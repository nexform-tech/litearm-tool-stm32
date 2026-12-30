"""关节阻抗测试引擎 —— 参数/增益/摆动与阶跃规划/runner/清理。"""
from __future__ import annotations

import math

import pytest

from litetool import impedance as IM
from litetool import impedance_io as IO
from tests.fake_arm import FakeArm, make_state


def _ready_arm(*, q=None):
    arm = FakeArm()
    arm.frame_period = 0
    arm.enable()
    IO.set_impedance_config(arm, IO.ImpedanceConfig())
    if q is not None:
        arm._raw_move_q = list(q)
    return arm


def _params(mode=IM.MODE_HOLD, **kw):
    p = IM.ImpedanceParams(
        mode=mode, duration_s=0.12, loop_hz=50.0, gain_mode=IM.GAIN_FIRMWARE,
        joint=3, sweep_amp=0.35, sweep_freq=0.30,
        step_amp=0.20, step_hold_s=0.05, step_cycles=1,
        record=True, sample_hz=100.0, log_every_s=30.0)
    for k, v in kw.items():
        setattr(p, k, v)
    return p


def test_params_validate():
    IM.ImpedanceParams().validate()
    bad = [
        {"mode": "bogus"},
        {"loop_hz": 10.0},
        {"loop_hz": 60.0},
        {"loop_hz": float("nan")},
        {"duration_s": -1.0},
        {"gain_mode": "bogus"},
        {"gain_mode": IM.GAIN_CUSTOM, "custom_kp": [1.0] * 6},
        {"gain_mode": IM.GAIN_CUSTOM, "custom_kp": [600.0] * 7},
        {"gain_mode": IM.GAIN_CUSTOM, "custom_kd": [6.0] * 7},
        {"joint": 0},
        {"joint": 8},
        {"mode": IM.MODE_SWEEP, "sweep_amp": 0.0},
        {"mode": IM.MODE_SWEEP, "sweep_freq": 0.0},
        {"mode": IM.MODE_STEP, "step_amp": 0.0},
        {"mode": IM.MODE_STEP, "step_hold_s": 0.0},
        {"mode": IM.MODE_STEP, "step_cycles": 0},
        {"sample_hz": 0.0},
        {"log_every_s": 0.0},
    ]
    for kw in bad:
        p = IM.ImpedanceParams()
        for k, v in kw.items():
            setattr(p, k, v)
        with pytest.raises(ValueError):
            p.validate()


def test_resolve_gains():
    kp, kd = IM.resolve_gains(_params(gain_mode=IM.GAIN_FIRMWARE))
    assert kp == [-1.0] * 7 and kd == [-1.0] * 7
    assert IM.resolve_gains(_params(gain_mode=IM.GAIN_LOW)) == (
        IM.LOW_KP, IM.LOW_KD)
    assert IM.resolve_gains(_params(gain_mode=IM.GAIN_TELEOP)) == (
        IM.TELEOP_KP, IM.TELEOP_KD)
    p = _params(gain_mode=IM.GAIN_CUSTOM, custom_kp=[1, 2, 3, 4, 5, 6, 7],
                custom_kd=[0.1] * 7)
    assert IM.resolve_gains(p) == ([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0],
                                   [0.1] * 7)


def test_sweep_setup_and_target_styles():
    limits = [{"q_min": -3.0, "q_max": 3.0} for _ in range(7)]
    q0 = [0.0] * 7
    setup = IM.sweep_setup(q0, limits, 2, 0.35)
    assert setup["style"] == "sym_sin" and setup["amp"] == pytest.approx(0.35)
    q, dq = IM.sweep_target(setup, 0.0, 0.30)
    assert q == pytest.approx(0.0)
    assert dq == pytest.approx(0.35 * 2 * math.pi * 0.30)
    q, dq = IM.sweep_target(setup, 0.25 / 0.30, 0.30)
    assert q == pytest.approx(0.35, abs=1e-6)
    assert dq == pytest.approx(0.0, abs=1e-6)

    # 靠近上限（J4 典型）：自动负向余弦，t=0 在 q0、半周期在 q0-2*amp
    lim_j4 = [{"q_min": -3.0, "q_max": 3.0} for _ in range(7)]
    lim_j4[3] = {"q_min": -3.071547, "q_max": 0.017547}
    setup_neg = IM.sweep_setup([0.1, 0.1, 0.1, 0.0, 0.1, 0.1, 0.1],
                               lim_j4, 3, 0.35)
    assert setup_neg["style"] == "neg_cos"
    q_start, dq_start = IM.sweep_target(setup_neg, 0.0, 0.30)
    assert q_start == pytest.approx(0.0) and dq_start == pytest.approx(0.0)
    q_half, _ = IM.sweep_target(setup_neg, 0.5 / 0.30, 0.30)
    assert q_half == pytest.approx(-2.0 * setup_neg["amp"])

    # 靠近下限：正向余弦
    lim_lo = [{"q_min": -3.0, "q_max": 3.0} for _ in range(7)]
    lim_lo[0] = {"q_min": -2.809547, "q_max": 2.809547}
    setup_pos = IM.sweep_setup([-2.78] + [0.0] * 6, lim_lo, 0, 0.35)
    assert setup_pos["style"] == "pos_cos"
    q_half2, _ = IM.sweep_target(setup_pos, 0.5 / 0.30, 0.30)
    assert q_half2 >= setup_pos["q0"]

    # 不可用起始角/窄限位报错
    with pytest.raises(ValueError, match="超出可用范围"):
        IM.sweep_setup([3.0] + [0.0] * 6, limits, 0, 0.35)
    narrow = [{"q_min": -0.01, "q_max": 0.01} for _ in range(7)]
    with pytest.raises(ValueError, match="范围太小"):
        IM.sweep_setup([0.0] * 7, narrow, 0, 0.35)


def test_sweep_target_clamps_to_limits():
    setup = {"q0": 0.0, "q_min": -0.1, "q_max": 0.1, "style": "sym_sin",
             "amp": 0.5, "joint": 0}
    # 超过上限 -> 钳到 q_max-0.005，正向 dq 清零
    q, dq = IM.sweep_target(setup, 0.25 / 0.5, 0.5)   # sin(pi/2)=1 -> 0.5
    assert q == pytest.approx(0.1 - IM.SWEEP_CLAMP_MARGIN)
    assert dq == pytest.approx(0.0)
    q2, dq2 = IM.sweep_target(setup, 0.75 / 0.5, 0.5)
    assert q2 == pytest.approx(-0.1 + IM.SWEEP_CLAMP_MARGIN)
    assert dq2 == pytest.approx(0.0)


def test_step_setup_directions_and_limits():
    limits = [{"q_min": -3.0, "q_max": 3.0} for _ in range(7)]
    s = IM.step_setup([0.1] * 7, limits, 2, 0.2)
    assert s["direction"] == 1.0 and s["amp"] == pytest.approx(0.2)
    assert s["target"] == pytest.approx(0.3)

    lim_j4 = [{"q_min": -3.0, "q_max": 3.0} for _ in range(7)]
    lim_j4[3] = {"q_min": -3.071547, "q_max": 0.017547}
    s2 = IM.step_setup([0.1, 0.1, 0.1, 0.0, 0.1, 0.1, 0.1], lim_j4, 3, 0.2)
    assert s2["direction"] == -1.0 and s2["amp"] == pytest.approx(0.2)
    assert s2["target"] == pytest.approx(-0.2)

    # 两侧都不足：取空间较大一侧并收窄幅值
    lim_narrow = [{"q_min": -0.15, "q_max": 0.15} for _ in range(7)]
    s3 = IM.step_setup([0.05] * 7, lim_narrow, 0, 0.2)
    assert s3["direction"] == -1.0
    assert s3["amp"] == pytest.approx(0.05 - (-0.15 + 0.02))
    # 两侧都太小 -> 报错
    tiny = [{"q_min": -0.01, "q_max": 0.01} for _ in range(7)]
    with pytest.raises(ValueError, match="可用行程不足"):
        IM.step_setup([0.0] * 7, tiny, 0, 0.2)


def test_runner_hold_collects_metrics_and_holds():
    arm = _ready_arm()
    arm.jf_phase = [0, 1, 2, 0, 0, 0, 0]
    arm.jf_contact_mask = 0x0002
    arm.jf_recover_mask = 0x0004
    events = []
    p = _params(IM.MODE_HOLD, duration_s=0.15, gain_mode=IM.GAIN_FIRMWARE)
    res = IM.ImpedanceRunner(p, progress=events.append).run(arm)
    assert res["mode"] == IM.MODE_HOLD
    assert res["frames_sent"] >= 5
    assert res["loop_hz_actual"] == pytest.approx(50.0, abs=8.0)
    assert res["max_loop_gap_s"] < IM.WATCHDOG_GAP_WARN_S
    assert res["metrics"]["contact_mask_union"] == 0x0002
    assert res["metrics"]["recover_mask_union"] == 0x0004
    assert res["metrics"]["active_polls"] > 0
    assert res["samples_recorded"] > 0
    assert res["samples_truncated"] is False
    assert res["opt_in"] is True
    calls = [c for c in arm.calls if c[0] == "joint_follow"]
    assert calls
    q_cmd, dq_cmd, kp, kd = calls[0][1]
    assert q_cmd == pytest.approx([0.1 * i for i in range(7)])
    assert dq_cmd == pytest.approx([0.0] * 7)
    assert kp == [-1.0] * 7 and kd == [-1.0] * 7
    hold = [c for c in arm.calls if c[0] == "movej"]
    assert hold and hold[-1][1][1] == pytest.approx(IM.HOLD_SPEED)
    kinds = [e["type"] for e in events]
    assert "plan" in kinds and "tick" in kinds and "done" in kinds
    phases = [e.get("name") for e in events if e["type"] == "phase"]
    assert phases[0] == "stream" and phases[-1] == "hold"
    # 时序样本结构
    s0 = res["samples"][0]
    for key in ("t", "q_cmd", "q", "dq", "tau", "jf_active",
                "jf_protecting", "state_active", "contact_mask",
                "recover_mask", "phase"):
        assert key in s0


def test_runner_sweep_uses_low_gains_and_limit_aware_style():
    arm = _ready_arm()
    p = _params(IM.MODE_SWEEP, joint=3, duration_s=0.20,
                gain_mode=IM.GAIN_LOW)
    res = IM.ImpedanceRunner(p).run(arm)
    assert res["sweep_style"] == "sym_sin"
    assert res["sweep_amp"] == pytest.approx(0.35)
    calls = [c for c in arm.calls if c[0] == "joint_follow"]
    assert calls[0][1][2] == pytest.approx(IM.LOW_KP)
    assert calls[0][1][3] == pytest.approx(IM.LOW_KD)
    j2 = [c[1][0][2] for c in calls]
    assert max(j2) - min(j2) > 0.05
    dq2 = [c[1][1][2] for c in calls]
    assert any(abs(v) > 0.05 for v in dq2)

    # J4 靠近软上限 -> 自动负向余弦，不越限
    q = [0.1, 0.1, 0.1, 0.0, 0.1, 0.1, 0.1]
    arm2 = _ready_arm(q=q)
    arm2.params.q_min[3] = -3.071547
    arm2.params.q_max[3] = 0.017547
    p2 = _params(IM.MODE_SWEEP, joint=4, duration_s=0.15,
                 gain_mode=IM.GAIN_TELEOP)
    res2 = IM.ImpedanceRunner(p2).run(arm2)
    assert res2["sweep_style"] == "neg_cos"
    targets = [c[1][0][3] for c in arm2.calls if c[0] == "joint_follow"]
    assert min(targets) >= -3.071547 and max(targets) <= 0.017547


def test_result_records_effective_gains_for_firmware_sentinel():
    arm = _ready_arm()
    arm.impedance_config.kp[0] = 12.5
    arm.impedance_config.kd[0] = 0.7
    res = IM.ImpedanceRunner(
        _params(IM.MODE_HOLD, duration_s=0.06,
                gain_mode=IM.GAIN_FIRMWARE)).run(arm)
    assert res["kp"][0] == -1.0 and res["kd"][0] == -1.0
    assert res["effective_kp"][0] == pytest.approx(12.5)
    assert res["effective_kd"][0] == pytest.approx(0.7)
    assert res["jf_config"]["kp"][0] == pytest.approx(12.5)
    # 显式增益时 effective 即帧内下发值
    arm2 = _ready_arm()
    res2 = IM.ImpedanceRunner(
        _params(IM.MODE_HOLD, duration_s=0.06,
                gain_mode=IM.GAIN_LOW)).run(arm2)
    assert res2["effective_kp"] == pytest.approx(IM.LOW_KP)
    assert res2["effective_kd"] == pytest.approx(IM.LOW_KD)


def test_runner_without_recording_omits_samples():
    arm = _ready_arm()
    res = IM.ImpedanceRunner(
        _params(IM.MODE_HOLD, duration_s=0.06, record=False)).run(arm)
    assert "samples" not in res
    assert res["samples_recorded"] == 0


def test_runner_rejects_sweep_peak_speed_over_vel_max():
    arm = _ready_arm()
    arm.impedance_config.vel_max[2] = 0.1
    p = _params(IM.MODE_SWEEP, joint=3, sweep_amp=0.35, sweep_freq=0.30,
                duration_s=0.1)
    with pytest.raises(IM.ImpedanceError, match="峰值速度"):
        IM.ImpedanceRunner(p).run(arm)
    assert not [c for c in arm.calls if c[0] in ("joint_follow", "movej")]


def test_runner_step_records_cycles():
    arm = _ready_arm()
    p = _params(IM.MODE_STEP, joint=3, step_amp=0.2, step_hold_s=0.1,
                step_cycles=2, loop_hz=50.0, gain_mode=IM.GAIN_TELEOP)
    res = IM.ImpedanceRunner(p).run(arm)
    assert res["step_cycles"] == 2
    assert res["step_direction"] == 1.0
    assert res["step_target"] == pytest.approx(0.1 * 2 + 0.2)
    recs = res["step_records"]
    assert len(recs) == 2
    for rec in recs:
        assert rec["cycle"] in (1, 2)
        assert rec["step_end_err"] is not None
        assert rec["home_end_err"] is not None
    calls = [c for c in arm.calls if c[0] == "joint_follow"]
    assert calls[0][1][2] == pytest.approx(IM.TELEOP_KP)
    targets = [c[1][0][2] for c in calls]
    assert any(abs(v - (0.1 * 2 + 0.2)) < 1e-6 for v in targets)
    assert any(abs(v - 0.1 * 2) < 1e-6 for v in targets)


def test_runner_cancel_stops_and_holds():
    arm = _ready_arm()
    p = _params(IM.MODE_HOLD, duration_s=0.0)       # 持续到停止
    ev = []
    runner = IM.ImpedanceRunner(p, progress=ev.append)

    def progress(info):
        if info.get("type") == "phase" and info.get("name") == "stream":
            runner.cancel()
        ev.append(info)

    runner._progress = progress
    with pytest.raises(IM.ImpedanceCancelled):
        runner.run(arm)
    assert not [c for c in arm.calls if c[0] == "joint_follow"]
    hold = [c for c in arm.calls if c[0] == "movej"]
    assert hold and hold[-1][1][1] == pytest.approx(IM.HOLD_SPEED)
    assert any(e["type"] == "phase" and e.get("name") == "cleanup"
               for e in ev)


def test_runner_preflight_rejects_bad_state():
    # 未 opt-in
    arm = FakeArm()
    arm.frame_period = 0
    arm.enable()
    with pytest.raises(IM.ImpedanceError, match="opt-in=false"):
        IM.ImpedanceRunner(_params()).run(arm)
    assert not [c for c in arm.calls if c[0] in ("joint_follow", "movej")]

    # 失能/轴故障/零重力/关节数不足/重力异常
    arm2 = _ready_arm()
    arm2.repeat_same = True
    arm2._a.state = make_state(flags=0)
    with pytest.raises(IM.ImpedanceError, match="未使能"):
        IM.ImpedanceRunner(_params()).run(arm2)
    arm2._a.state = make_state(flags=0x200, joint_fault=1)
    with pytest.raises(IM.ImpedanceError, match="机械臂故障"):
        IM.ImpedanceRunner(_params()).run(arm2)
    arm2._a.state = make_state(flags=0x200, mode=7)
    with pytest.raises(IM.ImpedanceError, match="零重力"):
        IM.ImpedanceRunner(_params()).run(arm2)
    arm2._a.state = make_state(n=1, flags=0x200)
    with pytest.raises(IM.ImpedanceError, match="状态帧关节数不足"):
        IM.ImpedanceRunner(_params()).run(arm2)

    arm3 = _ready_arm()
    for sub in range(3):
        arm3.ff_scalar[(6, sub)] = 0.0
    with pytest.raises(IM.ImpedanceError, match="重力向量模长"):
        IM.ImpedanceRunner(_params()).run(arm3)


def test_runner_normal_hold_failure_raises():
    arm = _ready_arm()
    ev = []
    runner = IM.ImpedanceRunner(
        _params(IM.MODE_HOLD, duration_s=0.06), progress=ev.append)

    def progress(info):
        if info.get("type") == "phase" and info.get("name") == "hold":
            # 在 normal hold 前注入一次 movej 拒绝
            arm._reject = __import__("litearm").CommandRejectedError(
                "movej rejected", cmd=0x01, code=0x06)
        ev.append(info)

    runner._progress = progress
    with pytest.raises(IM.ImpedanceError, match="保持当前位姿失败"):
        runner.run(arm)
    assert any(e["type"] == "phase" and e.get("name") == "hold" for e in ev)


def test_runner_fault_during_stream_aborts_without_hold():
    arm = _ready_arm()
    arm.repeat_same = True
    arm._a.state = make_state(flags=0x200, q=[0.1 * i for i in range(7)])
    ev = []
    runner = IM.ImpedanceRunner(_params(IM.MODE_HOLD, duration_s=0.3),
                                progress=ev.append)

    def progress(info):
        if info.get("type") == "tick":
            arm._a.state = make_state(flags=0x200, joint_fault=1,
                                      q=[0.1 * i for i in range(7)])
        ev.append(info)

    runner._progress = progress
    with pytest.raises(IM.ImpedanceError, match="机械臂故障"):
        runner.run(arm)
    assert not [c for c in arm.calls if c[0] == "movej"]
    assert any(e["type"] == "phase" and e.get("name") == "cleanup"
               for e in ev)


def test_runner_phase_poll_error_is_recorded(monkeypatch):
    arm = _ready_arm()
    real = IO.get_joint_follow_state
    state = {"n": 0}

    def flaky(a, timeout=0.6):
        state["n"] += 1
        if state["n"] == 1:
            return real(a, timeout=timeout)
        raise RuntimeError("0x29 timeout")

    monkeypatch.setattr(IO, "get_joint_follow_state", flaky)
    ev = []
    res = IM.ImpedanceRunner(_params(IM.MODE_HOLD, duration_s=0.12),
                             progress=ev.append).run(arm)
    assert res["metrics"]["phase_poll_errors"] > 0
    assert any(e.get("level") == "WARN" and "0x29" in e.get("message", "")
               for e in ev if e["type"] == "log")


def test_runner_warns_when_state_reports_inactive(monkeypatch):
    arm = _ready_arm()

    def inactive(a, timeout=0.6):
        return IO.JointFollowState(active=False, opt_in=True,
                                   phase=[0] * 7)

    monkeypatch.setattr(IO, "get_joint_follow_state", inactive)
    ev = []
    res = IM.ImpedanceRunner(_params(IM.MODE_HOLD, duration_s=0.3),
                             progress=ev.append).run(arm)
    assert res["metrics"]["inactive_polls"] >= 3
    assert any(e.get("level") == "WARN" and "active=false" in e.get("message", "")
               for e in ev if e["type"] == "log")


def test_runner_sample_cap(monkeypatch):
    arm = _ready_arm()
    monkeypatch.setattr(IM, "MAX_SAMPLES", 3)
    ev = []
    res = IM.ImpedanceRunner(
        _params(IM.MODE_HOLD, duration_s=0.15, sample_hz=200.0),
        progress=ev.append).run(arm)
    assert res["samples_recorded"] <= 3
    assert res["samples_truncated"] is True
    assert any(e.get("level") == "WARN" and "上限" in e.get("message", "")
               for e in ev if e["type"] == "log")
