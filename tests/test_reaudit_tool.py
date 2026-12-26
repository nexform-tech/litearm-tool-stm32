"""Regression tests from the second 20-round audit (tool side)."""
from __future__ import annotations

import os
import threading
import time
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from litetool import i18n
from tests.fake_arm import FakeArm, wait_for, worker_arm_factory


pytest.importorskip("PyQt5")
from PyQt5.QtWidgets import QApplication  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


# ------------------------------------------------------------------ ParamsPage H1
def test_params_page_saved_signals_deliver_tuple_without_typeerror(app):
    from litetool.gui.pages.params_page import ParamsPage
    from litetool.sdk_worker import TaskResult

    pg = ParamsPage()
    logs = []
    pg._log = logs.append
    try:
        pg._set_busy_ui(True)
        pg._unpack(TaskResult("固化", True, value=(True, "固化成功")), "固化",
                   pg._sig_saved)
        app.processEvents()
        assert not pg._busy
        assert "固化成功" in pg.status.text()

        pg._set_busy_ui(True)
        pg._unpack(TaskResult("固化", True, value=(False, "固件拒绝: 忙")), "固化",
                   pg._sig_saved)
        app.processEvents()
        assert not pg._busy
        assert "固件拒绝" in pg.status.text()
        assert any("固件拒绝" in line for line in logs)

        pg._set_busy_ui(True)
        pg._unpack(TaskResult("固化", False, error=RuntimeError("boom")), "固化",
                   pg._sig_saved)
        app.processEvents()
        assert not pg._busy
        assert "boom" in pg.status.text()
    finally:
        pg.shutdown() if hasattr(pg, "shutdown") else None


# ------------------------------------------------------------------ SdkWorker queue
def test_sdk_worker_close_drops_pending_and_isolates_old_generation():
    a1, a2 = FakeArm(), FakeArm()
    tasks = []
    started = threading.Event()
    release = threading.Event()

    w = __import__("litetool.sdk_worker", fromlist=["SdkWorker"]).SdkWorker(
        arm_factory=worker_arm_factory([a1, a2]), on_task=tasks.append)
    try:
        w.open(None)
        assert wait_for(lambda: w.online)

        def blocker(arm):
            started.set()
            release.wait(2.0)
            return "old"

        w.submit("阻塞", blocker)
        assert started.wait(1.0)
        queued = []
        w.submit("排队", lambda arm: "should-not-run", queued.append)
        w.close()
        assert queued and not queued[0].ok
        assert "已断开" in str(queued[0].error)
        release.set()  # old generation completion must not reach the new session
        time.sleep(0.05)
        before = len(tasks)
        w.open(None)
        assert wait_for(lambda: w.online)
        time.sleep(0.05)
        assert all(t.name != "阻塞" for t in tasks[before:])
    finally:
        release.set()
        w.close()


# ------------------------------------------------------------------ Gripper semantics
class _Grip:
    def __init__(self, channel="can0", can_id=8, mst_id=None):
        self.channel = channel
        self.can_id = can_id
        self.mst_id = mst_id
        self.config = SimpleNamespace(calibrated=True, mount="normal",
                                      pos_closed_rad=1.0, pos_open_rad=0.0,
                                      rad_to_mm=73.0)
        self.info = SimpleNamespace(firmware_version="1.4.0")
        self.enabled = False
        self.calls = []

    @property
    def is_enabled(self):
        return self.enabled

    def connect(self):
        self.calls.append("connect")

    def disconnect(self):
        self.calls.append("disconnect")

    def load_calibration(self, path=None, template=None):
        self.calls.append(("load_calibration", path, template))
        return True

    def get_state(self, wait=True):
        return SimpleNamespace(position_mm=1.0, force_n=0.0, torque_nm=0.0,
                               temperature_mos=30, temperature_coil=30,
                               error_code=0x0D, fresh=True, data_age_s=0.01,
                               is_enabled=self.enabled)

    def enable(self):
        self.enabled = True
        return SimpleNamespace(ok=True, state=self.get_state())

    def disable(self):
        self.enabled = False
        self.calls.append("disable")
        return True

    def request_stop(self):
        self.calls.append("request_stop")

    def stop(self):
        self.calls.append("stop")

    def refresh_status(self):
        return True

    def save_calibration(self, path=None):
        self.calls.append(("save_calibration", path))
        return path

    def load_calibration_file(self, path):
        return True


def test_local_calibration_task_ignores_preexisting_motor_fault():
    from litetool.gripper import GripperWorker

    g = _Grip()
    w = GripperWorker(factory=lambda **kw: g, poll_s=0.02)
    try:
        w.open()
        got = []
        w.load_calibration(path="/tmp/cal.json", cb=got.append)
        assert wait_for(lambda: got)
        assert got[0].ok, got[0].text
        assert got[0].value["calibrated"] is True
    finally:
        w.close()


def test_stop_now_does_not_mark_local_calibration_aborted_and_finishes_disabled():
    from litetool.gripper import GripperWorker

    started, release = threading.Event(), threading.Event()

    class SlowCalib(_Grip):
        def save_calibration(self, path=None):
            started.set()
            release.wait(2.0)
            self.enabled = True  # simulate a task ending enabled after stop_now
            return path

    g = SlowCalib()
    w = GripperWorker(factory=lambda **kw: g, poll_s=0.02)
    try:
        w.open()
        got = []
        w.save_calibration("/tmp/out.json", cb=got.append)
        assert started.wait(1.0)
        ok, why = w.stop_now()
        assert ok, why
        assert "不可中断" in why or "local" in why
        release.set()
        assert wait_for(lambda: got)
        assert got[0].ok, got[0].text
        assert not g.enabled, "task re-enabled after stop_now; worker must disable again"
    finally:
        release.set()
        w.close()


def test_task_error_message_english_and_no_unexpected_error():
    from litetool.gripper import task_error_message

    try:
        i18n.set_language("en")
        for raw in (RuntimeError("标定文件 /tmp/x 缺少必需字段 'foo'"),
                    RuntimeError("配置尚未标定：请先 load_calibration()"),
                    RuntimeError("slcan 发送超时：COM5 写超时")):
            msg = task_error_message(raw)
            assert msg and not i18n.has_chinese(msg), msg
        assert "unexpected" not in task_error_message(
            ValueError("something")).lower()
    finally:
        i18n.set_language("zh")


def test_old_litegrip_without_slcan_gets_upgrade_message(tmp_path):
    from litetool import gripper as gmod

    w = gmod.GripperWorker(factory=None, poll_s=0.02)
    w.available = lambda: (True, "")
    w._make = lambda **kw: _Grip()
    orig = gmod._sdk_supports_slcan
    gmod._sdk_supports_slcan = lambda: False
    try:
        with pytest.raises(gmod.GripperUnavailable) as ei:
            w.open(channel="COM5")
        assert "slcan" in str(ei.value) or "串口" in str(ei.value)
    finally:
        gmod._sdk_supports_slcan = orig
        w.close()


# ------------------------------------------------------------------ ports
def test_ports_labels_include_device_and_serial_and_reconnect_policy(monkeypatch):
    from litetool import ports

    class P:
        def __init__(self, dev, sn="", desc=""):
            self.device = dev
            self.vid, self.pid = ports.USB_VID, ports.USB_PID
            self.description = desc
            self.serial_number = sn

    class Broken:
        @property
        def device(self):
            raise RuntimeError("boom")

    import serial.tools.list_ports as lp

    monkeypatch.setattr(lp, "comports",
                        lambda: [Broken(), P("/dev/ttyACM0", "SN123", "d")])
    monkeypatch.setattr(ports, "usb_interface_number", lambda p: 1)
    rows = ports.find_ports()
    assert len(rows) == 1
    assert "/dev/ttyACM0" in rows[0]["description"]
    assert "SN123" in rows[0]["description"]

    one_arm = [{"device": "/dev/ttyACM9", "_role": "arm"}]
    assert ports.arm_reconnect_devices(prefer="/dev/ttyACM0", rows=one_arm) == \
        ["/dev/ttyACM0"]
    one_grip = [{"device": "/dev/ttyACM0", "_role": "gripper"}]
    assert ports.arm_reconnect_devices(prefer="/dev/ttyACM0", rows=one_grip) == []
    unknown = [{"device": "/dev/ttyACM0", "_role": "unknown"}]
    assert ports.arm_reconnect_devices(prefer="/dev/ttyACM0", rows=unknown) == \
        ["/dev/ttyACM0"]


# ------------------------------------------------------------------ upgrade pre-hook
def test_main_window_pre_upgrade_stops_or_refuses_gripper():
    from litetool.gui.main_window import MainWindow

    class W:
        online = True

        def __init__(self, stop_ok=True):
            self.stop_ok, self.closed = stop_ok, False

        def stop_now(self):
            return (True, "ok") if self.stop_ok else (False, "disable failed")

        def close(self):
            self.closed = True

    dummy = SimpleNamespace(pages={}, _log=lambda *a, **k: None)
    w1 = W(True)
    dummy.pages = {"gripper": SimpleNamespace(_worker=w1)}
    ok, why = MainWindow._prepare_gripper_for_upgrade(dummy)
    assert ok and w1.closed

    w2 = W(False)
    dummy.pages = {"gripper": SimpleNamespace(_worker=w2)}
    ok, why = MainWindow._prepare_gripper_for_upgrade(dummy)
    assert not ok and "disable failed" in why and not w2.closed


# ------------------------------------------------------------------ Params IO
def test_params_io_save_params_passes_timeout_and_classifies_codes():
    from litetool import params_io as PIO

    calls = []

    class Arm:
        def save_params(self, timeout=6.0):
            calls.append(timeout)

    ok, code = PIO.save_params(Arm(), 4.5)
    assert ok and code is None and calls == [4.5]
    assert "忙" in PIO.err_text(0x05, cmd=0x25) or "busy" in PIO.err_text(0x05, cmd=0x25)
    assert "can0" in PIO.err_text(0x06, cmd=0x25)
    assert PIO.err_text(0x03, cmd=0x25)
    assert PIO.err_text(0x03, cmd=0x36)
