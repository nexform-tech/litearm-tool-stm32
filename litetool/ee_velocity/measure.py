"""Hardware measurement routines (adapted from litearm-ee-velocity).

Every routine reads live device limits and never assumes 24V/48V.  The arm is
never disabled by this module; the runner restores the starting pose.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Callable, Sequence

import numpy as np

from litetool import params_io as PIO
from .analysis import PeakResult, analyze
from .sampler import StateSampler
from . import safety, search


@dataclass
class DeviceLimits:
    n: int
    q_min: list[float]
    q_max: list[float]
    speed_limit: list[float]
    vel_max: list[float]
    acc_max: list[float]
    jerk: list[float]
    caps: dict | None = None

    def as_dict(self) -> dict:
        return {
            "n": self.n,
            "q_min": list(self.q_min), "q_max": list(self.q_max),
            "speed_limit": list(self.speed_limit), "vel_max": list(self.vel_max),
            "acc_max": list(self.acc_max), "jerk": list(self.jerk),
            "caps": self.caps,
        }

    def speed_cap(self, j: int) -> float:
        return min(float(self.speed_limit[j]), float(self.vel_max[j]))


def read_device_limits(arm) -> DeviceLimits:
    """Read live 0x24 q limits + 0x0E motion limits + active motor caps."""
    n = int(getattr(arm, "n", 0) or 0)
    if n <= 0:
        raise safety.SafetyAbort("no joints reported by the arm")
    q_min, q_max = [], []
    speed_limit, vel_max, acc_max, jerk = [], [], [], []
    for i in range(n):
        try:
            jp = arm.params.get_joint_param(i).value
            jm = arm.params.get_joint_motion(i).value
        except AttributeError as e:
            raise safety.SafetyAbort(
                "current SDK/firmware does not expose 0x0E motion limits") from e
        q_min.append(float(jp.q_min))
        q_max.append(float(jp.q_max))
        speed_limit.append(float(jm.speed_limit))
        vel_max.append(float(jm.vel_max))
        acc_max.append(float(jm.acc_max))
        jerk.append(float(jm.jerk))
    caps = None
    try:
        caps = PIO.read_motor_caps(arm)
    except Exception:  # noqa: BLE001 - old firmware has no 0x0A
        caps = None
    return DeviceLimits(n, q_min, q_max, speed_limit, vel_max, acc_max, jerk, caps)


def jacobian_fn(arm):
    """Return the 3xN linear Jacobian (same URDF model as offline search)."""
    _ = arm

    def _f(q):
        Jv, _pos = search.jacobian_v(q)
        return Jv
    return _f


def fk_fn(arm):
    """Return flange/TCP position using the compiled URDF model."""
    _ = arm

    def _f(q):
        return search.chain(list(q))[0]
    return _f


def check_fk_match(arm, q, tolerance_m: float = 0.002) -> float:
    """Compare firmware ``get_tcp`` with local FK; return error in mm."""
    firmware = arm.get_tcp(timeout=1.0).value
    local = search.chain(list(q))[0]
    if firmware is None:
        return float("nan")
    err = float(np.linalg.norm(np.asarray(firmware[:3]) - np.asarray(local[:3])))
    if err > tolerance_m:
        raise safety.SafetyAbort(
            f"local FK differs from firmware TCP by {err * 1000:.2f} mm "
            f"(> {tolerance_m * 1000:.1f} mm); refusing to report speeds")
    return err * 1000.0


def prepare(arm) -> dict:
    """Read limits + do a read-only FK/TCP check; never moves the arm."""
    state = safety.read_state(arm)
    limits = read_device_limits(arm)
    q = [j.q for j in state.joints]
    fk_err = check_fk_match(arm, q)
    return {
        "firmware": getattr(arm, "firmware", ""),
        "n": limits.n,
        "limits": limits.as_dict(),
        "fk_error_mm": fk_err,
        "enabled": bool(getattr(state, "enabled", False)),
        "joint_fault": int(getattr(state, "joint_fault", 0) or 0),
        "q": q,
    }


def _run_with_sampler(arm, label: str, action, on_live=None) -> PeakResult:
    safety.check_healthy(arm, f"before {label}")

    def _live(d):
        if on_live is not None:
            on_live({"label": label, **d})

    sampler = StateSampler(arm, on_live=_live if on_live is not None else None)
    sampler.start()
    try:
        action()
    finally:
        rows = sampler.stop()
    safety.check_healthy(arm, f"after {label}")
    if on_live is not None:
        try:
            on_live({"label": label, "done": True, "rows": len(rows),
                     "max_temp": sampler.max_temp_peak})
        except Exception:
            pass
    return analyze(label, rows, jacobian_fn(arm), fk_fn(arm))


def run_movej(arm, target: Sequence[float], speed: float, label: str,
              on_live=None) -> PeakResult:
    return _run_with_sampler(
        arm, label, lambda: arm.movej(list(target), speed=float(speed)), on_live)


def run_movej_sync(arm, target: Sequence[float], speed: float, label: str,
                   on_live=None) -> PeakResult:
    if not hasattr(arm, "movej_sync"):
        raise safety.SafetyAbort("current SDK lacks movej_sync")
    return _run_with_sampler(
        arm, label, lambda: arm.movej_sync(list(target), speed=float(speed)), on_live)


def axis_scan(arm, speed: float, axes: Sequence[int], travel: float = 0.8,
              on_live=None, is_cancelled: Callable[[], bool] | None = None) -> list[PeakResult]:
    limits = read_device_limits(arm)
    params = [arm.params.get_joint_param(i).value for i in range(limits.n)]
    results: list[PeakResult] = []
    for i in axes:
        if i < 0 or i >= limits.n:
            continue
        if is_cancelled is not None and is_cancelled():
            break
        q = safety.read_initial_pose(arm)
        lo, hi = limits.q_min[i], limits.q_max[i]
        far = hi if (hi - q[i]) >= (q[i] - lo) else lo
        target = list(q)
        target[i] = q[i] + travel * (far - q[i])
        target[i] = min(max(target[i], lo + 0.02), hi - 0.02)
        if abs(target[i] - q[i]) < 0.05:
            continue
        results.append(run_movej(arm, target, speed, f"J{i + 1} full travel", on_live))
        if is_cancelled is not None and is_cancelled():
            break
        run_movej(arm, q, min(0.5, max(0.1, speed)), f"J{i + 1} return", on_live)
        time.sleep(0.2)
    _ = params
    return results


def extend_horizontal(arm, speed: float = 0.4, on_live=None) -> PeakResult:
    limits = read_device_limits(arm)
    state = safety.read_state(arm)
    q = [j.q for j in state.joints]
    target = list(q)
    if limits.n > 1:
        target[1] = -math.pi / 2
    for i in (2, 3):
        if i < limits.n:
            target[i] = min(max(q[i], limits.q_min[i] + 0.02),
                            limits.q_max[i] - 0.02)
    return run_movej(arm, target, min(speed, 0.4), "extend to horizontal", on_live)


def j1_swing(arm, speed: float, amplitude: float = 1.2,
             on_live=None, is_cancelled: Callable[[], bool] | None = None) -> list[PeakResult]:
    results = []
    q = safety.read_initial_pose(arm)
    limits = read_device_limits(arm)
    lo, hi = limits.q_min[0], limits.q_max[0]
    for sign in (-1.0, 1.0):
        if is_cancelled is not None and is_cancelled():
            break
        target = list(q)
        target[0] = min(max(q[0] + sign * amplitude, lo + 0.02), hi - 0.02)
        if abs(target[0] - q[0]) < 0.1:
            continue
        results.append(run_movej(arm, target, speed,
                                 f"J1 swing to {target[0]:+.2f}", on_live))
        run_movej(arm, q, min(0.5, max(0.1, speed)), "J1 swing return", on_live)
    return results


COMBO_POSES = {
    "A": [-1.6, -math.pi / 2, 0.0, 0.0, 0.0, 0.0, 0.0],
    "B": [1.6, -math.pi / 2, 0.0, -2.3, 0.0, 0.0, 0.0],
    "C": [1.6, -math.pi / 2, 0.0, 0.0, 0.0, 0.0, 0.0],
    "D": [-1.6, -math.pi / 2, 0.0, -2.3, 0.0, 0.0, 0.0],
}


def _fit_pose(pose: Sequence[float], limits: DeviceLimits) -> list[float]:
    out = []
    for i in range(limits.n):
        v = float(pose[i]) if i < len(pose) else 0.0
        v = min(max(v, limits.q_min[i] + 0.02), limits.q_max[i] - 0.02)
        out.append(v)
    return out


def combo_scan(arm, speed: float, on_live=None,
               is_cancelled: Callable[[], bool] | None = None) -> list[PeakResult]:
    limits = read_device_limits(arm)
    poses = {k: _fit_pose(v, limits) for k, v in COMBO_POSES.items()}
    moves = [
        ("A", "C", "A->C  (J1 swing)"),
        ("C", "A", "C->A  (J1 swing)"),
        ("A", "B", "A->B  (J1+J4)"),
        ("B", "A", "B->A  (J1+J4)"),
        ("B", "C", "B->C  (J1+J4)"),
    ]
    results: list[PeakResult] = []
    run_movej(arm, poses["A"], min(speed, 0.4), "setup A", on_live)
    for start, end, label in moves:
        if is_cancelled is not None and is_cancelled():
            break
        results.append(run_movej(arm, poses[end], speed, label, on_live))
    return results


#: Historical path (2026-12-15, 24V) kept only as a reference preset.
TOP_START = [0.7917, 1.5092, 1.2468, -1.9679, 1.6521, -0.8822, -1.2983]
TOP_DELTA = [-3.3715, -2.0731, -3.3715, 1.8535, -3.3715, 1.8643, 1.8643]


def random_scan(arm, speed: float, n: int = 8, seed: int = 11,
                min_axis_delta: float = 0.8, on_live=None,
                is_cancelled: Callable[[], bool] | None = None) -> list[PeakResult]:
    limits = read_device_limits(arm)
    lo = np.asarray(limits.q_min) + 0.15
    hi = np.asarray(limits.q_max) - 0.15
    if np.any(lo >= hi):
        raise safety.SafetyAbort("joint soft limits leave no random travel range")
    vertical = np.zeros(limits.n)
    rng = np.random.default_rng(seed)
    results: list[PeakResult] = []
    for k in range(n):
        if is_cancelled is not None and is_cancelled():
            break
        target = rng.uniform(lo, hi)
        for i in range(limits.n):
            if abs(target[i] - vertical[i]) < min_axis_delta:
                target[i] = hi[i] if rng.random() < 0.5 else lo[i]
        results.append(run_movej(arm, target, speed, f"random #{k}", on_live))
        run_movej(arm, vertical, min(0.4, max(0.1, speed)), f"random #{k} return", on_live)
    return results


def verify_target(arm, target: Sequence[float], speeds: Sequence[float],
                  on_live=None, is_cancelled: Callable[[], bool] | None = None) -> list[PeakResult]:
    limits = read_device_limits(arm)
    if len(target) != limits.n:
        raise safety.SafetyAbort(f"target needs {limits.n} values")
    for i, v in enumerate(target):
        if not (limits.q_min[i] <= float(v) <= limits.q_max[i]):
            raise safety.SafetyAbort(f"J{i + 1} target {v} outside soft limits")
    vertical = np.zeros(limits.n)
    results: list[PeakResult] = []
    for speed in speeds:
        if is_cancelled is not None and is_cancelled():
            break
        results.append(run_movej(arm, target, speed,
                                 f"verify speed={speed:.2f}", on_live))
        run_movej(arm, vertical, min(0.5, max(0.1, speed)), "verify return", on_live)
    return results


def repeat_sync_path(arm, start: Sequence[float], delta: Sequence[float],
                     repeat: int, speed: float, pause: float = 0.4,
                     temp_limit: float = 75.0, on_live=None,
                     on_progress=None,
                     is_cancelled: Callable[[], bool] | None = None) -> list[PeakResult]:
    """Repeat a synchronous-PTP path back and forth, with health/temp guards."""
    limits = read_device_limits(arm)
    if len(start) != limits.n or len(delta) != limits.n:
        raise safety.SafetyAbort(f"start/delta need {limits.n} values")
    start = [float(x) for x in start]
    end = [float(a + b) for a, b in zip(start, delta)]
    for name, q in (("start", start), ("end", end)):
        for i, v in enumerate(q):
            if not (limits.q_min[i] <= v <= limits.q_max[i]):
                raise safety.SafetyAbort(f"{name} J{i + 1}={v:.4f} outside soft limits")
    results: list[PeakResult] = []
    run_movej(arm, start, min(0.3, max(0.05, speed)), "move to start", on_live)
    safety.check_healthy(arm, "at start")
    for k in range(max(0, int(repeat))):
        if is_cancelled is not None and is_cancelled():
            break
        r1 = run_movej_sync(arm, end, speed, f"trip {k + 1} out", on_live)
        results.append(r1)
        if on_progress:
            on_progress({"phase": "leg", "label": r1.label,
                         "tcp_jac": r1.tcp_jac_peak, "tcp_fd": r1.tcp_fd_peak,
                         "done": k * 2 + 1, "total": int(repeat) * 2})
        if is_cancelled is not None and is_cancelled():
            break
        r2 = run_movej_sync(arm, start, speed, f"trip {k + 1} back", on_live)
        results.append(r2)
        if on_progress:
            on_progress({"phase": "leg", "label": r2.label,
                         "tcp_jac": r2.tcp_jac_peak, "tcp_fd": r2.tcp_fd_peak,
                         "done": k * 2 + 2, "total": int(repeat) * 2})
        temp = safety.max_coil_temp(arm)
        if temp > temp_limit:
            raise safety.SafetyAbort(
                f"temperature {temp:.1f} C above limit {temp_limit:.1f} C")
        time.sleep(max(0.0, float(pause)))
    return results


def direct_drive(arm, pose: Sequence[float], signs: Sequence[float],
                 speed_scale: float = 0.3, ramp: float = 0.3,
                 margin: float = 0.25, max_s: float = 2.0,
                 stop_s: float = 0.12, on_live=None,
                 is_cancelled: Callable[[], bool] | None = None) -> list[PeakResult]:
    """Experimental move_js velocity-reference drive using live limits."""
    limits = read_device_limits(arm)
    if len(signs) != limits.n:
        raise safety.SafetyAbort(f"signs need {limits.n} values")
    qd = [limits.speed_cap(i) * float(speed_scale) for i in range(limits.n)]
    dq_target = [float(signs[i]) * qd[i] for i in range(limits.n)]
    q_start = []
    for i in range(limits.n):
        lo, hi = limits.q_min[i] + margin, limits.q_max[i] - margin
        q_start.append(lo if signs[i] > 0 else hi)
    q0 = safety.read_initial_pose(arm)
    run_movej(arm, q_start, 0.3, "move to direct-drive start", on_live)
    safety.check_healthy(arm, "at direct-drive start")

    def _remaining(q_ref, dq, scale):
        best = float("inf")
        for i in range(limits.n):
            if dq[i] > 0:
                best = min(best, ((limits.q_max[i] - margin) - q_ref[i]) /
                           (dq[i] * scale) if scale > 0 else float("inf"))
            elif dq[i] < 0:
                best = min(best, (q_ref[i] - (limits.q_min[i] + margin)) /
                           (-dq[i] * scale) if scale > 0 else float("inf"))
        return best

    sampler = StateSampler(
        arm, on_live=(lambda d: on_live({"label": "direct drive", **d}))
        if on_live is not None else None)
    sampler.start()
    q_ref = np.asarray(q_start, dtype=float).copy()
    last = time.monotonic()
    t0 = last
    try:
        while True:
            if is_cancelled is not None and is_cancelled():
                break
            now = time.monotonic()
            dt = max(now - last, 1e-4)
            last = now
            t = now - t0
            scale = min(1.0, t / ramp) if ramp > 0 else 1.0
            if _remaining(q_ref, dq_target, scale) < stop_s or t > max_s:
                break
            q_ref = q_ref + np.asarray(dq_target) * scale * dt
            lo = np.asarray(limits.q_min) + margin
            hi = np.asarray(limits.q_max) - margin
            q_ref = np.minimum(np.maximum(q_ref, lo), hi)
            try:
                arm.move_js(q_ref.tolist(), (np.asarray(dq_target) * scale).tolist())
            except Exception as e:  # noqa: BLE001
                raise safety.SafetyAbort(f"move_js rejected: {e}") from e
            target_dt = 1.0 / 300.0
            spent = time.monotonic() - now
            if spent < target_dt:
                time.sleep(target_dt - spent)
    finally:
        rows = sampler.stop()
    safety.check_healthy(arm, "after direct drive")
    result = analyze("direct drive", rows, jacobian_fn(arm), fk_fn(arm))
    safety.restore(arm, q0)
    _ = pose
    return [result]
