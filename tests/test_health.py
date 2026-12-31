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
from litetool.health_poller import HealthPoller  # noqa: E402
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


def test_health_poller_runs_independently_of_page_and_busy():
    """轮询器不依赖诊断页可见或 SdkWorker.busy，运动等待期间也能出快照。"""
    import threading
    import time

    arm = SimpleNamespace(get_health=lambda timeout=1.0: _snap())
    got = []
    poll = threading.Event()
    busy = threading.Event()
    busy.set()                                  # 模拟运动命令占住所有者线程
    poller = HealthPoller(lambda: arm, lambda v, e: (got.append((v, e)), poll.set()),
                          interval=0.05, timeout=0.2,
                          should_poll=lambda: True)
    try:
        poller.start()
        assert poll.wait(1.0), "poller 应独立于 busy 产出结果"
        v, e = got[0]
        assert e is None and v.loop_budget_cyc == 1600000
    finally:
        poller.stop()


def test_mainwindow_health_result_updates_page_strip_and_unsupported():
    from litetool.gui.main_window import MainWindow
    _app()
    w = MainWindow(settings_mod.Settings.load(None))
    try:
        w._connected = True
        w.pages["diag"].set_online(True)
        w._on_health_result((_snap(), None))
        pg = w.pages["diag"]
        assert pg.health_vals["cpu_load"].text() == "10.0% / 20.0%"
        assert "正常" in w.strip.health_val.text()
        assert "10.0%" in w.strip.health_val.text()

        err = pa.UnsupportedByFirmwareError("no cmd", cmd=0x64, code=0)
        w._on_health_result((None, err))
        assert pg.health_unsupported
        assert w.strip.health_val.text() == "不支持"
        assert not w._should_poll_health()       # 旧固件不再轮询
    finally:
        w.close()


def test_analyze_ik_duty_and_total_load():
    snap = _snap(loop_last_cyc=160000, loop_max_cyc=160000,
                 ik_avg_cyc=480000, ik_max_cyc=480000)
    a = analyze(None, snap)
    assert a.cpu_last_pct == pytest.approx(10.0)
    assert a.ik_duty_avg_pct == pytest.approx(10.0)
    assert a.total_load_pct == pytest.approx(20.0)
    assert a.attention is False
    a2 = analyze(None, _snap(loop_last_cyc=160000, loop_max_cyc=160000,
                             ik_avg_cyc=4_800_000, ik_max_cyc=4_800_000))
    assert a2.total_load_pct == pytest.approx(110.0)
    assert a2.attention is True


def test_inactive_ik_does_not_keep_attention():
    snap = _snap(loop_last_cyc=160000, loop_max_cyc=160000,
                 ik_avg_cyc=4_800_000, ik_max_cyc=4_800_000)
    a_active = analyze(None, snap, ik_active=True)
    assert a_active.total_load_pct == pytest.approx(110.0)
    assert a_active.attention is True
    a_idle = analyze(None, snap, ik_active=False)
    assert a_idle.ik_duty_avg_pct == 0.0
    assert a_idle.total_load_pct == pytest.approx(10.0)
    assert a_idle.attention is False
