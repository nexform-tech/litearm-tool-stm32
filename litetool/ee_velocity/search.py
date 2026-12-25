"""Offline limits-aware searches for maximum TCP speed candidates.

Geometry constants come from the compiled URDF (``kin_model_data.h``); all
motion limits (q_min/q_max, speed_limit/vel_max, acc_max/jerk) are passed in
from the connected device by the caller.  No 24V/48V defaults live here.
"""
from __future__ import annotations

import itertools
import math
from typing import Sequence

import numpy as np

ORG_XYZ = np.array([
    [-2.23694604e-07, 7.53497322e-07, 0.13324993],
    [0.0, 0.0, 0.0],
    [0.0, -0.2995, 0.0],
    [0.038, 0.0, 0.0],
    [-0.038, -0.2225, 0.0],
    [0.0, 0.0, 0.0],
    [-0.074, 0.0, 0.0],
])
ORG_RPY = np.array([
    [0.0, 0.0, 1.57079265],
    [-1.57079633, 0.0, 0.0],
    [1.57079633, 0.0, 0.0],
    [-1.57079633, 0.0, 0.0],
    [1.57079633, 0.0, 0.0],
    [0.0, 1.57079633, 1.57079633],
    [1.57079633, 0.0, 0.0],
])
AXIS = np.array([
    [0, 0, 1], [0, 0, 1], [0, 0, 1], [0, 0, -1],
    [0, 0, 1], [0, 0, -1], [0, 0, -1],
], dtype=float)
EE_XYZ = np.array([-0.053749853, 6.97627774e-07, 1.77373939e-06])
EE_RPY = np.array([0.0, -1.5707881, -3.46291658e-06])


def _rpy_to_R(rpy):
    r, p, y = rpy
    Rx = np.array([[1, 0, 0], [0, math.cos(r), -math.sin(r)],
                   [0, math.sin(r), math.cos(r)]])
    Ry = np.array([[math.cos(p), 0, math.sin(p)], [0, 1, 0],
                   [-math.sin(p), 0, math.cos(p)]])
    Rz = np.array([[math.cos(y), -math.sin(y), 0],
                   [math.sin(y), math.cos(y), 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def _T(rpy, xyz):
    T = np.eye(4)
    T[:3, :3] = _rpy_to_R(rpy)
    T[:3, 3] = xyz
    return T


T_FIX = [_T(ORG_RPY[i], ORG_XYZ[i]) for i in range(7)]
T_TCP = _T(EE_RPY, EE_XYZ)


def _zrot(th, sign):
    c, s = math.cos(th), math.sin(th)
    T = np.eye(4)
    T[0, 0] = c
    T[0, 1] = -sign * s
    T[1, 0] = sign * s
    T[1, 1] = c
    return T


def chain(q):
    cur = np.eye(4)
    zs, pjs = [], []
    for i in range(7):
        tmp = cur @ T_FIX[i]
        zs.append(tmp[:3, :3] @ AXIS[i])
        pjs.append(tmp[:3, 3].copy())
        cur = tmp @ _zrot(q[i], 1 if AXIS[i][2] > 0 else -1)
    ee = cur @ T_TCP
    return ee[:3, 3], ee[:3, :3], zs, pjs


def jacobian_v(q):
    pos, _R, zs, pjs = chain(q)
    Jv = np.zeros((3, 7))
    for i in range(7):
        Jv[:, i] = np.cross(zs[i], pos - pjs[i])
    return Jv, pos


SIGNS = np.array(list(itertools.product([1.0, -1.0], repeat=7)))


def best_for_pose(q, qd):
    Jv, _pos = jacobian_v(q)
    A = Jv * np.asarray(qd, dtype=float)[None, :]
    vecs = (A[None, :, :] * SIGNS[:, None, :]).sum(axis=2)
    speeds = np.linalg.norm(vecs, axis=1)
    k = int(np.argmax(speeds))
    return float(speeds[k]), SIGNS[k], A


def search_optimal(q_min: Sequence[float], q_max: Sequence[float],
                   qd: Sequence[float], n_random: int = 20_000,
                   top: int = 5, seed: int = 20261215,
                   refine_rounds: int = 10) -> list[dict]:
    """Search pose/sign combinations maximizing predicted |Jv(q) * qd|."""
    qmin = np.asarray(q_min, dtype=float)
    qmax = np.asarray(q_max, dtype=float)
    qd = np.asarray(qd, dtype=float)
    if qmin.shape != (7,) or qmax.shape != (7,) or qd.shape != (7,):
        raise ValueError("q_min/q_max/qd need exactly 7 values")
    if np.any(qmax <= qmin):
        raise ValueError("q_max must be greater than q_min")
    rng = np.random.default_rng(seed)
    best = []
    for _ in range(max(0, int(n_random))):
        q = rng.uniform(qmin, qmax)
        s, sg, A = best_for_pose(q, qd)
        if len(best) < top or s > best[0][0]:
            best.append((s, q.copy(), sg.copy()))
            best.sort(key=lambda x: -x[0])
            best = best[:top]
    refined = []
    for s0, q0, sg0 in best:
        q = q0.copy()
        cur, sg, A = best_for_pose(q, qd)
        for rnd in range(refine_rounds):
            step = (qmax - qmin) / (4.0 * (2 ** rnd))
            improved = True
            while improved:
                improved = False
                for i in range(7):
                    for sign in (-1.0, 1.0):
                        qq = q.copy()
                        qq[i] = min(max(qq[i] + sign * step[i], qmin[i]), qmax[i])
                        s, sg2, A2 = best_for_pose(qq, qd)
                        if s > cur:
                            cur, q, sg, A = s, qq, sg2, A2
                            improved = True
        refined.append((cur, q, sg, A))
    refined.sort(key=lambda x: -x[0])
    out = []
    for cur, q, sg, A in refined:
        if any(np.max(np.abs(q - r["start"])) < 0.02 for r in out):
            continue
        out.append({
            "predicted": float(cur),
            "start": [float(x) for x in q],
            "signs": [int(x) for x in sg],
            "dq": [float(x) for x in sg * qd],
            "tcp": [float(x) for x in chain(q)[0]],
        })
    return out[:top]


def _sdot_profile(s: float, v_s: float, a_s: float) -> float:
    if a_s <= 0.0 or v_s <= 0.0:
        return 0.0
    s_acc = v_s * v_s / (2.0 * a_s)
    if s_acc < 0.5:
        if s <= s_acc:
            return math.sqrt(2.0 * a_s * s)
        if s >= 1.0 - s_acc:
            return math.sqrt(2.0 * a_s * (1.0 - s))
        return v_s
    if s <= 0.5:
        return math.sqrt(2.0 * a_s * s)
    return math.sqrt(2.0 * a_s * (1.0 - s))


def predict_sync(q0: np.ndarray, delta: np.ndarray, qd: np.ndarray,
                 acc: np.ndarray, jerk: np.ndarray | None = None):
    """Predict peak TCP speed along q0 + s*delta under live speed/acc limits."""
    travel = np.abs(delta)
    mask = travel > 1e-6
    if not np.any(mask):
        return 0.0, 0.0, np.zeros(7)
    v_s = float(np.min(qd[mask] / travel[mask]))
    a_s = float(np.min(acc[mask] / travel[mask]))
    best = 0.0
    best_s = 0.0
    for s in np.linspace(0.0, 1.0, 41):
        sd = _sdot_profile(float(s), v_s, a_s)
        if sd <= 0.0:
            continue
        q = q0 + s * delta
        Jv, _ = jacobian_v(q)
        v = sd * float(np.linalg.norm(Jv @ delta))
        if v > best:
            best, best_s = v, float(s)
    s_dot_at_half = _sdot_profile(0.5, v_s, a_s)
    _ = (jerk, best_s)
    return best, s_dot_at_half, s_dot_at_half * delta


def sync_search(q_min: Sequence[float], q_max: Sequence[float],
                qd: Sequence[float], acc: Sequence[float],
                jerk: Sequence[float], top: int = 5,
                n_random: int = 20_000, seed: int = 20261215,
                ratios: Sequence[float] = (0.6, 0.8, 1.0)) -> list[dict]:
    """Search synchronous-PTP paths using live q limits and speed/acc/jerk."""
    qmin = np.asarray(q_min, dtype=float)
    qmax = np.asarray(q_max, dtype=float)
    qd = np.asarray(qd, dtype=float)
    acc = np.asarray(acc, dtype=float)
    jerk = np.asarray(jerk, dtype=float)
    for name, arr in (("q_min", qmin), ("q_max", qmax), ("speed", qd),
                      ("acc", acc), ("jerk", jerk)):
        if arr.shape != (7,):
            raise ValueError(f"{name} needs exactly 7 values")
    if np.any(qmax <= qmin):
        raise ValueError("q_max must be greater than q_min")
    rng = np.random.default_rng(seed)
    travel_full = qmax - qmin
    best = []
    for _ in range(max(0, int(n_random))):
        q0 = rng.uniform(qmin, qmax)
        sign = rng.choice([-1.0, 1.0], size=7)
        ratio = rng.choice(ratios)
        delta = sign * travel_full * ratio
        q1 = q0 + delta
        if np.any(q1 < qmin) or np.any(q1 > qmax):
            continue
        if np.max(np.abs(delta)) < 0.8:
            continue
        sp, s_dot, qdot = predict_sync(q0, delta, qd, acc, jerk)
        if len(best) < top or sp > best[0][0]:
            best.append((sp, q0.copy(), delta.copy(), qdot.copy(), s_dot))
            best.sort(key=lambda x: -x[0])
            best = best[:top]
    out = []
    for sp, q0, delta, qdot, s_dot in best:
        out.append({
            "predicted": float(sp),
            "start": [float(x) for x in q0],
            "delta": [float(x) for x in delta],
            "qdot": [float(x) for x in qdot],
            "s_dot": float(s_dot),
        })
    return out
