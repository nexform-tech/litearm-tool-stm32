"""实时 IMU 轮询（SdkWorker 空闲拍）与页面实时显示测试。"""
from __future__ import annotations

import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from litetool import imu_io
from litetool.sdk_worker import SdkWorker
from tests.fake_arm import FakeArm, wait_for, worker_arm_factory


def test_sdk_worker_live_imu_polls_without_busy():
    arm = FakeArm()
    got = []
    w = SdkWorker(arm_factory=worker_arm_factory([arm]),
                  on_imu=lambda s, e: got.append((s, e)),
                  imu_live_interval_s=0.01)
    try:
        w.open(None)
        w.set_imu_live(True)
        assert wait_for(lambda: len(got) >= 3, timeout=2.0)
        s, e = got[0]
        assert e is None and s is not None
        assert s.accel == pytest.approx((0.0, 0.0, 9.81))
        assert s.valid is True
        assert not w.busy, "实时轮询不能占用任务队列/busy 标志"
        w.set_imu_live(False)
        time.sleep(0.03)
        n = len(got)
        time.sleep(0.1)
        assert len(got) == n, "关闭后不应继续轮询"
    finally:
        w.close()


def test_sdk_worker_live_imu_unsupported_stops_itself():
    arm = FakeArm()
    arm.imu_supported = False
    got = []
    w = SdkWorker(arm_factory=worker_arm_factory([arm]),
                  on_imu=lambda s, e: got.append((s, e)),
                  imu_live_interval_s=0.01)
    try:
        w.open(None)
        w.set_imu_live(True)
        assert wait_for(lambda: got, timeout=2.0)
        s, e = got[0]
        assert s is None and isinstance(e, imu_io.ImuUnsupportedError)
        time.sleep(0.05)
        n = len(got)
        time.sleep(0.1)
        assert len(got) == n, "固件不支持时应自动停掉轮询"
    finally:
        w.close()


# ------------------------------------------------------------------ 页面
_APP = None


def _app():
    global _APP
    from PyQt5.QtWidgets import QApplication
    _APP = _APP or QApplication.instance() or QApplication([])
    return _APP


class _Rec:
    def __init__(self, arm=None):
        self.arm = arm
        self.sent = []

    def __call__(self, name, fn, on_done=None):
        self.sent.append(name)
        if on_done is None:
            return
        if self.arm is None:
            on_done(type("R", (), {"ok": False, "value": None,
                                   "error": RuntimeError("未连接")})())
            return
        try:
            on_done(type("R", (), {"ok": True, "value": fn(self.arm),
                                   "error": None})())
        except Exception as e:  # noqa: BLE001
            on_done(type("R", (), {"ok": False, "value": None, "error": e})())


def _page():
    pytest.importorskip("PyQt5")
    from litetool.gui.pages.installation_page import InstallationPage
    from tests.fake_arm import make_state
    _app()
    p = InstallationPage()
    rec = _Rec(FakeArm())
    p.set_submit(rec)
    p.set_online(True)
    p.update_from(make_state(flags=0))
    return p, rec


def test_live_toggle_emits_and_renders_sample():
    p, _rec = _page()
    events = []
    p.sig_imu_live.connect(events.append)
    p.btn_imu_live.click()
    assert p._imu_live_on is True
    assert events[-1] is True
    assert "读取中" in p.lbl_imu_live.text()
    sample = imu_io.ImuSample(
        valid=True, err=0, tick_ms=12345,
        accel=(0.25, -0.5, 9.7), gyro=(0.01, 0.02, -0.03),
        temp_c=36.5, gravity_base=(-0.25, 0.5, -9.7))
    p.update_imu_live((sample, None))
    txt = p.lbl_imu_live.text()
    assert "tick=12345" in txt
    assert "accel" in txt and "gravity_base" in txt and "gyro" in txt
    assert "+0.2500" in txt and "-0.5000" in txt and "9.7000" in txt
    assert "36.50" in txt
    p.btn_imu_live.click()
    assert p._imu_live_on is False
    assert events[-1] is False


def test_live_error_unchecks_and_shows_reason():
    p, _rec = _page()
    events = []
    p.sig_imu_live.connect(events.append)
    p.btn_imu_live.click()
    p.update_imu_live((None, RuntimeError("boom")))
    assert p._imu_live_on is False
    assert not p.btn_imu_live.isChecked()
    assert events[-1] is False
    assert "读取失败" in p.lbl_imu_live.text()
    assert "boom" in p.lbl_imu_live.text()
    assert "失败" in p.status.text()


def test_live_stops_and_clears_on_disconnect():
    p, _rec = _page()
    p.btn_imu_live.click()
    p.update_imu_live((imu_io.ImuSample(
        valid=True, err=0, tick_ms=1,
        accel=(0.0, 0.0, 9.81), gyro=(0.0, 0.0, 0.0),
        temp_c=35.0, gravity_base=(0.0, 0.0, -9.81)), None))
    p.set_online(False)
    assert p._imu_live_on is False
    assert not p.btn_imu_live.isChecked()
    assert p._imu_live_sample is None
    assert "未开启" in p.lbl_imu_live.text()
