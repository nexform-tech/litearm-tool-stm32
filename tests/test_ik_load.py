"""Firmware IK 100Hz load-test worker and Diagnostics UI tests."""
from __future__ import annotations

import os
import threading
import time
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PyQt5")
pytest.importorskip("pyqtgraph")
pytest.importorskip("numpy")

import litearm as pa  # noqa: E402
from litearm.errors import CommandRejectedError, IKError, MotionTimeoutError  # noqa: E402
from litetool.ik_load import IkLoadStats, IkLoadWorker  # noqa: E402


class _FakeArm:
    def __init__(self, *, sleep: float = 0.0, behavior=None, tcp=(0.3, 0.0, 0.35, 0.0, 0.0, 0.0)):
        self.sleep = sleep
        self.behavior = behavior
        self.tcp = tcp
        self.ik_calls = []
        self.tcp_calls = 0
        self.state_calls = 0

    def get_tool_tcp(self, timeout=0.6):
        self.tcp_calls += 1
        return SimpleNamespace(value=self.tcp)

    def get_state(self, refresh=True, timeout=0.6):
        self.state_calls += 1
        return SimpleNamespace(value=SimpleNamespace(q=[0.1] * 7))

    def ik(self, pose, seed, timeout=1.0):
        idx = len(self.ik_calls)
        self.ik_calls.append((list(pose), None if seed is None else list(seed), timeout))
        if self.sleep:
            time.sleep(self.sleep)
        if self.behavior is not None:
            self.behavior(idx)
        return [0.2] * 7


def _run(worker, events, cond, timeout=2.0):
    worker.start()
    try:
        end = time.monotonic() + timeout
        while time.monotonic() < end and not cond():
            time.sleep(0.005)
    finally:
        worker.stop(join=True)
    return events


def test_ik_load_100hz_requests_only_ik():
    arm = _FakeArm()
    events = []
    cond = threading.Event()

    def on_ev(ev):
        events.append(ev)
        if ev["stats"].attempts >= 12:
            cond.set()

    w = IkLoadWorker(arm, rate=100.0, timeout=0.5, on_event=on_ev)
    _run(w, events, cond.is_set)
    done = [e for e in events if e["done"]]
    assert done, "应发出 done 事件"
    st = done[-1]["stats"]
    assert done[-1]["error"] is None
    assert st.attempts >= 12 and st.ok == st.attempts
    assert st.ik_fail == st.busy == st.timeout == st.other_err == 0
    assert 40.0 <= st.achieved_hz <= 130.0
    assert arm.tcp_calls == 1 and arm.state_calls == 1
    assert arm.ik_calls and len(arm.ik_calls[0][0]) == 6
    assert len(arm.ik_calls[0][1]) == 7


def test_ik_load_error_buckets_and_continuation():
    seq = [
        lambda: (_ for _ in ()).throw(IKError("unreachable")),
        lambda: (_ for _ in ()).throw(CommandRejectedError("busy", cmd=0x42, code=0x05)),
        lambda: (_ for _ in ()).throw(MotionTimeoutError("timeout")),
        lambda: (_ for _ in ()).throw(RuntimeError("other")),
    ]

    def behavior(i):
        if i < len(seq):
            seq[i]()

    arm = _FakeArm(behavior=behavior)
    events = []
    cond = threading.Event()

    def on_ev(ev):
        events.append(ev)
        if ev["stats"].attempts >= 6:
            cond.set()

    w = IkLoadWorker(arm, rate=200.0, timeout=0.5, on_event=on_ev)
    _run(w, events, cond.is_set)
    st = [e for e in events if e["done"]][-1]["stats"]
    assert st.attempts >= 6 and st.ok == st.attempts - 4
    assert (st.ik_fail, st.busy, st.timeout, st.other_err) == (1, 1, 1, 1)


def test_ik_load_slow_solver_reports_late_periods_and_lower_rate():
    arm = _FakeArm(sleep=0.015)
    events = []
    cond = threading.Event()

    def on_ev(ev):
        events.append(ev)
        if ev["stats"].attempts >= 4:
            cond.set()

    w = IkLoadWorker(arm, rate=100.0, timeout=0.5, on_event=on_ev)
    _run(w, events, cond.is_set)
    st = [e for e in events if e["done"]][-1]["stats"]
    assert st.attempts >= 4 and st.ok == st.attempts
    assert st.achieved_hz < 85.0
    assert st.late_periods >= 1
    assert st.lat_avg_ms >= 12.0 and st.lat_max_ms >= 12.0


def test_ik_load_setup_failure_reports_error():
    arm = _FakeArm(tcp=None)
    events = []
    w = IkLoadWorker(arm, rate=100.0, timeout=0.3, on_event=events.append)
    w.start()
    end = time.monotonic() + 2.0
    while time.monotonic() < end and not any(e["done"] for e in events):
        time.sleep(0.005)
    w.stop(join=True)
    done = [e for e in events if e["done"]]
    assert done and done[-1]["error"] is not None
    assert done[-1]["stats"].attempts == 0 and not arm.ik_calls


def test_diag_page_ik_load_display():
    from PyQt5.QtWidgets import QApplication
    from litetool.gui.pages.diag_page import DiagPage
    global _APP
    try:
        _APP
    except NameError:
        _APP = QApplication.instance() or QApplication([])
    pg = DiagPage()
    assert not pg.btn_ik_start.isEnabled()
    pg.set_online(True)
    assert pg.btn_ik_start.isEnabled() and not pg.btn_ik_stop.isEnabled()
    pg.set_ik_load_running(True)
    assert not pg.btn_ik_start.isEnabled() and pg.btn_ik_stop.isEnabled()
    st = IkLoadStats(target_hz=100.0, elapsed_s=1.5, attempts=149, ok=145,
                     ik_fail=1, busy=2, timeout=1, other_err=0,
                     lat_avg_ms=2.5, lat_max_ms=8.0, lat_p95_ms=4.0,
                     achieved_hz=99.3, late_periods=1)
    pg.update_ik_load(st)
    assert pg.ik_vals["ik_status"].text() == "运行中"
    assert pg.ik_vals["ik_rate"].text() == "99.3 / 100"
    assert pg.ik_vals["ik_count"].text() == "145 / 149"
    assert pg.ik_vals["ik_errors"].text() == "1 / 2 / 1 / 0"
    assert pg.ik_vals["ik_latency"].text() == "2.50 / 8.00 / 4.00"
    assert pg.ik_vals["ik_late"].text() == "1"
    pg.set_ik_load_running(False)
    assert pg.ik_vals["ik_status"].text() == "已停止"
    assert pg.btn_ik_start.isEnabled()
    pg.set_ik_load_error("timeout")
    assert "timeout" in pg.ik_vals["ik_status"].text()


def test_ik_load_target_modes_change_pose():
    arm = _FakeArm()
    events = []
    cond = threading.Event()

    def on_ev(ev):
        events.append(ev)
        if ev["stats"].attempts >= 4:
            cond.set()

    w = IkLoadWorker(arm, rate=50.0, timeout=0.5, target_mode="small",
                     on_event=on_ev)
    _run(w, events, cond.is_set)
    poses = [c[0] for c in arm.ik_calls]
    assert len(poses) >= 4
    assert any(abs(p[0] - 0.3) > 1e-3 or abs(p[1]) > 1e-3 for p in poses[1:])
    assert len({tuple(round(v, 5) for v in p[:3]) for p in poses[:4]}) >= 2

    arm2 = _FakeArm()
    ev2 = []
    cond2 = threading.Event()

    def on_ev2(ev):
        ev2.append(ev)
        if ev["stats"].attempts >= 2:
            cond2.set()

    w2 = IkLoadWorker(arm2, rate=50.0, timeout=0.5, target_mode="current",
                      on_event=on_ev2)
    _run(w2, ev2, cond2.is_set)
    assert all(c[0] == [0.3, 0.0, 0.35, 0.0, 0.0, 0.0] for c in arm2.ik_calls)


def test_diag_page_firmware_ik_duty_and_total():
    from PyQt5.QtWidgets import QApplication
    from litetool.gui.pages.diag_page import DiagPage
    global _APP
    try:
        _APP
    except NameError:
        _APP = QApplication.instance() or QApplication([])
    pg = DiagPage()
    pg.set_online(True)
    snap = SimpleNamespace(
        version=2, uptime_ticks=300, loop_last_cyc=160000,
        loop_max_cyc=320000, loop_overrun_cnt=0, loop_budget_cyc=1600000,
        can_rx_lost0=0, can_rx_lost1=0, can_tx_fail=0,
        usb_reply_dropped=0, usb_tx_dropped=0, usb_crc_err=0,
        can_rx_badlen=0, can_rx_unexpected=0, can_ecr=0, can_psr=0,
        can_err_events=[],
        log_capture_samples=0, log_capture_capacity=2400,
        flash_used_bytes=0xFFFFFFFF, flash_total_bytes=786432,
        ram_static_used_bytes=0xFFFFFFFF, ram_total_bytes=327680,
        ik_last_cyc=480000, ik_max_cyc=960000, ik_avg_cyc=480000)
    pg.set_health_snapshot(snap, now=time.monotonic())
    pg.set_ik_load_running(True)
    st = IkLoadStats(target_hz=100.0, elapsed_s=1.0, attempts=100, ok=100,
                     achieved_hz=100.0)
    pg.update_ik_load(st)
    # 480k cyc / 480 = 1000us; 960k -> 2000us; duty 10%/20%; control loop 10%
    assert pg.ik_vals["ik_fw_time"].text() == "1000 / 2000"
    assert pg.ik_vals["ik_fw_duty"].text() == "10.0 / 20.0"
    assert pg.ik_vals["ik_total"].text() == "10.0% + 10.0% = 20.0%"
