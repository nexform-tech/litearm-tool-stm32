"""多档位碰撞阈值标定算法与 runner（离线，FakeArm）。"""
from __future__ import annotations

import pytest

from litetool import contact_calib as CC
from litetool import contact_io as C
from tests.fake_arm import FakeArm


def _quick_params(**kw):
    p = CC.CalibParams(
        speeds=[0.15, 0.60],
        repeats=1,
        amplitudes=[0.1] * 7,
        static_seconds=0.02,
        settle_s=0.0,
        sample_interval_s=0.01,
        move_timeout_s=1.0,
    )
    for k, v in kw.items():
        setattr(p, k, v)
    return p


def test_make_plan_respects_limits_and_amplitudes():
    q0 = [0.0] * 7
    limits = [{"q_min": -1.0, "q_max": 1.0} for _ in range(7)]
    plan = CC.make_plan(q0, limits, [0.2] * 7, 0.1)
    assert len(plan) == 7
    neg, pos = plan[0]
    assert neg[0] == pytest.approx(-0.2)
    assert pos[0] == pytest.approx(0.2)
    assert neg[1:] == pytest.approx([0.0] * 6)
    assert pos[1:] == pytest.approx([0.0] * 6)


def test_make_plan_rejects_outside_margin_or_short_travel():
    limits = [{"q_min": -0.1, "q_max": 0.1} for _ in range(7)]
    with pytest.raises(ValueError):
        CC.make_plan([0.0] * 7, limits, [0.2] * 7, 0.08)  # 行程仅 0.04
    limits2 = [{"q_min": -3.0, "q_max": 3.0} for _ in range(7)]
    with pytest.raises(ValueError):
        CC.make_plan([0.0, 0.0, 0.0, 3.0, 0, 0, 0], limits2,
                     [0.2] * 7, 0.08)


def test_validate_rejects_bad_parameters():
    with pytest.raises(ValueError):
        _quick_params(speeds=[]).validate()
    with pytest.raises(ValueError):
        _quick_params(speeds=[0.0]).validate()
    with pytest.raises(ValueError):
        _quick_params(amplitudes=[0.1] * 6).validate()
    with pytest.raises(ValueError):
        _quick_params(dynamic_margin=1.0).validate()
    with pytest.raises(ValueError):
        _quick_params(hard_ratio=1.0).validate()


def test_calculate_result_floors_and_per_speed_peaks():
    static = [[0.01] * 4 for _ in range(7)]
    motion = {
        0.15: [[0.2] for _ in range(7)],
        0.60: [[0.3], [0.5], [0.15], [0.1], [0.05], [0.05], [0.05]],
    }
    params = _quick_params()
    res = CC.calculate_result(static, motion, [0.0] * 7, params)
    assert [s["speed"] for s in res["speeds"]] == [0.15, 0.60]
    assert res["speeds"][0]["peak"][0] == pytest.approx(0.2)
    assert res["speeds"][1]["peak"][1] == pytest.approx(0.5)
    sg = res["suggested"]
    assert len(sg["deadband"]) == 7
    assert len(sg["threshold"]) == 7
    assert len(sg["hard_threshold"]) == 7
    for i in range(7):
        assert sg["deadband"][i] >= CC.DEADBAND_FLOOR[i]
        assert sg["threshold"][i] >= CC.THRESHOLD_FLOOR[i] * params.joint_scale[i] - 1e-6
        assert sg["hard_threshold"][i] > sg["threshold"][i]
    # 高速度档位峰值应推高 J2 阈值
    assert sg["threshold"][1] > sg["threshold"][2]
    # 结果配置可被 ContactConfig 校验接受
    cfg = C.ContactConfig(enabled=True, deadband=sg["deadband"],
                          threshold=sg["threshold"],
                          hard_threshold=sg["hard_threshold"])
    cfg.validate()


def test_runner_completes_multi_speed_and_disables_measurement():
    arm = FakeArm()
    arm.frame_period = 0
    arm.enable()
    arm.contact_residual = [0.15] * 7
    params = _quick_params()
    events = []
    runner = CC.CalibrationRunner(params, progress=lambda d: events.append(d))
    res = runner.run(arm)
    kinds = [e["type"] for e in events]
    assert "plan" in kinds and "done" in kinds
    assert sum(1 for k in kinds if k == "move") == 7 * 2 * 3 * params.repeats
    assert res["suggested"]["threshold"][0] > 0
    # 2 个速度档位都采样到了运动峰值
    assert len(res["speeds"]) == 2
    assert res["speeds"][0]["peak"][0] == pytest.approx(0.15)
    # 测量配置已被关闭
    assert arm.contact_config.enabled is False
    assert arm.contact_phase == C.PHASE_DISABLED
    # MoveJ 原始命令确实下发过（正向/负向/回起点）
    moves = [c for c in arm.calls if c[0] == "raw_movej"]
    assert len(moves) >= 7 * 2 * 3 + 1


def test_runner_cancel_stops_and_cleans_up():
    arm = FakeArm()
    arm.frame_period = 0.01
    arm.enable()
    params = _quick_params(static_seconds=5.0)
    runner = CC.CalibrationRunner(params)
    # 在第一次静止采样前取消
    events = []

    def progress(info):
        events.append(info)
        if info.get("type") == "phase" and info.get("name") == "static_sample":
            runner.cancel()

    runner._progress = progress
    with pytest.raises(CC.CalibCancelled):
        runner.run(arm)
    assert arm.contact_config.enabled is False


def test_apply_suggested_sets_config_and_calibrates():
    arm = FakeArm()
    arm.frame_period = 0
    arm.enable()
    res = {"suggested": {
        "deadband": [0.1] * 7,
        "threshold": [0.5] * 7,
        "hard_threshold": [1.25] * 7,
    }}
    CC.apply_suggested(arm, res)
    assert arm.contact_config.enabled is True
    assert arm.contact_config.threshold == pytest.approx([0.5] * 7)
    assert arm.contact_config.hard_threshold == pytest.approx([1.25] * 7)
    assert arm.contact_phase == C.PHASE_ARMED


def test_preview_plan_read_only():
    arm = FakeArm()
    arm.frame_period = 0
    params = _quick_params()
    p = CC.preview_plan(arm, params)
    assert len(p["plan"]) == 7
    assert len(p["initial_q"]) == 7
    assert arm.contact_config.enabled is False


def test_runner_rejects_disabled_arm():
    from tests.fake_arm import make_state
    arm = FakeArm()
    arm.frame_period = 0
    arm.repeat_same = True
    arm._a.state = make_state(flags=0)   # 未使能状态帧
    with pytest.raises(CC.CalibError):
        CC.CalibrationRunner(_quick_params()).run(arm)


def test_validate_rejects_nan_margins():
    for field in ("deadband_margin", "dynamic_margin", "hard_ratio",
                  "settle_s", "sample_interval_s", "move_timeout_s",
                  "static_seconds", "limit_margin"):
        with pytest.raises(ValueError):
            _quick_params(**{field: float("nan")}).validate()


def test_runner_preflight_rejects_bad_gravity_sensitivity_and_latch():
    arm = FakeArm()
    arm.frame_period = 0
    arm.enable()
    # 重力向量模长异常 -> 拒绝且不启动测量配置
    for sub in range(3):
        arm.ff_scalar[(6, sub)] = 0.0
    with pytest.raises(CC.CalibError, match="重力向量模长"):
        CC.CalibrationRunner(_quick_params()).run(arm)
    assert arm.contact_config.enabled is False
    for sub, val in enumerate((0.0, 0.0, -9.81)):
        arm.ff_scalar[(6, sub)] = val
    # 灵敏度 0（检测关闭）
    arm.contact_mode_level = 0
    with pytest.raises(CC.CalibError, match="灵敏度"):
        CC.CalibrationRunner(_quick_params()).run(arm)
    # level 7/8 把速度限制在 0.50×，高于该档位的标定会失真
    arm.contact_mode_level = 7
    with pytest.raises(CC.CalibError, match="限制"):
        CC.CalibrationRunner(_quick_params(speeds=[0.60])).run(arm)
    # 锁存中
    arm.contact_mode_level = 6
    arm.contact_latched = True
    with pytest.raises(CC.CalibError, match="锁存"):
        CC.CalibrationRunner(_quick_params()).run(arm)
    assert arm.contact_config.enabled is False


def test_wait_contact_armed_fails_fast_when_disabled():
    from tests.fake_arm import make_state
    arm = FakeArm()
    arm.frame_period = 0
    arm.repeat_same = True
    arm._a.state = make_state(flags=0)
    with pytest.raises(CC.CalibError, match="未使能"):
        CC.wait_contact_armed(arm, timeout=5.0)


def test_apply_suggested_requires_enabled_arm():
    from tests.fake_arm import make_state
    arm = FakeArm()
    arm.frame_period = 0
    arm.repeat_same = True
    arm._a.state = make_state(flags=0)
    res = {"suggested": {
        "deadband": [0.1] * 7,
        "threshold": [0.5] * 7,
        "hard_threshold": [1.25] * 7,
    }}
    with pytest.raises(CC.CalibError, match="未使能"):
        CC.apply_suggested(arm, res)
