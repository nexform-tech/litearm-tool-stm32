import struct
from pathlib import Path

import pytest
import yaml

import litearm as pa
from litetool import motor_io as MIO
from litetool import param_catalog as C
from litetool import params_io as PIO
from tests.fake_arm import FakeArm

REPO = Path(__file__).resolve().parents[1]


def load_template():
    return yaml.safe_load((REPO / "templates" / "params_example.yaml").read_text("utf-8"))


def test_parse_valid_motor_section_and_invariants():
    arm = FakeArm()
    sec = MIO.parse_motor_section({
        "variant": "48V",
        **{k: list(v) for k, v in arm.motor_caps.items()},
    })
    assert sec["variant"] == "48V" and sec["tau_phys_max"][0] == 97.0

    bad = {k: list(v) for k, v in arm.motor_caps.items()}
    bad["mit_dq_max"][0] = 1.0
    with pytest.raises(ValueError, match="mit_dq_max"):
        MIO.parse_motor_section(bad)

    bad2 = {k: list(v) for k, v in arm.motor_caps.items()}
    bad2["speed_hw_max"][0] = 0.0
    with pytest.raises(ValueError, match="必须全部为正"):
        MIO.parse_motor_section(bad2)


def test_read_and_set_motor_caps_roundtrip():
    arm = FakeArm()
    caps = MIO.read_motor_caps(arm)
    assert caps["tau_phys_max"][0] == 97.0
    assert caps["mit_tau_max"][6] == 12.5

    sec = MIO.parse_motor_section({**{k: list(v) for k, v in caps.items()}})
    sec["speed_hw_max"][0] = 12.043
    sec["mit_dq_max"][4] = 48.0
    MIO.set_motor_caps(arm, sec)
    caps2 = MIO.read_motor_caps(arm)
    assert abs(caps2["speed_hw_max"][0] - 12.043) < 1e-4
    assert caps2["mit_dq_max"][4] == 48.0


def test_read_motor_check_payload():
    arm = FakeArm()
    arm.motor_check = {"status": 2, "mismatch_mask": 1 << 11, "seen_mask": 0x1FFFFF,
                       "actual": [[97.0, 6.283, 120.0] for _ in range(7)]}
    res = MIO.read_motor_check(arm)
    assert res["status"] == 2
    assert res["mismatch_mask"] == 1 << 11
    assert res["seen_mask"] == 0x1FFFFF
    assert res["actual"][0][0] == 97.0


def test_snapshot_read_dump_with_motor(tmp_path):
    arm = FakeArm()
    snap = PIO.read_snapshot(arm)
    assert "motor" in snap and snap["motor"]["speed_hw_max"][0] == pytest.approx(6.283, abs=1e-3)
    out = tmp_path / "cfg.yaml"
    PIO.dump_snapshot(snap, str(out))
    doc = yaml.safe_load(out.read_text("utf-8"))
    assert doc["motor"]["tau_phys_max"][0] == 97.0
    assert len(doc["global"]["gravity"]) == 3


def test_snapshot_motor_optional_on_old_firmware():
    arm = FakeArm()
    arm.motor_supported = False
    snap = PIO.read_snapshot(arm)
    assert "motor" not in snap


def test_normalize_snapshot_uses_motor_caps():
    raw = load_template()
    # 48V J5 jf_vel_max/tau_max 高于 24V 表 -> 不带 caps 必拒
    raw2 = yaml.safe_load(yaml.safe_dump(raw))
    raw2["joints"][4]["jf_vel_max"] = 47.124
    raw2["joints"][4]["tau_max"] = 18.0
    with pytest.raises(ValueError):
        C.normalize_snapshot(raw2)
    caps = {
        "tau_phys_max": [97.0, 97.0, 40.0, 40.0, 18.0, 18.0, 18.0],
        "speed_hw_max": [12.043, 12.043, 10.472, 10.472, 47.124, 47.124, 47.124],
        "mit_q_max": [12.566, 12.566, 12.5, 12.5, 12.5, 12.5, 12.5],
        "mit_dq_max": [20.0, 20.0, 20.0, 20.0, 48.0, 48.0, 48.0],
        "mit_tau_max": [120.0, 120.0, 40.0, 40.0, 18.0, 18.0, 18.0],
    }
    norm = C.normalize_snapshot(raw2, motor_limits=MIO.caps_joint_limits(caps))
    assert norm["joints"][4]["jf_vel_max"] == 47.124


def test_normalize_snapshot_q_limits_use_motor_pmax():
    raw = load_template()
    raw2 = yaml.safe_load(yaml.safe_dump(raw))
    raw2["joints"][0]["q_max"] = 13.0
    # 目录全局上限 15 允许 13.0; 但 motor.mit_q_max=12.5 时必须拒绝
    assert C.normalize_snapshot(raw2)["joints"][0]["q_max"] == 13.0
    caps = {
        "tau_phys_max": [97.0, 97.0, 40.0, 40.0, 12.5, 12.5, 12.5],
        "speed_hw_max": [6.283, 6.283, 5.864, 5.864, 20.944, 20.944, 20.944],
        "mit_q_max": [12.5] * 7,
        "mit_dq_max": [20.0, 20.0, 10.0, 10.0, 30.0, 30.0, 30.0],
        "mit_tau_max": [120.0, 120.0, 40.0, 40.0, 12.5, 12.5, 12.5],
    }
    with pytest.raises(ValueError, match="J1.q_max"):
        C.normalize_snapshot(raw2, motor_limits=MIO.caps_joint_limits(caps))
    caps["mit_q_max"][0] = 14.0
    norm = C.normalize_snapshot(raw2, motor_limits=MIO.caps_joint_limits(caps))
    assert norm["joints"][0]["q_max"] == 13.0


def test_motor_diff_lists_changed_fields_and_variant():
    old = {"variant": "24V",
           **{k: list(v) for k, v in FakeArm().motor_caps.items()}}
    new = {"variant": "48V", **{k: list(v) for k, v in old.items() if k != "variant"}}
    new["speed_hw_max"][0] = 12.043
    diffs = MIO.motor_diff(old, new)
    by_lab = {lab: (o, n) for lab, o, n in diffs}
    assert "motor.speed_hw_max[J1]" in by_lab
    assert by_lab["motor.speed_hw_max[J1]"][0] == 6.283
    assert by_lab["motor.speed_hw_max[J1]"][1] == 12.043
    assert by_lab["motor.variant"] == ("24V", "48V")
    assert MIO.motor_diff(old, old) == []


def test_check_report_lines_mismatch_and_unseen():
    caps = FakeArm().motor_caps
    check = {"status": 2, "mismatch_mask": 1 << (3 * 3 + 2),
             "seen_mask": 0x1FFFFF,
             "actual": [[97.0, 6.283, 120.0] for _ in range(7)]}
    lines = MIO.check_report_lines(check, caps)
    text = "\n".join(lines)
    assert "不一致" in lines[0]
    assert "J4 TMAX" in text and "40" in text and "120" in text

    check2 = {"status": 3, "mismatch_mask": 0, "seen_mask": 0x1FFFFF & ~1,
              "actual": [[0.0, 0.0, 0.0] for _ in range(7)]}
    text2 = "\n".join(MIO.check_report_lines(check2, caps))
    assert "未确认" in text2 and "J1 PMAX" in text2

    ok = {"status": 1, "mismatch_mask": 0, "seen_mask": 0x1FFFFF, "actual": []}
    assert "全部一致" in "\n".join(MIO.check_report_lines(ok, caps))
