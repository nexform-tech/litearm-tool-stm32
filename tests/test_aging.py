"""空载老化引擎 —— 轨迹解析 / 速度封顶 / runner / 取消与故障清理。"""
from __future__ import annotations

import pytest

from litetool import aging
from tests.fake_arm import FakeArm, make_state

HEADER = "t,q1,q2,q3,q4,q5,q6,q7,dq1,dq2,dq3,dq4,dq5,dq6,dq7"


def _write_traj(tmp_path, *, duration=0.1, q=None, dq_peak=0.0,
                q_cols="q", dq_cols="dq", name="traj.csv"):
    q = list(q) if q is not None else [0.1 * i for i in range(7)]
    t0, t1 = 0.0, float(duration)
    lines = [f"t,{','.join(f'{q_cols}{i}' for i in range(1, 8))},"
             f"{','.join(f'{dq_cols}{i}' for i in range(1, 8))}"]
    rows = [
        (t0, q, [0.0] * 7),
        (t1 / 2, q, [float(dq_peak)] * 7),
        (t1, q, [0.0] * 7),
    ]
    for t, qs, dqs in rows:
        lines.append(f"{t},{','.join(f'{v}' for v in qs)},"
                     f"{','.join(f'{v}' for v in dqs)}")
    p = tmp_path / name
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def _quick_params(path, **kw):
    p = aging.AgingParams(
        trajectory=str(path), cycles=1, duration_s=0.0, speed=1.0,
        speed_cap=True, sample_hz=20.0, log_every_s=10.0)
    for k, v in kw.items():
        setattr(p, k, v)
    return p


def test_builtin_trajectory_asset_loads_and_has_expected_shape():
    path = aging.resolve_trajectory_path()
    assert path.name == aging.DEFAULT_TRAJECTORY and path.is_file()
    traj = aging.Trajectory("")
    assert len(traj.times) == 2505
    assert traj.duration == pytest.approx(12.5195, abs=0.01)
    peak = traj.peak_dq()
    assert len(peak) == 7 and max(peak) > 1.0
    assert len(traj.at(0.0)) == 7 and len(traj.dq_at(0.0)) == 7


def test_trajectory_parse_supports_dqd_columns_and_rejects_bad_data(tmp_path):
    good = _write_traj(tmp_path, duration=0.2, q_cols="q", dq_cols="dqd")
    traj = aging.Trajectory(str(good))
    assert traj.duration == pytest.approx(0.2)
    assert traj.start() == pytest.approx([0.1 * i for i in range(7)])

    # Windows Excel 导出的 UTF-8 BOM 也能读
    bom = tmp_path / "bom.csv"
    bom.write_bytes(b"\xef\xbb\xbf" + good.read_bytes())
    assert aging.Trajectory(str(bom)).duration == pytest.approx(0.2)

    with pytest.raises(aging.AgingError, match="不存在"):
        aging.Trajectory(str(tmp_path / "missing.csv"))
    bad_cols = tmp_path / "bad_cols.csv"
    bad_cols.write_text("t,q1,q2,q3,q4,q5,q6,q7\n0,0,0,0,0,0,0,0\n",
                        encoding="utf-8")
    with pytest.raises(aging.AgingError, match="缺少列"):
        aging.Trajectory(str(bad_cols))
    bad_time = tmp_path / "bad_time.csv"
    bad_time.write_text(
        f"{HEADER}\n0,0,0,0,0,0,0,0,0,0,0,0,0,0,0\n"
        "0,0,0,0,0,0,0,0,0,0,0,0,0,0,0\n", encoding="utf-8")
    with pytest.raises(aging.AgingError, match="严格递增"):
        aging.Trajectory(str(bad_time))
    bad_nan = tmp_path / "bad_nan.csv"
    bad_nan.write_text(
        f"{HEADER}\n0,0,0,0,0,0,0,0,0,0,0,0,0,0,0\n"
        "0.1,nan,0,0,0,0,0,0,0,0,0,0,0,0,0\n", encoding="utf-8")
    with pytest.raises(aging.AgingError, match="NaN/Inf"):
        aging.Trajectory(str(bad_nan))
    one_point = tmp_path / "one.csv"
    one_point.write_text(f"{HEADER}\n0,0,0,0,0,0,0,0,0,0,0,0,0,0,0\n",
                         encoding="utf-8")
    with pytest.raises(aging.AgingError, match="至少需要 2 个点"):
        aging.Trajectory(str(one_point))


def test_params_validate():
    p = aging.AgingParams()
    p.validate()
    for kwargs in (
        {"duration_s": -1.0},
        {"duration_s": 0.0, "cycles": 0},
        {"cycles": -1},
        {"speed": -0.1},
        {"speed": float("nan")},
        {"sample_hz": 5.0},
        {"sample_hz": 200.0},
        {"log_every_s": 0.0},
        {"max_coil_c": [80.0] * 6},
        {"max_coil_c": [80.0] * 6 + [0.0]},
        {"max_coil_c": [80.0] * 6 + [float("nan")]},
    ):
        with pytest.raises(ValueError):
            q = aging.AgingParams(**kwargs)
            q.validate()
    # cycles>0 时允许 duration_s=0
    aging.AgingParams(cycles=1, duration_s=0.0).validate()


def test_trajectory_speed_cap():
    assert aging.trajectory_speed_cap([4.0] * 7, [0.0] * 7) is None
    cap, joint = aging.trajectory_speed_cap(
        [4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0], [2.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0])
    assert cap == pytest.approx(2.0) and joint == 0
    cap2, joint2 = aging.trajectory_speed_cap([4.0] * 7, [1.0] * 7)
    assert cap2 == pytest.approx(4.0) and joint2 == 0


def test_runner_completes_round_homes_and_reports_peaks(tmp_path):
    path = _write_traj(tmp_path, duration=0.1)
    arm = FakeArm()
    arm.frame_period = 0
    arm.enable()
    arm.temp_coil = 42.5
    events = []
    runner = aging.AgingRunner(_quick_params(path),
                               progress=lambda info: events.append(info))
    res = runner.run(arm)
    assert res["rounds"] == 1 and res["rounds_planned"] == 1
    assert res["passed"] is True
    assert res["peak_t_coil_c"] == pytest.approx([42.5] * 7)
    assert res["duration_s"] >= 0.08
    assert res["initial_q"] == pytest.approx([0.1 * i for i in range(7)])
    kinds = [e["type"] for e in events]
    assert "plan" in kinds and "done" in kinds and "tick" in kinds
    phases = [e.get("name") for e in events if e["type"] == "phase"]
    assert phases[:2] == ["move_start", "replay"] and phases[-1] == "home"
    assert len([c for c in arm.calls if c[0] == "move_js"]) >= 2
    assert len([c for c in arm.calls if c[0] == "home"]) == 1
    logs = [e["message"] for e in events if e["type"] == "log"]
    assert any("老化结束" in m for m in logs)


def test_runner_moves_to_start_when_far(tmp_path):
    path = _write_traj(tmp_path, duration=0.1, q=[0.0] * 7)
    arm = FakeArm()
    arm.frame_period = 0
    arm.enable()
    runner = aging.AgingRunner(_quick_params(path), move_speed=0.15)
    runner.run(arm)
    moves = [c for c in arm.calls if c[0] == "movej"]
    assert moves and moves[0][1][0] == pytest.approx([0.0] * 7)
    assert moves[0][1][1] == pytest.approx(0.15)


def test_runner_auto_speed_uses_vel_max_cap(tmp_path):
    path = _write_traj(tmp_path, duration=0.04, dq_peak=2.0)
    arm = FakeArm()
    arm.frame_period = 0
    arm.enable()
    events = []
    res = aging.AgingRunner(
        _quick_params(path, speed=0.0, cycles=1, duration_s=0.0),
        progress=events.append).run(arm)
    assert res["speed"] == pytest.approx(2.0)
    assert res["auto_speed"] is True and res["cap_joint"] == 0
    assert res["cap_speed"] == pytest.approx(2.0)
    logs = [e["message"] for e in events if e["type"] == "log"]
    assert any("硬件上限" in m for m in logs)
    # 正数请求超过上限时同样被 vel_max 封顶
    arm2 = FakeArm()
    arm2.frame_period = 0
    arm2.enable()
    res2 = aging.AgingRunner(
        _quick_params(path, speed=10.0), progress=lambda _i: None).run(arm2)
    assert res2["speed"] == pytest.approx(2.0)
    assert res2["auto_speed"] is False
    # 关闭封顶：自动按 1×，并给出告警
    arm3 = FakeArm()
    arm3.frame_period = 0
    arm3.enable()
    events3 = []
    res3 = aging.AgingRunner(
        _quick_params(path, speed=0.0, speed_cap=False),
        progress=events3.append).run(arm3)
    assert res3["speed"] == pytest.approx(1.0)
    assert any(e.get("level") == "WARN" for e in events3 if e["type"] == "log")


def test_runner_caps_by_speed_limit_and_global_speed(tmp_path):
    path = _write_traj(tmp_path, duration=0.02, dq_peak=2.0)
    arm = FakeArm()
    arm.frame_period = 0
    arm.enable()
    arm.params.speed_limit = [1.0] * 7       # vel_max 仍为 4.0
    events = []
    res = aging.AgingRunner(
        _quick_params(path, speed=0.0), global_speed=0.2,
        progress=events.append).run(arm)
    # 有效限速 = min(vel_max 4, speed_limit 1.0 × 全局速度 0.2) = 0.2
    assert res["speed"] == pytest.approx(0.1)
    assert res["effective_limits"][0] == pytest.approx(0.2)
    assert res["speed_limits"][0] == pytest.approx(1.0)
    assert res["vel_limits"][0] == pytest.approx(4.0)
    assert res["global_speed"] == pytest.approx(0.2)
    logs = [e["message"] for e in events if e["type"] == "log"]
    assert any("有效限速" in m for m in logs)


def test_runner_fallback_cap_when_vel_max_unreadable(tmp_path):
    path = _write_traj(tmp_path, duration=0.04, dq_peak=2.0)
    arm = FakeArm()
    arm.frame_period = 0
    arm.enable()
    # 让 get_joint_motion 抛错
    def boom(_idx):
        raise RuntimeError("no 0x0E")
    arm.params.get_joint_motion = boom
    events = []
    res = aging.AgingRunner(
        _quick_params(path, speed=0.0), progress=events.append).run(arm)
    assert res["speed"] == pytest.approx(aging.FALLBACK_SPEED_CAP)
    assert any(e.get("level") == "WARN" for e in events if e["type"] == "log")


def test_runner_cancel_stops_and_holds_current_pose(tmp_path):
    path = _write_traj(tmp_path, duration=0.5)
    arm = FakeArm()
    arm.frame_period = 0
    arm.enable()
    runner = aging.AgingRunner(_quick_params(path))

    def progress(info):
        if info.get("type") == "phase" and info.get("name") == "replay":
            runner.cancel()

    runner._progress = progress
    with pytest.raises(aging.AgingCancelled):
        runner.run(arm)
    assert not [c for c in arm.calls if c[0] == "home"]
    moves = [c for c in arm.calls if c[0] == "movej"]
    assert moves and moves[-1][1][0] == pytest.approx([0.1 * i for i in range(7)])
    assert moves[-1][1][1] == pytest.approx(0.1)


def test_runner_temp_limit_fails_before_motion_and_during_replay(tmp_path):
    path = _write_traj(tmp_path, duration=0.5)
    # 初始已超温：在起始位姿 movej 之前就拒绝（不运动、不清理）
    arm = FakeArm()
    arm.frame_period = 0
    arm.enable()
    arm.temp_coil = [90.0, 36.0, 36.0, 36.0, 36.0, 36.0, 36.0]
    events = []
    with pytest.raises(aging.AgingError, match="线圈温度超限"):
        aging.AgingRunner(_quick_params(path),
                          progress=events.append).run(arm)
    assert not [c for c in arm.calls if c[0] in ("movej", "move_js", "home")]
    assert not any(e["type"] == "phase" for e in events)

    # 回放中升温：中止并保持当前位置（movej 0.1），不回零
    arm2 = FakeArm()
    arm2.frame_period = 0
    arm2.enable()
    runner = aging.AgingRunner(_quick_params(path))

    def progress(info):
        if info.get("type") == "phase" and info.get("name") == "replay":
            arm2.temp_coil = 95.0
        events2.append(info)

    events2 = []
    runner._progress = progress
    with pytest.raises(aging.AgingError, match="线圈温度超限"):
        runner.run(arm2)
    assert not [c for c in arm2.calls if c[0] == "home"]
    moves = [c for c in arm2.calls if c[0] == "movej"]
    assert moves and moves[-1][1][1] == pytest.approx(0.1)
    assert any(e["type"] == "phase" and e.get("name") == "cleanup"
               for e in events2)


def test_runner_rejects_bad_state_and_gravity(tmp_path):
    path = _write_traj(tmp_path, duration=0.05)
    arm = FakeArm()
    arm.frame_period = 0
    arm.enable()
    arm.repeat_same = True
    arm._a.state = make_state(flags=0x200, joint_fault=0x1)
    with pytest.raises(aging.AgingError, match="机械臂故障"):
        aging.AgingRunner(_quick_params(path)).run(arm)
    arm._a.state = make_state(flags=0x200, mode=7)       # ZERO_G
    with pytest.raises(aging.AgingError, match="零重力"):
        aging.AgingRunner(_quick_params(path)).run(arm)
    arm._a.state = make_state(flags=0)                   # disabled
    with pytest.raises(aging.AgingError, match="未使能"):
        aging.AgingRunner(_quick_params(path)).run(arm)

    arm2 = FakeArm()
    arm2.frame_period = 0
    arm2.enable()
    for sub in range(3):
        arm2.ff_scalar[(6, sub)] = 0.0
    with pytest.raises(aging.AgingError, match="重力向量模长"):
        aging.AgingRunner(_quick_params(path)).run(arm2)


def test_runner_rejects_trajectory_outside_soft_limits(tmp_path):
    path = _write_traj(tmp_path, duration=0.05, q=[9.0] * 7)
    arm = FakeArm()
    arm.frame_period = 0
    arm.enable()
    with pytest.raises(aging.AgingError, match="超出 J1 软限位"):
        aging.AgingRunner(_quick_params(path)).run(arm)
    assert not [c for c in arm.calls if c[0] in ("movej", "move_js", "home")]


def test_runner_rejects_bad_move_speed(tmp_path):
    path = _write_traj(tmp_path, duration=0.05)
    arm = FakeArm()
    arm.frame_period = 0
    arm.enable()
    for bad in (0.0, 1.5, float("nan")):
        with pytest.raises(aging.AgingError, match="movej 速度"):
            aging.AgingRunner(_quick_params(path), move_speed=bad).run(arm)
    for bad in (0.0, 1.5, float("nan")):
        with pytest.raises(aging.AgingError, match="全局速度"):
            aging.AgingRunner(_quick_params(path), global_speed=bad).run(arm)
