"""夹爪 —— worker 线程、旁路停止、标定摘要与页面接线（全部离线）。"""
from __future__ import annotations

import logging
import os
import sys
import threading
import time
import types
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from litetool import i18n
from litetool.gripper import GripperTaskResult, GripperWorker, availability
from tests.fake_arm import wait_for


class FakeGrip:
    def __init__(self, channel="can0", can_id=8, mst_id=None):
        self.channel = channel
        self.can_id = can_id
        self.mst_id = mst_id
        self.config = SimpleNamespace(calibrated=True, mount="normal",
                                      pos_closed_rad=1.14, pos_open_rad=0.0,
                                      rad_to_mm=73.0)
        self.info = SimpleNamespace(firmware="fake-1.0")
        self.connected = False
        self.enabled = False
        self.stopped = False
        self.keepalives = 0
        self.calls = []

    def connect(self):
        self.connected = True
        self.calls.append("connect")

    def disconnect(self):
        self.connected = False
        self.calls.append("disconnect")

    def load_calibration(self, path=None, template=None):
        self.calls.append(("load_calibration", path, template))
        return True

    def get_state(self, wait=True):
        return SimpleNamespace(position_mm=12.3, force_n=4.5, torque_nm=0.45,
                               temperature_mos=30, temperature_coil=31,
                               error_code=1 if self.enabled else 0,
                               fresh=True, data_age_s=0.01,
                               is_enabled=self.enabled)

    def enable(self):
        self.enabled = True
        self.calls.append("enable")
        return SimpleNamespace(ok=True, state=self.get_state(), tries=1)

    def disable(self):
        self.enabled = False
        self.calls.append("disable")
        return True

    def open(self, speed=None, **kw):
        self.calls.append(("open", speed))
        return SimpleNamespace(ok=True)

    def close(self, speed=None, **kw):
        self.calls.append(("close", speed))
        return SimpleNamespace(ok=True)

    def grasp(self, force_n=None, hold_s=0.0, **kw):
        self.calls.append(("grasp", force_n, hold_s))
        return SimpleNamespace(ok=True)

    def write_zero(self):
        self.calls.append("write_zero")
        return SimpleNamespace(ok=True)

    def zero(self):
        self.calls.append("zero")

    def save_calibration(self, path=None):
        self.calls.append(("save_calibration", path))
        return path

    def refresh_status(self):
        self.calls.append("refresh_status")
        return True

    def send_mit_frame(self, q=0.0, kp=0.0, kd=0.0, dq=0.0, tau=0.0):
        self.calls.append(("send_mit_frame", q, kp, kd))
        self.keepalives += 1
        return self.enabled

    def stop(self):
        self.stopped = True
        self.calls.append("stop")


def _worker(grip=None, **kw):
    grip = grip or FakeGrip()
    w = GripperWorker(factory=lambda **kwargs: grip, poll_s=0.02, **kw)
    return w, grip


def test_worker_connects_polls_and_runs_actions():
    w, grip = _worker()
    try:
        w.open(channel="can0", can_id=8, mst_id=None)
        assert w.online
        assert wait_for(lambda: w.state is not None)
        assert w.state.position_mm == pytest.approx(12.3)

        got = []
        w.enable(cb=got.append)
        assert wait_for(lambda: got)
        assert got[0].ok and grip.enabled

        got2 = []
        w.grasp(20.0, 3.0, cb=got2.append)
        assert wait_for(lambda: got2)
        assert got2[0].ok and ("grasp", 20.0, 3.0) in grip.calls

        ok, why = w.stop_now()
        assert ok and grip.stopped
    finally:
        w.close()
    assert not w.online
    assert "disconnect" in grip.calls


class BlockingGraspGrip(FakeGrip):
    """保力循环直到失能才退出的假件 —— 用来验证"停止"真的能中止在途抓取。"""

    def __init__(self, channel="can0", can_id=8, mst_id=None):
        super().__init__(channel, can_id, mst_id)
        self.grasp_started = threading.Event()
        self.grasp_release = threading.Event()

    def grasp(self, force_n=None, hold_s=0.0, **kw):
        self.calls.append(("grasp", force_n, hold_s))
        self.grasp_started.set()
        self.grasp_release.wait(2.0)       # 只有 disable() 会放行
        return "grasped"

    def disable(self):
        self.enabled = False
        self.calls.append("disable")
        self.grasp_release.set()

    def stop(self):
        self.stopped = True
        self.calls.append("stop")


def test_stop_during_a_grasp_disables_and_drops_queued_work():
    """一帧零力矩压不住保力循环：必须失能 + 丢弃排队任务，且如实报"已中止"。"""
    grip = BlockingGraspGrip()
    w = GripperWorker(factory=lambda **kwargs: grip, poll_s=0.02)
    try:
        w.open()
        running, queued = [], []
        w.grasp(20.0, 30.0, cb=running.append)
        assert grip.grasp_started.wait(1.0)

        w.open_jaws(cb=queued.append)       # 排在抓取后面
        ok, why = w.stop_now()
        assert ok and "失能" in why, why
        assert "disable" in grip.calls

        assert wait_for(lambda: running), "在途抓取没有结束"
        assert not running[0].ok and "中止" in str(running[0].error)
        assert queued and not queued[0].ok and "丢弃" in str(queued[0].error)
    finally:
        w.close()


def test_stop_when_idle_only_sends_zero_torque():
    """空闲时只发零力矩帧，不改变使能态。"""
    w, grip = _worker()
    try:
        w.open()
        ok, why = w.stop_now()
        assert ok and "失能" not in why
        assert "disable" not in grip.calls
    finally:
        w.close()


def test_idle_enabled_motor_gets_zero_torque_keepalive_frames():
    """DM4310 在最后一帧控制帧后 ~100 ms 自锁 0x0D；空闲必须持续发保活帧。"""
    w, grip = _worker()
    try:
        w.open()
        enabled = []
        w.enable(cb=enabled.append)
        assert wait_for(lambda: enabled and enabled[0].ok and grip.enabled)
        assert wait_for(lambda: grip.keepalives >= 3, timeout=1.0), \
            "使能后空闲没有保活帧"
        frames = [c for c in grip.calls if c[0] == "send_mit_frame"]
        assert frames and all(c[1:] == (0.0, 0.0, 0.0) for c in frames)

        disabled = []
        w.disable(cb=disabled.append)
        assert wait_for(lambda: disabled and disabled[0].ok and not grip.enabled)
        time.sleep(0.15)
        settled = grip.keepalives
        time.sleep(0.15)
        assert grip.keepalives == settled, "失能后仍在发保活帧"
    finally:
        w.close()


class StopOnlyGrip(FakeGrip):
    """没有 send_mit_frame 的旧接口：同样的一帧零力矩退回 stop()。"""

    send_mit_frame = None


def test_keepalive_falls_back_to_stop_on_an_older_sdk():
    grip = StopOnlyGrip()
    w = GripperWorker(factory=lambda **kwargs: grip, poll_s=0.02)
    try:
        w.open()
        enabled = []
        w.enable(cb=enabled.append)
        assert wait_for(lambda: enabled and enabled[0].ok and grip.enabled)
        assert wait_for(lambda: grip.calls.count("stop") >= 2, timeout=1.0)
    finally:
        w.close()


class FailedEnableGrip(FakeGrip):
    """使能失败但正常返回 —— LiteGrip 1.x 不为此抛异常。"""

    def enable(self):
        self.calls.append("enable")
        return SimpleNamespace(ok=False, state=self.get_state(), tries=3)


class FalseReturningGrip(FakeGrip):
    def disable(self):
        self.enabled = False
        self.calls.append("disable")
        return False


class PostTaskFaultGrip(FakeGrip):
    """动作自身返回成功，但收尾时状态帧报通信丢失（0x0D）。"""

    def __init__(self, channel="can0", can_id=8, mst_id=None):
        super().__init__(channel, can_id, mst_id)
        self.faulted = False

    def open(self, speed=None, **kw):
        self.calls.append(("open", speed))
        self.faulted = True
        return SimpleNamespace(ok=True)

    def get_state(self, wait=True):
        st = super().get_state(wait)
        if self.faulted:
            st.error_code = 13
            st.is_enabled = False
        return st


def test_a_result_with_ok_false_is_reported_as_a_failed_task():
    grip = FailedEnableGrip()
    w = GripperWorker(factory=lambda **kwargs: grip, poll_s=0.02)
    try:
        w.open()
        got = []
        w.enable(cb=got.append)
        assert wait_for(lambda: got)
        assert not got[0].ok
        assert "ok=False" in str(got[0].error)
    finally:
        w.close()


def test_a_bare_false_return_is_reported_as_a_failed_task():
    grip = FalseReturningGrip()
    w = GripperWorker(factory=lambda **kwargs: grip, poll_s=0.02)
    try:
        w.open()
        enabled = []
        w.enable(cb=enabled.append)
        assert wait_for(lambda: enabled and enabled[0].ok)
        got = []
        w.disable(cb=got.append)
        assert wait_for(lambda: got)
        assert not got[0].ok
        assert "False" in str(got[0].error)
    finally:
        w.close()


def test_a_fault_latched_after_the_task_is_reported_as_failed():
    grip = PostTaskFaultGrip()
    w = GripperWorker(factory=lambda **kwargs: grip, poll_s=0.02)
    try:
        w.open()
        got = []
        w.open_jaws(cb=got.append)
        assert wait_for(lambda: got)
        assert not got[0].ok
        assert "13" in str(got[0].error)
    finally:
        w.close()


class LegacyRefreshGrip(FakeGrip):
    """安装路径上命中了一份没有 ``refresh_status`` 的同名模块。"""

    refresh_status = None


class NoKeepaliveGrip(FakeGrip):
    """既没有 send_mit_frame 也没有 stop —— 使能后必锁 0x0D，页面必须拦住。"""

    send_mit_frame = None
    stop = None


def test_refresh_reports_the_missing_sdk_api_instead_of_raising():
    grip = LegacyRefreshGrip()
    w = GripperWorker(factory=lambda **kwargs: grip, poll_s=0.02)
    try:
        w.open()
        assert not w.supports("refresh_status")
        assert w.can_keep_alive()
        got = []
        w.refresh(cb=got.append)
        assert wait_for(lambda: got)
        assert not got[0].ok
        assert "refresh_status" in str(got[0].error)
    finally:
        w.close()


def test_can_keep_alive_requires_one_of_the_two_frame_senders():
    grip = NoKeepaliveGrip()
    w = GripperWorker(factory=lambda **kwargs: grip, poll_s=0.02)
    try:
        w.open()
        assert not w.can_keep_alive()
    finally:
        w.close()


def test_task_text_keeps_the_action_name():
    try:
        i18n.set_language("zh")
        assert GripperTaskResult("夹爪使能", True).text == "夹爪使能 完成"
        assert (GripperTaskResult("夹爪抓取 20.0N/3.0s", True).text
                == "夹爪抓取 20.0N/3.0s 完成")
        i18n.set_language("en")
        assert GripperTaskResult("夹爪使能", True).text == "Gripper enable complete"
        assert "gripper task" in GripperTaskResult(
            "夹爪抓取 20.0N/3.0s", True).text
    finally:
        i18n.set_language("zh")



def test_calibration_summary_reports_travel_and_mount():
    w, _ = _worker()
    try:
        w.open()
        got = []
        w.calibration(cb=got.append)
        assert wait_for(lambda: got)
        summary = got[0].value
        assert summary["calibrated"] is True
        assert summary["mount"] == "normal"
        assert summary["travel_mm"] == pytest.approx(1.14 * 73.0)
    finally:
        w.close()


def test_submit_without_a_connection_is_rejected():
    w = GripperWorker()
    got = []
    w.enable(cb=got.append)
    assert got and not got[0].ok


def test_calibration_path_wins_over_mount():
    w, grip = _worker()
    try:
        w.open(mount="reverse", calibration_path="/tmp/cal.json")
        assert ("load_calibration", "/tmp/cal.json", None) in grip.calls
    finally:
        w.close()


def test_availability_accepts_windows_when_litegrip_is_installed(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setitem(sys.modules, "litegrip", types.ModuleType("litegrip"))
    assert availability() == (True, "")


def test_availability_reports_missing_litegrip_on_windows(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setitem(sys.modules, "litegrip", None)
    ok, why = availability()
    assert not ok
    assert "litegrip-python" in why


def test_open_passes_serial_channel_to_factory():
    seen = {}
    grip = FakeGrip()
    def factory(**kwargs):
        seen.update(kwargs)
        return grip
    w = GripperWorker(factory=factory, poll_s=0.02)
    try:
        w.open(channel="COM5")
        assert seen["channel"] == "COM5"
    finally:
        w.close()


# ------------------------------------------------------------ 生命周期 / 停止 / 保活
class _StopFalseGrip(FakeGrip):
    def stop(self):
        self.stopped = True
        self.calls.append("stop")
        return False


def test_stop_now_on_disabled_idle_gripper_is_success():
    """`LiteGrip.stop()` returns False when already disabled: not an error."""
    w = GripperWorker(factory=lambda **kw: _StopFalseGrip(), poll_s=0.02)
    try:
        w.open()
        assert wait_for(lambda: w.state is not None)
        ok, why = w.stop_now()
        assert ok, why
        assert "无需释放" in why or "nothing to release" in why
        assert "disable" not in w.grip.calls
    finally:
        w.close()


def test_stop_now_reports_stop_false_on_enabled_gripper():
    grip = _StopFalseGrip()
    grip.enabled = True
    w = GripperWorker(factory=lambda **kw: grip, poll_s=0.02)
    try:
        w.open()
        assert wait_for(lambda: w.state is not None and w.state.is_enabled)
        ok, why = w.stop_now()
        assert not ok
        assert "stop()" in why and "False" in why
        assert "disable" not in grip.calls
    finally:
        w.close()


class _BlockingDisableFalseGrip(BlockingGraspGrip):
    def disable(self):
        self.enabled = False
        self.calls.append("disable")
        return False          # 失能失败：在途动作可能继续


def test_stop_now_reports_disable_false_while_a_grasp_is_in_flight():
    grip = _BlockingDisableFalseGrip()
    w = GripperWorker(factory=lambda **kw: grip, poll_s=0.02)
    try:
        w.open()
        running, queued = [], []
        w.grasp(20.0, 30.0, cb=running.append)
        assert grip.grasp_started.wait(1.0)
        w.open_jaws(cb=queued.append)
        ok, why = w.stop_now()
        assert not ok, why
        assert "disable()" in why and "False" in why
        assert "disable" in grip.calls
        assert queued and not queued[0].ok and "丢弃" in str(queued[0].error)
        grip.grasp_release.set()
        assert wait_for(lambda: running)
        assert not running[0].ok and "中止" in str(running[0].error)
    finally:
        grip.grasp_release.set()
        w.close()


class _BlockingStopFalseGrip(BlockingGraspGrip):
    def stop(self):
        self.stopped = True
        self.calls.append("stop")
        return False


def test_stop_now_reports_stop_false_but_still_disables_inflight():
    grip = _BlockingStopFalseGrip()
    w = GripperWorker(factory=lambda **kw: grip, poll_s=0.02)
    try:
        w.open()
        running = []
        w.grasp(20.0, 30.0, cb=running.append)
        assert grip.grasp_started.wait(1.0)
        ok, why = w.stop_now()
        assert not ok, why
        assert "stop()" in why
        assert "disable" in grip.calls
        assert wait_for(lambda: running)
        assert not running[0].ok and "中止" in str(running[0].error)
    finally:
        w.close()


class _SlowGraspGrip(FakeGrip):
    """抓取在途时 close() 的 join 会超时；disable 不主动放行，方便模拟旧线程存活。"""

    def __init__(self, channel="can0", can_id=8, mst_id=None):
        super().__init__(channel, can_id, mst_id)
        self.grasp_started = threading.Event()
        self.release = threading.Event()

    def grasp(self, force_n=None, hold_s=0.0, **kw):
        self.calls.append(("grasp", force_n, hold_s))
        self.grasp_started.set()
        self.release.wait(2.0)
        return SimpleNamespace(ok=True)

    def disable(self):
        self.enabled = False
        self.calls.append("disable")
        return True


def test_close_drops_pending_tasks_and_reconnect_never_runs_them():
    first = _SlowGraspGrip()
    second = FakeGrip()
    grips = iter([first, second])
    w = GripperWorker(factory=lambda **kw: next(grips), poll_s=0.02,
                      close_join_s=0.05)
    try:
        w.open()
        old_thread = w._thread
        running, queued = [], []
        w.grasp(20.0, 30.0, cb=running.append)
        assert first.grasp_started.wait(1.0)
        w.open_jaws(cb=queued.append)
        w.close()
        assert queued and not queued[0].ok
        assert "断开" in str(queued[0].error)
        first.release.set()
        assert wait_for(lambda: not old_thread.is_alive(), timeout=2.0)
        assert running == [], "旧会话在途任务完成后不得回调进页面"
        # 重连：旧会话排队过的 open_jaws 绝不能在第二只夹爪上执行。
        w.open()
        assert ("open", None) not in second.calls
        got = []
        w.enable(cb=got.append)
        assert wait_for(lambda: got and got[0].ok)
        assert second.enabled
    finally:
        first.release.set()
        w.close()


def test_go_offline_drops_pending_tasks():
    grip = _SlowGraspGrip()
    w = GripperWorker(factory=lambda **kw: grip, poll_s=0.02,
                      close_join_s=0.05)
    try:
        w.open()
        old_thread = w._thread
        running, queued = [], []
        w.grasp(20.0, 30.0, cb=running.append)
        assert grip.grasp_started.wait(1.0)
        w.open_jaws(cb=queued.append)
        token = w._token
        w._go_offline("拔线", token=token)
        assert not w.online
        assert queued and not queued[0].ok
        assert "离线" in str(queued[0].error)
        grip.release.set()
        assert wait_for(lambda: not old_thread.is_alive(), timeout=2.0)
        assert running == [], "离线后旧在途任务完成不得回调进页面"
        assert "disconnect" in grip.calls
        assert ("open", None) not in grip.calls
    finally:
        grip.release.set()
        w.close()


def test_reopen_after_join_timeout_retires_the_old_session():
    first = _SlowGraspGrip()
    second = FakeGrip()
    grips = iter([first, second])
    w = GripperWorker(factory=lambda **kw: next(grips), poll_s=0.02,
                      close_join_s=0.05)
    try:
        w.open()
        old_thread, old_token = w._thread, w._token
        running, queued = [], []
        w.grasp(20.0, 30.0, cb=running.append)
        assert first.grasp_started.wait(1.0)
        w.open_jaws(cb=queued.append)
        ok, why = w.stop_now()       # 旧会话留下 interrupted 标记
        assert ok, why
        assert queued and not queued[0].ok
        w.open()                     # join 超时后立即重连
        assert w.online and w._thread is not old_thread
        assert w._token is not old_token
        # 新会话的任务不能被旧会话的 interrupted/stop 污染。
        got = []
        w.enable(cb=got.append)
        assert wait_for(lambda: got)
        assert got[0].ok, got[0].error
        assert second.enabled
        # 旧线程还卡在抓取里，此时不得消费新会话任务/发新会话保活。
        assert old_thread.is_alive()
        first.release.set()
        assert wait_for(lambda: not old_thread.is_alive(), timeout=2.0)
        assert running == [], "旧会话在途任务完成后不得回调到新会话页面"
        assert w.online and w._token is not old_token
        assert first.keepalives == 0, first.calls
    finally:
        first.release.set()
        w.close()


class _FailingKeepaliveGrip(FakeGrip):
    def __init__(self, channel="can0", can_id=8, mst_id=None):
        super().__init__(channel, can_id, mst_id)
        self.last_send_error = RuntimeError("slcan send failed")

    def send_mit_frame(self, q=0.0, kp=0.0, kd=0.0, dq=0.0, tau=0.0):
        self.calls.append(("send_mit_frame", q, kp, kd))
        return False


def test_keepalive_false_logs_a_rate_limited_warning_with_last_send_error():
    grip = _FailingKeepaliveGrip()
    logs = []
    w = GripperWorker(factory=lambda **kw: grip, log=logs.append, poll_s=0.02)
    try:
        w.open()
        got = []
        w.enable(cb=got.append)
        assert wait_for(lambda: got and got[0].ok)
        assert wait_for(lambda: any("保活帧发送失败" in m for m in logs))
        time.sleep(0.25)
        warns = [m for m in logs if "保活帧发送失败" in m]
        assert 1 <= len(warns) <= 2, warns
        assert any("slcan send failed" in m for m in warns), warns
        assert w.online, "保活失败只记日志，不直接杀死线程"
        got2 = []
        w.disable(cb=got2.append)
        assert wait_for(lambda: got2 and got2[0].ok)
    finally:
        w.close()


class _StaleGrip(FakeGrip):
    def __init__(self, channel="can0", can_id=8, mst_id=None):
        super().__init__(channel, can_id, mst_id)
        self.stale = False

    def get_state(self, wait=True):
        st = super().get_state(wait)
        if self.stale:
            return SimpleNamespace(
                position_mm=st.position_mm, force_n=st.force_n,
                torque_nm=st.torque_nm, temperature_mos=st.temperature_mos,
                temperature_coil=st.temperature_coil, error_code=1,
                fresh=False, data_age_s=2.5, is_enabled=True)
        return st


def test_enabled_stale_state_takes_the_worker_offline():
    grip = _StaleGrip()
    onlines = []
    w = GripperWorker(factory=lambda **kw: grip, poll_s=0.02,
                      on_online=lambda ok, why: onlines.append((ok, why)))
    try:
        w.open()
        got = []
        w.enable(cb=got.append)
        assert wait_for(lambda: got and got[0].ok)
        grip.stale = True
        assert wait_for(lambda: not w.online, timeout=2.0), "状态帧停滞应判离线"
        assert grip.connected is False
        assert any(ok is False for ok, _ in onlines), onlines
        assert ("disconnect" in grip.calls)
    finally:
        w.close()


def test_raising_state_and_online_callbacks_do_not_kill_the_worker():
    grip = FakeGrip()
    seen = []

    def on_state(st):
        seen.append("state")
        raise RuntimeError("state callback boom")

    def on_online(ok, why):
        seen.append(("online", ok))
        raise RuntimeError("online callback boom")

    w = GripperWorker(factory=lambda **kw: grip, poll_s=0.02,
                      on_state=on_state, on_online=on_online)
    try:
        w.open()
        assert wait_for(lambda: "state" in seen)
        assert w.online
        got = []
        w.open_jaws(cb=got.append)
        assert wait_for(lambda: got and got[0].ok)
    finally:
        w.close()
    assert any(item == ("online", False) for item in seen)


def test_keepalive_is_sent_before_a_queued_task_while_enabled():
    grip = FakeGrip()
    w = GripperWorker(factory=lambda **kw: grip, poll_s=0.02)
    try:
        w.open()
        got = []
        w.enable(cb=got.append)
        assert wait_for(lambda: got and got[0].ok)
        assert wait_for(lambda: grip.keepalives >= 1)
        grip.calls.clear()
        done = []
        w.refresh(cb=done.append)
        assert wait_for(lambda: done and done[0].ok)
        idx = grip.calls.index("refresh_status")
        assert idx > 0
        assert grip.calls[idx - 1][0] == "send_mit_frame", grip.calls
    finally:
        w.close()


def test_load_calibration_returns_summary_on_success():
    w, grip = _worker()
    try:
        w.open()
        got = []
        w.load_calibration(path="/tmp/cal.json", cb=got.append)
        assert wait_for(lambda: got)
        assert got[0].ok, got[0].error
        assert isinstance(got[0].value, dict)
        assert got[0].value["mount"] == "normal"
        assert ("load_calibration", "/tmp/cal.json", None) in grip.calls
    finally:
        w.close()


def test_availability_reports_missing_pyserial(monkeypatch):
    monkeypatch.setitem(sys.modules, "litegrip", types.ModuleType("litegrip"))
    monkeypatch.setitem(sys.modules, "serial", None)
    ok, why = availability()
    assert not ok
    assert "pyserial" in why
    assert "litegrip-python[serial]" in why


# ------------------------------------------------------------ 页面
pytest.importorskip("PyQt5")


@pytest.fixture(scope="module")
def app():
    from PyQt5.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class FakeWorker:
    def __init__(self, available=(True, "")):
        self._available = available
        self.online = False
        self.state = SimpleNamespace(
            position_mm=12.3, force_n=4.5, torque_nm=0.45,
            temperature_mos=30, temperature_coil=31, error_code=1,
            fresh=True, data_age_s=0.01, is_enabled=True)
        self.calls = []

    def available(self):
        return self._available

    def supports(self, name):
        return True

    def can_keep_alive(self):
        return True

    def open(self, **kw):
        self.calls.append(("open", kw))
        self.online = True

    def close(self):
        self.calls.append("close")
        self.online = False

    def enable(self, cb=None):
        self.calls.append("enable")

    def disable(self, cb=None):
        self.calls.append("disable")

    def open_jaws(self, speed=None, cb=None):
        self.calls.append("open")

    def close_jaws(self, speed=None, cb=None):
        self.calls.append("close_jaws")

    def grasp(self, force, hold, cb=None):
        self.calls.append(("grasp", force, hold))

    def refresh(self, cb=None):
        self.calls.append("refresh")

    def calibration(self, cb=None):
        self.calls.append("calibration")

    def load_calibration(self, path=None, mount=None, cb=None):
        self.calls.append(("load_calibration", path, mount))

    def save_calibration(self, path=None, cb=None):
        self.calls.append(("save_calibration", path))

    def write_zero(self, cb=None):
        self.calls.append("write_zero")

    def stop_now(self):
        self.calls.append("stop")
        return True, "sent"


def _page(worker):
    from litetool import settings
    from litetool.gui.pages.gripper_page import GripperPage
    return GripperPage(settings.Settings.load(None), worker=worker)


def test_page_connects_with_the_configured_identity(app):
    worker = FakeWorker()
    page = _page(worker)
    try:
        page.channel.setCurrentText("can1")
        page.can_id.setValue(9)
        page.mst_id.setValue(24)
        page._toggle_connect()
        assert worker.calls and worker.calls[0][0] == "open"
        kw = worker.calls[0][1]
        assert kw == {"channel": "can1", "can_id": 9, "mst_id": 24,
                      "mount": None, "calibration_path": None}
        page._tick()
        assert page.pos_lbl.text() == "+12.30"
        assert page.force_lbl.text() == "+4.50"
        assert page.temp_lbl.text() == "30/31"
    finally:
        page.shutdown()


def test_page_disables_motion_until_busy_clears(app):
    worker = FakeWorker()
    page = _page(worker)
    try:
        worker.online = True
        page._tick()
        assert page.btn_open.isEnabled()
        page._busy = True
        page._refresh()
        assert not page.btn_open.isEnabled()
        assert page.btn_stop.isEnabled(), "停止永远可达"
        page._on_task(GripperTaskResult("x", True))
        assert page.btn_open.isEnabled()
    finally:
        page.shutdown()


def test_page_reports_unavailable_install(app):
    worker = FakeWorker(available=(False, "litegrip-python: No module named 'litegrip'"))
    page = _page(worker)
    try:
        assert not page.btn_conn.isEnabled()
        assert "不可用" in page.conn_lbl.text()
        # 原因必须顶在页头（issue #44）：小灰字在连接组底部，读起来像按钮坏了。
        assert not page.avail_banner.isHidden()
        assert "litegrip-python" in page.avail_banner.text()
        # 用户最先点的是灰按钮本身，它自己的 tooltip 也要说明原因。
        assert "litegrip-python" in page.btn_conn.toolTip()
    finally:
        page.shutdown()


class LegacyWorker(FakeWorker):
    """自报 2.2.0 的运行时装载：没有新鲜度字段，也没有 refresh_status。"""

    def __init__(self):
        super().__init__()
        self.state = SimpleNamespace(
            position_mm=12.3, force_n=4.5, torque_nm=0.45,
            temperature_mos=30, temperature_coil=31, error_code=1,
            is_enabled=True)

    def supports(self, name):
        return False

    def can_keep_alive(self):
        return False


def test_page_renders_an_old_snapshot_without_crashing_or_hiding_buttons(app):
    worker = LegacyWorker()
    worker.online = True
    page = _page(worker)
    try:
        page._tick()                     # 旧实现在这里 AttributeError: data_age_s
        assert page.pos_lbl.text() == "+12.30"
        assert "不支持" in page.fresh_lbl.text()
        assert not page.btn_refresh.isEnabled(), "缺少 refresh_status 时刷新不可用"
        assert not page.btn_enable.isEnabled(), "发不出保活帧时必须拦住使能"
        assert page.btn_stop.isEnabled(), "停止 / 释放永远可达"
        assert "不兼容" in page.log_view.toPlainText()
    finally:
        page.shutdown()


def test_page_hides_the_unavailable_banner_when_supported(app):
    page = _page(FakeWorker())
    try:
        assert page.available
        assert page.avail_banner.isHidden()
        assert page.btn_conn.toolTip() == ""
    finally:
        page.shutdown()


def test_page_retranslates_the_unavailable_banner(app):
    from litetool import i18n

    worker = FakeWorker(available=(False, "litegrip-python: No module named 'litegrip'"))
    page = _page(worker)
    try:
        try:
            i18n.set_language("en")
            page.retranslate()
            assert "unavailable" in page.avail_banner.text().lower()
            assert "litegrip-python" in page.avail_banner.text()
            assert "Unavailable" in page.btn_conn.toolTip()
        finally:
            i18n.set_language("zh")
    finally:
        page.shutdown()


def test_nav_gripper_title_has_no_linux_only_when_available(monkeypatch, app):
    from litetool import settings
    from litetool.gui.main_window import MainWindow

    monkeypatch.setattr("litetool.gripper.availability", lambda: (True, ""))
    window = MainWindow(settings.Settings.load(None))
    try:
        item = window.nav._items["gripper"]
        assert item.text(0) == "夹爪", item.text(0)
        assert "仅 Linux" not in item.text(0)
        assert "仅 Linux" not in item.toolTip(0)
        assert "LiteGrip" in item.toolTip(0)
    finally:
        window.close()


def test_nav_gripper_shows_unavailable_reason_when_litegrip_missing(
        monkeypatch, app):
    from litetool import i18n, settings
    from litetool.gui.main_window import MainWindow

    reason = "litegrip-python: No module named 'litegrip'"
    monkeypatch.setattr("litetool.gripper.availability", lambda: (False, reason))
    window = MainWindow(settings.Settings.load(None))
    try:
        item = window.nav._items["gripper"]
        assert "仅 Linux" not in item.text(0), item.text(0)
        assert "不可用" in item.text(0)
        assert reason in item.toolTip(0)
        try:
            i18n.set_language("en")
            window.retranslate()
            assert "unavailable" in item.text(0).lower()
            assert "unavailable" in item.toolTip(0).lower()
            assert reason in item.toolTip(0)
        finally:
            i18n.set_language("zh")
    finally:
        window.close()


def test_page_lists_serial_and_can_and_prefers_gripper_serial(monkeypatch, app):
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_channels",
                        lambda: ["can0"])
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_serial_channels",
                        lambda: ["COM5"])
    worker = FakeWorker()
    page = _page(worker)
    try:
        items = [page.channel.itemText(i) for i in range(page.channel.count())]
        data = [page.channel.itemData(i) for i in range(page.channel.count())]
        assert items == ["夹爪串口（COM5）", "CAN 接口（can0）"]
        assert data == ["COM5", "can0"]
        assert page.channel.currentText() == "夹爪串口（COM5）"
        assert page.channel.currentData() == "COM5"
        assert page.channel_hint.isHidden()
        page._toggle_connect()
        assert worker.calls[0][1]["channel"] == "COM5"
    finally:
        page.shutdown()


def test_page_defaults_to_can_when_old_firmware_has_no_gripper_serial(
        monkeypatch, app):
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_channels",
                        lambda: ["can0"])
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_serial_channels",
                        lambda: [])
    worker = FakeWorker()
    page = _page(worker)
    try:
        items = [page.channel.itemText(i) for i in range(page.channel.count())]
        assert items == ["CAN 接口（can0）"]
        assert page.channel.currentData() == "can0"
        page._toggle_connect()
        assert worker.calls[0][1]["channel"] == "can0"
    finally:
        page.shutdown()


def test_page_populates_the_channel_dropdown(monkeypatch, app):
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_channels",
                        lambda: ["can1", "vcan0"])
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_serial_channels",
                        lambda: [])
    worker = FakeWorker()
    page = _page(worker)
    try:
        items = [page.channel.itemText(i) for i in range(page.channel.count())]
        assert items == ["CAN 接口（can1）", "CAN 接口（vcan0）"]
        assert page.channel.currentText() == "CAN 接口（can1）"
        assert page.channel.currentData() == "can1"
        page.channel.setCurrentText("vcan0")
        page._toggle_connect()
        assert worker.calls[0][1]["channel"] == "vcan0"
    finally:
        page.shutdown()


def test_page_with_no_channels_shows_a_readable_reason(monkeypatch, app):
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_channels",
                        lambda: [])
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_serial_channels",
                        lambda: [])
    worker = FakeWorker()
    page = _page(worker)
    try:
        assert page.channel.count() == 0
        assert page.channel.currentText() == ""
        assert not page.channel_hint.isHidden()
        assert "未发现" in page.channel_hint.text()
        assert "手动" in page.channel_hint.text()
        assert "手动" in page.channel.lineEdit().placeholderText()
        # 没有通道时点连接不能拿空/假通道去开，也不能崩。
        page._toggle_connect()
        assert worker.calls == []
        assert "没有可用的夹爪通道" in page.log_view.toPlainText()
        # 手输仍然可用：通道重新出现后提示收起。
        page.channel.setCurrentText("COM7")
        monkeypatch.setattr("litetool.gui.pages.gripper_page.list_serial_channels",
                            lambda: ["COM7"])
        page._refresh_channels()
        assert page.channel.currentData() == "COM7"
        assert page.channel_hint.isHidden()
        page._toggle_connect()
        assert worker.calls[-1][1]["channel"] == "COM7"
    finally:
        page.shutdown()


def test_refreshing_channels_keeps_a_typed_name(monkeypatch, app):
    found = ["can0"]
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_channels",
                        lambda: list(found))
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_serial_channels",
                        lambda: [])
    worker = FakeWorker()
    page = _page(worker)
    try:
        page.channel.setCurrentText("vcan0")
        found[:] = ["can0", "can1"]
        page._refresh_channels()
        assert page.channel.currentText() == "vcan0"
        assert page.channel.currentData() is None
        items = [page.channel.itemText(i) for i in range(page.channel.count())]
        assert items == ["CAN 接口（can0）", "CAN 接口（can1）", "vcan0"]
        page._toggle_connect()
        assert worker.calls[0][1]["channel"] == "vcan0"
    finally:
        page.shutdown()


def test_refreshing_channels_preserves_a_valid_selection(monkeypatch, app):
    cans = ["can0", "can1"]
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_channels",
                        lambda: list(cans))
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_serial_channels",
                        lambda: [])
    page = _page(FakeWorker())
    try:
        page.channel.setCurrentIndex(page.channel.findData("can1"))
        # 之后即使夹爪串口出现，用户已选的可用通道也不能被默认值抢走。
        monkeypatch.setattr("litetool.gui.pages.gripper_page.list_serial_channels",
                            lambda: ["COM5"])
        page._refresh_channels()
        assert page.channel.currentData() == "can1"
        assert page.channel.currentText() == "CAN 接口（can1）"
    finally:
        page.shutdown()


def test_typed_exact_item_label_resolves_to_that_items_userdata(monkeypatch, app):
    """手输文本恰好等于另一条目的显示标签时，解析成该条目的通道名。"""
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_channels",
                        lambda: ["can0", "can1"])
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_serial_channels",
                        lambda: [])
    worker = FakeWorker()
    page = _page(worker)
    try:
        # QComboBox 可编辑时 currentIndex 仍停在 can0，但用户把文本改成了 can1 的标签。
        page.channel.setCurrentText("CAN 接口（can1）")
        assert page.channel.currentIndex() == 0
        assert page._current_channel() == "can1"
        assert page._is_manual_channel() is False
        page._toggle_connect()
        assert worker.calls[0][1]["channel"] == "can1"
    finally:
        page.shutdown()


class _ConnectFailWorker(FakeWorker):
    def __init__(self, exc):
        super().__init__()
        self._exc = exc

    def open(self, **kw):
        self.calls.append(("open", kw))
        raise self._exc


_MSG_BEL = ("slcan 开启总线被固件拒绝（BEL）：CAN 接口(can0) 可能正被占用，"
            "先执行 `ip link set can0 down` 再重试。")
_MSG_TIMEOUT = ("slcan 握手超时：COM5 对 b'O\\r' 在 2.0 s 内没有回包。"
                "确认选的是夹爪串口（USB interface 3 / MI_03），"
                "不是机械臂串口（interface 1 / MI_01）。")


@pytest.mark.parametrize("raw, expected", [
    (_MSG_BEL, ("CAN interface is in use", "ip link set can0 down")),
    (_MSG_TIMEOUT, ("gripper port", "USB interface 3", "MI_03", "MI_01")),
])
def test_english_ui_translates_known_slcan_connect_errors_and_sanitizes_log(
        monkeypatch, app, raw, expected):
    from litetool import i18n
    from PyQt5.QtWidgets import QMessageBox

    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_channels",
                        lambda: ["can0"])
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_serial_channels",
                        lambda: ["COM5"])
    captured = []
    monkeypatch.setattr(QMessageBox, "critical",
                        lambda *a, **k: captured.append(a))
    debug_lines = []

    class _Handler(logging.Handler):
        def emit(self, record):
            debug_lines.append(record.getMessage())

    logger = logging.getLogger("litetool.gui.pages.gripper_page")
    old_level = logger.level
    handler = _Handler()
    logger.setLevel(logging.DEBUG)
    logger.addHandler(handler)
    page = _page(_ConnectFailWorker(RuntimeError(raw)))
    try:
        try:
            i18n.set_language("en")
            page._toggle_connect()
            assert captured, "连接失败必须弹出说明"
            message = captured[-1][2]
            assert not i18n.has_chinese(message), message
            for needle in expected:
                assert needle in message, message
            # 英文可见日志不再夹带原始中文；原始详情只进调试日志。
            log = page.log_view.toPlainText()
            assert log.strip()
            assert not i18n.has_chinese(log), log
            assert raw not in log, log
            for needle in expected:
                assert needle in log, log
            assert any(raw in line for line in debug_lines), debug_lines
        finally:
            i18n.set_language("zh")
    finally:
        logger.removeHandler(handler)
        logger.setLevel(old_level)
        page.shutdown()


_LITEGRIP_ERRORS = [
    (ImportError('SlcanTransport 需要 pyserial，但当前环境未安装。'
                 '请运行: pip install "litegrip-python[serial]"'
                 '（或 pip install "pyserial>=3.5"）'),
     ("pyserial", "pip install", "litegrip-python[serial]")),
    (RuntimeError("slcan 握手失败：向 COM5 发送 b'C\\r' 失败: "
                  "slcan 发送超时：COM5 在写超时内没有发出 4 字节。"),
     ("gripper serial port", "USB interface 3")),
    (RuntimeError("slcan 读取回包失败（COM5）：device disconnected"),
     ("Failed to read the reply", "USB interface 3")),
    (RuntimeError("CAN 接口 'can0' 不可用: [Errno 100] Network is down"),
     ("CAN interface is unavailable", "ip link set can0 up")),
    (RuntimeError("连接失败: module 'socket' has no attribute 'PF_CAN'"),
     ("CAN interface is unavailable",)),
    (RuntimeError("串口通道 'slcan:' 缺少端口名"
                  "（例如 'slcan:/dev/ttyACM1' 或 'COM5'）"),
     ("Invalid channel format", "slcan:COM5")),
    (RuntimeError("标定模板 'reverse' 读不出来（/opt/x）。不作出厂回退 —— "
                  "出厂文件的限位方向未必与所点名的模板一致。"),
     ("calibration file/template",)),
    (RuntimeError("slcan 握手被固件拒绝（BEL）：COM5 拒绝了 b'S8\\r'"),
     ("rejected the handshake (BEL)", "gripper serial port")),
    (RuntimeError("发生了一件无法识别的事"), ("RuntimeError",)),
]


@pytest.mark.parametrize("err, expected", _LITEGRIP_ERRORS)
def test_connect_error_message_covers_real_litegrip_errors_in_english(err, expected):
    from litetool.gripper import connect_error_message

    try:
        i18n.set_language("en")
        msg = connect_error_message(err)
        assert msg
        assert not i18n.has_chinese(msg), msg
        assert msg != i18n.tr("未知错误")
        for needle in expected:
            assert needle in msg, (needle, msg)
        if "BEL" in str(err) and "S8" in str(err):
            assert "in use" not in msg, msg
            assert "ip link set can0 down" not in msg, msg
    finally:
        i18n.set_language("zh")


def test_connect_error_message_passes_english_details_and_handles_empty():
    from litetool.gripper import connect_error_message

    try:
        i18n.set_language("en")
        assert connect_error_message(RuntimeError("something english happened")) \
            == "something english happened"
        assert connect_error_message(RuntimeError("")) == ""
    finally:
        i18n.set_language("zh")


def test_chinese_ui_also_shows_actionable_slcan_guidance(app, monkeypatch):
    from PyQt5.QtWidgets import QMessageBox

    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_channels",
                        lambda: ["can0"])
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_serial_channels",
                        lambda: ["COM5"])
    captured = []
    monkeypatch.setattr(QMessageBox, "critical",
                        lambda *a, **k: captured.append(a))
    page = _page(_ConnectFailWorker(RuntimeError(_MSG_BEL)))
    try:
        page._toggle_connect()
        assert "正被占用" in captured[-1][2]
        assert "ip link set can0 down" in captured[-1][2]
    finally:
        page.shutdown()


# ------------------------------------------------------------ 页面：线程 / 通道 / 连接保护
def _spin(app, cond, timeout=2.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    app.processEvents()
    return cond()


def _real_page(worker):
    from litetool import settings
    from litetool.gui.pages.gripper_page import GripperPage
    return GripperPage(settings.Settings.load(None), worker=worker)


def test_page_initial_connection_label_is_not_a_dash(app):
    page = _page(FakeWorker())
    try:
        assert "未连接" in page.conn_lbl.text()
    finally:
        page.shutdown()


def test_real_worker_callbacks_and_logs_run_on_the_gui_thread_and_log_once(
        app, monkeypatch):
    from PyQt5.QtWidgets import QApplication
    from litetool.gui.pages.gripper_page import GripperPage

    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_channels",
                        lambda: [])
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_serial_channels",
                        lambda: ["COM5"])
    grip = FakeGrip(channel="COM5")
    main_tid = threading.get_ident()
    task_threads = []

    class RecordingPage(GripperPage):
        def _on_task(self, res):
            task_threads.append(threading.get_ident())
            super()._on_task(res)

    worker = GripperWorker(factory=lambda **kw: grip, poll_s=0.02)
    page = RecordingPage(__import__("litetool.settings", fromlist=["Settings"]).Settings.load(None),
                         worker=worker)
    log_threads = []
    page.set_log(lambda msg: log_threads.append(threading.get_ident()))
    try:
        page._toggle_connect()
        assert worker.online
        page._act("张开", page._worker.open_jaws)
        assert _spin(app, lambda: task_threads), "任务回调没有回到 GUI 线程"
        assert task_threads == [main_tid], task_threads
        assert log_threads and all(t == main_tid for t in log_threads), log_threads
        lines = [ln for ln in page.log_view.toPlainText().splitlines()
                 if "夹爪张开" in ln]
        assert len(lines) == 1, lines
        assert any("夹爪张开" in ln for ln in page._log_lines)
        _ = QApplication.instance()
    finally:
        page.shutdown()


def test_page_with_no_channels_keeps_the_hint_after_manual_entry_and_refresh(
        monkeypatch, app):
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_channels",
                        lambda: [])
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_serial_channels",
                        lambda: [])
    page = _page(FakeWorker())
    try:
        assert page._no_channels
        page.channel.setCurrentText("COM7")
        page._refresh_channels()
        assert page._no_channels, "真实枚举为空时提示不能因为合成手输项消失"
        assert not page.channel_hint.isHidden()
        assert "手动" in page.channel.lineEdit().placeholderText()
        assert page.channel.currentText() == "COM7"
        assert page._current_channel() == "COM7"
    finally:
        page.shutdown()


def test_retranslate_does_not_re_enumerate_and_keeps_selection_on_failure(
        monkeypatch, app):
    from litetool import i18n

    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_channels",
                        lambda: ["can0", "can1"])
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_serial_channels",
                        lambda: ["COM5"])
    page = _page(FakeWorker())
    try:
        page.channel.setCurrentIndex(page.channel.findData("can0"))
        calls = []

        def boom():
            calls.append("enum")
            raise RuntimeError("transient usb glitch")

        monkeypatch.setattr("litetool.gui.pages.gripper_page.list_channels",
                            lambda: (calls.append("enum"), [])[1])
        monkeypatch.setattr("litetool.gui.pages.gripper_page.list_serial_channels",
                            boom)
        page._log(i18n.tr("夹爪已断开"))
        page._log("[OK] 某条不可重译的动态中文日志")
        try:
            i18n.set_language("en")
            page.retranslate()
            assert calls == [], "切语言不得重新枚举硬件"
            assert page.channel.currentData() == "can0"
            assert page.channel.currentText() == "CAN interface (can0)"
            log = page.log_view.toPlainText()
            assert "Gripper disconnected" in log
            assert not i18n.has_chinese(log), log
        finally:
            i18n.set_language("zh")
        # 刷新遇到瞬时枚举失败：保留上一轮列表与当前选择，不清空。
        page._refresh_channels()
        assert page.channel.currentData() == "can0"
        assert page.channel.count() == 3
        assert not page._no_channels
    finally:
        page.shutdown()


def test_page_hint_distinguishes_missing_pyserial(monkeypatch, app):
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_channels",
                        lambda: [])
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_serial_channels",
                        lambda: [])
    monkeypatch.setattr(
        "litetool.gui.pages.gripper_page.serial_enumeration_status",
        lambda: ("pyserial_missing", "No module named 'serial'"))
    page = _page(FakeWorker())
    try:
        assert page._no_channels
        hint = page.channel_hint.text()
        assert "pyserial" in hint and "pip install" in hint, hint
        assert "手动" in hint
        assert "手动" in page.channel.lineEdit().placeholderText()
    finally:
        page.shutdown()


def test_page_offline_transition_clears_calibration(app):
    worker = FakeWorker()
    worker.online = True
    page = _page(worker)
    try:
        page._tick()
        assert page._online is True
        page._on_task(GripperTaskResult("读取标定", True, value={
            "channel": "COM5", "can_id": 8, "mst_id": None,
            "calibrated": True, "mount": "normal",
            "closed_rad": 1.0, "open_rad": 0.0, "travel_mm": 73.0}))
        assert "行程" in page.calib_lbl.text()
        worker.online = False
        page._tick()
        assert page._calib is None
        assert page.calib_lbl.text() == "—"
        assert page.pos_lbl.text() == "—"
    finally:
        page.shutdown()


def test_page_calibration_mount_is_translated(app):
    from litetool import i18n

    page = _page(FakeWorker())
    try:
        for mount, zh, en in (("normal", "正装", "Standard"),
                              ("reverse", "反装", "Reverse")):
            page._calib = {
                "channel": "COM5", "can_id": 8, "mst_id": None,
                "calibrated": True, "mount": mount,
                "closed_rad": 1.0, "open_rad": 0.0, "travel_mm": 73.0}
            try:
                i18n.set_language("zh")
                page._render_calib()
                assert zh in page.calib_lbl.text()
                assert "normal" not in page.calib_lbl.text()
                i18n.set_language("en")
                page._render_calib()
                assert en in page.calib_lbl.text()
                assert not i18n.has_chinese(page.calib_lbl.text())
            finally:
                i18n.set_language("zh")
    finally:
        page.shutdown()


def test_page_load_calibration_success_updates_summary(monkeypatch, app):
    from PyQt5.QtWidgets import QFileDialog

    summary = {"channel": "COM5", "can_id": 8, "mst_id": None,
               "calibrated": True, "mount": "reverse",
               "closed_rad": 1.14, "open_rad": 0.0, "travel_mm": 83.22}

    class _LoadWorker(FakeWorker):
        def load_calibration(self, path=None, mount=None, cb=None):
            super().load_calibration(path, mount, cb)
            cb(GripperTaskResult("加载标定", True, value=summary))

    worker = _LoadWorker()
    worker.online = True
    page = _page(worker)
    try:
        monkeypatch.setattr(QFileDialog, "getOpenFileName",
                            lambda *a, **k: ("/tmp/cal.json", ""))
        page._load_calibration()
        assert "83.2" in page.calib_lbl.text(), page.calib_lbl.text()
        assert "反装" in page.calib_lbl.text()
    finally:
        page.shutdown()


def test_page_toggle_connect_ignores_reentrant_clicks_and_disables_button(app):
    class _ReentrantWorker(FakeWorker):
        def __init__(self):
            super().__init__()
            self.page = None
            self.during = []

        def open(self, **kw):
            self.calls.append(("open", kw))
            self.during.append((self.page.btn_conn.isEnabled(),
                                self.page.btn_conn.text()))
            self.page._toggle_connect()       # 双击/重入必须被忽略
            self.online = True

    worker = _ReentrantWorker()
    page = _page(worker)
    worker.page = page
    try:
        page.channel.setCurrentText("can1")
        page._toggle_connect()
        assert [c[0] for c in worker.calls] == ["open"]
        enabled, text = worker.during[0]
        assert enabled is False
        assert "连接中" in text
        assert page._connecting is False
    finally:
        page.shutdown()


def test_page_goes_offline_when_enabled_state_goes_stale(app, monkeypatch):
    """拔线后 worker 判离线，页面不能继续显示绿色已连接。"""
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_channels",
                        lambda: [])
    monkeypatch.setattr("litetool.gui.pages.gripper_page.list_serial_channels",
                        lambda: ["COM5"])
    grip = _StaleGrip()
    worker = GripperWorker(factory=lambda **kw: grip, poll_s=0.02)
    page = _real_page(worker)
    try:
        page._toggle_connect()
        assert _spin(app, lambda: worker.online)
        page._toggle_enable()
        assert _spin(app, lambda: grip.enabled and page._online)
        grip.stale = True
        assert _spin(app, lambda: not worker.online, timeout=2.0)
        assert _spin(app, lambda: not page._online, timeout=1.0)
        assert "未连接" in page.conn_lbl.text()
        assert not page.btn_open.isEnabled()
        assert page.pos_lbl.text() == "—"
    finally:
        page.shutdown()


def test_stop_now_failure_reason_is_english_without_chinese():
    from litetool import i18n

    grip = _BlockingDisableFalseGrip()
    w = GripperWorker(factory=lambda **kw: grip, poll_s=0.02)
    try:
        w.open()
        running = []
        w.grasp(20.0, 30.0, cb=running.append)
        assert grip.grasp_started.wait(1.0)
        try:
            i18n.set_language("en")
            ok, why = w.stop_now()
            assert not ok
            assert not i18n.has_chinese(why), why
            assert "disable" in why.lower()
        finally:
            i18n.set_language("zh")
        grip.grasp_release.set()
        assert wait_for(lambda: running)
    finally:
        grip.grasp_release.set()
        w.close()


def test_page_load_calibration_with_bool_result_follows_up_with_calibration(
        monkeypatch, app):
    from PyQt5.QtWidgets import QFileDialog

    class _BoolLoadWorker(FakeWorker):
        def load_calibration(self, path=None, mount=None, cb=None):
            super().load_calibration(path, mount, cb)
            cb(GripperTaskResult("加载标定", True, value=True))

    worker = _BoolLoadWorker()
    worker.online = True
    page = _page(worker)
    try:
        monkeypatch.setattr(QFileDialog, "getOpenFileName",
                            lambda *a, **k: ("/tmp/cal.json", ""))
        page._load_calibration()
        assert "calibration" in [c[0] if isinstance(c, tuple) else c
                                 for c in worker.calls]
    finally:
        page.shutdown()
