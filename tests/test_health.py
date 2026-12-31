"""STM32 health snapshot display/analysis tests (tool side)."""
from __future__ import annotations

import os
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PyQt5")
pytest.importorskip("pyqtgraph")
pytest.importorskip("numpy")

from PyQt5.QtWidgets import QApplication  # noqa: E402

import litearm as pa  # noqa: E402

from litetool.health import (HealthMonitor, analyze, bus_state_from_psr,  # noqa: E402
                             wrap_delta)
from litetool.gui.pages.diag_page import DiagPage  # noqa: E402
from litetool import settings as settings_mod  # noqa: E402


def _snap(**over):
    d = dict(
        version=1, uptime_ticks=300 * 3600, loop_last_cyc=160000,
        loop_max_cyc=320000, loop_overrun_cnt=2, loop_budget_cyc=1600000,
        can_rx_lost0=0, can_rx_lost1=0, can_tx_fail=0,
        usb_reply_dropped=0, usb_tx_dropped=0, usb_crc_err=0,
        can_rx_badlen=0, can_rx_unexpected=0, can_ecr=0, can_psr=0,
        can_err_events=[0, 0, 0, 0, 0], log_capture_samples=17,
        log_capture_capacity=2400, flash_used_bytes=300 * 1024,
        flash_total_bytes=768 * 1024, ram_static_used_bytes=230 * 1024,
        ram_total_bytes=320 * 1024,
    )
    d.update(over)
    return SimpleNamespace(**d)


def test_wrap_delta_and_bus_state():
    assert wrap_delta(5, 0xFFFFFFFE) == 7
    assert bus_state_from_psr(0) == "active"
    assert bus_state_from_psr(0x40) == "error_warning"
    assert bus_state_from_psr(0x20) == "error_passive"
    assert bus_state_from_psr(0x80) == "bus_off"


def test_analyze_percentages_deltas_and_attention():
    s1 = _snap()
    s2 = _snap(loop_last_cyc=640000, loop_max_cyc=1600000,
               loop_overrun_cnt=3, can_rx_lost0=2, can_tx_fail=1,
               can_psr=0x40)
    a = analyze(s1, s2)
    assert a.cpu_last_pct == pytest.approx(40.0)
    assert a.cpu_peak_pct == pytest.approx(100.0)
    assert a.deltas["loop_overrun_cnt"] == 1
    assert a.deltas["can_rx_lost0"] == 2
    assert a.deltas["can_tx_fail"] == 1
    assert a.link_delta == 3
    assert a.flash_pct == pytest.approx(300 / 768 * 100)
    assert a.ram_pct == pytest.approx(230 / 320 * 100)
    assert a.log_pct == pytest.approx(17 / 2400 * 100)
    assert a.bus_state == "error_warning"
    assert a.attention is True

    # 首次快照无增量；稳定值不触发 attention
    a0 = analyze(None, _snap(can_psr=0))
    assert a0.link_delta == 0 and a0.attention is False


def test_unavailable_memory_sentinel_is_none():
    a = analyze(None, _snap(flash_used_bytes=0xFFFFFFFF,
                            ram_static_used_bytes=0xFFFFFFFF))
    assert a.flash_pct is None and a.ram_pct is None


def test_monitor_resets_on_uptime_rollback():
    m = HealthMonitor()
    m.accept(_snap(uptime_ticks=1000, can_rx_lost0=50), 10.0)
    a = m.accept(_snap(uptime_ticks=100, can_rx_lost0=0), 11.0)
    assert a.deltas["can_rx_lost0"] == 0      # 重启不产生假增量


_APP = None


def _app():
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def test_diag_page_health_display_and_temp():
    _app()
    pg = DiagPage()
    pg.set_online(True)
    pg.set_health_snapshot(_snap(), now=100.0)
    assert pg.health_vals["health_status"].text() == "正常"
    assert pg.health_vals["cpu_load"].text() == "10.0% / 20.0%"
    assert "Flash" not in pg.health_vals["mem"].text()  # 值里是 K / %
    assert pg.health_vals["mem"].text().startswith("300.0/768K")
    assert pg.health_vals["log_buf"].text().startswith("17/2400")

    pg.set_health_snapshot(_snap(can_rx_lost0=3, uptime_ticks=300 * 3601),
                           now=101.0)
    assert pg.health_vals["can_rx_lost"].text() == "3/0 (+3/+0)"
    assert pg.health_vals["health_status"].text() == "注意"

    st = SimpleNamespace(joints=[
        SimpleNamespace(t_mos=30.0, t_coil=40.0),
        SimpleNamespace(t_mos=50.0, t_coil=35.0)])
    pg.update_from(st)
    assert pg.health_vals["motor_temp"].text() == "50.0 °C (J2)"

    pg.set_health_error(now=110.0, unsupported=True)
    assert pg.health_vals["health_status"].text() == "固件不支持（需 1.21.0+）"
    assert pg.health_unsupported is True

    pg.set_online(False)
    assert pg.health_vals["health_status"].text() == "未连接"


def test_mainwindow_health_polling_gating_and_unsupported(monkeypatch):
    from litetool.gui.main_window import MainWindow
    app = _app()
    w = MainWindow(settings_mod.Settings.load(None))
    try:
        calls = []
        w.worker.submit = lambda name, fn, cb=None: calls.append((name, fn, cb))
        w._connected = True
        w.pages["diag"].set_online(True)
        w.current_page = lambda: w.pages["diag"]
        w._health_next = 0.0
        w._poll_health()
        assert len(calls) == 1 and w._health_inflight
        w._poll_health()
        assert len(calls) == 1                  # 在途时不再排队

        snap = _snap()
        w._on_health_result(SimpleNamespace(ok=True, value=snap, error=None))
        assert not w._health_inflight
        assert w.pages["diag"].health_vals["cpu_load"].text() == "10.0% / 20.0%"

        # 页面不可见时不轮询
        w._health_next = 0.0
        w.current_page = lambda: w.pages["overview"]
        w._poll_health()
        assert len(calls) == 1

        # 旧固件不支持：只探测一次后停用并提示
        w.current_page = lambda: w.pages["diag"]
        w._health_next = 0.0
        w._poll_health()
        assert len(calls) == 2
        err = pa.UnsupportedByFirmwareError("no cmd", cmd=0x64, code=0)
        w._on_health_result(SimpleNamespace(ok=False, value=None, error=err))
        assert w.pages["diag"].health_unsupported
        w._health_next = 0.0
        w._poll_health()
        assert len(calls) == 2                  # 不再轮询
    finally:
        w.close()
