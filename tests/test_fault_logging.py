"""故障锁存必须留下可追溯的证据 —— issue #55。

现场症状：连续点动时臂突然失能，日志只有一句「运动控制已锁定 — 检测到
FAULT/急停锁存」，没有 flags / joint_fault / 原因，事后无法判断是哪一轴、
为什么锁。本文件钉住：无论锁存前是否解锁过，锁存瞬间都要写完整快照；
0x51 的异步原因到货后也要补一条。
"""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PyQt5")
pytest.importorskip("pyqtgraph")
pytest.importorskip("numpy")

import litearm as pa                                      # noqa: E402
from PyQt5.QtWidgets import QApplication                   # noqa: E402

from litetool import settings as settings_mod              # noqa: E402
from litetool.gui.main_window import MainWindow            # noqa: E402
from litetool.sdk_worker import TaskResult                 # noqa: E402
from tests.fake_arm import make_state                      # noqa: E402


@pytest.fixture
def win():
    app = QApplication.instance() or QApplication([])
    _ = app
    w = MainWindow(settings_mod.Settings.load(None))
    yield w
    w.close()


def _records(w, event):
    return [r for r in w.slog.recent() if r["event"] == event]


def _fault_state(flags=0x203, joint_fault=0x0008):
    st = make_state(flags=flags, joint_fault=joint_fault, mode=1)
    # 1.12.2 的 161B 状态帧会带逐轴原因；1.12.3 改走 0x51。
    st.fault_reason = [0, 0, 0, 1, 0, 0, 0]          # J4: CAN 反馈丢失
    return st


def test_armed_fault_logs_the_full_snapshot(win):
    win._connected = True
    win.unlock_cb.setChecked(True)
    assert win._armed

    win.worker._state = _fault_state()
    win._tick()

    assert not win._armed, "故障锁存后必须收回解锁"
    assert not win.unlock_cb.isChecked()

    lines = [t for t in win._log_tail if "故障锁存快照" in t]
    assert lines, "armed 锁存也必须留下快照"
    line = lines[-1]
    for token in ("mode=MOVE_J", "enabled=True", "flags=0x0203",
                  "[FAULT,WD_TRIPPED]", "joint_fault=0x0008", "J4", "CAN"):
        assert token in line, line

    rec = _records(win, "fault.latched")[-1]
    f = rec["fields"]
    assert f["mode"] == "MOVE_J"
    assert f["enabled"] is True
    assert f["armed"] is True, "锁存前的解锁态也要记下来"
    assert f["flags"] == 0x203
    assert f["flag_names"] == ["FAULT", "WD_TRIPPED"]
    assert f["joint_fault"] == 0x0008
    assert f["fault_axes"] == [3]
    assert f["fault_reasons"] == [[3, 1]]
    assert "J4" in f["fault_detail"]


def test_unlocked_fault_logs_the_same_snapshot(win):
    """没解锁过也要记 —— 旧实现的非 armed 分支只写一行 `故障: <detail>`。"""
    win._connected = True
    win.worker._state = _fault_state(flags=0x201, joint_fault=0)

    win._tick()

    rec = _records(win, "fault.latched")[-1]
    assert rec["fields"]["armed"] is False
    assert rec["fields"]["flags"] == 0x201
    assert rec["fields"]["joint_fault"] == 0
    assert "FAULT" in rec["fields"]["flag_names"]


def test_fault_detail_query_is_logged_when_it_arrives(win):
    """0x51 是异步的：锁存快照里没有原因时，应答到货必须补一条。"""
    win.worker._state = make_state(flags=0x200, joint_fault=0x000C, mode=1)
    detail = pa.FaultDetail(fault_tick=1234, fault_cause=4,
                            fault_reason=[0, 2, 0, 1], drop_hold_reason=1)

    win._on_fault_detail(TaskResult("读故障详情", True, value=detail))

    rec = _records(win, "fault.detail")[-1]
    f = rec["fields"]
    assert f["fault_tick"] == 1234
    assert f["fault_cause"] == 4
    assert f["fault_axes"] == [1, 3]
    assert f["fault_reasons"] == [[1, 2], [3, 1]]
    assert f["drop_hold_reason"] == 1
    assert "J2" in rec["body"] and "J4" in rec["body"]


def test_new_fault_bitmap_drops_the_previous_0x51_detail(win):
    """位图一变，上一份 0x51 原因就不再适用 —— 不能把旧原因写进新快照。"""
    win._submit = lambda name, fn, cb=None: None
    win._fault_detail = pa.FaultDetail(fault_reason=[0, 0, 0, 1])
    win._last_fault_bits = 0x0008
    win._fault_query_inflight = False

    win._sync_fault_detail(make_state(flags=0x800, joint_fault=0x000C))

    assert win._fault_detail is None
    assert win._last_fault_bits == 0x000C
