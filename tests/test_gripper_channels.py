"""夹爪通道枚举 —— Linux CAN 接口与板载夹爪 CDC 串口（interface 3）。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

from litetool import gripper as G
from litetool.gripper import list_channels, list_serial_channels


def _iface(root: Path, name: str, type_value: str | None = None) -> None:
    d = root / name
    d.mkdir()
    if type_value is not None:
        (d / "type").write_text(type_value, encoding="ascii")


def test_lists_only_arp_hrd_can(tmp_path):
    _iface(tmp_path, "can0", "280\n")
    _iface(tmp_path, "can1", "280")
    _iface(tmp_path, "vcan0", "280")
    _iface(tmp_path, "eth0", "1")
    _iface(tmp_path, "wlan0", "1")
    _iface(tmp_path, "broken")                 # 没有 type 文件
    _iface(tmp_path, "bad", "not-an-int")      # 内容不是整数
    assert list_channels(str(tmp_path)) == ["can0", "can1", "vcan0"]


def test_missing_sysfs_is_empty(tmp_path):
    assert list_channels(str(tmp_path / "missing")) == []


# ------------------------------------------------------------ 夹爪串口
class _Port:
    def __init__(self, device, vid=None, pid=None, location=""):
        self.device = device
        self.vid = vid
        self.pid = pid
        self.location = location


@pytest.fixture
def fake_serial_ports(monkeypatch):
    from serial.tools import list_ports
    rows = [
        _Port("/dev/ttyACM2", G.USB_VID, G.USB_PID, "1-1:1.3"),  # 夹爪 iface 3
        _Port("/dev/ttyACM1", G.USB_VID, G.USB_PID, "1-1:1.1"),  # 机械臂 iface 1
        _Port("/dev/ttyACM0", G.USB_VID, G.USB_PID, "1-1:1.2"),  # 板载其它接口
        _Port("/dev/ttyACM3", G.USB_VID, G.USB_PID, "1-2:1.3"),  # 第二个夹爪口
        _Port("/dev/ttyUSB0", 0x0403, 0x6001, "1-1:1.3"),        # 非板载，同 iface 号
    ]
    ifaces = {
        "/dev/ttyACM2": 3,
        "/dev/ttyACM1": 1,
        "/dev/ttyACM0": 2,
        "/dev/ttyACM3": 3,
        "/dev/ttyUSB0": 3,
    }
    monkeypatch.setattr(list_ports, "comports", lambda: rows)
    monkeypatch.setattr(G, "usb_interface_number", lambda p: ifaces.get(p.device))
    return rows


def test_lists_only_board_gripper_cdc_interface_3(fake_serial_ports):
    assert list_serial_channels() == ["/dev/ttyACM2", "/dev/ttyACM3"]


def test_serial_channels_missing_pyserial_is_empty(monkeypatch):
    monkeypatch.setitem(sys.modules, "serial", None)
    assert list_serial_channels() == []


def test_serial_channels_probe_failure_is_empty(monkeypatch):
    from serial.tools import list_ports
    def boom():
        raise RuntimeError("enumeration failed")
    monkeypatch.setattr(list_ports, "comports", boom)
    assert list_serial_channels() == []


def test_serial_channels_are_naturally_sorted(monkeypatch):
    from serial.tools import list_ports
    rows = [
        _Port("/dev/ttyACM10", G.USB_VID, G.USB_PID, "1-1:1.3"),
        _Port("/dev/ttyACM2", G.USB_VID, G.USB_PID, "1-1:1.3"),
        _Port("COM10", G.USB_VID, G.USB_PID, "1-1:1.3"),
        _Port("COM2", G.USB_VID, G.USB_PID, "1-1:1.3"),
    ]
    monkeypatch.setattr(list_ports, "comports", lambda: rows)
    monkeypatch.setattr(G, "usb_interface_number", lambda p: 3)
    out = list_serial_channels()
    # 数字段按数值排，不是按字符串（COM10 不能排在 COM2 前面）。
    assert out.index("COM2") < out.index("COM10")
    assert out.index("/dev/ttyACM2") < out.index("/dev/ttyACM10")


def test_serial_channels_skips_one_failing_probe_and_keeps_others(monkeypatch):
    from serial.tools import list_ports
    rows = [
        _Port("/dev/ttyACM2", G.USB_VID, G.USB_PID, "1-1:1.3"),
        _Port("/dev/ttyACM4", G.USB_VID, G.USB_PID, "1-2:1.3"),
        _Port("/dev/ttyACM3", G.USB_VID, G.USB_PID, "1-3:1.3"),
    ]

    def probe(p):
        if p.device == "/dev/ttyACM4":
            raise RuntimeError("sysfs unreadable")
        return 3

    monkeypatch.setattr(list_ports, "comports", lambda: rows)
    monkeypatch.setattr(G, "usb_interface_number", probe)
    assert list_serial_channels() == ["/dev/ttyACM2", "/dev/ttyACM3"]
