"""碰撞标定页 —— 参数解析 / 预览 / 启动门禁 / 进度 / 应用（离线 FakeArm）。"""
from __future__ import annotations

import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402

pytest.importorskip("PyQt5")
from PyQt5.QtWidgets import QApplication, QMessageBox  # noqa: E402

from litetool import contact_calib as CC  # noqa: E402
from litetool import contact_io as C  # noqa: E402
from litetool.gui.pages import contact_calib_page as CP  # noqa: E402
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

    monkeypatch.setattr(CP.QMessageBox, "warning", fake_warn)
    monkeypatch.setattr(CP.QMessageBox, "question", fake_question)
    return calls


def _arm():
    arm = FakeArm()
    arm.frame_period = 0
    arm.enable()
    return arm


def _page(arm=None, st=None, armed=True):
    _app()
    p = CP.ContactCalibPage()
    rec = _Recorder(arm)
    p.set_submit(rec)
    p.set_online(True)
    p.set_armed(armed)
    p.update_from(st if st is not None else make_state(flags=0x200))
    return p, rec


def test_parse_float_list_and_invalid():
    assert CP.parse_float_list("0.15, 0.35,0.6", 3, "x") == pytest.approx([0.15, 0.35, 0.6])
    with pytest.raises(ValueError):
        CP.parse_float_list("1, 2", 3, "x")
    with pytest.raises(ValueError):
        CP.parse_float_list("1, x, 3", 3, "x")
    with pytest.raises(ValueError):
        CP.parse_float_list("nan, 1", 2, "x")


def test_collect_params_parses_speeds_and_dedups():
    p, _rec = _page()
    p.ed_speeds.setText("0.15, 0.6, 0.15")
    params = p._collect_params()
    assert params.speeds == pytest.approx([0.15, 0.6])
    assert len(params.amplitudes) == 7 and len(params.joint_scale) == 7
    p.ed_speeds.setText("")
    with pytest.raises(ValueError):
        p._collect_params()


def test_preview_populates_plan_without_motion():
    p, rec = _page(arm=_arm(), armed=False)
    p._on_preview()
    assert rec.sent
    assert p._preview is not None
    assert "J1:" in p.preview_lbl.text()
    assert "计划" not in p.preview_lbl.text() or "当前位置" in p.preview_lbl.text()
    assert "标定计划已生成" in p.status.text()


def test_start_gated_by_motion_unlock(monkeypatch):
    _dialogs(monkeypatch)
    p, _rec = _page(armed=False)
    got = []
    p.start_req.connect(lambda params: got.append(params))
    p._on_start()
    assert got == []
    assert "运动解锁" in p.status.text()


def test_start_gated_by_enabled_state(monkeypatch):
    _dialogs(monkeypatch)
    p, _rec = _page(arm=_arm(), st=make_state(flags=0), armed=True)
    got = []
    p.start_req.connect(lambda params: got.append(params))
    p._on_start()
    assert got == []
    assert "使能" in p.status.text()


def test_start_confirm_cancel_and_emit(monkeypatch):
    calls = _dialogs(monkeypatch, question=QMessageBox.Cancel)
    p, _rec = _page(arm=_arm(), armed=True)
    got = []
    p.start_req.connect(lambda params: got.append(params))
    p._on_start()
    assert got == [] and any(k == "question" for k, _, _ in calls)
    assert "已取消" in p.status.text()

    _dialogs(monkeypatch, question=QMessageBox.Ok)
    p._on_start()
    assert len(got) == 1 and isinstance(got[0], CC.CalibParams)
    assert p._calib_running is True


def test_invalid_params_blocks_start(monkeypatch):
    calls = _dialogs(monkeypatch)
    p, _rec = _page(arm=_arm(), armed=True)
    p.ed_speeds.setText("0.15, 1.5")
    got = []
    p.start_req.connect(lambda params: got.append(params))
    p._on_start()
    assert got == []
    assert any(k == "warn" for k, _, _ in calls)
    assert "标定参数无效" in p.status.text()


def test_runner_progress_result_and_apply(monkeypatch):
    arm = _arm()
    arm.contact_residual = [0.15] * 7
    p, rec = _page(arm=arm, armed=True)
    p.ed_speeds.setText("0.15, 0.60")
    p.spn_static.setValue(0.5)
    p.spn_repeats.setValue(1)
    # 缩短时间参数，走真实 runner
    orig_collect = p._collect_params

    def quick_params():
        params = orig_collect()
        params.static_seconds = 0.02
        params.settle_s = 0.0
        params.sample_interval_s = 0.01
        params.move_timeout_s = 1.0
        return params

    p._collect_params = quick_params  # type: ignore[assignment]
    _dialogs(monkeypatch, question=QMessageBox.Ok)
    got = []
    p.start_req.connect(lambda params: got.append(params))
    p._on_start()
    assert len(got) == 1
    params = got[0]
    runner = CC.CalibrationRunner(params, progress=p.on_calib_progress)
    p.mark_calib_started(runner)
    rec.sent.clear()
    assert p.btn_cancel.isEnabled()
    rec("标定", lambda a: runner.run(a), p.on_calib_done)
    assert p._result is not None
    assert p._result["suggested"]["threshold"][0] > 0
    assert "标定完成" in p.status.text()
    # 结果表：关节 + 两个速度档位峰值 + 3 个建议值 = 6 列
    assert p.tbl.columnCount() == 6
    assert "0.15" in p.tbl.horizontalHeaderItem(1).text()
    assert p.tbl.item(0, 0).text() == "J1"
    assert p.btn_apply.isEnabled()
    # 进度最后一条为完成
    assert "标定完成" in p.progress_lbl.text()

    # 应用建议值
    _dialogs(monkeypatch, question=QMessageBox.Ok)
    p._on_apply()
    assert arm.contact_config.enabled is True
    assert arm.contact_config.threshold[0] == pytest.approx(
        p._result["suggested"]["threshold"][0])
    assert "已写入 RAM" in p.status.text()
    assert "已写入 RAM" in p.summary_lbl.text()


def test_apply_requires_result_and_enabled(monkeypatch):
    _dialogs(monkeypatch)
    p, _rec = _page(arm=_arm(), armed=True)
    p._on_apply()
    assert "尚无标定结果" in p.status.text()

    p._result = {"suggested": {"deadband": [0.1] * 7,
                                "threshold": [0.5] * 7,
                                "hard_threshold": [1.25] * 7}}
    p.update_from(make_state(flags=0))
    p._on_apply()
    assert "使能" in p.status.text()


def test_cancel_running_requests_runner_cancel():
    arm = _arm()
    p, _rec = _page(arm=arm, armed=True)

    class _R:
        def __init__(self):
            self.cancelled = False

        def cancel(self):
            self.cancelled = True

    r = _R()
    p._calib_running = True
    p._runner = r
    p._on_cancel()
    assert r.cancelled is True
    assert "正在取消" in p.status.text()
    r2 = _R()
    p._runner = r2
    assert p.cancel_running() is True and r2.cancelled is True


def test_cancelled_callback_is_info_not_error():
    p, _rec = _page(arm=_arm(), armed=True)
    p._calib_running = True
    p.on_calib_done(_Res(False, None, CC.CalibCancelled("user")))
    assert p._calib_running is False
    assert "已取消" in p.status.text()


def test_export_result(tmp_path, monkeypatch):
    p, _rec = _page(arm=_arm(), armed=True)
    p._result = {"suggested": {"deadband": [0.1] * 7,
                                "threshold": [0.5] * 7,
                                "hard_threshold": [1.25] * 7}}
    out = tmp_path / "calib.json"
    monkeypatch.setattr(CP.os.path, "expanduser", lambda path: str(out))
    p._on_export()
    assert out.is_file()
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["suggested"]["threshold"] == [0.5] * 7
    assert data["applied_to_ram"] is False
    assert "已导出" in p.status.text()
    p._applied = True
    p._on_export()
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["applied_to_ram"] is True


def test_result_headers_translate_in_english():
    from litetool import i18n

    p, _rec = _page(arm=_arm(), armed=True)
    p._result = {
        "speeds": [{"speed": 0.15, "peak": [0.1] * 7}],
        "static": [{"count": 3}],
        "suggested": {"deadband": [0.1] * 7, "threshold": [0.5] * 7,
                      "hard_threshold": [1.25] * 7},
    }
    i18n.set_language("en")
    try:
        p.retranslate()
        headers = [p.tbl.horizontalHeaderItem(c).text()
                   for c in range(p.tbl.columnCount())]
        assert headers[0] == "Joint"
        assert "Deadband (Nm)" in headers
        assert "死区" not in " ".join(headers)
        assert "尚未" not in p.summary_lbl.text()
    finally:
        i18n.set_language("zh")
        p.retranslate()


def test_apply_rejects_zero_g_or_fault(monkeypatch):
    _dialogs(monkeypatch)
    p, _rec = _page(arm=_arm(), armed=True)
    p._result = {"suggested": {"deadband": [0.1] * 7,
                                "threshold": [0.5] * 7,
                                "hard_threshold": [1.25] * 7}}
    p.update_from(make_state(flags=0x200, mode=7))  # ZERO_G
    p._on_apply()
    assert "已拒绝" in p.status.text() and "零重力" in p.status.text()


def test_denied_by_main_resets_running():
    p, _rec = _page(arm=_arm(), armed=True)
    p._calib_running = True
    p.calib_denied("门禁")
    assert p._calib_running is False
    assert "已拒绝" in p.status.text()


def test_main_window_contact_calib_gate_and_flow():
    import time

    from litetool import settings as settings_mod
    from litetool.gui.main_window import MainWindow

    app = _app()
    w = MainWindow(settings_mod.Settings.load(None))
    arm = _arm()
    arm.frame_period = 0.002          # 给所有者线程/事件循环让出 GIL
    arm.contact_residual = [0.15] * 7
    w.worker._factory = lambda port: arm
    w.worker.open(None)
    w._apply_online(True, "test")

    def pump(pred, timeout=4.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            app.processEvents()
            if pred():
                return True
            time.sleep(0.005)
        app.processEvents()
        return pred()

    params = CC.CalibParams(speeds=[0.15], repeats=1, amplitudes=[0.1] * 7,
                            static_seconds=0.02, settle_s=0.0,
                            sample_interval_s=0.01, move_timeout_s=1.0)
    try:
        assert pump(lambda: w._n == 7)
        page = w.pages["contact_calib"]
        w._on_contact_calib_start(params)      # 未解锁 -> 门禁拒绝
        assert not page._calib_running
        assert "已拒绝" in page.status.text()

        w.unlock_cb.setChecked(True)
        assert w._armed
        # 全局速度 20% 低于最高档位 0.60× -> 拒绝（否则固件调速器会静默限速）
        slow = CC.CalibParams(speeds=[0.60], repeats=1, amplitudes=[0.1] * 7,
                              static_seconds=0.02, settle_s=0.0,
                              sample_interval_s=0.01, move_timeout_s=1.0)
        w._on_contact_calib_start(slow)
        assert not page._calib_running
        assert "全局速度" in page.status.text()
        w._on_set_speed(100)
        assert pump(lambda: not w.worker.busy)
        w._on_contact_calib_start(params)
        assert pump(lambda: page._result is not None)
        assert pump(lambda: not w.worker.busy)
        assert "标定完成" in page.status.text()
        assert any(cmd == C.CMD_SET_CONTACT_CONFIG
                   for cmd, _pl, _g in arm.frames)
        # 撤销运动解锁会取消正在运行的标定（页面回调被调用）
        calls = []
        page.cancel_running = lambda: calls.append(1) or False
        w.unlock_cb.setChecked(False)
        assert calls
    finally:
        w.close()
