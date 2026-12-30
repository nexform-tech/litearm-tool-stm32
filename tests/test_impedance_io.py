"""关节阻抗协议层 —— 配置/相位编解码、校验与 FakeArm 原始查询。"""
from __future__ import annotations

import pytest

from litetool import impedance_io as IO
from tests.fake_arm import FakeArm


def test_config_codec_roundtrip_defaults():
    cfg = IO.ImpedanceConfig()
    cfg.validate()
    raw = IO.encode_impedance_config(cfg)
    assert len(raw) == IO.CONFIG_PAYLOAD_LEN == 140
    back = IO.decode_impedance_config(raw)
    assert back.kp == pytest.approx(IO.DEFAULT_KP)
    assert back.kd == pytest.approx(IO.DEFAULT_KD)
    assert back.tau_contact == pytest.approx(IO.DEFAULT_TAU_CONTACT)
    assert back.max_delta == pytest.approx(IO.DEFAULT_MAX_DELTA)
    assert back.vel_max == pytest.approx(IO.DEFAULT_VEL_MAX)


def test_config_validate_rejects_bad_values():
    base = IO.ImpedanceConfig()
    bad_cases = []
    for attr, val in (
        ("kp", [501.0] + [0.0] * 6),
        ("kp", [-1.0] + [0.0] * 6),
        ("kd", [5.1] + [0.0] * 6),
        ("tau_contact", [0.0] * 7),
        ("tau_contact", [121.0] * 7),
        ("max_delta", [0.6] * 7),
        ("max_delta", [0.0] * 7),
        ("vel_max", [20.1] * 7),
        ("vel_max", [0.0] * 7),
        ("kp", [float("nan")] + [0.0] * 6),
        ("kp", [0.0] * 6),
    ):
        cfg = IO.ImpedanceConfig(
            kp=list(base.kp), kd=list(base.kd),
            tau_contact=list(base.tau_contact),
            max_delta=list(base.max_delta), vel_max=list(base.vel_max))
        setattr(cfg, attr, val)
        bad_cases.append(cfg)
    for cfg in bad_cases:
        with pytest.raises(ValueError):
            cfg.validate()
    with pytest.raises(IO.ImpedanceProtocolError):
        IO.decode_impedance_config(b"\x00" * 139)
    with pytest.raises(IO.ImpedanceProtocolError):
        IO.decode_impedance_config(b"\xff" * 140)


def test_joint_follow_state_codec_and_validation():
    st = IO.JointFollowState(active=True, opt_in=True, contact_mask=0x0005,
                             recover_mask=0x0010,
                             phase=[0, 1, 2, 0, 1, 2, 0])
    raw = IO.encode_joint_follow_state(st)
    assert len(raw) == IO.STATE_PAYLOAD_LEN == 13
    back = IO.decode_joint_follow_state(raw)
    assert back.active is True and back.opt_in is True
    assert back.contact_mask == 0x0005 and back.recover_mask == 0x0010
    assert back.phase == st.phase
    assert back.phase_names == ["FREE", "CONTACT", "RECOVER", "FREE",
                                "CONTACT", "RECOVER", "FREE"]
    with pytest.raises(IO.ImpedanceProtocolError):
        IO.decode_joint_follow_state(b"\x00" * 12)
    bad = bytearray(raw)
    bad[6] = 3
    with pytest.raises(IO.ImpedanceProtocolError, match="相位"):
        IO.decode_joint_follow_state(bytes(bad))


def test_fake_arm_config_read_write_and_state():
    arm = FakeArm()
    arm.frame_period = 0
    arm.enable()
    cfg = IO.get_impedance_config(arm)
    assert cfg.kp == pytest.approx(IO.DEFAULT_KP)
    st = IO.get_joint_follow_state(arm)
    assert st.opt_in is False and st.active is False
    cfg.vel_max[0] = 3.5
    cfg.tau_contact[4] = 3.0
    IO.set_impedance_config(arm, cfg)
    assert arm.impedance_opt_in is True
    back = IO.get_impedance_config(arm)
    assert back.vel_max[0] == pytest.approx(3.5)
    assert back.tau_contact[4] == pytest.approx(3.0)
    st2 = IO.get_joint_follow_state(arm)
    assert st2.opt_in is True and st2.active is False

    arm.jf_state_active = True
    arm.jf_contact_mask = 0x0002
    arm.jf_recover_mask = 0x0004
    arm.jf_phase = [0, 1, 2, 0, 0, 0, 0]
    st3 = IO.get_joint_follow_state(arm)
    assert st3.active is True
    assert st3.contact_mask == 0x0002 and st3.recover_mask == 0x0004
    assert st3.phase[1] == 1 and st3.phase[2] == 2


def test_fake_arm_rejections_and_unsupported():
    arm = FakeArm()
    arm.frame_period = 0
    arm.enable()
    bad = IO.ImpedanceConfig()
    bad.tau_contact[4] = 20.0            # FakeArm J5 tau_max=12.5
    with pytest.raises(ValueError, match="tau_max"):
        IO.set_impedance_config(arm, bad)
    assert arm.impedance_opt_in is False

    arm.impedance_supported = False
    with pytest.raises(IO.ImpedanceUnsupportedError):
        IO.get_impedance_config(arm)
    with pytest.raises(IO.ImpedanceUnsupportedError):
        IO.get_joint_follow_state(arm)
    arm.impedance_supported = True

    arm.reject(0x1F, 0x01, "get_impedance_config")
    with pytest.raises(IO.ImpedanceRejectedError) as ei:
        IO.get_impedance_config(arm)
    assert ei.value.code == 0x01 and ei.value.cmd == 0x1F

    arm.write_error = RuntimeError("link down")
    with pytest.raises(IO.ImpedanceError, match="通信失败"):
        IO.get_impedance_config(arm)


def test_err_text_and_flags_summary():
    assert "tau_max" in IO.err_text(0x02, IO.CMD_SET_IMPEDANCE_CONFIG)
    assert "空" in IO.err_text(0x01, IO.CMD_GET_IMPEDANCE_CONFIG)
    assert "空" in IO.err_text(0x01, IO.CMD_GET_JOINT_FOLLOW_STATE)
    assert "未使能" in IO.err_text(0x03, IO.CMD_JOINT_FOLLOW)
    assert "零重力" in IO.err_text(0x04, IO.CMD_JOINT_FOLLOW)
    assert "掉线" in IO.err_text(0x06, IO.CMD_JOINT_FOLLOW)
    assert "1.18.0" in IO.err_text(0x00, IO.CMD_SET_IMPEDANCE_CONFIG)
    f = IO.flags_summary(IO.FLAG_JF_ACTIVE | IO.FLAG_JF_PROTECTING)
    assert f == {"jf_active": True, "jf_protecting": True}
    assert IO.flags_summary(0) == {"jf_active": False, "jf_protecting": False}
