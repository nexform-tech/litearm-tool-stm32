"""Task-level orchestration for the TCP velocity page.

Functions here take the SDK ``Arm`` and return plain Python data so the GUI
worker can run them through ``SdkWorker.submit``.  All limits come from the
device via ``measure.read_device_limits``; nothing is hardcoded to 24V/48V.
"""
from __future__ import annotations

import time
from typing import Any, Callable, Optional

import numpy as np

from . import measure, safety, search
from .analysis import PeakResult, tcp_speed_jacobian


def _progress(progress: Optional[Callable[[dict], None]], payload: dict) -> None:
    if progress is None:
        return
    try:
        progress(payload)
    except Exception:  # noqa: BLE001 - UI callback failure must not abort motion
        pass


def _is_cancelled(cancel) -> bool:
    if cancel is None:
        return False
    if callable(cancel):
        return bool(cancel())
    return bool(getattr(cancel, "is_set", lambda: False)())


def prepare(arm) -> dict:
    return measure.prepare(arm)


def search_sync(arm, opts: dict, progress: Optional[Callable[[dict], None]] = None) -> dict:
    t0 = time.monotonic()
    limits = measure.read_device_limits(arm)
    _progress(progress, {"phase": "search", "kind": "sync",
                         "message": "searching synchronous PTP candidates"})
    cands = search.sync_search(
        limits.q_min, limits.q_max, limits.speed_limit,
        limits.acc_max, limits.jerk,
        top=int(opts.get("top", 5)),
        n_random=int(opts.get("n_random", 20000)),
        seed=int(opts.get("seed", 20261215)),
    )
    return {
        "kind": "sync",
        "candidates": cands,
        "limits": limits.as_dict(),
        "elapsed_s": time.monotonic() - t0,
    }


def search_optimal(arm, opts: dict, progress: Optional[Callable[[dict], None]] = None) -> dict:
    t0 = time.monotonic()
    limits = measure.read_device_limits(arm)
    _progress(progress, {"phase": "search", "kind": "optimal",
                         "message": "searching pose/sign candidates"})
    cands = search.search_optimal(
        limits.q_min, limits.q_max, limits.vel_max,
        n_random=int(opts.get("n_random", 20000)),
        top=int(opts.get("top", 5)),
        seed=int(opts.get("seed", 20261215)),
    )
    return {
        "kind": "optimal",
        "candidates": cands,
        "limits": limits.as_dict(),
        "elapsed_s": time.monotonic() - t0,
    }


def _make_live(arm, progress: Optional[Callable[[dict], None]]):
    jac = measure.jacobian_fn(arm)
    fk = measure.fk_fn(arm)
    last = {"t": None, "p": None, "max_tcp": 0.0}

    def on_live(sample: dict) -> None:
        if sample.get("done"):
            _progress(progress, {
                "phase": "sample_done",
                "label": sample.get("label", ""),
                "rows": sample.get("rows", 0),
                "max_temp": sample.get("max_temp", 0.0),
                "max_tcp": last["max_tcp"],
            })
            return
        q = sample.get("q") or []
        dq = sample.get("dq") or []
        t = float(sample.get("t", 0.0))
        try:
            v_jac = tcp_speed_jacobian(jac(q), dq)
            p = np.asarray(fk(q)[:3], dtype=float)
            if last["t"] is not None and t > last["t"]:
                v_fd = float(np.linalg.norm((p - last["p"]) / (t - last["t"])))
            else:
                v_fd = 0.0
            last["t"], last["p"] = t, p
            if v_jac > last["max_tcp"]:
                last["max_tcp"] = v_jac
        except Exception:  # noqa: BLE001 - live computation must not kill motion
            return
        _progress(progress, {
            "phase": "live",
            "label": sample.get("label", ""),
            "t": t,
            "v_jac": float(v_jac),
            "v_fd": float(v_fd),
            "q": list(q),
            "dq": list(dq),
            "temp": float(sample.get("temp", 0.0)),
            "max_tcp": float(last["max_tcp"]),
        })
    return on_live


def run_scenario(arm, payload: dict,
                 progress: Optional[Callable[[dict], None]] = None,
                 cancel=None) -> dict:
    """Run one measurement/stress scenario safely and return partial results on abort."""
    t0 = time.monotonic()
    scenario = str(payload.get("scenario", "axes"))
    speed = float(payload.get("speed", 0.3))
    results: list[PeakResult] = []
    message = ""
    aborted = False
    limits = None
    fk_err = float("nan")
    orig_q = None
    restore_pct = payload.get("restore_speed_percent")
    on_live = _make_live(arm, progress)
    try:
        limits = measure.read_device_limits(arm)
        orig_q = safety.read_initial_pose(arm)
        fk_err = measure.check_fk_match(arm, orig_q)
        safety.check_healthy(arm, "before test")
        safety.ensure_enabled(arm)
        safety.reset_governor(arm)
        safety.status_rate_300hz(arm)
        _progress(progress, {"phase": "start", "scenario": scenario,
                             "speed": speed, "limits": limits.as_dict(),
                             "fk_error_mm": fk_err})
        if scenario == "axes":
            axes = payload.get("axes") or list(range(limits.n))
            results = measure.axis_scan(
                arm, speed, axes, float(payload.get("travel", 0.8)),
                on_live=on_live, is_cancelled=lambda: _is_cancelled(cancel))
            if payload.get("extend") and not _is_cancelled(cancel):
                try:
                    results.append(measure.extend_horizontal(
                        arm, min(speed, 0.4), on_live=on_live))
                    results += measure.j1_swing(
                        arm, speed, on_live=on_live,
                        is_cancelled=lambda: _is_cancelled(cancel))
                except Exception as e:
                    if isinstance(e, safety.SafetyAbort):
                        raise
                    message = f"extend/j1_swing skipped: {e}"
        elif scenario == "combo":
            results = measure.combo_scan(
                arm, speed, on_live=on_live,
                is_cancelled=lambda: _is_cancelled(cancel))
        elif scenario == "random":
            results = measure.random_scan(
                arm, speed, n=int(payload.get("n", 8)),
                seed=int(payload.get("seed", 11)), on_live=on_live,
                is_cancelled=lambda: _is_cancelled(cancel))
        elif scenario == "verify":
            results = measure.verify_target(
                arm, payload.get("target") or [], payload.get("speeds") or [0.5, 1.0],
                on_live=on_live, is_cancelled=lambda: _is_cancelled(cancel))
        elif scenario == "sync_repeat":
            results = measure.repeat_sync_path(
                arm, payload.get("start") or [], payload.get("delta") or [],
                int(payload.get("repeat", 1)), speed,
                float(payload.get("pause", 0.4)),
                float(payload.get("temp_limit", 75.0)),
                on_live=on_live,
                on_progress=lambda d: _progress(progress, d),
                is_cancelled=lambda: _is_cancelled(cancel))
        elif scenario == "direct_drive":
            results = measure.direct_drive(
                arm, payload.get("pose") or [], payload.get("signs") or [],
                speed_scale=speed, ramp=float(payload.get("ramp", 0.3)),
                margin=float(payload.get("margin", 0.25)),
                max_s=float(payload.get("max_s", 2.0)),
                stop_s=float(payload.get("stop_s", 0.12)),
                on_live=on_live, is_cancelled=lambda: _is_cancelled(cancel))
        else:
            raise ValueError(f"unknown scenario: {scenario}")
    except safety.SafetyAbort as e:
        aborted = True
        message = str(e)
    finally:
        if orig_q is not None:
            try:
                safety.restore(arm, orig_q, speed=0.4)
            except Exception:
                pass
        if restore_pct is not None:
            try:
                arm.set_speed(restore_pct)
            except Exception:
                pass
    return {
        "scenario": scenario,
        "results": results,
        "limits": limits.as_dict() if limits else None,
        "fk_error_mm": fk_err,
        "aborted": aborted,
        "message": message,
        "elapsed_s": time.monotonic() - t0,
    }
