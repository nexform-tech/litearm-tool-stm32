"""断线自愈 —— 判离线、按退避重拨、优先上次的口、丢弃旧命令、手动断开不重试。"""
from __future__ import annotations

import os
import threading
import time

import pytest

from litetool.sdk_worker import SdkWorker
from tests.fake_arm import FakeArm, wait_for, worker_arm_factory


def _worker(arms, **kw):
    logs, onlines, attempts, tasks = [], [], [], []
    w = SdkWorker(
        arm_factory=worker_arm_factory(arms),
        log=logs.append,
        on_online=lambda ok, why: onlines.append((ok, why)),
        on_task=tasks.append,
        on_reconnect=lambda n, why: attempts.append((n, why)),
        offline_timeout=0.05,
        idle_timeout=0.005,
        reconnect_initial_s=0.01,
        reconnect_max_s=0.02,
        **kw,
    )
    return w, logs, onlines, attempts, tasks


def test_link_loss_reconnects_and_reports_attempts():
    first = FakeArm()
    second = FakeArm(firmware="Litearm9.9-7J")
    w, logs, onlines, attempts, _ = _worker([first, second])
    try:
        w.open("p1")
        assert wait_for(lambda: w.state is not None)

        first.silent = True
        assert wait_for(lambda: any(ok is False for ok, _ in onlines)), "断线必须报离线"
        assert wait_for(lambda: w.online and w.arm is second), "必须重拨到下一条链路"
        assert w.firmware == "Litearm9.9-7J"
        assert attempts and attempts[0][0] == 1
        assert first.closed, "旧句柄必须关掉，不能留着占串口"
        assert any("重连" in m for m in logs)
    finally:
        w.close()


def test_manual_close_stops_retrying():
    first = FakeArm()
    calls = []

    def factory(port):
        calls.append(port)
        if len(calls) == 1:
            return first
        raise OSError("device gone")

    w = SdkWorker(arm_factory=factory, offline_timeout=0.05, idle_timeout=0.005,
                  reconnect_initial_s=0.02, reconnect_max_s=0.05)
    try:
        w.open("p1")
        first.silent = True
        assert wait_for(lambda: len(calls) >= 3), "失败后必须按退避继续尝试"
    finally:
        w.close()
    n = len(calls)
    time.sleep(0.2)
    assert len(calls) == n, "用户断开后不得再抢串口"


def test_initial_connect_failure_is_not_retried():
    calls = []

    def factory(port):
        calls.append(port)
        raise OSError("no device")

    w = SdkWorker(arm_factory=factory)
    with pytest.raises(OSError):
        w.open("p1")
    time.sleep(0.05)
    assert calls == ["p1"], "首次连接失败由用户决定，不自动重试"
    assert w._thread is None


def test_offline_drops_pending_tasks():
    """排队命令是在旧链路上受理的意图，重连后执行它等于让臂突然动一下。"""
    arm = FakeArm()
    w = SdkWorker(arm_factory=lambda port: arm)
    w._arm = arm
    ran, got = [], []
    w.submit("late", lambda a: ran.append(1), got.append)
    assert not got, "没有线程时任务只应排队"

    w._go_offline("拔线")
    assert ran == []
    assert got and not got[0].ok
    assert "断线" in str(got[0].error)


def test_reconnect_retries_only_the_last_port_when_it_is_gone(monkeypatch):
    """上次的口消失时只重试旧端口，绝不自动拨向枚举到的另一块臂板。"""
    first = FakeArm()
    second = FakeArm(firmware="Litearm9.9-7J")
    calls = []

    def factory(port):
        calls.append(port)
        if port == "p1" and calls.count("p1") == 1:
            return first
        if port == "p2":
            return second
        raise OSError(f"{port} gone")

    monkeypatch.setattr("litetool.ports.find_ports",
                        lambda: [{"device": "p2", "_role": "arm"},
                                 {"device": "p3", "_role": ""}])
    w = SdkWorker(arm_factory=factory, offline_timeout=0.05, idle_timeout=0.005,
                  reconnect_initial_s=0.01, reconnect_max_s=0.02)
    try:
        w.open("p1")
        assert wait_for(lambda: w.state is not None)
        first.silent = True
        assert wait_for(lambda: calls.count("p1") >= 2)
        time.sleep(0.08)
        assert "p2" not in calls, "旧端口消失时不得自动连到另一块板"
        assert not w.online
        assert w._port == "p1"
    finally:
        w.close()


def test_manual_reconnect_retires_the_old_reconnect_thread(monkeypatch):
    """issue #43：手动重连成功后，旧的自动重连线程不能再活着抢端口。

    旧实现的 `close()` 在 join 超时后仍会 `clear()` 共享 Event —— 卡在阻塞工厂
    调用里的旧线程被"复活"，与新线程同时跑 `_reconnect()`。这里让旧线程卡在
    幽灵口的工厂调用里（对应日志里 COM60 的写超时），再手动连到新口。
    """
    first = FakeArm()
    second = FakeArm(firmware="Litearm2.0-7J")
    late = FakeArm()
    blocked, entered = threading.Event(), threading.Event()
    opened = []

    def factory(port):
        if port == "phantom":
            entered.set()
            blocked.wait(2.0)
            return late          # 即使最后成功，过期线程也只能把它关掉
        if port == "p1" and not opened:
            opened.append(port)
            return first
        if port == "p2":
            return second
        raise OSError(f"{port} gone")

    monkeypatch.setattr("litetool.ports.find_ports",
                        lambda: [{"device": "phantom", "_role": "arm"}])
    w = SdkWorker(arm_factory=factory, offline_timeout=0.05, idle_timeout=0.005,
                  reconnect_initial_s=0.01, reconnect_max_s=0.02,
                  close_join_s=0.05)
    try:
        w.open("p1")
        old = w._thread
        assert wait_for(lambda: w.state is not None)
        w._port = "phantom"          # 模拟上次端口名已变；重连只会重试旧名字
        first.silent = True
        assert wait_for(entered.is_set), "旧线程应已卡在幽灵口的工厂调用里"

        # 用户手动在新口重连：close() 的 join 会超时，但新会话必须立刻可用。
        w.open("p2")
        assert w.online and w.arm is second
        assert w._thread is not old

        blocked.set()
        assert wait_for(lambda: not old.is_alive()), "过期重连线程必须退出"
        assert wait_for(lambda: late.closed), "过期线程打开的链路必须被关掉"
        assert w.arm is second and not second.closed, "过期线程不得抢走新会话的 arm"
        assert w.online
    finally:
        blocked.set()
        w.close()


def test_reconnect_skips_non_usb_placeholder_ports(monkeypatch):
    """幽灵 COM60–COM67 没有 USB VID/PID：重连不能逐个拨过去白等写超时。"""
    first = FakeArm()
    calls, logs = [], []

    def factory(port):
        calls.append(port)
        if len(calls) == 1:
            return first
        raise OSError(f"{port} gone")

    monkeypatch.setattr("litetool.ports.find_ports", lambda: [
        {"device": "COM60", "_rank": 2, "_role": ""},
        {"device": "COM61", "_rank": 2, "_role": ""},
    ])
    w = SdkWorker(arm_factory=factory, log=logs.append, offline_timeout=0.05,
                  idle_timeout=0.005, reconnect_initial_s=0.01,
                  reconnect_max_s=0.02)
    try:
        w.open("COM10")
        first.silent = True
        assert wait_for(lambda: len(calls) >= 2)
        time.sleep(0.05)
        assert "COM60" not in calls and "COM61" not in calls
        # 每轮一条摘要，而不是每个口一条 WARN（幽灵口能刷几分钟）
        assert any("个端口均无响应" in m for m in logs), logs
    finally:
        w.close()


def test_candidate_ports_never_fan_out_across_multiple_arm_boards(monkeypatch):
    """多块臂板同时在场：只认上次的臂口，绝不扇出到另一块板。"""
    w = SdkWorker(arm_factory=lambda port: FakeArm())
    rows = [
        {"device": "/dev/ttyACM0", "_rank": 1, "_role": ""},
        {"device": "/dev/ttyACM1", "_rank": 0, "_role": "arm"},
        {"device": "/dev/ttyACM2", "_rank": 0, "_role": "gripper"},
        {"device": "/dev/ttyACM3", "_rank": 0, "_role": "unknown"},
        {"device": "/dev/ttyACM4", "_rank": 0, "_role": "arm"},
        {"device": "/dev/ttyS0", "_rank": 2, "_role": ""},
    ]
    monkeypatch.setattr("litetool.ports.find_ports", lambda: rows)
    w._port = "/dev/ttyACM1"
    assert w._candidate_ports() == ["/dev/ttyACM1"]
    # 上次的口已不在枚举结果：只重试旧名字，绝不拨向另一块臂板。
    w._port = "/dev/ttyACM9"
    assert w._candidate_ports() == ["/dev/ttyACM9"]
    # 多块板场景：A 已拔掉、枚举里只剩 B —— 也绝不自动连 B。
    monkeypatch.setattr("litetool.ports.find_ports", lambda: [
        {"device": "/dev/ttyACM4", "_rank": 0, "_role": "arm"},
    ])
    w._port = "/dev/ttyACM1"
    assert w._candidate_ports() == ["/dev/ttyACM1"]
    # 上次的口现在被分类成夹爪口：不得进入机械臂候选；多板时也不猜别的板。
    monkeypatch.setattr("litetool.ports.find_ports", lambda: rows)
    w._port = "/dev/ttyACM2"
    assert w._candidate_ports() == []
    w._port = None
    assert w._candidate_ports() == []


def test_candidate_ports_without_arm_port_only_keeps_last_port(monkeypatch):
    w = SdkWorker(arm_factory=lambda port: FakeArm())
    w._port = "/dev/ttyACM0"
    monkeypatch.setattr("litetool.ports.find_ports", lambda: [
        {"device": "/dev/ttyACM1", "_rank": 0, "_role": "gripper"},
        {"device": "/dev/ttyACM2", "_rank": 0, "_role": "unknown"},
        {"device": "/dev/ttyACM3", "_rank": 1, "_role": ""},
    ])
    assert w._candidate_ports() == ["/dev/ttyACM0"]


def test_candidate_ports_fall_back_to_a_lone_unknown_board_port(monkeypatch):
    """上次端口已不在枚举里时只重试旧名字（不自动拨向剩下的唯一板口）。"""
    w = SdkWorker(arm_factory=lambda port: FakeArm())
    w._port = "/dev/ttyACM1"
    monkeypatch.setattr("litetool.ports.find_ports", lambda: [
        {"device": "/dev/ttyACM0", "_rank": 1, "_role": ""},
        {"device": "/dev/ttyACM2", "_rank": 0, "_role": "unknown"},
        {"device": "/dev/ttyS0", "_rank": 2, "_role": ""},
    ])
    assert w._candidate_ports() == ["/dev/ttyACM1"]
    # 没有上次端口时，唯一未知板口仍按 SDK 单口兼容回退。
    w._port = None
    assert w._candidate_ports() == ["/dev/ttyACM2"]


def test_candidate_ports_do_not_use_unknown_when_gripper_is_also_present(monkeypatch):
    w = SdkWorker(arm_factory=lambda port: FakeArm())
    w._port = "/dev/ttyACM0"
    monkeypatch.setattr("litetool.ports.find_ports", lambda: [
        {"device": "/dev/ttyACM2", "_rank": 0, "_role": "gripper"},
        {"device": "/dev/ttyACM3", "_rank": 0, "_role": "unknown"},
    ])
    assert w._candidate_ports() == ["/dev/ttyACM0"]


def test_candidate_ports_drop_a_last_port_now_classified_as_gripper(monkeypatch):
    """升级/重枚举后同一端口名变成夹爪口：不得再作为机械臂候选。"""
    w = SdkWorker(arm_factory=lambda port: FakeArm())
    monkeypatch.setattr("litetool.ports.find_ports", lambda: [
        {"device": "/dev/ttyACM1", "_rank": 0, "_role": "arm"},
        {"device": "/dev/ttyACM2", "_rank": 0, "_role": "gripper"},
    ])
    w._port = "/dev/ttyACM2"
    assert w._candidate_ports() == []
    monkeypatch.setattr("litetool.ports.find_ports", lambda: [
        {"device": "/dev/ttyACM2", "_rank": 0, "_role": "gripper"},
    ])
    assert w._candidate_ports() == []


def test_reconnect_never_dials_gripper_port(monkeypatch):
    first = FakeArm()
    calls = []

    def factory(port):
        calls.append(port)
        if port == "/dev/ttyACM1" and calls.count(port) == 1:
            return first
        raise OSError(f"{port} gone")

    monkeypatch.setattr("litetool.ports.find_ports", lambda: [
        {"device": "/dev/ttyACM1", "_rank": 0, "_role": "arm"},
        {"device": "/dev/ttyACM2", "_rank": 0, "_role": "gripper"},
        {"device": "/dev/ttyACM3", "_rank": 0, "_role": "unknown"},
    ])
    w = SdkWorker(arm_factory=factory, offline_timeout=0.05, idle_timeout=0.005,
                  reconnect_initial_s=0.01, reconnect_max_s=0.02)
    try:
        w.open("/dev/ttyACM1")
        assert wait_for(lambda: w.state is not None)
        first.silent = True
        assert wait_for(lambda: len(calls) >= 3)
        time.sleep(0.05)
        assert "/dev/ttyACM2" not in calls, "夹爪口不得进入机械臂重连候选"
        assert "/dev/ttyACM3" not in calls, "未知接口的板载口也不得进入候选"
    finally:
        w.close()


# ------------------------------------------------------------ GUI 接线
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PyQt5")


@pytest.fixture(scope="module")
def app():
    from PyQt5.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _win():
    from litetool import settings
    from litetool.gui.main_window import MainWindow
    return MainWindow(settings.Settings.load(None))


def test_main_window_shows_reconnect_state(app):
    w = _win()
    try:
        w.worker._on_reconnect(2, "正在自动重连（第 2 次）…")
        assert "重连中(2)" in w.dot.text()
        assert "固件: —" == w.fw_lbl.text()
    finally:
        w.close()


def test_reconnect_does_not_restore_the_motion_unlock(app):
    w = _win()
    try:
        w._connected = True
        w.unlock_cb.setChecked(True)
        assert w._armed

        w._apply_online(False, "拔线")
        assert not w._armed, "断线必须收回解锁"

        w._apply_online(True, "已重连")
        assert not w._armed, "重连不得把旧解锁态带回来"
    finally:
        w.close()
