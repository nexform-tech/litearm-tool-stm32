"""关节阻抗 / joint_follow（0x08 + 0x1E/0x1F/0x29）测试引擎。

对齐固件 ``litearm-stm32`` 1.18.0 的 opt-in 关节阻抗模式与
``tools/test_single_arm_impedance.py``，并提供比 bench 脚本更完整的测试模式：

* ``hold``  —— 原位弹性阻抗体验：所有关节目标固定在起始位姿，用手推拉观察
  Δq / τ / 相位；
* ``sweep`` —— 单关节往复受阻：余弦摆动，靠软限位自动选择方向/幅值，可手挡
  验证 CONTACT 限矩与 RECOVER 平滑回位；
* ``step``  —— 单关节阶跃响应：从起始位姿阶跃到目标并保持，再回原位，重复多轮；
  记录每轮稳态偏差、峰值偏差/力矩/速度。

在 SDK 所有者线程按固定频率（20..50 Hz，固件 0x08 看门狗 0.1 s）连续发送
``arm.joint_follow(q, dq, kp, kd)``，轮询 0x29 相位与状态帧 flags bit14/15，
记录逐关节峰值/RMS 误差、峰值力矩/速度、相位计数、环路间隔最大缺口与时序样本；
结束/取消/异常时用 ``movej`` 到当前实测位姿保持（不自动失能、不回零）。
"""
from __future__ import annotations

import math
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from litetool import i18n
from litetool import impedance_io as IO

DOF = IO.NJOINTS

MODE_HOLD = "hold"
MODE_SWEEP = "sweep"
MODE_STEP = "step"
MODES = (MODE_HOLD, MODE_SWEEP, MODE_STEP)

GAIN_FIRMWARE = "firmware"
GAIN_LOW = "low"
GAIN_TELEOP = "teleop"
GAIN_CUSTOM = "custom"
GAIN_MODES = (GAIN_FIRMWARE, GAIN_LOW, GAIN_TELEOP, GAIN_CUSTOM)

#: 与 firmware/tools/test_single_arm_impedance.py 同源的默认增益
LOW_KP = [25.0, 25.0, 25.0, 25.0, 10.0, 10.0, 10.0]
LOW_KD = [1.8, 1.8, 1.8, 1.8, 0.5, 0.5, 0.5]
TELEOP_KP = IO.DEFAULT_KP
TELEOP_KD = IO.DEFAULT_KD

MIN_LOOP_HZ = 20.0
MAX_LOOP_HZ = 50.0
MIN_STEP_AMP = 0.01
SWEEP_LIMIT_MARGIN = 0.03
SWEEP_CLAMP_MARGIN = 0.005
STEP_LIMIT_MARGIN = 0.02
PHASE_POLL_INTERVAL_S = 0.10
PROGRESS_INTERVAL_S = 0.10
MAX_SAMPLES = 50000
HOLD_SPEED = 0.1
WATCHDOG_GAP_WARN_S = 0.09
GRAVITY_NORM_MIN = 8.0
GRAVITY_NORM_MAX = 11.5
GRAVITY_SCALAR_ITEM = 6


class ImpedanceError(RuntimeError):
    """阻抗测试过程错误（前置检查/状态/通信/固件拒绝）。"""


class ImpedanceCancelled(ImpedanceError):
    """用户取消阻抗测试。"""


@dataclass
class ImpedanceParams:
    """阻抗测试参数。"""

    mode: str = MODE_HOLD
    duration_s: float = 0.0            # hold/sweep 有效：0 = 持续到停止
    loop_hz: float = 50.0
    gain_mode: str = GAIN_FIRMWARE
    custom_kp: List[float] = field(default_factory=lambda: list(TELEOP_KP))
    custom_kd: List[float] = field(default_factory=lambda: list(TELEOP_KD))
    joint: int = 3                     # 1-based，sweep/step 用
    sweep_amp: float = 0.35
    sweep_freq: float = 0.30
    step_amp: float = 0.20
    step_hold_s: float = 2.0
    step_cycles: int = 1
    record: bool = True
    sample_hz: float = 20.0
    log_every_s: float = 30.0

    def validate(self) -> None:
        if self.mode not in MODES:
            raise ValueError(i18n.tr("测试模式非法：{mode}", mode=self.mode))
        if not math.isfinite(float(self.loop_hz)) \
                or not (MIN_LOOP_HZ <= float(self.loop_hz) <= MAX_LOOP_HZ):
            raise ValueError(i18n.tr(
                "下发频率须在 {lo:g}..{hi:g} Hz（固件 0x08 看门狗 0.1 s）",
                lo=MIN_LOOP_HZ, hi=MAX_LOOP_HZ))
        if not math.isfinite(float(self.duration_s)) \
                or float(self.duration_s) < 0.0:
            raise ValueError(i18n.tr("持续时间须为有限非负数（0=持续到停止）"))
        if self.gain_mode not in GAIN_MODES:
            raise ValueError(i18n.tr("增益来源非法：{mode}", mode=self.gain_mode))
        if self.gain_mode == GAIN_CUSTOM:
            for name, vec, hi in (("kp", self.custom_kp, IO.KP_MAX),
                                  ("kd", self.custom_kd, IO.KD_MAX)):
                if len(vec) != DOF:
                    raise ValueError(i18n.tr("{name} 须为 {n} 个数",
                                             name=name, n=DOF))
                if any(not math.isfinite(float(v))
                       or not (0.0 <= float(v) <= hi) for v in vec):
                    raise ValueError(i18n.tr(
                        "{name} 须在 0..{hi:g} 内", name=name, hi=hi))
        if not (1 <= int(self.joint) <= DOF):
            raise ValueError(i18n.tr("测试关节须在 1..{n}", n=DOF))
        if self.mode == MODE_SWEEP:
            if not math.isfinite(float(self.sweep_amp)) \
                    or not (0.01 <= float(self.sweep_amp) <= 1.0):
                raise ValueError(i18n.tr("摆动幅度须在 0.01..1.0 rad"))
            if not math.isfinite(float(self.sweep_freq)) \
                    or not (0.01 <= float(self.sweep_freq) <= 5.0):
                raise ValueError(i18n.tr("摆动频率须在 0.01..5.0 Hz"))
        if self.mode == MODE_STEP:
            if not math.isfinite(float(self.step_amp)) \
                    or not (0.005 <= float(self.step_amp) <= 1.0):
                raise ValueError(i18n.tr("阶跃幅度须在 0.005..1.0 rad"))
            if not math.isfinite(float(self.step_hold_s)) \
                    or not (0.1 <= float(self.step_hold_s) <= 60.0):
                raise ValueError(i18n.tr("阶跃保持时间须在 0.1..60.0 s"))
            if not (1 <= int(self.step_cycles) <= 100):
                raise ValueError(i18n.tr("阶跃轮数须在 1..100"))
        if not math.isfinite(float(self.sample_hz)) or float(self.sample_hz) <= 0:
            raise ValueError(i18n.tr("记录采样率须 > 0"))
        if not math.isfinite(float(self.log_every_s)) \
                or float(self.log_every_s) <= 0.0:
            raise ValueError(i18n.tr("日志间隔须 > 0 s"))


def resolve_gains(params: ImpedanceParams) -> Tuple[List[float], List[float]]:
    """返回实际下发的 (kp, kd)；firmware 模式用 -1 哨兵（固件 0x1E 配置）。"""
    if params.gain_mode == GAIN_FIRMWARE:
        return [-1.0] * DOF, [-1.0] * DOF
    if params.gain_mode == GAIN_LOW:
        return list(LOW_KP), list(LOW_KD)
    if params.gain_mode == GAIN_TELEOP:
        return list(TELEOP_KP), list(TELEOP_KD)
    return [float(v) for v in params.custom_kp], [float(v) for v in params.custom_kd]


def _state_now(arm: Any) -> Any:
    msg = arm.get_state(refresh=False)
    st = getattr(msg, "value", msg)
    if st is None:
        raise ImpedanceError(i18n.tr("状态帧不可用"))
    return st


def _joints(st: Any) -> List[Any]:
    joints = getattr(st, "joints", []) or []
    if len(joints) < DOF:
        raise ImpedanceError(i18n.tr("状态帧关节数不足 {n}", n=DOF))
    return list(joints[:DOF])


def _q_dq_tau(st: Any) -> Tuple[List[float], List[float], List[float]]:
    joints = _joints(st)
    return (
        [float(getattr(j, "q", 0.0) or 0.0) for j in joints],
        [float(getattr(j, "dq", 0.0) or 0.0) for j in joints],
        [float(getattr(j, "tau", 0.0) or 0.0) for j in joints],
    )


def check_robot_state(st: Any) -> None:
    mode = getattr(st, "mode_name", "")
    if mode == "EMERGENCY":
        raise ImpedanceError(i18n.tr("机械臂处于 EMERGENCY 锁存，阻抗测试中止"))
    if mode == "ZERO_G":
        raise ImpedanceError(i18n.tr("零重力模式下不可进行阻抗测试"))
    jf = int(getattr(st, "joint_fault", 0) or 0)
    if jf or bool(getattr(st, "faulted", False)):
        flags = int(getattr(st, "flags", 0) or 0)
        raise ImpedanceError(i18n.tr(
            "阻抗测试中止：机械臂故障（joint_fault=0x{f:04X}，flags=0x{flags:04X}）",
            f=jf, flags=flags))
    if not bool(getattr(st, "enabled", False)):
        raise ImpedanceError(i18n.tr("机械臂未使能，阻抗测试中止"))


def _check_gravity(arm: Any) -> None:
    get_ff = getattr(arm, "get_ff_scalar", None)
    if not callable(get_ff):
        raise ImpedanceError(i18n.tr("当前 SDK 不支持读取重力向量"))
    try:
        vals = []
        for sub in range(3):
            raw = get_ff(GRAVITY_SCALAR_ITEM, sub, timeout=0.5)
            vals.append(float(getattr(raw, "value", raw)))
    except Exception as e:  # noqa: BLE001
        raise ImpedanceError(i18n.tr("读取重力向量失败：{err}", err=e)) from e
    if any(not math.isfinite(v) for v in vals):
        raise ImpedanceError(i18n.tr("重力向量含 NaN/Inf"))
    norm = math.sqrt(sum(v * v for v in vals))
    if not (GRAVITY_NORM_MIN <= norm <= GRAVITY_NORM_MAX):
        raise ImpedanceError(i18n.tr(
            "重力向量模长 {norm:.3f} m/s² 异常（应在 {lo:g}..{hi:g}），"
            "请先到安装方向页检查 gravity 配置",
            norm=norm, lo=GRAVITY_NORM_MIN, hi=GRAVITY_NORM_MAX))


def _read_limits(arm: Any) -> List[Dict[str, float]]:
    params = getattr(arm, "params", None)
    getter = getattr(params, "all_joint_params", None)
    if not callable(getter):
        raise ImpedanceError(i18n.tr("当前 SDK 不支持读取关节参数"))
    try:
        jps = getter()
    except Exception as e:  # noqa: BLE001
        raise ImpedanceError(i18n.tr("读取关节参数失败：{err}", err=e)) from e
    if len(jps) < DOF:
        raise ImpedanceError(i18n.tr("无法读取 {n} 个关节参数", n=DOF))
    out = []
    for i in range(DOF):
        lo = float(jps[i].q_min)
        hi = float(jps[i].q_max)
        if not (math.isfinite(lo) and math.isfinite(hi) and lo < hi):
            raise ImpedanceError(i18n.tr("J{axis} 软限位非法", axis=i + 1))
        out.append({"q_min": lo, "q_max": hi})
    return out


def sweep_setup(q0: Sequence[float], limits: Sequence[Dict[str, float]],
                joint_index: int, amp: float) -> Dict[str, Any]:
    """按 bench 脚本规则确定摆动样式/幅值（靠限位自动换偏置）。"""
    i = int(joint_index)
    q = float(q0[i])
    lo = float(limits[i]["q_min"])
    hi = float(limits[i]["q_max"])
    if not (lo + SWEEP_CLAMP_MARGIN <= q <= hi - SWEEP_CLAMP_MARGIN):
        raise ValueError(i18n.tr(
            "J{axis} 当前角 {q:.3f} 超出可用范围 [{lo:.3f}, {hi:.3f}]",
            axis=i + 1, q=q, lo=lo + SWEEP_CLAMP_MARGIN,
            hi=hi - SWEEP_CLAMP_MARGIN))
    safe_lo = lo + SWEEP_LIMIT_MARGIN
    safe_hi = hi - SWEEP_LIMIT_MARGIN
    if not (safe_lo < safe_hi):
        raise ValueError(i18n.tr("J{axis} 软限位范围太小，无法摆动", axis=i + 1))
    amp_in = float(amp)
    if q + amp_in > safe_hi and q - amp_in >= safe_lo:
        style = "neg_cos"
        amp_used = min(amp_in, 0.5 * (q - safe_lo))
    elif q - amp_in < safe_lo and q + amp_in <= safe_hi:
        style = "pos_cos"
        amp_used = min(amp_in, 0.5 * (safe_hi - q))
    else:
        style = "sym_sin"
        amp_used = amp_in
    if amp_used < 0.005:
        raise ValueError(i18n.tr(
            "J{axis} 可用摆动幅值不足（{amp:.4f} rad）", axis=i + 1,
            amp=amp_used))
    return {
        "joint": i, "q0": q, "q_min": lo, "q_max": hi,
        "style": style, "amp": float(amp_used),
    }


def sweep_target(setup: Dict[str, Any], elapsed: float,
                 freq: float) -> Tuple[float, float]:
    """给定时间返回被摆动关节的 (q_target, dq_ref)。"""
    omega = 2.0 * math.pi * float(freq)
    q0 = float(setup["q0"])
    amp = float(setup["amp"])
    style = setup["style"]
    if style == "neg_cos":
        q = q0 - amp * (1.0 - math.cos(omega * elapsed))
        dq = -amp * omega * math.sin(omega * elapsed)
    elif style == "pos_cos":
        q = q0 + amp * (1.0 - math.cos(omega * elapsed))
        dq = amp * omega * math.sin(omega * elapsed)
    else:
        q = q0 + amp * math.sin(omega * elapsed)
        dq = amp * omega * math.cos(omega * elapsed)
    lo = float(setup["q_min"]) + SWEEP_CLAMP_MARGIN
    hi = float(setup["q_max"]) - SWEEP_CLAMP_MARGIN
    if q >= hi:
        q = hi
        if dq > 0.0:
            dq = 0.0
    elif q <= lo:
        q = lo
        if dq < 0.0:
            dq = 0.0
    return q, dq


def step_setup(q0: Sequence[float], limits: Sequence[Dict[str, float]],
               joint_index: int, amp: float) -> Dict[str, Any]:
    """确定阶跃方向与幅值（正向优先，靠限位自动反向/收窄）。"""
    i = int(joint_index)
    q = float(q0[i])
    lo = float(limits[i]["q_min"])
    hi = float(limits[i]["q_max"])
    amp_in = float(amp)
    avail_pos = hi - STEP_LIMIT_MARGIN - q
    avail_neg = q - (lo + STEP_LIMIT_MARGIN)
    if avail_pos >= amp_in:
        direction, used = 1.0, amp_in
    elif avail_neg >= amp_in:
        direction, used = -1.0, amp_in
    else:
        if max(avail_pos, avail_neg) < MIN_STEP_AMP:
            raise ValueError(i18n.tr(
                "J{axis} 可用行程不足（+{pos:.3f}/-{neg:.3f} rad），无法阶跃",
                axis=i + 1, pos=max(0.0, avail_pos), neg=max(0.0, avail_neg)))
        if avail_pos >= avail_neg:
            direction, used = 1.0, max(MIN_STEP_AMP, avail_pos)
        else:
            direction, used = -1.0, max(MIN_STEP_AMP, avail_neg)
    return {
        "joint": i, "q0": q, "q_min": lo, "q_max": hi,
        "direction": direction, "amp": float(used),
        "target": q + direction * float(used),
    }


class ImpedanceRunner:
    """在 SDK 所有者线程跑阻抗测试；progress 回调可跨线程发射 Qt 信号。"""

    def __init__(self, params: ImpedanceParams,
                 progress: Optional[Callable[[Dict[str, Any]], None]] = None,
                 cancel_event: Optional[threading.Event] = None):
        self.params = params
        self._progress = progress or (lambda _info: None)
        self._cancel = cancel_event or threading.Event()
        self._last_error: Optional[str] = None
        self.last_state: Optional[IO.JointFollowState] = None

    def cancel(self) -> None:
        self._cancel.set()

    @property
    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def _emit(self, kind: str, **info: Any) -> None:
        try:
            self._progress({"type": kind, **info})
        except Exception:  # noqa: BLE001 - 进度回调失败不能中断测试
            pass

    def _check_cancel(self) -> None:
        if self._cancel.is_set():
            raise ImpedanceCancelled(i18n.tr("用户取消阻抗测试"))

    def _safe_hold(self, arm: Any) -> Optional[str]:
        """停止 0x08 流并用 movej 到当前实测位保持；返回失败说明或 None。"""
        try:
            st = _state_now(arm)
            if not (bool(getattr(st, "enabled", False))
                    and int(getattr(st, "joint_fault", 0) or 0) == 0
                    and getattr(st, "mode_name", "") not in ("EMERGENCY", "ZERO_G")):
                return None
            q, _dq, _tau = _q_dq_tau(st)
            arm.movej(q, speed=HOLD_SPEED)
            return None
        except Exception as exc:  # noqa: BLE001
            return f"{type(exc).__name__}: {exc}"

    def _poll_phase(self, arm: Any) -> Tuple[Optional[IO.JointFollowState], Optional[str]]:
        try:
            jst = IO.get_joint_follow_state(arm, timeout=0.4)
            self.last_state = jst
            return jst, None
        except Exception as exc:  # noqa: BLE001
            return None, f"{type(exc).__name__}: {exc}"

    def run(self, arm: Any) -> Dict[str, Any]:
        p = self.params
        p.validate()
        st = _state_now(arm)
        check_robot_state(st)
        q0, _dq0, _tau0 = _q_dq_tau(st)
        _check_gravity(arm)
        limits = _read_limits(arm)
        jf_state = IO.get_joint_follow_state(arm, timeout=0.6)
        self.last_state = jf_state
        if not jf_state.opt_in:
            raise ImpedanceError(i18n.tr(
                "阻抗未启用（opt-in=false）：请先在配置区写入 0x1E 启用固件内建关节阻抗"))
        jf_cfg = IO.get_impedance_config(arm, timeout=0.6)
        kp_vec, kd_vec = resolve_gains(p)
        gain_label = {
            GAIN_FIRMWARE: i18n.tr("固件 0x1E 配置（K/B=-1 哨兵）"),
            GAIN_LOW: i18n.tr("低增益（25/1.8，腕部 10/0.5）"),
            GAIN_TELEOP: i18n.tr("双臂遥操增益（200/3，腕部 80/1.5）"),
            GAIN_CUSTOM: i18n.tr("自定义"),
        }[p.gain_mode]
        joint_idx = int(p.joint) - 1
        setup: Dict[str, Any] = {}
        if p.mode == MODE_SWEEP:
            try:
                setup = sweep_setup(q0, limits, joint_idx, p.sweep_amp)
            except ValueError as e:
                raise ImpedanceError(str(e)) from e
            peak_dq = abs(float(setup["amp"])) * 2.0 * math.pi * float(p.sweep_freq)
            v_lim = float(jf_cfg.vel_max[joint_idx])
            if peak_dq > v_lim + 1e-9:
                raise ImpedanceError(i18n.tr(
                    "J{axis} 摆动峰值速度 {v:.3f} rad/s 超过该轴 vel_max {lim:.3f} rad/s",
                    axis=joint_idx + 1, v=peak_dq, lim=v_lim))
            mode_desc = i18n.tr("J{axis} 往复受阻", axis=joint_idx + 1)
        elif p.mode == MODE_STEP:
            try:
                setup = step_setup(q0, limits, joint_idx, p.step_amp)
            except ValueError as e:
                raise ImpedanceError(str(e)) from e
            mode_desc = i18n.tr("J{axis} 阶跃响应", axis=joint_idx + 1)
        else:
            mode_desc = i18n.tr("原位弹性阻抗体验")
        total_step_s = (float(p.step_cycles) * 2.0 * float(p.step_hold_s)
                        if p.mode == MODE_STEP else 0.0)

        plan_info: Dict[str, Any] = {
            "mode": p.mode, "joint": joint_idx + 1,
            "loop_hz": float(p.loop_hz), "duration_s": float(p.duration_s),
            "gain_mode": p.gain_mode, "gain_label": gain_label,
            "kp": list(kp_vec), "kd": list(kd_vec),
            "opt_in": bool(jf_state.opt_in),
            "initial_q": list(q0),
        }
        if p.mode == MODE_SWEEP:
            plan_info.update(sweep_style=setup["style"],
                             sweep_amp=float(setup["amp"]),
                             sweep_freq=float(p.sweep_freq))
        elif p.mode == MODE_STEP:
            plan_info.update(step_amp=float(setup["amp"]),
                             step_hold_s=float(p.step_hold_s),
                             step_cycles=int(p.step_cycles),
                             step_direction=float(setup["direction"]),
                             step_target=float(setup["target"]))
        self._emit("plan", **plan_info)
        self._emit("log", level="INFO", message=i18n.tr(
            "阻抗测试开始：{mode} · 增益 {gain} · 下发 {hz:g} Hz · {limit}",
            mode=mode_desc, gain=gain_label, hz=float(p.loop_hz),
            limit=(i18n.tr("{cycles} 轮 × 保持 {hold:g}s",
                           cycles=int(p.step_cycles),
                           hold=float(p.step_hold_s))
                   if p.mode == MODE_STEP else
                   (i18n.tr("持续 {dur:g}s", dur=float(p.duration_s))
                    if p.duration_s > 0 else i18n.tr("持续到停止")))))
        if p.mode == MODE_SWEEP and abs(float(setup["amp"]) - float(p.sweep_amp)) > 1e-9:
            self._emit("log", level="WARN", message=i18n.tr(
                "J{axis} 受软限位限制，摆动幅值 {amp:.3f} rad（请求 {req:.3f} rad）",
                axis=joint_idx + 1, amp=float(setup["amp"]),
                req=float(p.sweep_amp)))
        if p.mode == MODE_STEP and abs(float(setup["amp"]) - float(p.step_amp)) > 1e-9:
            self._emit("log", level="WARN", message=i18n.tr(
                "J{axis} 受软限位限制，阶跃幅值 {amp:.3f} rad（请求 {req:.3f} rad）",
                axis=joint_idx + 1, amp=float(setup["amp"]),
                req=float(p.step_amp)))

        # 统计量
        peak_abs_err = [0.0] * DOF
        peak_err_pos = [0.0] * DOF
        peak_err_neg = [0.0] * DOF
        peak_abs_dq = [0.0] * DOF
        peak_abs_tau = [0.0] * DOF
        sum_sq_err = [0.0] * DOF
        samples_n = 0
        phase_counts = [[0, 0, 0] for _ in range(DOF)]
        phase_polls = 0
        active_polls = 0
        inactive_polls = 0
        inactive_streak = 0
        inactive_warned = False
        phase_poll_errors = 0
        contact_mask_union = 0
        recover_mask_union = 0
        jf_active_ticks = 0
        jf_protecting_ticks = 0
        total_ticks = 0
        sends = 0
        max_loop_gap = 0.0
        watchdog_gaps = 0
        gap_warned = False
        last_send_t: Optional[float] = None
        recorded: List[Dict[str, Any]] = []
        samples_truncated = False
        step_records: List[Dict[str, Any]] = []
        step_cur: Optional[Dict[str, Any]] = None
        step_prev_cycle: Optional[int] = None
        last_jst: Optional[IO.JointFollowState] = jf_state
        last_poll_t = -1e9
        next_progress = -1e9
        next_sample = -1e9
        next_log = float(p.log_every_s)
        t0 = time.monotonic()
        next_tick = t0
        final_q: List[float] = list(q0)
        elapsed = 0.0

        try:
            self._emit("phase", name="stream")
            while True:
                self._check_cancel()
                now = time.monotonic()
                elapsed = now - t0
                if p.mode == MODE_STEP:
                    if elapsed >= total_step_s:
                        break
                elif p.duration_s > 0.0 and elapsed >= float(p.duration_s):
                    break
                q_cmd = list(q0)
                dq_cmd = [0.0] * DOF
                cycle_idx = -1
                in_step = False
                if p.mode == MODE_SWEEP:
                    qs, dqs = sweep_target(setup, elapsed, p.sweep_freq)
                    q_cmd[joint_idx] = qs
                    dq_cmd[joint_idx] = dqs
                elif p.mode == MODE_STEP:
                    cycle_len = 2.0 * float(p.step_hold_s)
                    cycle_idx = int(elapsed // cycle_len)
                    within = elapsed - cycle_idx * cycle_len
                    in_step = within < float(p.step_hold_s)
                    q_cmd[joint_idx] = float(setup["target"]) \
                        if in_step else float(setup["q0"])
                send_t = time.monotonic()
                if last_send_t is not None:
                    gap = send_t - last_send_t
                    if gap > max_loop_gap:
                        max_loop_gap = gap
                    if gap > WATCHDOG_GAP_WARN_S:
                        watchdog_gaps += 1
                        if not gap_warned:
                            gap_warned = True
                            self._emit("log", level="WARN", message=i18n.tr(
                                "0x08 下发间隔 {gap:.3f}s 超过看门狗余量（0.1 s），"
                                "固件可能已进入 fail-soft 持位", gap=gap))
                last_send_t = send_t
                arm.joint_follow(q_cmd, dq_cmd, kp_vec, kd_vec)
                sends += 1
                st_now = _state_now(arm)
                check_robot_state(st_now)
                q_act, dq_act, tau_act = _q_dq_tau(st_now)
                final_q = q_act
                total_ticks += 1
                fsum = IO.flags_summary(getattr(st_now, "flags", 0))
                if fsum["jf_active"]:
                    jf_active_ticks += 1
                if fsum["jf_protecting"]:
                    jf_protecting_ticks += 1
                for i in range(DOF):
                    err = q_cmd[i] - q_act[i]
                    aerr = abs(err)
                    if aerr > peak_abs_err[i]:
                        peak_abs_err[i] = aerr
                    if err > peak_err_pos[i]:
                        peak_err_pos[i] = err
                    if err < peak_err_neg[i]:
                        peak_err_neg[i] = err
                    if abs(dq_act[i]) > peak_abs_dq[i]:
                        peak_abs_dq[i] = abs(dq_act[i])
                    if abs(tau_act[i]) > peak_abs_tau[i]:
                        peak_abs_tau[i] = abs(tau_act[i])
                    sum_sq_err[i] += err * err
                samples_n += 1
                if p.mode == MODE_STEP:
                    if step_cur is None or cycle_idx != step_prev_cycle:
                        if step_cur is not None:
                            step_records.append(step_cur)
                        step_cur = {
                            "cycle": int(cycle_idx) + 1,
                            "step_target": float(setup["target"]),
                            "step_end_q": None, "home_end_q": None,
                        }
                        step_prev_cycle = cycle_idx
                    if in_step:
                        step_cur["step_end_q"] = float(q_act[joint_idx])
                    else:
                        step_cur["home_end_q"] = float(q_act[joint_idx])
                now2 = time.monotonic()
                if now2 >= next_progress:
                    next_progress = now2 + PROGRESS_INTERVAL_S
                    self._emit(
                        "tick", elapsed=now2 - t0, mode=p.mode,
                        target_q=[round(v, 5) for v in q_cmd],
                        q=[round(v, 5) for v in q_act],
                        dq=[round(v, 4) for v in dq_act],
                        tau=[round(v, 3) for v in tau_act],
                        jf_active=fsum["jf_active"],
                        jf_protecting=fsum["jf_protecting"],
                        phases=list(last_jst.phase) if last_jst else [0] * DOF,
                        opt_in=bool(last_jst.opt_in) if last_jst else True,
                        state_active=bool(last_jst.active) if last_jst else False,
                        contact_mask=int(last_jst.contact_mask) if last_jst else 0,
                        recover_mask=int(last_jst.recover_mask) if last_jst else 0,
                        peak_err=[round(v, 5) for v in peak_abs_err],
                        peak_tau=[round(v, 3) for v in peak_abs_tau])
                if now2 - last_poll_t >= PHASE_POLL_INTERVAL_S:
                    last_poll_t = now2
                    phase_polls += 1
                    jst, perr = self._poll_phase(arm)
                    if jst is not None:
                        last_jst = jst
                        if jst.active:
                            active_polls += 1
                            inactive_streak = 0
                            contact_mask_union |= jst.contact_mask
                            recover_mask_union |= jst.recover_mask
                            for i in range(DOF):
                                ph = int(jst.phase[i])
                                if 0 <= ph < 3:
                                    phase_counts[i][ph] += 1
                        else:
                            inactive_polls += 1
                            inactive_streak += 1
                            if inactive_streak >= 3 and not inactive_warned:
                                inactive_warned = True
                                self._emit("log", level="WARN", message=i18n.tr(
                                    "0x29 连续报告 active=false：0x08 阻抗会话"
                                    "可能已中断（看门狗或状态切换）"))
                    else:
                        phase_poll_errors += 1
                        if perr and perr != self._last_error:
                            self._last_error = perr
                            self._emit("log", level="WARN", message=i18n.tr(
                                "读取关节跟随状态 0x29 失败：{err}", err=perr))
                if p.record and now2 - t0 >= next_sample:
                    next_sample = (now2 - t0) + 1.0 / float(p.sample_hz)
                    if len(recorded) < MAX_SAMPLES:
                        recorded.append({
                            "t": round(now2 - t0, 4),
                            "q_cmd": [round(v, 6) for v in q_cmd],
                            "q": [round(v, 6) for v in q_act],
                            "dq": [round(v, 4) for v in dq_act],
                            "tau": [round(v, 3) for v in tau_act],
                            "jf_active": bool(fsum["jf_active"]),
                            "jf_protecting": bool(fsum["jf_protecting"]),
                            "state_active": bool(last_jst.active)
                            if last_jst else False,
                            "contact_mask": int(last_jst.contact_mask)
                            if last_jst else 0,
                            "recover_mask": int(last_jst.recover_mask)
                            if last_jst else 0,
                            "phase": list(last_jst.phase) if last_jst
                            else [0] * DOF,
                        })
                    elif not samples_truncated:
                        samples_truncated = True
                        self._emit("log", level="WARN", message=i18n.tr(
                            "时序样本达到上限 {n}，后续不再记录", n=MAX_SAMPLES))
                if now2 - t0 >= next_log:
                    next_log += float(p.log_every_s)
                    self._emit("log", level="INFO", message=i18n.tr(
                        "阻抗测试进行中：{mode} {elapsed:.0f}s，最大偏差 "
                        "{err:.4f} rad，峰值力矩 {tau:.2f} Nm",
                        mode=mode_desc, elapsed=now2 - t0,
                        err=max(peak_abs_err, default=0.0),
                        tau=max(peak_abs_tau, default=0.0)))
                next_tick += 1.0 / float(p.loop_hz)
                delay = next_tick - time.monotonic()
                if delay > 0.0:
                    if self._cancel.wait(delay):
                        self._check_cancel()
                else:
                    next_tick = time.monotonic()
            elapsed = time.monotonic() - t0
            self._check_cancel()
            if step_cur is not None:
                step_records.append(step_cur)
                step_cur = None
        except BaseException:
            self._emit("phase", name="cleanup")
            hold_err = self._safe_hold(arm)
            if hold_err:
                self._emit("log", level="WARN", message=i18n.tr(
                    "停止保持 movej 失败（{err}）；请确认机械臂状态",
                    err=hold_err))
            raise
        self._emit("phase", name="hold")
        check_robot_state(_state_now(arm))
        hold_err = self._safe_hold(arm)
        if hold_err:
            raise ImpedanceError(i18n.tr(
                "测试结束保持当前位姿失败：{err}；请立即确认机械臂状态",
                err=hold_err))

        if step_records:
            for rec in step_records:
                step_act = rec.get("step_end_q")
                home_act = rec.get("home_end_q")
                rec["step_end_err"] = (
                    round(abs(float(setup["target"]) - float(step_act)), 5)
                    if step_act is not None else None)
                rec["home_end_err"] = (
                    round(abs(float(setup["q0"]) - float(home_act)), 5)
                    if home_act is not None else None)
                rec["step_end_q"] = (round(float(step_act), 5)
                                     if step_act is not None else None)
                rec["home_end_q"] = (round(float(home_act), 5)
                                     if home_act is not None else None)

        actual_hz = sends / elapsed if elapsed > 1e-9 else 0.0
        metrics_joints = []
        for i in range(DOF):
            n = max(1, samples_n)
            metrics_joints.append({
                "joint": i + 1,
                "peak_abs_err": round(peak_abs_err[i], 5),
                "peak_err_pos": round(peak_err_pos[i], 5),
                "peak_err_neg": round(peak_err_neg[i], 5),
                "peak_abs_dq": round(peak_abs_dq[i], 4),
                "peak_abs_tau": round(peak_abs_tau[i], 3),
                "rms_err": round(math.sqrt(sum_sq_err[i] / n), 5),
            })
        result: Dict[str, Any] = {
            "mode": p.mode,
            "joint": joint_idx + 1,
            "duration_s": round(float(elapsed), 2),
            "loop_hz": float(p.loop_hz),
            "loop_hz_actual": round(float(actual_hz), 2),
            "frames_sent": int(sends),
            "total_ticks": int(total_ticks),
            "max_loop_gap_s": round(float(max_loop_gap), 4),
            "watchdog_gaps": int(watchdog_gaps),
            "gain_mode": p.gain_mode,
            "gain_label": gain_label,
            "kp": [float(v) for v in kp_vec],
            "kd": [float(v) for v in kd_vec],
            "effective_kp": [float(v) for v in (
                jf_cfg.kp if p.gain_mode == GAIN_FIRMWARE else kp_vec)],
            "effective_kd": [float(v) for v in (
                jf_cfg.kd if p.gain_mode == GAIN_FIRMWARE else kd_vec)],
            "jf_config": {
                "kp": [float(v) for v in jf_cfg.kp],
                "kd": [float(v) for v in jf_cfg.kd],
                "tau_contact": [float(v) for v in jf_cfg.tau_contact],
                "max_delta": [float(v) for v in jf_cfg.max_delta],
                "vel_max": [float(v) for v in jf_cfg.vel_max],
            },
            "opt_in": bool(jf_state.opt_in),
            "initial_q": [round(float(v), 5) for v in q0],
            "final_q": [round(float(v), 5) for v in final_q],
            "metrics": {
                "joints": metrics_joints,
                "max_abs_err": round(max(peak_abs_err, default=0.0), 5),
                "max_abs_tau": round(max(peak_abs_tau, default=0.0), 3),
                "max_abs_dq": round(max(peak_abs_dq, default=0.0), 4),
                "phase_counts": phase_counts,
                "phase_polls": int(phase_polls),
                "active_polls": int(active_polls),
                "inactive_polls": int(inactive_polls),
                "phase_poll_errors": int(phase_poll_errors),
                "contact_mask_union": int(contact_mask_union),
                "recover_mask_union": int(recover_mask_union),
                "jf_active_ticks": int(jf_active_ticks),
                "jf_protecting_ticks": int(jf_protecting_ticks),
            },
            "samples_recorded": len(recorded),
            "samples_truncated": bool(samples_truncated),
            "firmware": str(getattr(arm, "firmware", "") or ""),
        }
        if p.mode == MODE_SWEEP:
            result.update({
                "sweep_style": setup["style"],
                "sweep_amp": round(float(setup["amp"]), 4),
                "sweep_freq": float(p.sweep_freq),
            })
        elif p.mode == MODE_STEP:
            result.update({
                "step_amp": round(float(setup["amp"]), 4),
                "step_hold_s": float(p.step_hold_s),
                "step_cycles": int(p.step_cycles),
                "step_direction": float(setup["direction"]),
                "step_target": round(float(setup["target"]), 5),
                "step_records": step_records,
            })
        if p.record:
            result["samples"] = recorded
        self._emit("log", level="INFO", message=i18n.tr(
            "阻抗测试结束：{frames} 帧 / {dur:.1f}s，最大偏差 {err:.4f} rad，"
            "峰值力矩 {tau:.2f} Nm，保护采样 {prot}",
            frames=int(sends), dur=float(elapsed),
            err=max(peak_abs_err, default=0.0),
            tau=max(peak_abs_tau, default=0.0),
            prot=int(jf_protecting_ticks)))
        self._emit("done", result=result)
        return result
