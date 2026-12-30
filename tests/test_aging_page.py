"""老化测试页 —— 参数 / 门禁 / 轨迹选择 / 进度结果 / 导出 / 主窗口接线。"""
from __future__ import annotations

import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402

pytest.importorskip("PyQt5")
from PyQt5.QtWidgets import QApplication, QMessageBox  # noqa: E402

from litetool import aging  # noqa: E402
from litetool.gui.pages import aging_page as AP  # noqa: E402
from tests.fake_arm import FakeArm, make_state  # noqa: E402

HEADER = "t,q1,q2,q3,q4,q5,q6,q7,dq1,dq2,dq3,dq4,dq5,dq6,dq7"


class _Res:
    def __init__(self, ok, value=None, error=None):
        self.ok, self.value, self.error = ok, value, error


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

    monkeypatch.setattr(AP.QMessageBox, "warning", fake_warn)
    monkeypatch.setattr(AP.QMessageBox, "question", fake_question)
    return calls


def _arm():
    arm = FakeArm()
    arm.frame_period = 0
    arm.enable()
    return arm


def _write_traj(tmp_path, *, duration=0.1, name="traj.csv"):
    q = [0.1 * i for i in range(7)]
    lines = [HEADER]
    for t, dq in ((0.0, 0.0), (duration / 2, 0.0), (duration, 0.0)):
        lines.append(f"{t},{','.join(str(v) for v in q)},{','.join([str(dq)] * 7)}")
    p = tmp_path / name
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def _page(arm=None, st=None, armed=True):
    _app()
    p = AP.AgingPage()
    logs = []
    p.set_log(lambda m, **kw: logs.append(m))
    p.set_online(True)
    p.set_armed(armed)
    p.update_from(st if st is not None else make_state(flags=0x200))
    return p, logs


def test_collect_params_defaults_and_validation():
    p, _logs = _page()
    params = p._collect_params()
    assert params.trajectory == ""
    assert params.duration_s == pytest.approx(aging.DEFAULT_DURATION_S)
    assert params.cycles == 0
    assert params.speed == pytest.approx(aging.DEFAULT_SPEED)
    assert params.speed_cap is True
    assert params.sample_hz == pytest.approx(aging.DEFAULT_SAMPLE_HZ)
    assert params.max_coil_c == pytest.approx(aging.DEFAULT_MAX_COIL_C)
    p.spn_cycles.setValue(3)
    p.spn_hz.setValue(12.0)
    p.coil_spins[0].setValue(70.0)
    q = p._collect_params()
    assert q.cycles == 3 and q.sample_hz == pytest.approx(12.0)
    assert q.max_coil_c[0] == pytest.approx(70.0)


def test_pick_and_restore_builtin_trajectory(tmp_path, monkeypatch):
    traj = _write_traj(tmp_path)
    p, _logs = _page()
    p._result = {"rounds": 1}
    monkeypatch.setattr(AP.QFileDialog, "getOpenFileName",
                        lambda *a, **k: (str(traj), ""))
    p._on_pick()
    assert p._traj_path == str(traj)
    assert traj.name in p.traj_lbl.text()
    assert p._result is None
    p._on_builtin()
    assert p._traj_path == ""
    assert aging.DEFAULT_TRAJECTORY in p.traj_lbl.text()


def test_start_gates(monkeypatch, tmp_path):
    _dialogs(monkeypatch)
    p, _logs = _page(armed=False)
    got = []
    p.start_req.connect(lambda params: got.append(params))
    p._on_start()
    assert got == [] and "运动解锁" in p.status.text()

    p.set_armed(True)
    p.update_from(make_state(flags=0))
    p._on_start()
    assert got == [] and "使能" in p.status.text()

    p.update_from(make_state(flags=0x200, joint_fault=1))
    p._on_start()
    assert got == [] and "关节故障" in p.status.text()


def test_requires_seven_joints():
    p, _logs = _page(st=make_state(n=1, flags=0x200))
    assert "需要 7 关节" in p.hint_lbl.text()
    assert not p.btn_start.isEnabled()
    p._on_start()
    assert "需要 7 关节" in p.status.text()


def test_invalid_trajectory_blocks_start(monkeypatch, tmp_path):
    calls = _dialogs(monkeypatch)
    p, _logs = _page()
    p._traj_path = str(tmp_path / "missing.csv")
    got = []
    p.start_req.connect(lambda params: got.append(params))
    p._on_start()
    assert got == [] and any(k == "warn" for k, _, _ in calls)
    assert "失败" in p.status.text() and not p._running


def test_start_confirm_cancel_and_emit(monkeypatch, tmp_path):
    traj = _write_traj(tmp_path)
    calls = _dialogs(monkeypatch, question=QMessageBox.Cancel)
    p, _logs = _page()
    p._traj_path = str(traj)
    p.spn_cycles.setValue(1)
    got = []
    p.start_req.connect(lambda params: got.append(params))
    p._on_start()
    assert got == [] and any(k == "question" for k, _, _ in calls)
    assert "已取消" in p.status.text()

    _dialogs(monkeypatch, question=QMessageBox.Ok)
    p._on_start()
    assert len(got) == 1 and isinstance(got[0], aging.AgingParams)
    assert p._running is True and p._result is None


def test_progress_logs_result_and_table(monkeypatch, tmp_path):
    traj = _write_traj(tmp_path)
    arm = _arm()
    _dialogs(monkeypatch, question=QMessageBox.Ok)
    p, logs = _page(arm=arm)
    p._traj_path = str(traj)
    p.spn_cycles.setValue(1)
    p.spn_duration.setValue(0.1)
    p.spn_hz.setValue(20.0)

    def run_now(params):
        runner = aging.AgingRunner(params, progress=p.on_aging_progress)
        p.mark_started(runner)
        try:
            res = runner.run(arm)
            p.on_aging_done(_Res(True, res))
        except BaseException as e:  # noqa: BLE001
            p.on_aging_done(_Res(False, None, e))

    p.start_req.connect(run_now)
    p._on_start()
    assert p._result is not None and p._running is False
    assert p._result["rounds"] == 1
    assert p.tbl.item(0, 2).text() == "36.0"
    assert p.tbl.item(0, 3).text() == "85"
    assert "通过" in p.summary_lbl.text()
    assert "老化完成" in p.progress_lbl.text()
    assert "老化完成" in p.status.text()
    assert any("老化结束" in m for m in logs)
    assert any("[OK] 老化完成" in m for m in logs)
    assert p.btn_export.isEnabled()
    assert p.btn_start.isEnabled()


def test_stop_requests_cancel_and_cancel_done_is_info():
    p, logs = _page()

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

    p.on_aging_done(_Res(False, None, aging.AgingCancelled("user")))
    assert "已取消老化" in p.status.text()
    assert any("老化已取消" in m for m in logs)


def test_failure_done_logs_error():
    p, logs = _page()
    p._running = True
    p.on_aging_done(_Res(False, None, aging.AgingError("温度超限")))
    assert "失败" in p.status.text() and "温度超限" in p.status.text()
    assert any("[ERR] 老化失败" in m for m in logs)


def test_export_report(tmp_path, monkeypatch):
    p, logs = _page()
    p._result = {"trajectory_name": "traj.csv", "rounds": 2,
                 "rounds_planned": 2, "duration_s": 25.0,
                 "speed": 1.0, "peak_t_coil_c": [40.0] * 7,
                 "passed": True}
    out = tmp_path / "report.json"
    monkeypatch.setattr(AP.os.path, "expanduser", lambda path: str(out))
    p._on_export()
    assert out.is_file()
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["rounds"] == 2 and data["passed"] is True
    assert "exported_at" in data
    assert any("老化报告已导出" in m for m in logs)


def test_main_window_aging_gate_and_flow(tmp_path):
    import time

    from litetool import settings as settings_mod
    from litetool.gui.main_window import MainWindow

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

    traj = _write_traj(tmp_path, duration=0.1)
    params = aging.AgingParams(trajectory=str(traj), cycles=1, duration_s=0.0,
                               speed=1.0, speed_cap=True, sample_hz=20.0,
                               log_every_s=10.0)
    try:
        assert pump(lambda: w._n == 7)
        page = w.pages["aging"]
        w._on_aging_start(params)             # 未解锁 -> 拒绝
        assert not page._running and "已拒绝" in page.status.text()

        w.unlock_cb.setChecked(True)
        w._on_aging_start(params)
        assert pump(lambda: page._result is not None)
        assert pump(lambda: not w.worker.busy)
        assert page._result["rounds"] == 1
        assert "老化完成" in page.status.text()
        assert len([c for c in arm.calls if c[0] == "move_js"]) >= 2
        assert len([c for c in arm.calls if c[0] == "home"]) >= 1

        calls = []
        page.cancel_running = lambda: calls.append(1) or False
        w.unlock_cb.setChecked(False)
        assert calls

        # 用户取消 aging 不应被主窗口记成错误，也不应点亮顶栏红框
        from litetool.sdk_worker import TaskResult
        before = w._last_exc
        w._on_task(TaskResult("空载老化", False,
                              error=aging.AgingCancelled("user")), None)
        assert w._last_exc is before
        assert any("[INFO] 空载老化 已取消" in s for s in w._log_tail)
        assert not any("[ERR] 空载老化" in s for s in w._log_tail)
    finally:
        w.close()
