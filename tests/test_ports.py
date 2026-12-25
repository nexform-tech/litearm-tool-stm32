"""串口枚举 —— 标签必须**如实**，并按 USB 接口号区分机械臂/夹爪。

2026-09-13 实测事故：本机同时插着板载 CDC（`1d50:606f` → ttyACM2）和 ATK 调试探针
（`04d8:00df` → ttyACM0），另有 31 个内核占位节点 `/dev/ttyS*`。旧实现给**每一个**
串口都套上 "LiteArm STM32" 前缀，于是下拉框里 34 个条目全叫 LiteArm —— 用户照着
一个写着 LiteArm 的条目点 [连接]，只拿到一句超时，完全不知道为什么。
"""
import pytest

from litetool import ports as P


class _Port:
    def __init__(self, device, vid=None, pid=None, description="",
                 location="", hwid=""):
        self.device = device
        self.vid = vid
        self.pid = pid
        self.description = description
        self.location = location
        self.hwid = hwid


@pytest.fixture
def fake_ports(monkeypatch):
    from serial.tools import list_ports
    rows = [
        _Port("/dev/ttyS0"),                                     # 内核占位节点
        _Port("/dev/ttyS1"),
        _Port("/dev/ttyACM0", 0x04D8, 0x00DF, "ATK-FS-HID-CMSIS-DAP"),
        _Port("/dev/ttyACM1", P.USB_VID, P.USB_PID, "STM32 Virtual ComPort",
              location="1-1:1.1",
              hwid="USB VID:PID=1D50:606F SER=1 LOCATION=1-1:1.1"),
        _Port("/dev/ttyACM2", P.USB_VID, P.USB_PID, "STM32 Virtual ComPort",
              location="1-1:1.3",
              hwid="USB VID:PID=1D50:606F SER=1 LOCATION=1-1:1.3"),
    ]
    ifaces = {"/dev/ttyACM1": 1, "/dev/ttyACM2": 3}

    def fake_interface(p):
        # ports.py 必须把 pyserial 的端口对象原样交给探测函数
        assert p.location or p.hwid
        return ifaces.get(p.device)

    monkeypatch.setattr(list_ports, "comports", lambda: rows)
    monkeypatch.setattr(P, "usb_interface_number", fake_interface)
    return rows


def test_arm_board_port_is_first_and_labelled(fake_ports):
    f = P.find_ports()
    assert f[0]["device"] == "/dev/ttyACM1"
    assert f[0]["_ours"] is True
    assert f[0]["_rank"] == 0
    assert f[0]["_interface"] == 1
    assert f[0]["_role"] == "arm"
    assert "机械臂" in f[0]["description"]
    assert "MI_01" in f[0]["description"]


def test_gripper_board_port_is_labelled(fake_ports):
    row = next(r for r in P.find_ports() if r["device"] == "/dev/ttyACM2")
    assert row["_ours"] is True
    assert row["_rank"] == 0
    assert row["_interface"] == 3
    assert row["_role"] == "gripper"
    assert "夹爪" in row["description"]
    assert "MI_03" in row["description"]
    assert "机械臂" not in row["description"]


def test_non_board_ports_do_not_claim_to_be_litearm(fake_ports):
    """这是本次事故的核心：非板载口绝不能自称 LiteArm。"""
    for r in P.find_ports():
        if not r["_ours"]:
            assert "LiteArm" not in r["description"], r["description"]
            assert r["_interface"] is None
            assert r["_role"] == ""


def test_probe_shows_its_own_name_and_vid_pid(fake_ports):
    row = next(r for r in P.find_ports() if r["device"] == "/dev/ttyACM0")
    assert "ATK-FS-HID-CMSIS-DAP" in row["description"]
    assert "04D8:00DF" in row["description"]
    assert row["_interface"] is None
    assert row["_role"] == ""


def test_system_placeholders_sorted_last_and_labelled(fake_ports):
    f = P.find_ports()
    assert f[-1]["device"].startswith("/dev/ttyS")
    row = next(r for r in f if r["device"] == "/dev/ttyS0")
    assert "非 USB" in row["description"]
    assert row["_interface"] is None
    assert row["_role"] == ""


def test_order_is_board_then_usb_then_system(fake_ports):
    f = P.find_ports()
    assert [r["_rank"] for r in f] == [0, 0, 1, 2, 2]
    assert [r["device"] for r in f[:2]] == ["/dev/ttyACM1", "/dev/ttyACM2"]


def test_arm_port_precedes_gripper_regardless_of_device_name(monkeypatch):
    from serial.tools import list_ports
    rows = [
        _Port("/dev/ttyACM0", P.USB_VID, P.USB_PID, "STM32 Virtual ComPort"),
        _Port("/dev/ttyACM1", P.USB_VID, P.USB_PID, "STM32 Virtual ComPort"),
    ]
    ifaces = {"/dev/ttyACM0": 3, "/dev/ttyACM1": 1}
    monkeypatch.setattr(list_ports, "comports", lambda: rows)
    monkeypatch.setattr(P, "usb_interface_number", lambda p: ifaces[p.device])
    f = P.find_ports()
    assert [r["device"] for r in f] == ["/dev/ttyACM1", "/dev/ttyACM0"]
    assert [r["_role"] for r in f] == ["arm", "gripper"]


def test_interface_probe_only_runs_for_board_ports(fake_ports, monkeypatch):
    probed = []
    monkeypatch.setattr(P, "usb_interface_number",
                        lambda p: probed.append(p.device) or 1)
    P.find_ports()
    assert probed == ["/dev/ttyACM1", "/dev/ttyACM2"]


@pytest.mark.parametrize("iface", [None, 0, 2, 4])
def test_board_port_with_other_or_missing_interface_is_unknown(monkeypatch, iface):
    from serial.tools import list_ports
    rows = [_Port("/dev/ttyACM7", P.USB_VID, P.USB_PID, "STM32 Virtual ComPort")]
    monkeypatch.setattr(list_ports, "comports", lambda: rows)
    monkeypatch.setattr(P, "usb_interface_number", lambda p: iface)
    row = P.find_ports()[0]
    assert row["_ours"] is True
    assert row["_rank"] == 0
    assert row["_interface"] == iface
    assert row["_role"] == "unknown"
    assert "板载 CDC" in row["description"]
    assert "机械臂" not in row["description"]
    assert "夹爪" not in row["description"]


def test_no_ports_at_all(monkeypatch):
    from serial.tools import list_ports
    monkeypatch.setattr(list_ports, "comports", lambda: [])
    assert P.find_ports() == []


def test_missing_device_name_is_skipped(monkeypatch):
    from serial.tools import list_ports
    monkeypatch.setattr(list_ports, "comports", lambda: [_Port(""), _Port("/dev/x")])
    assert [r["device"] for r in P.find_ports()] == ["/dev/x"]


def test_unknown_interface_port_precedes_gripper(monkeypatch):
    """板载排序：臂口 → 接口未知（单口回退候选）→ 夹爪口。"""
    from serial.tools import list_ports
    rows = [
        _Port("/dev/ttyACM0", P.USB_VID, P.USB_PID, "STM32 Virtual ComPort"),
        _Port("/dev/ttyACM1", P.USB_VID, P.USB_PID, "STM32 Virtual ComPort"),
        _Port("/dev/ttyACM2", P.USB_VID, P.USB_PID, "STM32 Virtual ComPort"),
    ]
    ifaces = {"/dev/ttyACM0": 3, "/dev/ttyACM1": None, "/dev/ttyACM2": 1}
    monkeypatch.setattr(list_ports, "comports", lambda: rows)
    monkeypatch.setattr(P, "usb_interface_number", lambda p: ifaces[p.device])
    f = P.find_ports()
    assert [r["device"] for r in f] == [
        "/dev/ttyACM2", "/dev/ttyACM1", "/dev/ttyACM0"]
    assert [r["_role"] for r in f] == ["arm", "unknown", "gripper"]


def test_arm_candidates_accept_a_lone_unknown_board_port():
    rows = [
        {"device": "/dev/ttyACM0", "_rank": 0, "_role": "unknown"},
        {"device": "/dev/ttyUSB0", "_rank": 1, "_role": ""},
        {"device": "/dev/ttyS0", "_rank": 2, "_role": ""},
    ]
    assert P.arm_candidate_devices(rows) == ["/dev/ttyACM0"]


def test_arm_candidates_never_mix_unknown_with_other_board_ports():
    rows = [
        {"device": "/dev/ttyACM1", "_rank": 0, "_role": "arm"},
        {"device": "/dev/ttyACM2", "_rank": 0, "_role": "gripper"},
        {"device": "/dev/ttyACM3", "_rank": 0, "_role": "unknown"},
    ]
    assert P.arm_candidate_devices(rows) == ["/dev/ttyACM1"]
    # 只有夹爪口还不够：未知口不算唯一板载口。
    assert P.arm_candidate_devices([
        {"device": "/dev/ttyACM2", "_rank": 0, "_role": "gripper"},
        {"device": "/dev/ttyACM3", "_rank": 0, "_role": "unknown"},
    ]) == []


def test_comports_failure_returns_empty_instead_of_aborting(monkeypatch):
    from serial.tools import list_ports

    def boom():
        raise RuntimeError("enumeration blew up")

    monkeypatch.setattr(list_ports, "comports", boom)
    assert P.find_ports() == []


def test_one_failing_probe_only_downgrades_that_board_port(monkeypatch):
    from serial.tools import list_ports
    rows = [
        _Port("/dev/ttyACM1", P.USB_VID, P.USB_PID, "STM32 Virtual ComPort"),
        _Port("/dev/ttyACM2", P.USB_VID, P.USB_PID, "STM32 Virtual ComPort"),
        _Port("/dev/ttyACM3", P.USB_VID, P.USB_PID, "STM32 Virtual ComPort"),
    ]

    def probe(p):
        if p.device == "/dev/ttyACM2":
            raise RuntimeError("registry unreadable")
        return {"/dev/ttyACM1": 1, "/dev/ttyACM3": 3}[p.device]

    monkeypatch.setattr(list_ports, "comports", lambda: rows)
    monkeypatch.setattr(P, "usb_interface_number", probe)
    f = P.find_ports()
    roles = {r["device"]: r["_role"] for r in f}
    assert roles == {"/dev/ttyACM1": "arm",
                     "/dev/ttyACM2": "unknown",
                     "/dev/ttyACM3": "gripper"}
    row = next(r for r in f if r["device"] == "/dev/ttyACM2")
    assert row["_interface"] is None
    assert "板载 CDC" in row["description"]


def test_interface_map_is_fetched_once_per_enumeration(monkeypatch):
    from serial.tools import list_ports
    rows = [
        _Port("/dev/ttyACM1", P.USB_VID, P.USB_PID, "STM32 Virtual ComPort"),
        _Port("/dev/ttyACM2", P.USB_VID, P.USB_PID, "STM32 Virtual ComPort"),
    ]
    seen = []
    maps = []

    def probe(p, windows_map=None):
        seen.append((p.device, windows_map))
        return {"/dev/ttyACM1": 1, "/dev/ttyACM2": 3}[p.device]

    map_obj = {"COM1": 1, "COM2": 3}

    def fake_map():
        maps.append(1)
        return map_obj

    monkeypatch.setattr(list_ports, "comports", lambda: rows)
    monkeypatch.setattr(P, "usb_interface_number", probe)
    monkeypatch.setattr(P, "windows_interface_map", fake_map)
    f = P.find_ports()
    assert maps == [1], "注册表映射整次枚举只取一次"
    assert [role for _, role in ((r["device"], r["_role"]) for r in f)] == \
        ["arm", "gripper"]
    assert all(m == map_obj for _, m in seen)


def test_natural_key_is_uniform_tuples_and_sorts_com2_before_com10():
    assert P.natural_key("COM2") < P.natural_key("COM10")
    assert P.natural_key("/dev/ttyACM2") < P.natural_key("/dev/ttyACM10")
    # 混合 int/str 的旧 key 在数字开头 vs 字母开头时会 TypeError。
    assert P.natural_key("2abc") < P.natural_key("abc")


def test_non_board_ports_use_natural_order(monkeypatch):
    from serial.tools import list_ports
    rows = [
        _Port("COM10", 0x0403, 0x6001, "FTDI"),
        _Port("COM2", 0x0403, 0x6001, "FTDI"),
    ]
    monkeypatch.setattr(list_ports, "comports", lambda: rows)
    monkeypatch.setattr(P, "usb_interface_number", lambda p: None)
    assert [r["device"] for r in P.find_ports()] == ["COM2", "COM10"]
