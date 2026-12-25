"""TCP velocity stress page tests (offscreen)."""
from __future__ import annotations

import os
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest

pytest.importorskip("PyQt5")
pytest.importorskip("pyqtgraph")

from PyQt5.QtWidgets import QApplication, QMessageBox

from litetool.ee_velocity.analysis import PeakResult
from litetool.gui.pages import tcp_velocity_page as TV

_APP = None


def _app():
    global _APP
    _APP = QApplication.instance() or QApplication([])


def _page():
    _app()
    pg = TV.TcpVelocityPage()
    pg.set_submit(lambda *a, **k: None)
    pg.set_online(True)
    pg.set_armed(True)
    pg.set_fault_blocked(False)
    return pg


def _result(label="run"):
    rows = [(k / 300.0, [0.0] * 7, [1.0] * 7) for k in range(4)]
    J = np.zeros((6, 7)); J[0, 0] = 1.0
    from litetool.ee_velocity import analysis
    return analysis.analyze(label, rows, lambda q: J, lambda q: (0, 0, 0))


def test_page_gated_by_unlock_and_online():
    _app()
    pg = TV.TcpVelocityPage()
    pg.set_submit(lambda *a, **k: None)
    pg.set_online(True)
    pg.set_armed(False)
    pg.set_fault_blocked(False)
    assert not pg.btn_run.isEnabled()
    assert pg.btn_prepare.isEnabled()
    pg.set_armed(True)
    assert pg.btn_run.isEnabled()


def test_prepare_populates_limits_and_fk_info():
    pg = _page()
    limits = {
        "n": 7, "speed_limit": [12.0] * 7, "vel_max": [12.0] * 7,
        "acc_max": [16.0] * 7, "jerk": [320.0] * 7,
        "q_min": [-3.0] * 7, "q_max": [3.0] * 7,
        "caps": {"speed_hw_max": [48.0] * 7, "mit_dq_max": [50.0] * 7},
    }
    res = SimpleNamespace(ok=True, value={
        "firmware": "Litearm1.16.0-7J", "n": 7, "limits": limits,
        "fk_error_mm": 0.0, "enabled": True, "joint_fault": 0, "q": [0.0] * 7,
    }, error=None, text="")
    pg._on_prepare_done(res)
    assert pg.limits_table.item(0, 1).text() == "12.000"
    assert pg.limits_table.item(6, 1).text() == "48.000"
    assert "1.16.0" in pg.prep_lbl.text()


def test_live_progress_updates_numbers_and_curve():
    pg = _page()
    pg.begin_run()
    pg._on_progress({
        "phase": "live", "label": "trip 1 out", "t": 1.0,
        "v_jac": 5.25, "v_fd": 5.1, "q": [0.0] * 7, "dq": [1.5] * 7,
        "temp": 42.0, "max_tcp": 5.25,
    })
    assert "5.250" in pg.live_lbl.text()
    assert "42.0" in pg.live_lbl.text()
    assert len(pg._plot_t) == 1
    assert pg._plot_jac[-1] == pytest.approx(5.25)


def test_result_table_process_table_and_export(monkeypatch, tmp_path):
    pg = _page()
    r = _result()
    pg._on_run_done(SimpleNamespace(
        ok=True, value={"results": [r], "limits": None, "aborted": False,
                        "message": "", "elapsed_s": 0.1, "fk_error_mm": 0.0},
        error=None, text=""))
    assert pg.res_table.rowCount() == 1
    assert pg.proc_table.rowCount() == 4
    assert "最大 TCP" in pg.summary_lbl.text()
    assert pg.btn_export.isEnabled()

    out = tmp_path / "out.csv"
    monkeypatch.setattr(TV.QFileDialog, "getSaveFileName",
                        staticmethod(lambda *a, **k: (str(out), "")))
    pg._on_export()
    assert out.is_file()
    assert out.read_text(encoding="utf-8").splitlines()[0].startswith("label,t_s")


def test_stop_sets_cancel_event():
    pg = _page()
    pg.begin_run()
    pg._on_stop()
    assert pg.cancel_event.is_set()
    assert not pg.btn_stop.isEnabled()


def test_payload_requires_high_speed_confirmation(monkeypatch):
    pg = _page()
    pg.speed.setValue(0.8)
    pg.high_ok.setChecked(False)
    calls = []
    emitted = []
    pg.run_req.connect(emitted.append)
    monkeypatch.setattr(TV.QMessageBox, "warning",
                        staticmethod(lambda *a, **k: calls.append(a) or QMessageBox.Ok))
    pg._on_run()
    assert calls
    assert emitted == []
