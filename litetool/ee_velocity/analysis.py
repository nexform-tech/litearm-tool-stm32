"""Pure peak-speed analysis. No hardware or ``litearm`` imports live here.

Callers provide the samples (times, joint positions, joint velocities) and two
callables:

* ``jacobian_fn(q) -> 6xN matrix``: world-aligned geometric Jacobian. Only the
  first three rows (linear part) are used.
* ``fk_fn(q) -> (x, y, z, ...)``: forward kinematics for the same frame.

Two independent estimates are produced for every run:

1. Jacobian method: ``|Jv(q) * dq|`` per sample.
2. FK finite difference: central difference of the FK position.

Agreement between the two is the primary data-quality check. They differ when
the sampling rate is too low, timestamps are duplicated, or the wrong FK frame
is used.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Iterable, Sequence

import numpy as np


@dataclass
class PeakResult:
    """Peak speeds and derived statistics for one captured motion."""

    label: str
    frames: int
    duration_s: float
    eff_hz: float
    dq_peak: list[float]
    tcp_jac_peak: float
    tcp_fd_peak: float
    q_peak: list[float] = field(default_factory=list)
    #: Full per-frame data: times, q matrix, dq matrix, jacobian speeds, fd speeds.
    times: np.ndarray | None = None
    q: np.ndarray | None = None
    dq: np.ndarray | None = None
    v_jac: np.ndarray | None = None
    v_fd: np.ndarray | None = None


def tcp_speed_jacobian(jacobian: Sequence[Sequence[float]],
                       dq: Sequence[float]) -> float:
    """Return the TCP linear speed ``|Jv * dq|`` for one sample.

    ``jacobian`` is 6xN (rows 0..2 are the linear part); ``dq`` is length N.
    """
    J = np.asarray(jacobian, dtype=float)
    v = np.asarray(dq, dtype=float)
    if J.ndim != 2 or J.shape[1] != v.shape[0]:
        raise ValueError(
            f"jacobian shape {J.shape} does not match dq length {v.shape[0]}")
    return float(np.linalg.norm(J[:3] @ v))


def _fk_speeds(times: np.ndarray,
               positions: np.ndarray) -> np.ndarray:
    """Central-difference speed from FK positions. Endpoints stay zero."""
    n = len(times)
    out = np.zeros(n, dtype=float)
    for i in range(1, n - 1):
        dt = times[i + 1] - times[i - 1]
        if dt > 0:
            out[i] = float(
                np.linalg.norm((positions[i + 1] - positions[i - 1]) / dt))
    return out


def analyze(label: str,
            rows: Iterable[tuple[float, Sequence[float], Sequence[float]]],
            jacobian_fn: Callable[[Sequence[float]], Sequence[Sequence[float]]],
            fk_fn: Callable[[Sequence[float]], Sequence[float]]) -> PeakResult:
    """Compute peak joint/TCP speeds from ``(t, q, dq)`` rows.

    Raises ``ValueError`` when there is nothing to analyze.
    """
    rows = list(rows)
    if not rows:
        raise ValueError(f"{label}: no samples captured")
    if len(rows) < 3:
        raise ValueError(f"{label}: need at least 3 samples, got {len(rows)}")

    t = np.asarray([r[0] for r in rows], dtype=float)
    q = np.asarray([r[1] for r in rows], dtype=float)
    dq = np.asarray([r[2] for r in rows], dtype=float)
    if t.shape[0] != q.shape[0] or q.shape != dq.shape:
        raise ValueError("times, positions and velocities must align")

    tt = t - t[0]
    duration = float(tt[-1])
    eff_hz = float((len(rows) - 1) / duration) if duration > 0 else 0.0

    v_jac = np.asarray([tcp_speed_jacobian(jacobian_fn(q[i]), dq[i])
                        for i in range(len(rows))], dtype=float)

    pos = np.asarray([np.asarray(fk_fn(q[i]), dtype=float)[:3]
                      for i in range(len(rows))], dtype=float)
    v_fd = _fk_speeds(tt, pos)

    i_peak = int(np.argmax(v_jac))
    return PeakResult(
        label=label,
        frames=len(rows),
        duration_s=duration,
        eff_hz=eff_hz,
        dq_peak=np.max(np.abs(dq), axis=0).tolist(),
        tcp_jac_peak=float(v_jac.max()),
        tcp_fd_peak=float(v_fd.max()),
        q_peak=q[i_peak].tolist(),
        times=tt, q=q, dq=dq, v_jac=v_jac, v_fd=v_fd,
    )


def summarize(results: Sequence[PeakResult]) -> str:
    """Human-readable summary suitable for a terminal or a report appendix."""
    lines = [f"{'run':28s} {'frames':>6s} {'dq peak (rad/s)':>28s} "
             f"{'tcp J':>8s} {'tcp FD':>8s}"]
    for r in results:
        dq = ", ".join(f"{v:.2f}" for v in r.dq_peak)
        lines.append(f"{r.label:28s} {r.frames:6d} {dq:>28s} "
                     f"{r.tcp_jac_peak:8.3f} {r.tcp_fd_peak:8.3f}")
    if results:
        best = max(results, key=lambda r: r.tcp_jac_peak)
        lines.append("")
        lines.append(f"max TCP speed: {best.tcp_jac_peak:.3f} m/s ({best.label}), "
                     f"FK-difference {best.tcp_fd_peak:.3f} m/s")
    return "\n".join(lines)


def write_csv(path, samples: Sequence[tuple[str, PeakResult]]) -> int:
    """Write long-form CSV: one row per sample, one block per run.

    Columns: label, t_s, q1..qN, dq1..dqN, tcp_speed_jac, tcp_speed_fd.
    Returns the number of data rows written.
    """
    import csv

    n = len(samples[0][1].dq_peak) if samples else 0
    header = ["label", "t_s"] + [f"q{i + 1}" for i in range(n)] + \
             [f"dq{i + 1}" for i in range(n)] + \
             ["tcp_speed_jac", "tcp_speed_fd"]
    written = 0
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        for label, r in samples:
            if r.times is None or r.q is None or r.dq is None:
                continue
            for i in range(len(r.times)):
                w.writerow([label, f"{r.times[i]:.6f}",
                            *[f"{x:.6f}" for x in r.q[i]],
                            *[f"{x:.6f}" for x in r.dq[i]],
                            f"{r.v_jac[i]:.6f}", f"{r.v_fd[i]:.6f}"])
                written += 1
    return written
