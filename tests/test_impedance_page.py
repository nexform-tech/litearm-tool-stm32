"""关节阻抗页 —— 配置读写 / 门禁 / 测试结果 / 导出 / 主窗口接线。"""
from __future__ import annotations

import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402

pytest.importorskip("PyQt5")
from PyQt5.QtWidgets import QApplication, QMessageBox  # noqa: E402

from litetool import impedance as IM  # noqa: E402
from litetool import impedance_io as IO  # noqa: E402
from litetool.gui.pages import impedance_page as IP  # noqa: E402
from tests.fake_arm import FakeArm, make_state  # noqa: E402


class _Res:
    def __init__(self, ok, value=None, error=None):
        self.ok, self.value, self.error = ok, value, error


class _Recorder:
    def __init__(self, arm=None):
        self.sent = []
        self.arm = arm

    def __call__(self, name, fn, on_done=None):
        self.sent.append(name)
        if on_done is None:
            return
        if self.arm is None:
            on_done(_Res(False, None, RuntimeError("未连接")))
            return
        try:
            on_done(_Res(True, fn(self.arm)))
        except BaseException as e:  # noqa: BLE001
            on_done(_Res(False, None, e))


_APP = None


def _app():
    global _APP
    _APP = QApplication.instance() or QApplication([])
    return _APP


def _dialogs(monkeypatch, *, question=QMessageBox.Ok):
    calls = []

    def fake_warn(_parent, title, text, *a, **kw):
        calls.append(("warn", title, text))
        return QMessageBox.Ok

    def fake_question(_parent, title, text, *a, **kw):
        calls.append(("question", title, text))
        return question

    monkeypatch.setattr(IP.QMessageBox, "warning", fake_warn)
    monkeypatch.setattr(IP.QMessageBox, "question", fake_question)
    return calls


def _arm(*, opt_in=True):
    arm = FakeArm()
    arm.frame_period = 0
    arm.enable()
    if opt_in:
        IO.set_impedance_config(arm, IO.ImpedanceConfig())
    return arm


def _page(arm=None, st=None, armed=True, submit=True):
    _app()
    p = IP.ImpedancePage()
    rec = _Recorder(arm)
    logs = []
    p.set_log(lambda m, **kw: logs.append(m))
    if submit:
        p.set_submit(rec)
    p.set_online(True)
    p.set_armed(armed)
    p.update_from(st if st is not None else make_state(flags=0x200))
    return p, rec, logs


def _set_combo_data(combo, data):
    idx = combo.findData(data)
    assert idx >= 0
    combo.setCurrentIndex(idx)


def test_collect_params_and_mode_widgets():
    p, _rec, _logs = _page()
    params = p._collect_params()
    assert params.mode == IM.MODE_HOLD
    assert params.gain_mode == IM.GAIN_FIRMWARE
    assert params.loop_hz == pytest.approx(50.0)
    assert params.record is True
    assert p.spn_sweep_amp.isEnabled() is False
    assert p.spn_step_amp.isEnabled() is False
    assert p.spn_joint.isEnabled() is False
    assert p.ed_kp.isEnabled() is False

    _set_combo_data(p.cb_mode, IM.MODE_SWEEP)
    assert p.spn_sweep_amp.isEnabled() and p.spn_sweep_freq.isEnabled()
    assert not p.spn_step_amp.isEnabled()
    assert p.spn_joint.isEnabled() and p.spn_duration.isEnabled()
    _set_combo_data(p.cb_mode, IM.MODE_STEP)
    assert p.spn_step_amp.isEnabled() and p.spn_step_hold.isEnabled()
    assert p.spn_step_cycles.isEnabled()
    assert not p.spn_duration.isEnabled()
    assert p.spn_sweep_amp.isEnabled() is False

    _set_combo_data(p.cb_gain, IM.GAIN_CUSTOM)
    assert p.ed_kp.isEnabled() and p.ed_kd.isEnabled()
    p.ed_kp.setText("1, 2, 3, 4, 5, 6, 7")
    p.ed_kd.setText("0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7")
    q = p._collect_params()
    assert q.custom_kp == pytest.approx([1, 2, 3, 4, 5, 6, 7])
    p.ed_kp.setText("1, 2")
    with pytest.raises(ValueError):
        p._collect_params()


def test_cfg_defaults_read_write_and_local_errors(monkeypatch, tmp_path):
    arm = _arm(opt_in=False)
    p, rec, logs = _page(arm=arm)
    p._on_cfg_defaults()
    assert "尚未写入" in p.status.text()
    p.cfg_spins[0][0].setValue(150.0)
    _dialogs(monkeypatch, question=QMessageBox.Ok)
    p._on_cfg_write()
    assert rec.sent and arm.impedance_opt_in is True
    assert arm.impedance_config.kp[0] == pytest.approx(150.0)
    assert p._jf_state is not None and p._jf_state.opt_in is True
    assert "已写入 RAM" in p.status.text()
    assert any("写入 0x1E" in m for m in logs)

    # 读取配置覆盖表格
    arm.impedance_config.vel_max[0] = 4.5
    p._on_cfg_read()
    assert p.cfg_spins[4][0].value() == pytest.approx(4.5)
    assert "已读取阻抗配置与状态" in p.status.text()

    # tau_contact 超过 FakeArm J5 tau_max(12.5) -> 写入失败提示
    p.cfg_spins[2][4].setValue(20.0)
    p._on_cfg_write()
    assert "失败" in p.status.text() and "tau_max" in p.status.text()
    assert arm.impedance_config.tau_contact[4] == pytest.approx(2.0)

    # 固件拒绝 ERR{0x1E,0x02} -> 失败
    p.cfg_spins[2][4].setValue(2.0)
    arm._handle_impedance = lambda cmd, payload: ("ERR", bytes([cmd, 0x02]))
    p._on_cfg_write()
    assert "失败" in p.status.text()

    # 会话 active 中拒绝写配置
    arm._handle_impedance = None
    p._jf_state = IO.JointFollowState(opt_in=True, active=True)
    p._on_cfg_write()
    assert "已拒绝" in p.status.text() and "active" in p.status.text()


def test_start_gates(monkeypatch):
    _dialogs(monkeypatch)
    p, _rec, _logs = _page(armed=False)
    got = []
    p.start_req.connect(lambda params: got.append(params))
    p._on_start()
    assert got == [] and "运动解锁" in p.status.text()

    p.set_armed(True)
    p.update_from(make_state(flags=0))
    p._on_start()
    assert got == [] and "使能" in p.status.text()

    p.update_from(make_state(n=1, flags=0x200))
    p._on_start()
    assert got == [] and "7 关节" in p.status.text()

    p.update_from(make_state(flags=0x200, joint_fault=1))
    p._on_start()
    assert got == [] and "关节故障" in p.status.text()

    p.update_from(make_state(flags=0x200, mode=7))
    p._on_start()
    assert got == [] and "ZERO_G" in p.status.text()

    p.update_from(make_state(flags=0x200))
    p._jf_state = IO.JointFollowState(opt_in=False)
    p._on_start()
    assert got == [] and "opt-in=false" in p.status.text()


def test_start_confirm_cancel_and_emit(monkeypatch):
    calls = _dialogs(monkeypatch, question=QMessageBox.Cancel)
    p, _rec, _logs = _page(arm=_arm())
    p._jf_state = IO.JointFollowState(opt_in=True)
    got = []
    p.start_req.connect(lambda params: got.append(params))
    p._on_start()
    assert got == [] and any(k == "question" for k, _, _ in calls)
    assert "已取消" in p.status.text()

    _dialogs(monkeypatch, question=QMessageBox.Ok)
    p._on_start()
    assert len(got) == 1 and isinstance(got[0], IM.ImpedanceParams)
    assert p._running is True and p._result is None

    # hold 模式确认框不显示无关的 J3；sweep/step 才显示测试关节
    p._running = False
    p._runner = None
    calls2 = _dialogs(monkeypatch, question=QMessageBox.Ok)
    p._on_start()
    text_hold = [txt for kind, _t, txt in calls2 if kind == "question"][-1]
    assert "J3" not in text_hold
    p._running = False
    p._runner = None
    _set_combo_data(p.cb_mode, IM.MODE_SWEEP)
    calls3 = _dialogs(monkeypatch, question=QMessageBox.Ok)
    p._on_start()
    text_sweep = [txt for kind, _t, txt in calls3 if kind == "question"][-1]
    assert "J3" in text_sweep


def test_invalid_params_blocks_start(monkeypatch):
    calls = _dialogs(monkeypatch)
    p, _rec, _logs = _page(arm=_arm())
    p._jf_state = IO.JointFollowState(opt_in=True)
    _set_combo_data(p.cb_gain, IM.GAIN_CUSTOM)
    p.ed_kp.setText("1, 2, 3")
    got = []
    p.start_req.connect(lambda params: got.append(params))
    p._on_start()
    assert got == [] and any(k == "warn" for k, _, _ in calls)
    assert "失败" in p.status.text()


def test_progress_result_live_table_and_exports(monkeypatch, tmp_path):
    arm = _arm()
    _dialogs(monkeypatch, question=QMessageBox.Ok)
    p, _rec, logs = _page(arm=arm)
    p._jf_state = IO.JointFollowState(opt_in=True)
    p.spn_duration.setValue(0.12)
    p.spn_loop_hz.setValue(50.0)
    _set_combo_data(p.cb_mode, IM.MODE_HOLD)
    _set_combo_data(p.cb_gain, IM.GAIN_FIRMWARE)

    def run_now(params):
        runner = IM.ImpedanceRunner(params, progress=p.on_impedance_progress)
        p.mark_started(runner)
        try:
            res = runner.run(arm)
            p.on_impedance_done(_Res(True, res))
        except BaseException as e:  # noqa: BLE001
            p.on_impedance_done(_Res(False, None, e))

    p.start_req.connect(run_now)
    p._on_start()
    assert p._result is not None and p._running is False
    assert p._samples
    assert p._result["mode"] == IM.MODE_HOLD
    assert p.live_tbl.item(0, 1).text() != "—"
    assert p.live_tbl.item(0, 7).text() != "—"
    assert "模式 hold" in p.summary_lbl.text()
    assert "阻抗测试完成" in p.progress_lbl.text()
    assert "阻抗测试完成" in p.status.text()
    assert any("[OK] 阻抗测试完成" in m for m in logs)
    assert p.btn_export.isEnabled() and p.btn_csv.isEnabled()

    out_json = tmp_path / "imp.json"
    out_csv = tmp_path / "imp.csv"

    def fake_expand(path):
        return str(out_json if path.endswith(".json") else out_csv)

    monkeypatch.setattr(IP.os.path, "expanduser", fake_expand)
    p._on_export_json()
    p._on_export_csv()
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert data["mode"] == IM.MODE_HOLD and "samples" not in data
    assert "metrics" in data and "exported_at" in data
    lines = out_csv.read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("t,q_cmd1,")
    assert "phase7" in lines[0]
    assert len(lines) == 1 + len(p._samples)


def test_stop_cancel_and_done_states():
    p, _rec, logs = _page(arm=_arm())

    class _R:
        def __init__(self):
            self.cancelled = False

        def cancel(self):
            self.cancelled = True

    r = _R()
    p._running = True
    p._runner = r
    p._on_stop()
    assert r.cancelled is True
    assert not p.btn_stop.isEnabled()
    assert "正在停止" in p.status.text()
    p._running = True
    p._runner = r
    assert p.cancel_running() is True

    p.on_impedance_done(_Res(False, None, IM.ImpedanceCancelled("user")))
    assert "已取消阻抗测试" in p.status.text()
    assert any("阻抗测试已取消" in m for m in logs)

    p.on_impedance_done(_Res(False, None, IM.ImpedanceError("not enabled")))
    assert "失败" in p.status.text() and "not enabled" in p.status.text()
    assert any("[ERR] 阻抗测试失败" in m for m in logs)


def test_retranslate_english_result_and_live_table():
    from litetool import i18n
    from litetool.gui import i18n_ui

    p, _rec, _logs = _page(arm=_arm())
    p._result = {
        "mode": IM.MODE_HOLD, "frames_sent": 10, "duration_s": 0.2,
        "loop_hz_actual": 50.0, "max_loop_gap_s": 0.02,
        "metrics": {
            "max_abs_err": 0.01, "max_abs_tau": 2.0,
            "jf_protecting_ticks": 0, "contact_mask_union": 0,
            "recover_mask_union": 0,
            "joints": [{"peak_abs_err": 0.01, "peak_abs_tau": 2.0}] * 7,
        },
    }
    p._last_tick = {
        "target_q": [0.0] * 7, "q": [0.0] * 7, "dq": [0.0] * 7,
        "tau": [0.0] * 7, "phases": [0, 1, 2, 0, 0, 0, 0],
        "peak_err": [0.01] * 7, "peak_tau": [2.0] * 7,
    }
    p._jf_state = IO.JointFollowState(opt_in=True, active=True, phase=[0] * 7)
    i18n.set_language("en")
    try:
        i18n_ui.retranslate_all()
        p.retranslate()
        assert "Mode hold" in p.summary_lbl.text()
        assert "opt-in" in p.lbl_opt_in.text() and "Yes" in p.lbl_opt_in.text()
        assert "opt-in：Yes" == p.lbl_opt_in.text()
        assert "FREE" in p.lbl_phases.text()
        assert "kp stiffness" in p._cfg_label_items[0].text()
        # live 表头由 tr_header 登记，英文切换已重写
        assert p.live_tbl.horizontalHeaderItem(1).text() == "Target q(rad)"
        assert p.live_tbl.item(1, 6).text() == "CONTACT"
        text = " ".join([p.status.text(), p.summary_lbl.text(),
                         p.progress_lbl.text(), p.lbl_phases.text(),
                         p.lbl_flags.text()] +
                        [p._cfg_label_items[i].text() for i in range(5)])
        assert not any("\u4e00" <= ch <= "\u9fff" for ch in text)
    finally:
        i18n.set_language("zh")
        i18n_ui.retranslate_all()
        p.retranslate()


def test_offline_ignores_late_callbacks():
    p, _rec, _logs = _page(arm=_arm())
    p._result = {"mode": "hold"}
    p.set_online(False)
    assert p._result is None
    p.on_impedance_done(_Res(True, {"mode": "hold"}))
    assert p._result is None
    assert "离线" in p.status.text()


def test_main_window_impedance_gate_and_flow():
    import time

    from litetool import settings as settings_mod
    from litetool.gui.main_window import MainWindow
    from litetool.sdk_worker import TaskResult

    app = _app()
    w = MainWindow(settings_mod.Settings.load(None))
    arm = _arm()
    arm.frame_period = 0.002
    w.worker._factory = lambda port: arm
    w.worker.open(None)
    w._apply_online(True, "test")

    def pump(pred, timeout=5.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            app.processEvents()
            if pred():
                return True
            time.sleep(0.005)
        app.processEvents()
        return pred()

    try:
        assert pump(lambda: w._n == 7)
        page = w.pages["impedance"]
        # 配置/状态读取走主窗口注入的 submit
        page._on_cfg_read()
        assert pump(lambda: not page._busy and not w.worker.busy)
        assert page._jf_state is not None and page._jf_state.opt_in is True
        params = IM.ImpedanceParams(
            mode=IM.MODE_HOLD, duration_s=0.12, loop_hz=50.0,
            gain_mode=IM.GAIN_FIRMWARE, record=True, sample_hz=100.0)
        w._on_impedance_start(params)          # 未解锁 -> 拒绝
        assert not page._running and "已拒绝" in page.status.text()

        w.unlock_cb.setChecked(True)
        w._on_impedance_start(params)
        assert pump(lambda: page._result is not None)
        assert pump(lambda: not w.worker.busy)
        assert page._result["mode"] == IM.MODE_HOLD
        assert "阻抗测试完成" in page.status.text()
        assert len([c for c in arm.calls if c[0] == "joint_follow"]) >= 2
        assert len([c for c in arm.calls if c[0] == "movej"]) >= 1

        calls = []
        page.cancel_running = lambda: calls.append(1) or False
        w.unlock_cb.setChecked(False)
        assert calls

        before = w._last_exc
        w._on_task(TaskResult("关节阻抗测试", False,
                              error=IM.ImpedanceCancelled("user")), None)
        assert w._last_exc is before
        assert any("[INFO] 关节阻抗测试 已取消" in s for s in w._log_tail)
        assert not any("[ERR] 关节阻抗测试" in s for s in w._log_tail)
    finally:
        w.close()
