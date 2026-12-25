"""Safety gates and shutdown helpers for TCP speed runs."""
from __future__ import annotations


class SafetyAbort(RuntimeError):
    """Raised when the arm is not in a state where measurement may continue."""


def read_state(arm, timeout: float = 1.0):
    state = arm.get_state(refresh=True, timeout=timeout).value
    if state is None:
        raise SafetyAbort("no status frame received")
    return state


def check_healthy(arm, tag: str) -> None:
    state = read_state(arm)
    if state.joint_fault:
        raise SafetyAbort(f"{tag}: joint fault latched (0x{state.joint_fault:X})")
    if getattr(state, "drop_hold_reason", 0):
        raise SafetyAbort(f"{tag}: drop-hold latched "
                          f"(reason={state.drop_hold_reason})")
    if not state.enabled:
        raise SafetyAbort(f"{tag}: arm is disabled")


def ensure_enabled(arm) -> None:
    state = read_state(arm)
    if state.enabled:
        return
    arm.enable()
    if not read_state(arm).enabled:
        raise SafetyAbort("enable failed")


def reset_governor(arm) -> None:
    """Set the global speed governor to 100% (0x21)."""
    arm.set_speed(100)


def status_rate_300hz(arm) -> bool:
    """Try to switch status frames to 300 Hz (0x28 item34). Returns success."""
    try:
        arm.set_ff_scalar(34, 0, 300.0)
        return True
    except Exception:
        return False


def read_initial_pose(arm) -> list[float]:
    return [j.q for j in read_state(arm).joints]


def max_coil_temp(arm) -> float:
    state = read_state(arm)
    return max((float(j.t_coil) for j in state.joints), default=0.0)


def restore(arm, q0, speed: float = 0.4) -> None:
    """Move back to ``q0`` and keep the arm enabled; never masks the original error."""
    try:
        state = read_state(arm)
        if state.enabled and q0 is not None:
            arm.movej(list(q0), speed=float(speed))
    except Exception:
        pass
