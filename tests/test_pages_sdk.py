"""页面 → SDK 的端到端接线 —— 用真 `SdkWorker` 驱动假 `Arm`。

单元测试各自验形状，这一层验**接线**：用户点一下按钮，最终真的落到哪个 SDK 调用上。
"功能全覆盖"这句话只有在这里才被真正验证 —— 少接一根线，这里就会红。
"""
import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PyQt5")
pytest.importorskip("pyqtgraph")
pytest.importorskip("numpy")

from PyQt5.QtWidgets import QApplication                     # noqa: E402

from litetool import settings as settings_mod                # noqa: E402
from litetool.gui.main_window import MainWindow              # noqa: E402
from tests.fake_arm import FakeArm, make_state               # noqa: E402


def pump(app, pred, timeout=4.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        app.processEvents()
        if pred():
            return True
        time.sleep(0.005)
    app.processEvents()
    return pred()


@pytest.fixture
def win():
    app = QApplication.instance() or QApplication([])
    w = MainWindow(settings_mod.Settings.load(None))
    arm = FakeArm()
    w.worker._factory = lambda port: arm
    w.worker.open(None)
    w._apply_online(True, "test")
    assert pump(app, lambda: w._n == 7)
    # 本文件验的是「接线」不是「闸门」—— 先把运动解锁，否则每条运动命令都会被
    # MainWindow 的 _motion_denied 挡掉（闸门本身由 test_safety_ui 覆盖）
    w.unlock_cb.setChecked(True)
    assert w._armed
    yield w, arm, app
    w.close()


def calls_of(arm, name):
    return [c for c in arm.calls if c[0] == name]


# ---------------------------------------------------------------- 整机
def test_enable_and_disable_reach_sdk(win):
    w, arm, app = win
    w._on_ctrl_cmd("enable")
    assert pump(app, lambda: calls_of(arm, "enable"))
    w._on_ctrl_cmd("disable")
    assert pump(app, lambda: calls_of(arm, "disable"))


def test_home_confirmed_reaches_sdk(win, monkeypatch):
    from PyQt5.QtWidgets import QMessageBox
    w, arm, app = win
    monkeypatch.setattr("litetool.gui.main_window.QMessageBox.question",
                        lambda *a, **k: QMessageBox.Ok)
    w._on_ctrl_cmd("home")
    assert pump(app, lambda: calls_of(arm, "home"))


def test_home_resyncs_joint_targets(win, monkeypatch):
    """回零成功后目标框必须跟到最终实测位，不能留着就绪姿态。"""
    from PyQt5.QtWidgets import QMessageBox
    from litetool.gui.pages.joint_page import READY_POSE
    w, arm, app = win
    monkeypatch.setattr("litetool.gui.main_window.QMessageBox.question",
                        lambda *a, **k: QMessageBox.Ok)
    w.pages["joint"].mj_row.set_value(list(READY_POSE))
    w._on_ctrl_cmd("home")
    assert pump(app, lambda: calls_of(arm, "home"))
    expected = [0.1 * i for i in range(7)]      # FakeArm home 的最终实测位
    assert pump(app, lambda: w.pages["joint"].mj_row.value() == pytest.approx(expected))


def test_joint_movej_does_not_overwrite_a_fresh_target(win, monkeypatch):
    """关节页自己下发的 movej 结束后，不能把操作员刚输入的下一目标冲掉。"""
    from PyQt5.QtWidgets import QMessageBox
    w, arm, app = win
    monkeypatch.setattr("litetool.gui.main_window.QMessageBox.warning",
                        lambda *a, **k: QMessageBox.Ok)
    w.pages["joint"].mj_row.set_value([1.0] * 7)
    w._on_movej([0.0] * 7)
    assert pump(app, lambda: calls_of(arm, "movej"))
    time.sleep(0.05)
    app.processEvents()
    assert w.pages["joint"].mj_row.value() == [1.0] * 7


def test_clear_faults_and_reset_reach_sdk(win, monkeypatch):
    from PyQt5.QtWidgets import QMessageBox
    w, arm, app = win
    monkeypatch.setattr("litetool.gui.main_window.QMessageBox.question",
                        lambda *a, **k: QMessageBox.Ok)
    w._on_ctrl_cmd("clear_faults")
    assert pump(app, lambda: calls_of(arm, "clear_faults"))
    w._on_ctrl_cmd("reset")
    assert pump(app, lambda: calls_of(arm, "reset"))


def test_speed_and_park_reach_sdk(win):
    w, arm, app = win
    w._on_set_speed(35)
    assert pump(app, lambda: any(c[1] == 35 for c in calls_of(arm, "set_speed")))
    assert w._speed_percent == 35
    w.pages["machine"].park_req.emit()
    assert pump(app, lambda: calls_of(arm, "park"))


def _arm_speed_sync(w):
    """测试里显式重置"待对齐"状态 —— 不依赖 QTimer 有没有先跑过。"""
    w._speed_sync_pending = True
    w._speed_sync_prev_q = None
    w._speed_sync_still = 0


def test_connect_syncs_firmware_governor_when_idle(win):
    """上次会话残留的固件限速必须在新会话里被清掉 —— 0x21 没有读回命令。"""
    w, arm, app = win
    arm.calls.clear()
    _arm_speed_sync(w)
    w.worker._state = make_state(n=7, mode=0, flags=0)      # INIT / disabled
    w._tick()
    assert pump(app, lambda: calls_of(arm, "set_speed"))
    assert calls_of(arm, "set_speed")[0][1] == 20          # default_speed 0.2 → 20%


def test_governor_sync_waits_while_joints_move(win):
    w, arm, app = win
    arm.calls.clear()
    _arm_speed_sync(w)
    for i in range(12):
        w.worker._state = make_state(n=7, mode=1, flags=0x200,
                                     q=[0.1 + 0.01 * i] * 7)
        w._tick()
    app.processEvents()
    time.sleep(0.05)
    app.processEvents()
    assert not calls_of(arm, "set_speed")


def test_governor_sync_after_arm_holds_still(win):
    """使能 + MOVE_J 的静止保持：连续 0.5 s 不动后允许对齐。"""
    w, arm, app = win
    arm.calls.clear()
    _arm_speed_sync(w)
    st = make_state(n=7, mode=1, flags=0x200)               # enabled, MOVE_J
    for _ in range(12):
        w.worker._state = st
        w._tick()
    assert pump(app, lambda: calls_of(arm, "set_speed"))
    assert calls_of(arm, "set_speed")[0][1] == 20


def test_global_speed_default_is_a_low_start(win):
    """整机页默认速度来自 config 的 default_speed（0.2 → 20%），不是全速。"""
    w, arm, app = win
    assert w._speed_percent == 20
    assert w.pages["machine"].speed.value() == 20
    assert w.pages["machine"].speed_lbl.text() == "20%"


def test_global_speed_is_the_movej_speed(win, monkeypatch):
    """issue #54：全局百分比就是 movej 的 speed，不再乘页面速度。"""
    from PyQt5.QtWidgets import QMessageBox
    w, arm, app = win
    monkeypatch.setattr("litetool.gui.main_window.QMessageBox.warning",
                        lambda *a, **k: QMessageBox.Ok)
    w._on_set_speed(50)
    assert pump(app, lambda: calls_of(arm, "set_speed"))
    w._on_movej([0.0] * 7)
    assert pump(app, lambda: calls_of(arm, "movej"))
    assert calls_of(arm, "movej")[0][1] == ([0.0] * 7, pytest.approx(0.5))

    arm.calls.clear()
    w.pages["cart"].btn_ready.click()
    assert pump(app, lambda: calls_of(arm, "movej"))
    _q, speed = calls_of(arm, "movej")[0][1]
    assert speed == pytest.approx(0.5)


def test_global_speed_is_the_movep_and_jog_speed(win, monkeypatch):
    from PyQt5.QtWidgets import QMessageBox
    w, arm, app = win
    monkeypatch.setattr("litetool.gui.main_window.QMessageBox.warning",
                        lambda *a, **k: QMessageBox.Ok)
    w._on_set_speed(50)
    assert pump(app, lambda: calls_of(arm, "set_speed"))
    w._on_movep([0.30, 0.0, 0.35, 3.1416, 0.0, 0.0])
    assert pump(app, lambda: calls_of(arm, "move_p"))
    assert calls_of(arm, "move_p")[0][1][1] == pytest.approx(0.5)

    arm.calls.clear()
    w._on_jog_step("X", "translate", 0.005, "base", 1)
    assert pump(app, lambda: calls_of(arm, "move_l"))
    _pose, speed, _wait = calls_of(arm, "move_l")[0][1]
    assert speed == pytest.approx(0.5)


def test_global_speed_zero_blocks_motion(win):
    w, arm, app = win
    w._on_set_speed(0)
    assert pump(app, lambda: calls_of(arm, "set_speed"))
    w._on_movej([0.0] * 7)
    app.processEvents()
    time.sleep(0.05)
    app.processEvents()
    assert not calls_of(arm, "movej")


def test_status_now_reports_metrics(win):
    w, arm, app = win
    w._on_status_now()
    assert pump(app, lambda: "seq=" in w.pages["machine"].status_lbl.text())


# ---------------------------------------------------------------- 关节
def test_movej_reaches_sdk(win, monkeypatch):
    from PyQt5.QtWidgets import QMessageBox
    w, arm, app = win
    monkeypatch.setattr("litetool.gui.main_window.QMessageBox.warning",
                        lambda *a, **k: QMessageBox.Ok)
    w._on_movej([0.0] * 7)
    assert pump(app, lambda: calls_of(arm, "movej"))
    assert calls_of(arm, "movej")[0][1] == ([0.0] * 7, pytest.approx(0.2))


def test_cart_ready_pose_reaches_sdk(win, monkeypatch):
    """笛卡尔页的「就绪姿态」最终落在 movej，且目标是按轴数裁剪的 READY_POSE。"""
    from PyQt5.QtWidgets import QMessageBox
    from litetool.gui.pages.joint_page import READY_POSE
    w, arm, app = win
    monkeypatch.setattr("litetool.gui.main_window.QMessageBox.warning",
                        lambda *a, **k: QMessageBox.Ok)
    w.pages["joint"].mj_row.set_value([2.0] * 7)
    w.pages["cart"].btn_ready.click()
    assert pump(app, lambda: calls_of(arm, "movej"))
    q, _speed = calls_of(arm, "movej")[0][1]
    assert q == list(READY_POSE)
    # 笛卡尔页发起的就绪姿态到点后，关节页目标框回填最终实测位。
    assert pump(app, lambda: w.pages["joint"].mj_row.value()
                == pytest.approx([0.1 * i for i in range(7)]))


def test_move_js_mit_one_mit_all_reach_sdk(win, monkeypatch):
    from PyQt5.QtWidgets import QMessageBox
    w, arm, app = win
    monkeypatch.setattr("litetool.gui.main_window.QMessageBox.warning",
                        lambda *a, **k: QMessageBox.Ok)
    w._on_move_js([0.0] * 7, [0.0] * 7, None)
    assert pump(app, lambda: calls_of(arm, "move_js"))
    w._on_mit_one(2, 0.0, 0.0, 30.0, 2.0, 0.0)
    assert pump(app, lambda: calls_of(arm, "send_mit"))
    w._on_mit_all([0.0] * 7, [0.0] * 7, [30.0] * 7, [2.0] * 7, [0.0] * 7)
    assert pump(app, lambda: calls_of(arm, "send_mit_all"))


# ---------------------------------------------------------------- 笛卡尔
def test_get_tcp_and_ik_report_back(win, monkeypatch):
    from PyQt5.QtWidgets import QMessageBox
    w, arm, app = win
    w._on_get_tcp()
    assert pump(app, lambda: w.pages["cart"]._tcp is not None)
    monkeypatch.setattr("litetool.gui.main_window.QMessageBox.warning",
                        lambda *a, **k: QMessageBox.Ok)
    w._on_ik([0.3, 0.0, 0.35, 3.14, 0.0, 0.0], None)
    assert pump(app, lambda: w.pages["cart"].ik_out.toPlainText())


def test_movep_reaches_sdk(win, monkeypatch):
    from PyQt5.QtWidgets import QMessageBox
    w, arm, app = win
    monkeypatch.setattr("litetool.gui.main_window.QMessageBox.warning",
                        lambda *a, **k: QMessageBox.Ok)
    w._on_movep([0.30, 0.0, 0.35, 3.1416, 0.0, 0.0])
    assert pump(app, lambda: calls_of(arm, "move_p"))


# ---------------------------------------------------------------- 零重力 / 采集 / 诊断
def test_zero_g_start_and_stop_reach_sdk(win):
    w, arm, app = win
    w._on_zero_g(True)
    assert pump(app, lambda: calls_of(arm, "zero_g_start"))
    assert pump(app, lambda: w.pages["zerog"].btn.isChecked())
    w._on_zero_g(False)
    assert pump(app, lambda: calls_of(arm, "zero_g_stop"))
    assert pump(app, lambda: not w.pages["zerog"].btn.isChecked())


def test_capture_start_read_dump_reach_sdk(win, tmp_path):
    """注意 pump 的条件要落在**界面已更新**上：worker 记下调用 ≠ GUI 已处理回调。"""
    w, arm, app = win
    page = w.pages["capture"]
    page.n_ticks.setValue(30)
    page.btn_start.click()
    assert pump(app, lambda: "已开始记录 30 拍" in page.prog_lbl.text())
    page.btn_prog.click()
    assert pump(app, lambda: "42 拍" in page.prog_lbl.text())
    page.btn_read.click()
    assert pump(app, lambda: "读回 3 拍" in page.prog_lbl.text())
    page.btn_capture.click()
    assert pump(app, lambda: calls_of(arm, "log.capture"))


def test_capture_dump_writes_file(win, tmp_path, monkeypatch):
    w, arm, app = win
    out = tmp_path / "cap.bin"
    monkeypatch.setattr("litetool.gui.pages.capture_page.QFileDialog.getSaveFileName",
                        lambda *a, **k: (str(out), ""))
    w.pages["capture"].btn_dump.click()
    assert pump(app, lambda: calls_of(arm, "log.dump"))
    # FakeArm 先记调用、再写文件 —— 只等调用会跟写盘赛跑（Windows CI 上实际输过）。
    assert pump(app, lambda: out.exists() and out.stat().st_size > 0)


def test_kin_bench_parsed_into_diag_page(win):
    w, arm, app = win
    w._on_bench()
    assert pump(app, lambda: calls_of(arm, "kin_bench"))
    assert pump(app, lambda: w.pages["diag"].vals["reply_dropped"].text() == "1")
    assert w.pages["diag"].vals["loop_overruns"].text() == "2"
    assert w.pages["diag"].vals["reg_req"].text() == "14"
    assert w.pages["diag"].vals["reg_reply"].text() == "13"
    assert w.pages["diag"].vals["struct_reject"].text() == "0"
    assert w.pages["diag"].vals["save_ack4"].text() == "7"
    assert w.pages["diag"].vals["cmode_unseen"].text() == "0"
    assert w.pages["diag"].vals["cmode_mask"].text() == "0x7F"
    assert w.pages["diag"].vals["cmode_heal"].text() == "0"
    assert w.pages["diag"].vals["bad_len"].text() == "0"
    assert w.pages["diag"].vals["rxs_axes"].text() == \
        "J1:101 J2:102 J3:103 J4:104 J5:105 J6:106 J7:107"
    assert "LOOP14000" in w.pages["diag"].raw.toPlainText()
    assert "LINKS rxs0=101" in w.pages["diag"].raw.toPlainText()


# ---------------------------------------------------------------- 参数页
def test_params_refresh_reads_through_sdk(win):
    """参数页 [刷新当前] 必须真的走 SDK 的 params/ff 读口。"""
    w, arm, app = win
    pg = w.pages["params"]
    pg._on_refresh()
    assert pump(app, lambda: pg._device_synced)
    assert len(calls_of(arm, "get_joint_param")) == 7
    assert calls_of(arm, "get_ff_scalar")
    assert pg.btn_apply_all.isEnabled()


# ---------------------------------------------------------------- 台架 1J
def test_ik_on_1j_bench_does_not_send_bad_seed():
    """台架 1J：实测角只有 1 个，不能当 IK 种子喂给 SDK（它要 7 个模型轴）。

    真 SDK 会抛 `q_seed 需 7 个`；替身原先不校验，把这条真缺陷藏住了 —— 现在会。
    """
    app = QApplication.instance() or QApplication([])
    w = MainWindow(settings_mod.Settings.load(None))
    arm = FakeArm(n=1)
    w.worker._factory = lambda port: arm
    w.worker.open(None)
    w._apply_online(True, "bench")
    try:
        assert pump(app, lambda: w._n == 1)
        assert w.pages["cart"]._seed_q and len(w.pages["cart"]._seed_q) == 1
        w._on_ik([0.3, 0.0, 0.35, 0.0, 0.0, 0.0], w.pages["cart"]._seed_q)
        assert pump(app, lambda: w.pages["cart"].ik_out.toPlainText())
        txt = w.pages["cart"].ik_out.toPlainText()
        assert "失败" not in txt, f"台架 IK 失败: {txt}"
        # 真正发给 SDK 的 seed 必须是 None（由 SDK 按模型轴构造）
        _, seed = calls_of(arm, "ik")[0][1]
        assert seed is None, f"喂了长度 {len(seed)} 的种子给 SDK"
    finally:
        w.close()


# ---------------------------------------------------------------- 安装方向 / IMU
def test_install_imu_live_reaches_page_and_stops_on_nav(win):
    """实时 IMU 经 SdkWorker 空闲拍 → 信号桥 → 安装方向页；切页自动停止。"""
    w, arm, app = win
    pg = w.pages["install"]
    pg.btn_imu_live.click()
    assert pg._imu_live_on is True
    assert pump(app, lambda: pg._imu_live_sample is not None, timeout=2.0)
    txt = pg.lbl_imu_live.text()
    assert "gravity_base" in txt and "accel" in txt and "gyro" in txt
    w._on_nav("overview")
    assert pg._imu_live_on is False
    assert not pg.btn_imu_live.isChecked()
    assert pg.lbl_imu_live.text() != ""      # 保留最后值并标明已停止
