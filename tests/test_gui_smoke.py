"""GUI 冒烟 —— offscreen 构造主窗口/各页并跑几轮空转，防 import/布局回归。

需要 PyQt5/pyqtgraph；无显示环境时用 offscreen 平台插件。
"""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PyQt5")
pytest.importorskip("pyqtgraph")
pytest.importorskip("numpy")

from litetool import settings as settings_mod                 # noqa: E402
from tests.fake_arm import make_state                         # noqa: E402

PAGE_KEYS = ("overview", "scene", "capture", "log", "machine", "fault", "joint",
             "cart", "zerog", "gripper", "params", "motion", "install", "activation",
             "firmware", "guide", "diag", "settings")


def _win():
    from PyQt5.QtWidgets import QApplication
    from litetool.gui.main_window import MainWindow
    app = QApplication.instance() or QApplication([])
    _ = app
    return MainWindow(settings_mod.Settings.load(None))


def test_mainwindow_constructs_and_ticks_offscreen():
    w = _win()
    w._tick()            # worker 无状态的空转分支
    w._tick_plot()
    w._apply_busy()
    w.close()


def test_nav_has_three_groups_and_all_pages_registered():
    w = _win()
    assert w.nav.topLevelItemCount() == 3, "监视/操作/参数 三个分组"
    assert w.stack.count() == len(PAGE_KEYS)
    for key in PAGE_KEYS:
        assert key in w.pages, f"缺页面 {key}"
    w.close()


def test_activate_raises_an_existing_window():
    """第二个实例启动时走这里：窗口已隐藏/最小化也要能重新显示。"""
    w = _win()
    w.show()
    w.hide()
    w.activate()
    assert w.isVisible()
    w.close()


def test_log_page_is_wired_to_main_window_logs():
    w = _win()
    assert w.pages["log"].table.rowCount() >= 1, "启动那行 INFO 应进入日志页"
    assert w.pages["log"].slog is w.slog
    w.close()


def test_tick_with_full_state_touches_every_page():
    """一帧真实形状的状态喂进去，各页都不该抛异常。"""
    w = _win()
    w.worker._state = make_state(n=7, q=[0.1 * i for i in range(7)])
    w._tick()
    assert w._n == 7
    assert w.pages["overview"].plot._n == 7
    assert w.pages["joint"].mj_row.n == 7
    assert w.pages["overview"].table.table.rowCount() == 7
    w.close()


def test_narrow_bench_1j_state_is_handled():
    """台架 1J：关节数变化要重建各页输入行，不能崩。"""
    w = _win()
    w.worker._state = make_state(n=1)
    w._tick()
    assert w._n == 1
    assert w.pages["joint"].mj_row.n == 1
    w.close()


def test_params_page_registered_with_full_table():
    w = _win()
    pg = w.pages["params"]
    assert pg.table.columnCount() == 8          # 1 参数列 + J1..J7
    assert pg.table.rowCount() >= 16
    w.close()


def test_tuning_guide_page_builds_and_reveals():
    from PyQt5.QtWidgets import QApplication
    from litetool.gui.pages.guide_page import TuningGuidePage
    app = QApplication.instance() or QApplication([])
    _ = app
    g = TuningGuidePage()
    assert len(g._key_widget) >= 33
    assert "kp" in g._key_widget and "gravity" in g._key_widget
    assert "FRICTION" in g._key_widget
    g.reveal("kp")
    g.reveal("FRICTION")
    g.close()


def test_guide_jump_from_params():
    """params.show_guide -> 切到指南页并定位。"""
    w = _win()
    w._on_guide("kp")
    assert w.current_page() is w.pages["guide"]
    w.close()


def test_window_min_height_is_usable():
    """`QStackedWidget` 的最小高度取所有页的 max —— 任何一页撑高都会废掉整个窗口。

    曾经关节页用竖排关节输入，页面 2500px 高，把窗口最小高度顶到 2500px。
    """
    w = _win()
    assert w.minimumSizeHint().height() < 900, (
        f"窗口最小高度 {w.minimumSizeHint().height()}px —— 某页太高了")
    w.close()


def test_overview_zoom_toggles_table():
    w = _win()
    ov = w.pages["overview"]
    # 用 isHidden()（显式隐藏态）而非 isVisible()：offscreen 下窗口未 show，
    # 子控件一律报 not visible，断言不出"被逻辑隐藏"这件事
    assert not ov.split.widget(0).isHidden()
    ov.btn_zoom.setChecked(True)
    assert ov.split.widget(0).isHidden()
    ov.btn_zoom.setChecked(False)
    assert not ov.split.widget(0).isHidden()
    w.close()


def test_motion_pages_start_locked():
    """所有会动臂的页面在解锁前一律禁用。"""
    w = _win()
    for key in ("machine", "joint", "cart", "zerog"):
        page = w.pages[key]
        for name in ("btn_home", "btn_mj", "btn_ready", "btn_mp", "btn"):
            b = getattr(page, name, None)
            if b is not None:
                assert not b.isEnabled(), f"{key}.{name} 未解锁却可用"
    w.close()


def test_scene_page_is_read_only_and_offline_safe():
    """3D 页不是运动页：不参与解锁，也不该在离线时崩。"""
    w = _win()
    scene = w.pages["scene"]
    assert scene not in (w.pages["machine"], w.pages["joint"])
    scene.set_online(False)
    assert "未连接" in scene.placeholder.text()
    scene.update_from(None)
    # 页面未 show，不应创建 OpenGL 控件；只允许空状态
    assert scene._view is None
    w.close()


def test_scene_page_handles_1j_bench():
    """1J 台架没有 7 轴模型：必须走空状态，不能套 7J 模型。"""
    w = _win()
    scene = w.pages["scene"]
    scene.update_from(make_state(n=1))
    assert "1J" in scene.placeholder.text()
    assert scene.stack.currentWidget() is scene.placeholder
    assert not scene.btn_iso.isEnabled()
    w.close()


def test_capture_and_diag_pages_idle_offline():
    w = _win()
    assert not w.pages["capture"].btn_start.isEnabled()
    assert not w.pages["diag"].btn_bench.isEnabled()
    w._apply_online(True, "test")
    assert w.pages["diag"].btn_bench.isEnabled()
    w.close()


def test_plot_has_no_in_plot_legend_to_clip_or_drag():
    """关节开关行取代了图内图例 —— 图例会被子图高度截掉，也不能再被拖走。"""
    w = _win()
    ov = w.pages["overview"]
    ov.set_joints(1)
    assert all(pi.legend is None for pi in ov.plot.plots)
    assert ov.plot.joints.n == 1
    w.close()


def test_activation_auto_read_uses_firmware_version():
    """连上自动读授权记录时，固件版本要已经喂进页面 —— 旧固件才能直接说"升级"。"""
    from PyQt5.QtWidgets import QApplication

    from litetool.sdk_worker import TaskResult

    w = _win()
    w.worker._firmware = "Litearm1.5.3-7J"

    def fake_submit(name, fn, on_done=None):
        # 旧固件：0x2F 被 SDK 等成超时，read_record 回 supported=None；
        # 页面用已经喂进来的固件版本把"升级固件"从"查链路"里分出来。
        # 不启动所有者线程/不跑 qWait：Qt 5.15.19 offscreen 下那条路径会偶发段错误。
        if on_done is not None:
            on_done(TaskResult(name, True, value={"supported": None}))

    w.worker.submit = fake_submit
    w._apply_online(True, "fake")
    QApplication.instance().processEvents()
    hint = w.pages["activation"].record_hint.text()
    assert "升级固件" in hint and "1.8.0" in hint, hint
    w.close()


def test_upgrading_locks_connect_and_unlock():
    """固件升级期间设备在 bootloader 里：连接/解锁入口必须锁死。"""
    w = _win()
    w._set_upgrading(True)
    assert not w.btn_conn.isEnabled()
    assert not w.unlock_cb.isEnabled()
    assert "升级中" in w.dot.text()
    w._set_upgrading(False)
    assert w.btn_conn.isEnabled()
    assert w.unlock_cb.isEnabled()
    assert "离线" in w.dot.text()
    w.close()


def test_upgrade_candidates_prefer_the_hint_then_our_arm_cdc(monkeypatch):
    """端口名重枚举后会变 —— 上次的口是提示，板载臂口（interface 1）才是"找回来"的依据。"""
    w = _win()
    rows = [{"device": "/dev/ttyACM0", "_ours": False, "_role": ""},
            {"device": "/dev/ttyACM1", "_ours": True, "_role": "arm"},
            {"device": "/dev/ttyACM2", "_ours": True, "_role": "gripper"},
            {"device": "/dev/ttyACM4", "_ours": True, "_role": "unknown"}]
    monkeypatch.setattr("litetool.gui.main_window.ports_mod.find_ports",
                        lambda: rows)
    assert w._upgrade_candidates("/dev/ttyACM9") == [
        "/dev/ttyACM9", "/dev/ttyACM1"]
    assert w._upgrade_candidates(None) == ["/dev/ttyACM1"]
    # 上一次的口现在被分类成夹爪口：不得再进入机械臂候选。
    assert w._upgrade_candidates("/dev/ttyACM2") == ["/dev/ttyACM1"]
    w.close()


def test_upgrade_candidates_never_fan_out_across_multiple_arm_boards(monkeypatch):
    """多块臂板同时在场：绝不从上次的口静默跳到另一块板。"""
    w = _win()
    rows = [{"device": "/dev/ttyACM1", "_ours": True, "_role": "arm"},
            {"device": "/dev/ttyACM2", "_ours": True, "_role": "gripper"},
            {"device": "/dev/ttyACM3", "_ours": True, "_role": "arm"}]
    monkeypatch.setattr("litetool.gui.main_window.ports_mod.find_ports",
                        lambda: rows)
    assert w._upgrade_candidates("/dev/ttyACM9") == ["/dev/ttyACM9"]
    assert w._upgrade_candidates("/dev/ttyACM1") == ["/dev/ttyACM1"]
    assert w._upgrade_candidates("/dev/ttyACM2") == []
    assert w._upgrade_candidates(None) == []
    w.close()


def test_upgrading_disables_the_gripper_page_controls():
    w = _win()
    try:
        page = w.pages["gripper"]
        assert page.btn_conn.isEnabled() == page.available
        w._set_upgrading(True)
        assert not page.btn_conn.isEnabled()
        assert not page.btn_stop.isEnabled()
        w._set_upgrading(False)
        assert page.btn_conn.isEnabled() == page.available
    finally:
        w.close()


def test_upgrade_reconnect_refreshes_gripper_channels(monkeypatch):
    w = _win()
    try:
        page = w.pages["gripper"]
        refreshed = []
        monkeypatch.setattr(page, "refresh_channels",
                            lambda: refreshed.append(1))
        monkeypatch.setattr(w, "_upgrade_candidates",
                            lambda hint: ["/dev/ttyACM1"])
        monkeypatch.setattr(w.worker, "open", lambda port: None)
        w.worker._firmware = "Litearm1.17.0"
        w._reconnect_after_upgrade("/dev/ttyACM0")
        assert refreshed == [1]
    finally:
        w.close()


def test_nav_list_exposes_public_item_and_tooltip_api():
    w = _win()
    try:
        item = w.nav.item("gripper")
        assert item is not None
        assert item.data(0, 0x0100) == "gripper"
        w.nav.set_tooltip("gripper", "custom tip")
        assert item.toolTip(0) == "custom tip"
    finally:
        w.close()


def test_upgrade_candidates_fall_back_to_a_lone_unknown_board_port(monkeypatch):
    """唯一板载口且接口号未知时，升级后重连同样沿用单口兼容回退。"""
    w = _win()
    rows = [{"device": "/dev/ttyACM0", "_ours": False, "_role": ""},
            {"device": "/dev/ttyACM2", "_ours": True, "_role": "unknown"}]
    monkeypatch.setattr("litetool.gui.main_window.ports_mod.find_ports",
                        lambda: rows)
    assert w._upgrade_candidates(None) == ["/dev/ttyACM2"]
    assert w._upgrade_candidates("/dev/ttyACM9") == [
        "/dev/ttyACM9", "/dev/ttyACM2"]
    w.close()


def test_stale_offline_signal_is_ignored_while_upgrading():
    """升级自己 close 掉 worker 的那条 False 如果晚于重连的 True 到达，必须丢掉。"""
    w = _win()
    w._upgrading = True
    w.worker._online = True
    w._connected = True
    w._on_online(False, "升级自己的 close（过期）")
    assert w._connected is True

    w._upgrading = False
    w.worker._online = False
    w._on_online(False, "真的掉了")
    assert w._connected is False
    w.close()
