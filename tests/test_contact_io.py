"""碰撞检测协议（0x16~0x1C）编解码与原始查询封装（离线）。"""
from __future__ import annotations

import struct

import pytest

from litetool import contact_io as C
from tests.fake_arm import FakeArm


def _cfg(**kw):
    c = C.default_config()
    for k, v in kw.items():
        setattr(c, k, v)
    return c


def _mode_payload(**kw):
    m = C.ContactMode(**kw)
    return C.encode_contact_mode_reply(m)


def _state_payload(**kw):
    s = C.ContactState(**kw)
    return C.encode_contact_state(s)


# ------------------------------------------------------------------ 编解码
def test_config_roundtrip_and_length():
    cfg = _cfg(enabled=True, min_joints=2, debounce_cycles=4,
               hard_debounce_cycles=3, leak=0.5,
               ko=[31.0] * 7, deadband=[0.2] * 7,
               threshold=[1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0],
               hard_threshold=[2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0])
    raw = C.encode_contact_config(cfg)
    assert len(raw) == C.CONFIG_PAYLOAD_LEN == 120
    back = C.decode_contact_config(raw)
    assert back.enabled is True and back.min_joints == 2
    assert back.debounce_cycles == 4 and back.hard_debounce_cycles == 3
    assert back.leak == pytest.approx(0.5)
    assert back.threshold == pytest.approx([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0])
    assert back.hard_threshold == pytest.approx([2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0])


@pytest.mark.parametrize("kw", [
    {"min_joints": 0}, {"min_joints": 8},
    {"debounce_cycles": 0}, {"hard_debounce_cycles": 0},
    {"leak": -0.1}, {"leak": 101.0},
    {"ko": [0.0] * 7}, {"deadband": [-0.1] * 7},
    {"threshold": [0.0] * 7},
    {"hard_threshold": [5.0] * 7, "threshold": [5.0] * 7},
])
def test_config_rejects_invalid_values(kw):
    cfg = _cfg(**kw)
    with pytest.raises(ValueError):
        C.encode_contact_config(cfg)


def test_config_decode_rejects_bad_length():
    with pytest.raises(C.ContactProtocolError):
        C.decode_contact_config(b"\x00" * 119)


def test_mode_encode_decode_and_level_backfill():
    raw = C.encode_contact_mode(C.RESPONSE_HOLD, 7, True, True, 300)
    assert len(raw) == 5
    assert raw == bytes([0, 7, 3, 0x2C, 0x01])

    p = _mode_payload(response=1, level=6, static_detect=True, auto_clear=True,
                      auto_clear_ms=450, warn_mask=0x03, resume_flags=1,
                      threshold=[1.0] * 7, hard_threshold=[2.0] * 7)
    assert len(p) == C.MODE_PAYLOAD_LEN == 64
    m = C.decode_contact_mode(p)
    assert m.response == 1 and m.level == 6
    assert m.static_detect is True and m.auto_clear is True
    assert m.auto_clear_ms == 450 and m.warn_mask == 3
    assert m.resume_available is True
    assert m.threshold == pytest.approx([1.0] * 7)
    assert m.hard_threshold == pytest.approx([2.0] * 7)


def test_mode_encode_rejects_invalid():
    with pytest.raises(ValueError):
        C.encode_contact_mode(3, 6, True, False, 300)
    with pytest.raises(ValueError):
        C.encode_contact_mode(0, 9, True, False, 300)
    with pytest.raises(ValueError):
        C.encode_contact_mode(0, 6, True, True, 50)


def test_state_roundtrip_and_validation():
    p = _state_payload(phase=C.PHASE_LATCHED_HARD, enabled=True, latched=True,
                       hard_latched=True, joint_mask=0x0005,
                       calibration_samples=123, residual=[0.1] * 7,
                       peak=[0.2] * 7)
    assert len(p) == C.STATE_PAYLOAD_LEN == 64
    s = C.decode_contact_state(p)
    assert s.phase == C.PHASE_LATCHED_HARD and s.latched and s.hard_latched
    assert s.joint_mask == 5 and s.calibration_samples == 123
    assert s.residual == pytest.approx([0.1] * 7)

    bad = bytearray(p)
    struct.pack_into("<f", bad, 8, float("nan"))
    with pytest.raises(C.ContactProtocolError):
        C.decode_contact_state(bytes(bad))

    bad_phase = bytearray(p)
    bad_phase[0] = 9
    with pytest.raises(C.ContactProtocolError):
        C.decode_contact_state(bytes(bad_phase))


def test_level_scale_and_effective_thresholds():
    assert C.level_scale(0) == 0.0
    assert C.level_scale(6) == pytest.approx(1.0)
    assert C.level_scale(8) == pytest.approx(0.92)
    th, hard = C.effective_thresholds([1.0] * 7, [2.0] * 7, 8)
    assert th == pytest.approx([0.92] * 7)
    assert hard == pytest.approx([1.84] * 7)


# ------------------------------------------------------------------ 执行通道
class _StubAck:
    def __init__(self, kind="RSP", payload=b"", exc=None):
        self.kind = kind
        self.payload = payload
        self.exc = exc
        self.calls = []

    def expect(self, want, timeout, label, raise_on_err=True, echo_cmd=None):
        self.calls.append((want, timeout, label, raise_on_err, echo_cmd))
        if self.exc is not None:
            raise self.exc
        return self.kind, self.payload


class _StubArm:
    def __init__(self, ack):
        self._ack = ack
        self.writes = []

    def _write_query(self, cmd, payload=b""):
        self.writes.append((cmd, payload))

    def _require(self):
        return self._ack


def test_get_state_and_mode_use_raw_query():
    ack = _StubAck(payload=_state_payload(phase=C.PHASE_ARMED, enabled=True))
    arm = _StubArm(ack)
    s = C.get_contact_state(arm, timeout=0.4)
    assert s.phase == C.PHASE_ARMED and s.enabled
    assert arm.writes == [(C.CMD_GET_CONTACT_STATE, b"")]
    want, timeout, label, raise_on_err, echo = ack.calls[0]
    assert (want, timeout, raise_on_err, echo) == (
        C.RSP_CONTACT_STATE, 0.4, False, C.CMD_GET_CONTACT_STATE)

    ack2 = _StubAck(payload=_mode_payload(level=4, static_detect=False))
    arm2 = _StubArm(ack2)
    m = C.get_contact_mode(arm2)
    assert m.level == 4 and m.static_detect is False
    assert arm2.writes == [(C.CMD_GET_CONTACT_MODE, b"")]


def test_set_commands_send_expected_payload():
    ack = _StubAck(kind="ACK", payload=bytes([C.CMD_SET_CONTACT_MODE]))
    arm = _StubArm(ack)
    C.set_contact_mode(arm, C.RESPONSE_WARN, 3, False, True, 500)
    assert arm.writes == [(C.CMD_SET_CONTACT_MODE, bytes([1, 3, 2, 0xF4, 0x01]))]
    assert ack.calls[0][0] == C.RSP_ACK and ack.calls[0][4] == C.CMD_SET_CONTACT_MODE

    for fn, cmd in [ (C.calibrate_contact, C.CMD_CONTACT_CALIBRATE),
                     (C.clear_contact, C.CMD_CLEAR_CONTACT),
                     (C.resume_contact, C.CMD_CONTACT_RESUME) ]:
        ack = _StubAck(kind="ACK", payload=bytes([cmd]))
        arm = _StubArm(ack)
        fn(arm)
        assert arm.writes == [(cmd, b"")]


def test_old_firmware_unsupported_maps_to_error():
    ack = _StubAck(kind="ERR", payload=bytes([C.CMD_GET_CONTACT_MODE, 0x00]))
    with pytest.raises(C.ContactUnsupportedError) as ei:
        C.get_contact_mode(_StubArm(ack))
    assert "1.18.0" in str(ei.value)


def test_firmware_rejection_maps_to_code():
    ack = _StubAck(kind="ERR", payload=bytes([C.CMD_SET_CONTACT_CONFIG, 0x06]))
    cfg = _cfg(enabled=True)
    with pytest.raises(C.ContactRejectedError) as ei:
        C.set_contact_config(_StubArm(ack), cfg)
    assert ei.value.code == 0x06
    assert "锁存" in str(ei.value)


def test_err_text_is_command_aware_for_0x07():
    ack = _StubAck(kind="ERR", payload=bytes([C.CMD_CONTACT_RESUME, 0x07]))
    with pytest.raises(C.ContactRejectedError) as ei:
        C.resume_contact(_StubArm(ack))
    assert ei.value.code == 0x07
    assert "未静止" in str(ei.value) or "反馈" in str(ei.value)
    assert "0x16" not in str(ei.value)


def test_timeout_wraps_to_contact_error():
    ack = _StubAck(exc=TimeoutError("no reply"))
    with pytest.raises(C.ContactError):
        C.get_contact_state(_StubArm(ack))


# ------------------------------------------------------------------ FakeArm 闭环
def test_fake_arm_contact_commands_end_to_end():
    arm = FakeArm()
    arm.enable()
    m = C.get_contact_mode(arm)
    assert m.level == 6 and m.response == C.RESPONSE_HOLD

    cfg = _cfg(enabled=True, threshold=[0.2] * 7, hard_threshold=[0.5] * 7)
    C.set_contact_config(arm, cfg)
    assert arm.contact_configured is True
    C.set_contact_mode(arm, C.RESPONSE_HOLD, 6, True, False, 300)
    st = C.get_contact_state(arm)
    assert st.phase == C.PHASE_ARMED and st.enabled

    arm.contact_latched = True
    arm.contact_phase = C.PHASE_LATCHED_HOLD
    arm.contact_joint_mask = 0x0003
    with pytest.raises(C.ContactRejectedError) as ei:
        C.set_contact_config(arm, _cfg(enabled=True))
    assert ei.value.code == 0x06
    with pytest.raises(C.ContactRejectedError) as ei:
        C.calibrate_contact(arm)
    assert ei.value.code == 0x06

    C.clear_contact(arm)
    st = C.get_contact_state(arm)
    assert st.phase == C.PHASE_ARMED and not st.latched
    arm.contact_resume_available = True
    C.resume_contact(arm)
    assert arm.contact_resume_available is False
    with pytest.raises(C.ContactRejectedError) as ei:
        C.resume_contact(arm)
    assert ei.value.code == 0x05


def test_fake_arm_unsupported_firmware():
    arm = FakeArm()
    arm.contact_supported = False
    with pytest.raises(C.ContactUnsupportedError):
        C.get_contact_mode(arm)
