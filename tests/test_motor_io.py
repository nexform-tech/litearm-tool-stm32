"""Motor main-parameter protocol (0x5E/0x5F/0x60, RSP 0x61) unit tests."""
import struct

import pytest

from litetool import motor_io as MIO


def _rec(rid: int, flags: int, value) -> bytes:
    if flags & MIO.PARAM_F_UNAVAIL:
        raw = 0
    elif flags & MIO.PARAM_F_U32:
        raw = int(value) & 0xFFFFFFFF
    else:
        raw = struct.unpack("<I", struct.pack("<f", float(value)))[0]
    return bytes([rid, flags]) + struct.pack("<I", raw)


def test_parse_motor_params_decodes_float_u32_and_unavailable():
    flags = {r: (MIO.PARAM_F_WRITE if r in MIO.WRITABLE_RIDS else 0)
             for r, *_ in MIO.PARAM_DEFS}
    flags[7] |= MIO.PARAM_F_U32
    flags[9] |= MIO.PARAM_F_U32 | MIO.PARAM_F_MANAGED
    flags[11] |= MIO.PARAM_F_UNAVAIL
    payload = bytearray([2, len(MIO.PARAM_DEFS)])
    for rid, name, _grp, _unit, _dec in MIO.PARAM_DEFS:
        val = 123 if rid == 7 else (2000 if rid == 9 else 1.25)
        payload += _rec(rid, flags[rid], val)
    out = MIO.parse_motor_params(bytes(payload), 2)
    assert out["joint"] == 2 and out["count"] == len(MIO.PARAM_DEFS)
    assert out["params"][21]["value"] == pytest.approx(1.25, abs=1e-6)
    assert out["params"][7]["value"] == 123 and isinstance(out["params"][7]["value"], int)
    assert out["params"][9]["value"] == 2000
    assert out["params"][11]["value"] is None


def test_parse_motor_params_rejects_short_or_wrong_joint():
    with pytest.raises(Exception):
        MIO.parse_motor_params(b"\x00", 0)
    with pytest.raises(Exception):
        MIO.parse_motor_params(b"\x02\x00", 0)


def test_validate_param_value_matches_firmware_limits():
    assert MIO.validate_param_value(5, -5.0) is None          # DEC must be < 0
    assert MIO.validate_param_value(5, 5.0) is not None
    assert MIO.validate_param_value(21, 12.5) is None
    assert MIO.validate_param_value(21, 0.0) is not None
    assert MIO.validate_param_value(30, 0.5) is None
    assert MIO.validate_param_value(30, 1.5) is not None
    assert MIO.validate_param_value(11, 1.0) is not None      # DAMP is RO


class _StubAck:
    def __init__(self, payload: bytes):
        self.payload = payload
        self.expect_args = None

    def expect(self, rsp_id, timeout, name, echo_cmd=None):
        self.expect_args = (rsp_id, timeout, name, echo_cmd)
        return None, self.payload


class _StubArm:
    def __init__(self, payload: bytes = b""):
        self._a = _StubAck(payload)
        self.queries = []
        self.cmds = []

    def _write_query(self, cmd, payload, *args, **kwargs):
        self.queries.append((cmd, bytes(payload)))

    def _cmd(self, cmd, payload, name, timeout=1.0):
        self.cmds.append((cmd, bytes(payload), name, timeout))


def test_read_write_save_frames():
    payload = bytes([0, 2]) + _rec(21, MIO.PARAM_F_WRITE, 12.5) + _rec(22, MIO.PARAM_F_WRITE, 20.0)
    arm = _StubArm(payload)
    out = MIO.read_motor_params(arm, 0)
    assert arm.queries == [(MIO.CMD_MOTOR_PARAM_READ, b"\x00")]
    assert arm._a.expect_args[:2] == (MIO.RSP_MOTOR_PARAM, 2.0)
    assert out["params"][21]["value"] == pytest.approx(12.5)

    arm.cmds.clear()
    MIO.write_motor_param(arm, 3, 23, 40.0)
    cmd, data, name, timeout = arm.cmds[-1]
    assert cmd == MIO.CMD_MOTOR_PARAM_WRITE and name == "motor_param_write"
    assert data == bytes([3, 23]) + struct.pack("<f", 40.0)
    assert timeout == 1.5

    arm.cmds.clear()
    MIO.save_motor_params(arm, 0x05)
    cmd, data, name, timeout = arm.cmds[-1]
    assert cmd == MIO.CMD_MOTOR_PARAM_SAVE and data == b"\x05"
    assert timeout == 6.0
    with pytest.raises(ValueError):
        MIO.write_motor_param(arm, 0, 5, 1.0)   # DEC positive rejected host-side


def test_set_can_passthrough_frames():
    arm = _StubArm()
    MIO.set_can_passthrough(arm, True)
    cmd, data, name, timeout = arm.cmds[-1]
    assert cmd == MIO.CMD_CAN_PASSTHROUGH == 0x62
    assert data == b"\x01" and name == "can_passthrough" and timeout == 1.5
    MIO.set_can_passthrough(arm, False)
    cmd, data, _name, _timeout = arm.cmds[-1]
    assert cmd == MIO.CMD_CAN_PASSTHROUGH and data == b"\x00"


def test_param_expected_value_from_caps():
    caps = {"mit_q_max": [12.566] * 7, "mit_dq_max": [20.0] * 7, "mit_tau_max": [120.0] * 7}
    assert MIO.param_expected_value(21, caps, 0) == pytest.approx(12.566)
    assert MIO.param_expected_value(22, caps, 0) == pytest.approx(20.0)
    assert MIO.param_expected_value(23, caps, 0) == pytest.approx(120.0)
    assert MIO.param_expected_value(4, caps, 0) is None
