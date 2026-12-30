"""碰撞检测页 —— 离线（FakeArm）页面逻辑与闸门测试。"""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402

pytest.importorskip("PyQt5")
from PyQt5.QtWidgets import QApplication, QMessageBox  # noqa: E402

from litetool import contact_io as C  # noqa: E402
from litetool.gui.pages import contact_page as CP  # noqa: E402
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


def _page(arm=None, st=None):
    _app()
    p = CP.ContactPage()
    rec = _Recorder(arm)
    p.set_submit(rec)
    p.set_online(True)
    p.update_from(st if st is not None else make_state(flags=0))
    return p, rec


def _dialogs(monkeypatch, *, question=QMessageBox.Ok):
    calls = []

    def fake_warn(_parent, title, text, *a, **kw):
        calls.append(("warn", title, text))
        return QMessageBox.Ok

    def fake_question(_parent, title, text, *a, **kw):
        calls.append(("question", title, text))
        return question

    monkeypatch.setattr(CP.QMessageBox, "warning", fake_warn)
    monkeypatch.setattr(CP.QMessageBox, "question", fake_question)
    return calls


def _arm_with_state():
    arm = FakeArm()
    arm.enable()
    arm.contact_configured = True
    arm.contact_config = C.default_config()
    arm.contact_config.enabled = True
    arm.contact_phase = C.PHASE_ARMED
    arm.contact_enabled = True
    arm.contact_latched = False
    arm.contact_mode_level = 6
    arm.contact_residual = [0.01 * i for i in range(7)]
    arm.contact_peak = [0.02 * i for i in range(7)]
    return arm


# ---------------------------------------------------------------- 读取/渲染
def test_read_populates_state_mode_and_table():
    arm = _arm_with_state()
    p, rec = _page(arm=arm, st=make_state(flags=0x200))
    assert p._state is None
    p._on_read_all()
    assert rec.sent and "读取状态与模式" in rec.sent[0]
    assert p._state is not None and p._state.phase == C.PHASE_ARMED
    assert p._mode is not None and p._mode.level == 6
    assert "已武装" in p.lbl_phase.text()
    assert p.tbl.item(0, 1).text() == f"{C.DEFAULT_THRESHOLD[0]:.3f}"
    assert "碰撞状态与模式" in p.status.text()
    assert p.btn_read.isEnabled()


def test_read_mode_backfills_raw_thresholds_from_level():
    arm = _arm_with_state()
    arm.contact_config.threshold = [1.0] * 7
    arm.contact_config.hard_threshold = [2.0] * 7
    arm.contact_mode_level = 4  # scale 1.25
    p, _rec = _page(arm=arm, st=make_state(flags=0x200))
    p._on_read_all()
    assert p._mode.threshold[0] == pytest.approx(1.25)
    assert p._th_spins[0].value() == pytest.approx(1.0, abs=1e-4)
    assert p._hard_spins[0].value() == pytest.approx(2.0, abs=1e-4)
    assert p.spn_level.value() == 4


def test_unsupported_firmware_reports_error():
    arm = FakeArm()
    arm.contact_supported = False
    p, _rec = _page(arm=arm)
    p._on_read_all()
    assert "1.18.0" in p.status.text() or "不支持" in p.status.text()


def test_status_flags_bit12_shows_hint():
    p, _rec = _page(arm=_arm_with_state(),
                    st=make_state(flags=0x1000))
    assert not p.hint_lbl.isHidden()
    assert "锁存" in p.hint_lbl.text()
    assert "CONTACT_LATCHED" in p.lbl_frame.text()


# ---------------------------------------------------------------- 模式
def test_apply_mode_sends_payload_and_updates_arm(monkeypatch):
    _dialogs(monkeypatch, question=QMessageBox.Ok)
    arm = _arm_with_state()
    p, rec = _page(arm=arm, st=make_state(flags=0x200))
    p.cmb_response.setCurrentIndex(p.cmb_response.findData(C.RESPONSE_WARN))
    p.spn_level.setValue(4)
    p.chk_static.setChecked(False)
    p.chk_auto_clear.setChecked(True)
    p.spn_auto_ms.setValue(500)
    p._on_apply_mode()
    assert rec.sent
    assert arm.contact_mode_response == C.RESPONSE_WARN
    assert arm.contact_mode_level == 4
    assert arm.contact_mode_static is False
    assert arm.contact_mode_auto_clear is True
    assert arm.contact_mode_auto_clear_ms == 500
    assert "已下发碰撞模式" in p.status.text()
    assert p._busy is False


def test_latched_rejection_maps_to_error_text():
    arm = _arm_with_state()
    arm.contact_latched = True
    p, _rec = _page(arm=arm, st=make_state(flags=0x1000))
    p._on_apply_mode()
    assert "失败" in p.status.text()
    assert "锁存" in p.status.text()


# ---------------------------------------------------------------- 阈值配置
def test_invalid_config_blocks_without_sending(monkeypatch):
    calls = _dialogs(monkeypatch)
    p, rec = _page(arm=_arm_with_state(), st=make_state(flags=0x200))
    p._hard_spins[0].setValue(p._th_spins[0].value())   # 硬 <= 软
    p._on_apply_cfg()
    assert rec.sent == []
    assert any(k == "warn" and "配置无效" in t for k, t, _ in calls)
    assert "配置无效" in p.status.text()


def test_apply_config_asks_confirm_when_arm_enabled(monkeypatch):
    calls = _dialogs(monkeypatch, question=QMessageBox.Cancel)
    arm = _arm_with_state()
    p, rec = _page(arm=arm, st=make_state(flags=0x200))
    p.chk_enabled.setChecked(True)
    p._on_apply_cfg()
    assert rec.sent == []
    assert any(k == "question" for k, _, _ in calls)
    assert "已取消" in p.status.text()

    calls = _dialogs(monkeypatch, question=QMessageBox.Ok)
    p._on_apply_cfg()
    assert rec.sent
    assert arm.contact_configured
    assert arm.contact_config.enabled is True
    assert "已下发阈值配置" in p.status.text()


def test_apply_config_packs_controls(monkeypatch):
    _dialogs(monkeypatch, question=QMessageBox.Ok)
    arm = _arm_with_state()
    p, rec = _page(arm=arm, st=make_state(flags=0x200))
    p.spn_min_joints.setValue(2)
    p.spn_debounce.setValue(4)
    p.spn_hard_debounce.setValue(5)
    p.spn_leak.setValue(0.5)
    p.spn_ko.setValue(42.0)
    p._dead_spins[0].setValue(0.15)
    p._th_spins[0].setValue(0.8)
    p._hard_spins[0].setValue(1.8)
    p._on_apply_cfg()
    assert rec.sent
    cfg = arm.contact_config
    assert cfg.min_joints == 2 and cfg.debounce_cycles == 4
    assert cfg.hard_debounce_cycles == 5
    assert cfg.leak == pytest.approx(0.5)
    assert cfg.ko[0] == pytest.approx(42.0)
    assert cfg.deadband[0] == pytest.approx(0.15)
    assert cfg.threshold[0] == pytest.approx(0.8)
    assert cfg.hard_threshold[0] == pytest.approx(1.8)


def test_reset_defaults_only_updates_controls():
    p, rec = _page(arm=_arm_with_state())
    p._th_spins[0].setValue(9.0)
    p._on_reset_defaults()
    assert p._th_spins[0].value() == pytest.approx(C.DEFAULT_THRESHOLD[0])
    assert rec.sent == []
    assert "尚未下发" in p.status.text()


# ---------------------------------------------------------------- 操作
def test_calibrate_requires_enabled_arm(monkeypatch):
    _dialogs(monkeypatch)
    p, rec = _page(arm=_arm_with_state(), st=make_state(flags=0))
    p._on_calibrate()
    assert rec.sent == []
    assert "须先使能" in p.status.text()


def test_calibrate_confirm_and_send(monkeypatch):
    calls = _dialogs(monkeypatch, question=QMessageBox.Cancel)
    arm = _arm_with_state()
    p, rec = _page(arm=arm, st=make_state(flags=0x200))
    p._on_calibrate()
    assert rec.sent == [] and any(k == "question" for k, _, _ in calls)

    _dialogs(monkeypatch, question=QMessageBox.Ok)
    p._on_calibrate()
    assert rec.sent
    assert any(cmd == C.CMD_CONTACT_CALIBRATE
               for cmd, _pl, _g in arm.frames)
    assert "标定已启动" in p.status.text()


def test_clear_confirm_and_send(monkeypatch):
    _dialogs(monkeypatch, question=QMessageBox.Cancel)
    arm = _arm_with_state()
    arm.contact_latched = True
    arm.contact_phase = C.PHASE_LATCHED_HOLD
    p, rec = _page(arm=arm, st=make_state(flags=0x1000))
    p._on_clear()
    assert rec.sent == []

    _dialogs(monkeypatch, question=QMessageBox.Ok)
    p._on_clear()
    assert rec.sent
    assert arm.contact_latched is False
    assert arm.contact_phase == C.PHASE_ARMED
    assert "已清除碰撞锁存" in p.status.text()


def test_calibrate_rejected_when_page_state_latched():
    arm = _arm_with_state()
    arm.contact_latched = True
    arm.contact_phase = C.PHASE_LATCHED_HOLD
    p, rec = _page(arm=arm, st=make_state(flags=0x1200))
    p._state = C.ContactState(phase=C.PHASE_LATCHED_HOLD, latched=True)
    p._on_calibrate()
    assert rec.sent == []
    assert "锁存中" in p.status.text()


# ---------------------------------------------------------------- 恢复/使能/轮询
def test_resume_button_gated_by_arm_and_mode():
    arm = _arm_with_state()
    arm.contact_resume_available = True
    p, rec = _page(arm=arm, st=make_state(flags=0x200))
    p._on_read_all()
    rec.sent.clear()
    p.set_armed(False)
    assert not p.btn_resume.isEnabled()
    p.set_armed(True)
    assert p.btn_resume.isEnabled()
    got = []
    p.resume_req.connect(lambda: got.append(True))
    p.btn_resume.click()
    assert got == [True]
    assert rec.sent == []


def _latched_arm():
    arm = _arm_with_state()
    arm.contact_latched = True
    arm.contact_hard_latched = False
    arm.contact_phase = C.PHASE_LATCHED_HOLD
    arm.contact_joint_mask = 0x0003
    arm.contact_resume_available = True
    return arm


def test_quick_recover_clears_waits_and_auto_resumes(monkeypatch):
    _dialogs(monkeypatch, question=QMessageBox.Ok)
    arm = _latched_arm()
    p, rec = _page(arm=arm, st=make_state(flags=0x1200))
    p.set_armed(True)
    p._on_read_all()
    assert p._state is not None and p._state.latched
    assert p._mode is not None and p._mode.resume_available
    assert p.btn_recover.isEnabled()
    p.set_active(True)
    rec.sent.clear()
    got = []
    p.resume_req.connect(lambda: got.append(True))

    p._on_recover()
    assert any("解除锁存并恢复" in n for n in rec.sent)
    assert p._recover_pending is True
    assert p._state.phase == C.PHASE_ARMED and not p._state.latched
    assert got == [], "首次轮询只确认 ARMED，需再一拍稳定后才恢复"

    p._poll_tick()
    assert got == [True]
    assert p._recover_pending is False
    assert "自动恢复" in p.status.text()


def test_quick_recover_requires_motion_unlock(monkeypatch):
    _dialogs(monkeypatch, question=QMessageBox.Ok)
    arm = _latched_arm()
    p, rec = _page(arm=arm, st=make_state(flags=0x1200))
    p.set_armed(False)
    p._on_read_all()
    assert not p.btn_recover.isEnabled()
    rec.sent.clear()
    p._on_recover()
    assert rec.sent == []
    assert "运动解锁" in p.status.text()


def test_quick_recover_without_target_is_rejected(monkeypatch):
    _dialogs(monkeypatch, question=QMessageBox.Ok)
    arm = _latched_arm()
    arm.contact_resume_available = False
    p, rec = _page(arm=arm, st=make_state(flags=0x1200))
    p.set_armed(True)
    p._on_read_all()
    assert not p.btn_recover.isEnabled()
    rec.sent.clear()
    p._on_recover()
    assert rec.sent == []
    assert "没有可恢复" in p.status.text()


def test_quick_recover_timeout_cancels_pending():
    arm = _latched_arm()
    p, rec = _page(arm=arm, st=make_state(flags=0x1200))
    p.set_armed(True)
    p._on_read_all()
    p.set_active(True)
    p._recover_pending = True
    p._recover_deadline = 0.0
    rec.sent.clear()
    p._poll_tick()
    assert p._recover_pending is False
    assert "超时" in p.status.text()
    assert rec.sent == []


def _pending_recover_page(mode=None):
    arm = _latched_arm()
    p, rec = _page(arm=arm, st=make_state(flags=0x1200))
    p.set_armed(True)
    p._on_read_all()
    p._recover_pending = True
    p._recover_armed_ticks = 0
    p._recover_deadline = 1e18
    p._state = C.ContactState(phase=C.PHASE_ARMED, enabled=True)
    if mode is not None:
        p._mode = mode
    return p, rec


def test_quick_recover_waits_for_mode_frame():
    p, _rec = _pending_recover_page(mode=None)
    p._mode = None
    p._maybe_continue_recover()
    assert p._recover_pending is True
    assert "无可恢复" not in p.status.text()


def test_quick_recover_cancels_on_fault_block():
    p, _rec = _pending_recover_page()
    p.set_fault_blocked(True)
    p._maybe_continue_recover()
    p._maybe_continue_recover()
    assert p._recover_pending is False
    assert "故障" in p.status.text()


def test_quick_recover_cancels_if_unlock_lost():
    p, _rec = _pending_recover_page()
    got = []
    p.resume_req.connect(lambda: got.append(True))
    p.set_armed(False)
    p._maybe_continue_recover()
    p._maybe_continue_recover()
    assert p._recover_pending is False
    assert got == []
    assert "解锁" in p.status.text()


def test_quick_recover_waits_on_nonfinite_dq():
    p, _rec = _pending_recover_page()
    st = make_state(flags=0x1200)
    st.joints[0].dq = float("nan")
    p._st = st
    p._maybe_continue_recover()
    assert p._recover_pending is True
    assert p._recover_armed_ticks == 0
    assert "静止" in p.status.text()


def test_offline_blocks_operations():
    p, rec = _page(arm=_arm_with_state())
    p.set_online(False)
    p._on_read_all()
    assert rec.sent == []
    assert "未连接" in p.status.text()


def test_live_poll_updates_state():
    arm = _arm_with_state()
    arm.contact_residual[0] = 0.123
    p, rec = _page(arm=arm, st=make_state(flags=0x200))
    p._th_spins[0].setValue(9.87)
    p.set_active(True)
    rec.sent.clear()
    p._poll_tick()
    assert rec.sent == ["碰撞状态刷新"]
    assert p._state is not None
    assert p._state.residual[0] == pytest.approx(0.123)
    # 实时刷新只更新显示，不能覆盖操作员正在编辑的阈值控件
    assert p._th_spins[0].value() == pytest.approx(9.87)


def test_live_poll_error_then_recover_status():
    arm = _arm_with_state()
    p, rec = _page(arm=arm, st=make_state(flags=0x200))
    p.set_active(True)
    p._on_poll_done(_Res(False, None, C.ContactError("超时")))
    assert "刷新失败" in p.status.text()
    rec.sent.clear()
    p._poll_tick()
    assert "已恢复" in p.status.text()


def test_fault_block_disables_writes_but_not_reads():
    p, _rec = _page(arm=_arm_with_state(), st=make_state(flags=0x40))
    p.set_fault_blocked(True)
    assert p.btn_read.isEnabled()
    assert not p.btn_apply_cfg.isEnabled()
    assert not p.btn_apply_mode.isEnabled()
    assert not p.btn_calibrate.isEnabled()
    assert not p.btn_clear.isEnabled()


def test_main_window_contact_resume_requires_motion_unlock():
    """0x1C 会动臂：MainWindow 收到 resume_req 后必须过运动闸门再提交。"""
    import time

    from litetool import settings as settings_mod
    from litetool.gui.main_window import MainWindow

    app = _app()
    w = MainWindow(settings_mod.Settings.load(None))
    arm = _arm_with_state()
    arm.contact_resume_available = True
    w.worker._factory = lambda port: arm
    w.worker.open(None)
    w._apply_online(True, "test")

    def pump(pred, timeout=3.0):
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
        w._on_contact_resume()
        app.processEvents()
        time.sleep(0.05)
        app.processEvents()
        assert not any(cmd == C.CMD_CONTACT_RESUME for cmd, _, _ in arm.frames)

        w.unlock_cb.setChecked(True)
        assert w._armed
        w._on_contact_resume()
        assert pump(lambda: any(cmd == C.CMD_CONTACT_RESUME
                                for cmd, _, _ in arm.frames))
        assert pump(lambda: not w.pages["contact"]._busy)
        assert "已恢复暂停轨迹" in w.pages["contact"].status.text()
    finally:
        w.close()
