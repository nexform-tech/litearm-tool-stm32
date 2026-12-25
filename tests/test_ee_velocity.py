"""Tests for the embedded ee-velocity core: analysis, live limits, search, runner."""
from __future__ import annotations

import time
from types import SimpleNamespace

import numpy as np
import pytest

from litetool.ee_velocity import analysis, measure, runner, search
from tests.fake_arm import FakeArm


class _K:
    def fk(self, q, frame="flange"):
        return (0.30, 0.0, 0.35, 3.1416, 0.0, 0.0)

    def jacobian(self, q, frame="flange"):
        m = np.zeros((6, 7))
        m[0, 0] = 1.0
        m[1, 1] = 1.0
        m[2, 2] = 1.0
        return SimpleNamespace(matrix=m)


def _caps48():
    return {
        "tau_phys_max": [97.0, 97.0, 40.0, 40.0, 12.5, 12.5, 12.5],
        "speed_hw_max": [12.043, 12.043, 11.729, 11.729, 47.124, 47.124, 47.124],
        "mit_q_max": [12.566, 12.566, 12.5, 12.5, 12.5, 12.5, 12.5],
        "mit_dq_max": [20.0, 20.0, 20.0, 20.0, 50.0, 50.0, 50.0],
        "mit_tau_max": [120.0, 120.0, 40.0, 40.0, 12.5, 12.5, 12.5],
    }


def test_analysis_jacobian_and_fk_difference():
    J = np.vstack([np.eye(3), np.zeros((3, 3))])
    rows = []
    for k in range(31):
        t = k / 300.0
        rows.append((t, [t, 0.0, 0.0], [1.0, 0.0, 0.0]))
    r = analysis.analyze("linear", rows, lambda q: J, lambda q: (q[0], q[1], q[2]))
    assert r.tcp_jac_peak == pytest.approx(1.0)
    assert r.tcp_fd_peak == pytest.approx(1.0, rel=1e-6)
    assert r.frames == 31


def test_read_device_limits_is_live_not_24v():
    arm = FakeArm()
    arm.motor_caps = _caps48()
    arm.params.q_min = [-2.0] * 7
    arm.params.q_max = [2.0] * 7
    arm.params.speed_limit = [12.043, 12.043, 11.729, 11.729, 47.124, 47.124, 47.124]
    arm.params.vel_max = [12.043, 12.043, 11.729, 11.729, 47.124, 47.124, 47.124]
    arm.params.acc_max = [16.0, 16.0, 14.0, 14.0, 40.0, 30.0, 40.0]
    arm.params.jerk = [320.0, 320.0, 280.0, 280.0, 800.0, 600.0, 800.0]
    lim = measure.read_device_limits(arm)
    assert lim.q_max[0] == 2.0
    assert lim.speed_cap(4) == pytest.approx(47.124)
    assert lim.acc_max[4] == 40.0
    assert lim.caps["speed_hw_max"][4] == pytest.approx(47.124)


def test_search_uses_live_speed_and_limits():
    qmin = [-2.8, -1.7, -2.8, -3.0, -2.8, -1.5, -1.5]
    qmax = [2.8, 1.7, 2.8, 0.0, 2.8, 1.5, 1.5]
    qd24 = np.array([6.283, 6.283, 5.864, 5.864, 20.944, 20.944, 20.944])
    qd48 = np.array([12.043, 12.043, 11.729, 11.729, 47.124, 47.124, 47.124])
    acc = np.array([1000.0] * 7)
    jerk = np.array([320.0, 320.0, 280.0, 280.0, 800.0, 600.0, 800.0])
    q0 = np.zeros(7)
    delta = np.array([0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0])
    s24 = search.predict_sync(q0, delta, qd24, acc, jerk)[0]
    s48 = search.predict_sync(q0, delta, qd48, acc, jerk)[0]
    assert s48 > s24 * 1.5
    cands = search.sync_search(qmin, qmax, qd48, acc, jerk, top=3, n_random=10000)
    assert cands
    for c in cands:
        end = np.asarray(c["start"]) + np.asarray(c["delta"])
        assert np.all(end >= np.asarray(qmin) - 1e-9)
        assert np.all(end <= np.asarray(qmax) + 1e-9)
    assert not hasattr(search, "QDEFAULT")
    opt = search.search_optimal(qmin, qmax, qd48, n_random=200, top=2)
    assert opt and all(len(c["start"]) == 7 for c in opt)


def test_prepare_reads_limits_and_checks_fk():
    arm = FakeArm()
    q = [0.1 * i for i in range(7)]
    pos = search.chain(q)[0]
    arm.get_tcp = lambda timeout=0.6: SimpleNamespace(value=(*pos, 0.0, 0.0, 0.0))
    out = measure.prepare(arm)
    assert out["fk_error_mm"] == pytest.approx(0.0, abs=1e-3)
    assert out["limits"]["n"] == 7
    assert "speed_limit" in out["limits"]


def test_sync_repeat_scenario_uses_live_speed_and_restores_governor():
    arm = FakeArm()
    arm.frame_period = 0.0
    q0 = [0.1 * i for i in range(7)]
    pos = search.chain(q0)[0]
    arm.get_tcp = lambda timeout=0.6: SimpleNamespace(value=(*pos, 0.0, 0.0, 0.0))
    arm.movej = lambda q, speed=1.0: (time.sleep(0.03) or arm.get_state().value)
    arm.movej_sync = lambda q, speed=1.0: time.sleep(0.03)
    arm.params.q_min = [-3.0] * 7
    arm.params.q_max = [3.0] * 7
    arm.params.speed_limit = [12.043, 12.043, 11.729, 11.729, 47.124, 47.124, 47.124]
    arm.params.vel_max = arm.params.speed_limit[:]
    arm.params.acc_max = [16.0] * 7
    arm.params.jerk = [320.0] * 7
    arm.motor_caps = _caps48()
    payload = {
        "scenario": "sync_repeat", "speed": 0.5, "start": [0.0] * 7,
        "delta": [0.4] * 7, "repeat": 1, "pause": 0.0, "temp_limit": 75.0,
        "restore_speed_percent": 25,
    }
    res = runner.run_scenario(arm, payload)
    assert res["aborted"] is False, res["message"]
    assert len(res["results"]) == 2
    assert ("set_speed", 100) in arm.calls
    assert arm.calls[-1] == ("set_speed", 25)


def test_runner_prepare_does_not_move():
    arm = FakeArm()
    arm.frame_period = 0.0
    q0 = [0.1 * i for i in range(7)]
    pos = search.chain(q0)[0]
    arm.get_tcp = lambda timeout=0.6: SimpleNamespace(value=(*pos, 0.0, 0.0, 0.0))
    out = runner.prepare(arm)
    assert out["n"] == 7
    assert not any(c[0].startswith("move") for c in arm.calls)
