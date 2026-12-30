"""多档位碰撞阈值标定引擎（固件 1.18.0 接触保护）。

流程与固件仓 ``tools/contact_tune.py`` 对齐，但在工具里复用 SDK 所有者线程与
:mod:`litetool.contact_io` 原始查询通道，支持一次标定多个速度档位并比较各档位
的残差峰值：

1. 读取当前位置 / 逐关节软限位，按幅度生成每轴 ``正向 -> 负向 -> 起点`` 计划；
2. 下发“测量用高阈值”配置（避免标定运动误触发），静止标定至 ``ARMED``；
3. 静止采样 ``static_seconds``，再按速度档位列表逐个执行 MoveJ 并采样残差；
4. 按逐关节统计建议 ``deadband / threshold / hard_threshold``；
5. 结束时恢复“保护关闭 + 默认阈值”安全态（不自动失能，避免重力负载掉臂）。

所有运动/采样都在 SDK 所有者线程（SdkWorker 任务）中执行；本模块只负责纯算法
与单线程 runner，UI 通过 progress 回调获取进度。
"""
from __future__ import annotations

import math
import statistics
import struct
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from litetool import contact_io as C
from litetool import i18n

CMD_MOVE_J = 0x01
DOF = C.NJOINTS

#: 默认逐关节行程幅度（rad）与固件仓 contact_tune.py 一致
DEFAULT_AMPLITUDES = [0.25, 0.20, 0.25, 0.20, 0.35, 0.30, 0.40]
DEFAULT_SPEEDS = [0.15, 0.35, 0.60]
DEADBAND_FLOOR = [0.05, 0.08, 0.04, 0.04, 0.02, 0.02, 0.02]
THRESHOLD_FLOOR = [0.25, 0.40, 0.12, 0.12, 0.05, 0.05, 0.05]
MEASURE_THRESHOLD = [1000.0] * DOF
MEASURE_HARD_THRESHOLD = [2000.0] * DOF
MIN_JOINT_TRAVEL = 0.08
CAL_TIMEOUT_S = 7.0
GRAVITY_NORM_MIN = 8.0
GRAVITY_NORM_MAX = 11.5
GRAVITY_SCALAR_ITEM = 6            # 0x2C item 6 sub 0..2 = base 系 gravity
CONTACT_LEVEL_SPEED_CAP = 0.50     # level 7/8 固件限速


class CalibError(RuntimeError):
    """标定过程错误（固件拒绝 / 到位超时 / 状态异常）。"""


class CalibCancelled(CalibError):
    """用户取消标定。"""


def percentile(values: Sequence[float], p: float) -> float:
    if not values:
        return 0.0
    xs = sorted(float(v) for v in values)
    x = (len(xs) - 1) * p
    lo = int(math.floor(x))
    hi = int(math.ceil(x))
    return xs[lo] if lo == hi else xs[lo] + (xs[hi] - xs[lo]) * (x - lo)


def abs_stats(values: Sequence[float]) -> Dict[str, float]:
    xs = [abs(float(v)) for v in values]
    if not xs:
        return {"count": 0, "median": 0.0, "p99": 0.0, "p999": 0.0, "max": 0.0}
    return {
        "count": len(xs),
        "median": statistics.median(xs),
        "p99": percentile(xs, 0.99),
        "p999": percentile(xs, 0.999),
        "max": max(xs),
    }


@dataclass
class CalibParams:
    """多档位标定参数。"""

    speeds: List[float] = field(default_factory=lambda: list(DEFAULT_SPEEDS))
    repeats: int = 1
    amplitudes: List[float] = field(default_factory=lambda: list(DEFAULT_AMPLITUDES))
    static_seconds: float = 3.0
    limit_margin: float = 0.08
    deadband_margin: float = 1.25
    dynamic_margin: float = 1.50
    joint_scale: List[float] = field(default_factory=lambda: [1.0] * DOF)
    hard_ratio: float = 2.5
    settle_s: float = 0.30
    sample_interval_s: float = 0.05
    move_timeout_s: float = 25.0
    pos_tol: float = 0.035
    vel_tol: float = 0.06

    def validate(self) -> None:
        if not self.speeds:
            raise ValueError(i18n.tr("速度档位不能为空"))
        if any(not math.isfinite(float(s)) or not (0.0 < float(s) <= 1.0)
               for s in self.speeds):
            raise ValueError(i18n.tr("速度档位须在 (0, 1] 区间"))
        if len(self.amplitudes) != DOF:
            raise ValueError(i18n.tr("逐关节幅度须为 {n} 个数", n=DOF))
        if any(not math.isfinite(float(a)) or float(a) <= 0.0
               for a in self.amplitudes):
            raise ValueError(i18n.tr("逐关节幅度须为有限正数"))
        if len(self.joint_scale) != DOF:
            raise ValueError(i18n.tr("逐关节倍率须为 {n} 个数", n=DOF))
        if any(not math.isfinite(float(s)) or float(s) <= 0.0
               for s in self.joint_scale):
            raise ValueError(i18n.tr("逐关节倍率须为有限正数"))
        if int(self.repeats) < 1:
            raise ValueError(i18n.tr("重复次数须 ≥ 1"))
        if not (0.0 <= float(self.static_seconds) <= 60.0):
            raise ValueError(i18n.tr("静止采样时间须在 0..60 s"))
        if not (0.0 <= float(self.limit_margin) < 0.5):
            raise ValueError(i18n.tr("限位留边须在 0..0.5 rad"))
        if not math.isfinite(float(self.deadband_margin)) \
                or float(self.deadband_margin) < 1.0:
            raise ValueError(i18n.tr("死区裕量须 ≥ 1.0"))
        if not math.isfinite(float(self.dynamic_margin)) \
                or float(self.dynamic_margin) <= 1.0:
            raise ValueError(i18n.tr("动态裕量须 > 1.0"))
        if not math.isfinite(float(self.hard_ratio)) \
                or float(self.hard_ratio) <= 1.0:
            raise ValueError(i18n.tr("硬阈值比例须 > 1.0"))
        if not math.isfinite(float(self.settle_s)) \
                or not math.isfinite(float(self.sample_interval_s)) \
                or float(self.settle_s) < 0.0 \
                or float(self.sample_interval_s) <= 0.0:
            raise ValueError(i18n.tr("到位稳定/采样间隔参数非法"))
        if not math.isfinite(float(self.move_timeout_s)) \
                or float(self.move_timeout_s) <= 0.0:
            raise ValueError(i18n.tr("单段运动超时须 > 0"))


def _limit_pair(limit: Any) -> Tuple[float, float]:
    if isinstance(limit, dict):
        return float(limit["q_min"]), float(limit["q_max"])
    return float(getattr(limit, "q_min")), float(getattr(limit, "q_max"))


def make_plan(q0: Sequence[float], limits: Sequence[Any],
              amplitudes: Sequence[float], margin: float) -> List[Tuple[List[float], List[float]]]:
    """生成每轴 ``(负向目标, 正向目标)`` 计划；越界/行程不足抛 ValueError。"""
    if len(q0) != DOF or len(limits) != DOF or len(amplitudes) != DOF:
        raise ValueError(i18n.tr("标定计划需要 {n} 个关节数据", n=DOF))
    plan: List[Tuple[List[float], List[float]]] = []
    for i in range(DOF):
        q_min, q_max = _limit_pair(limits[i])
        lo = q_min + float(margin)
        hi = q_max - float(margin)
        q = float(q0[i])
        if not (lo < hi) or not (lo <= q <= hi):
            raise ValueError(i18n.tr(
                "J{axis} 当前角 {q:.3f} 不在留边后的软限位 [{lo:.3f}, {hi:.3f}]",
                axis=i + 1, q=q, lo=lo, hi=hi))
        neg = max(lo, q - float(amplitudes[i]))
        pos = min(hi, q + float(amplitudes[i]))
        if pos - neg < MIN_JOINT_TRAVEL:
            raise ValueError(i18n.tr(
                "J{axis} 可用标定行程不足 {need:.2f} rad",
                axis=i + 1, need=MIN_JOINT_TRAVEL))
        q_neg, q_pos = list(q0), list(q0)
        q_neg[i], q_pos[i] = neg, pos
        plan.append((q_neg, q_pos))
    return plan


def calculate_result(static_samples: Sequence[Sequence[float]],
                     motion_samples: Dict[float, Sequence[Sequence[float]]],
                     firmware_peak: Sequence[float],
                     params: CalibParams,
                     extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """由采样计算逐关节建议阈值与各速度档位峰值。"""
    static_stats = [abs_stats(static_samples[i]) for i in range(DOF)]
    speeds_out = []
    motion_max = [0.0] * DOF
    for speed in params.speeds:
        buckets = motion_samples.get(float(speed), [[] for _ in range(DOF)])
        stats = [abs_stats(buckets[i]) for i in range(DOF)]
        peaks = [stats[i]["max"] for i in range(DOF)]
        for i in range(DOF):
            motion_max[i] = max(motion_max[i], peaks[i])
        speeds_out.append({"speed": float(speed), "stats": stats, "peak": peaks})
    deadband, threshold, hard = [], [], []
    for i in range(DOF):
        db = max(DEADBAND_FLOOR[i],
                 static_stats[i]["p999"] * float(params.deadband_margin),
                 static_stats[i]["max"] * 1.10)
        raw_peak = max(motion_max[i], float(firmware_peak[i]))
        normal = max(THRESHOLD_FLOOR[i],
                     (raw_peak - db) * float(params.dynamic_margin))
        normal *= float(params.joint_scale[i])
        deadband.append(round(db, 4))
        threshold.append(round(normal, 4))
        hard.append(round(normal * float(params.hard_ratio), 4))
    result: Dict[str, Any] = {
        "static": static_stats,
        "speeds": speeds_out,
        "firmware_peak": [round(float(v), 4) for v in firmware_peak],
        "suggested": {
            "deadband": deadband,
            "threshold": threshold,
            "hard_threshold": hard,
            "deadband_margin": float(params.deadband_margin),
            "dynamic_margin": float(params.dynamic_margin),
            "hard_ratio": float(params.hard_ratio),
            "joint_scale": [float(v) for v in params.joint_scale],
        },
        "params": {
            "speeds": [float(s) for s in params.speeds],
            "repeats": int(params.repeats),
            "amplitudes": [float(a) for a in params.amplitudes],
            "static_seconds": float(params.static_seconds),
            "limit_margin": float(params.limit_margin),
        },
    }
    if extra:
        result.update(extra)
    return result


def _state_now(arm: Any) -> Any:
    msg = arm.get_state()
    st = getattr(msg, "value", msg)
    if st is None:
        raise CalibError(i18n.tr("状态帧不可用"))
    return st


def _check_robot_state(st: Any) -> None:
    if not bool(getattr(st, "enabled", False)):
        raise CalibError(i18n.tr("机械臂未使能，无法执行标定"))
    if int(getattr(st, "joint_fault", 0) or 0):
        raise CalibError(i18n.tr(
            "关节故障锁存 joint_fault=0x{f:04X}，请先处理",
            f=int(getattr(st, "joint_fault", 0) or 0)))
    if getattr(st, "mode_name", "") == "EMERGENCY":
        raise CalibError(i18n.tr("机械臂处于 EMERGENCY 锁存"))
    if getattr(st, "mode_name", "") == "ZERO_G":
        raise CalibError(i18n.tr("零重力模式下不可标定"))


def _q_dq(st: Any) -> Tuple[List[float], List[float]]:
    joints = getattr(st, "joints", []) or []
    if len(joints) < DOF:
        raise CalibError(i18n.tr("状态帧关节数不足 {n}", n=DOF))
    return ([float(j.q) for j in joints[:DOF]],
            [float(j.dq) for j in joints[:DOF]])


def _read_limits(arm: Any) -> List[Dict[str, float]]:
    all_params = arm.params.all_joint_params()
    limits = [{"q_min": float(p.q_min), "q_max": float(p.q_max),
               "tau_max": float(p.tau_max)} for p in all_params[:DOF]]
    if len(limits) != DOF:
        raise CalibError(i18n.tr("无法读取 {n} 个关节参数", n=DOF))
    return limits


def _check_gravity(arm: Any) -> None:
    """核对固件 gravity 向量模长（安装方向/参数错误会让残差与阈值失真）。"""
    get_ff = getattr(arm, "get_ff_scalar", None)
    if not callable(get_ff):
        raise CalibError(i18n.tr("当前 SDK 不支持读取重力向量"))
    try:
        vals = []
        for sub in range(3):
            raw = get_ff(GRAVITY_SCALAR_ITEM, sub, timeout=0.5)
            vals.append(float(getattr(raw, "value", raw)))
    except Exception as e:  # noqa: BLE001 - 读取失败按标定前置条件失败处理
        raise CalibError(i18n.tr("读取重力向量失败：{err}", err=e)) from e
    if any(not math.isfinite(v) for v in vals):
        raise CalibError(i18n.tr("重力向量含 NaN/Inf"))
    norm = math.sqrt(sum(v * v for v in vals))
    if not (GRAVITY_NORM_MIN <= norm <= GRAVITY_NORM_MAX):
        raise CalibError(i18n.tr(
            "重力向量模长 {norm:.3f} m/s² 异常（应在 {lo:g}..{hi:g}），"
            "请先到安装方向页检查 gravity 配置",
            norm=norm, lo=GRAVITY_NORM_MIN, hi=GRAVITY_NORM_MAX))


def _ensure_contact_ready(arm: Any, speeds: Sequence[float] = ()) -> None:
    """确认碰撞保护未被锁存、灵敏度未关闭，且速度档位不会被 level 7/8 限速。"""
    cs = C.get_contact_state(arm, timeout=0.6)
    if cs.latched or cs.hard_latched:
        raise CalibError(i18n.tr(
            "碰撞保护处于锁存状态，请先到碰撞检测页清除锁存"))
    mode = C.get_contact_mode(arm, timeout=0.6)
    level = int(getattr(mode, "level", 0))
    if level <= 0:
        raise CalibError(i18n.tr(
            "碰撞检测灵敏度为 0（检测已关闭），请先到碰撞检测页把灵敏度调至 1..6"))
    if level >= 7 and any(float(s) > CONTACT_LEVEL_SPEED_CAP
                          for s in speeds):
        raise CalibError(i18n.tr(
            "当前灵敏度等级 {level} 会把运动速度限制在 {cap:.2f}×；"
            "请先把灵敏度调至 ≤6，或把最高速度档位调到 ≤{cap:.2f}",
            level=level, cap=CONTACT_LEVEL_SPEED_CAP))


def wait_contact_armed(arm: Any, timeout: float = CAL_TIMEOUT_S,
                       cancel_event: Optional[threading.Event] = None) -> None:
    """等待固件静止标定进入 ARMED；锁存/状态异常/超时/取消抛错。"""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cancel_event is not None and cancel_event.is_set():
            raise CalibCancelled(i18n.tr("用户取消标定"))
        _check_robot_state(_state_now(arm))
        cs = C.get_contact_state(arm, timeout=0.5)
        if cs.latched or cs.hard_latched:
            raise CalibError(i18n.tr("标定阶段碰撞保护已经锁存"))
        if cs.phase == C.PHASE_ARMED:
            return
        time.sleep(0.05)
    raise CalibError(i18n.tr(
        "静止标定未在 {s:.1f} 秒内进入 ARMED；确认机械臂完全静止", s=timeout))


def apply_suggested(arm: Any, result: Dict[str, Any],
                    timeout: float = CAL_TIMEOUT_S) -> None:
    """把建议阈值写入 RAM（0x16 enabled=1）并完成一次静止标定。"""
    sg = result.get("suggested") or {}
    for key in ("deadband", "threshold", "hard_threshold"):
        if len(sg.get(key) or []) != DOF:
            raise ValueError(i18n.tr("建议配置缺少 {key}", key=key))
    _check_robot_state(_state_now(arm))
    _ensure_contact_ready(arm)
    cfg = C.ContactConfig(
        enabled=True,
        min_joints=C.DEFAULT_MIN_JOINTS,
        debounce_cycles=C.DEFAULT_DEBOUNCE,
        hard_debounce_cycles=C.DEFAULT_HARD_DEBOUNCE,
        leak=C.DEFAULT_LEAK,
        ko=list(C.DEFAULT_KO),
        deadband=[float(v) for v in sg["deadband"]],
        threshold=[float(v) for v in sg["threshold"]],
        hard_threshold=[float(v) for v in sg["hard_threshold"]],
    )
    C.set_contact_config(arm, cfg)
    C.calibrate_contact(arm)
    wait_contact_armed(arm, timeout=timeout)


def preview_plan(arm: Any, params: CalibParams) -> Dict[str, Any]:
    """只读预览标定计划（不运动、不改配置）。"""
    params.validate()
    st = _state_now(arm)
    q0, _dq = _q_dq(st)
    limits = _read_limits(arm)
    plan = make_plan(q0, limits, params.amplitudes, params.limit_margin)
    return {"initial_q": q0, "limits": limits, "plan": plan}


class CalibrationRunner:
    """在 SDK 所有者线程执行多档位标定；progress 回调可跨线程发射 Qt 信号。"""

    def __init__(self, params: CalibParams,
                 progress: Optional[Callable[[Dict[str, Any]], None]] = None,
                 cancel_event: Optional[threading.Event] = None):
        self.params = params
        self._progress = progress or (lambda _info: None)
        self._cancel = cancel_event or threading.Event()
        self.firmware_peak = [0.0] * DOF
        self.static_samples: List[List[float]] = [[] for _ in range(DOF)]
        self.motion_samples: Dict[float, List[List[float]]] = {
            float(s): [[] for _ in range(DOF)] for s in params.speeds
        }

    def cancel(self) -> None:
        self._cancel.set()

    @property
    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def _emit(self, kind: str, **info: Any) -> None:
        try:
            self._progress({"type": kind, **info})
        except Exception:  # noqa: BLE001 - 进度回调失败不能中断标定
            pass

    def _check_cancel(self) -> None:
        if self._cancel.is_set():
            raise CalibCancelled(i18n.tr("用户取消标定"))

    def _cmd_ack(self, arm: Any, cmd: int, payload: bytes = b"",
                 label: str = "", timeout: float = 1.5) -> None:
        write_query = getattr(arm, "_write_query", None)
        require = getattr(arm, "_require", None)
        if not callable(write_query) or not callable(require):
            raise CalibError(i18n.tr("当前 SDK 不支持原始命令通道"))
        ack = require()
        try:
            write_query(cmd, payload)
            kind, pl = ack.expect(C.RSP_ACK, timeout, label,
                                  raise_on_err=False, echo_cmd=cmd)
        except Exception as e:  # noqa: BLE001
            raise CalibError(i18n.tr("{label}: {err}", label=label, err=e)) from e
        if kind == "ERR":
            p = bytes(pl or b"")
            code = int(p[1]) if len(p) >= 2 else 0xFF
            if cmd == CMD_MOVE_J:
                move_j_texts = {
                    0x01: "运动命令载荷非法",
                    0x02: "运动目标或速度非法（NaN/越界）",
                    0x03: "机械臂未使能或处于急停锁存",
                    0x04: "零重力拖动进行中，拒绝运动命令",
                    0x06: "掉线持位/故障锁存中，拒绝运动命令",
                }
                if code in move_j_texts:
                    raise CalibError(
                        f"{label}: {i18n.tr(move_j_texts[code])}")
            raise CalibError(f"{label}: {C.err_text(code, cmd)}")

    def _send_movej(self, arm: Any, target: Sequence[float],
                    speed: float, label: str) -> None:
        payload = struct.pack("<8f", *(list(target) + [float(speed)]))
        self._cmd_ack(arm, CMD_MOVE_J, payload, label, timeout=1.5)

    def _sample_contact(self, arm: Any, speed: Optional[float] = None,
                        group: Optional[str] = None) -> C.ContactState:
        cs = C.get_contact_state(arm, timeout=0.5)
        if cs.latched or cs.hard_latched:
            raise CalibError(i18n.tr("采样阶段碰撞保护锁存"))
        for i in range(DOF):
            self.firmware_peak[i] = max(self.firmware_peak[i], abs(cs.peak[i]))
        if group == "static":
            for i in range(DOF):
                self.static_samples[i].append(cs.residual[i])
        elif group == "motion" and speed is not None:
            bucket = self.motion_samples.setdefault(
                float(speed), [[] for _ in range(DOF)])
            for i in range(DOF):
                bucket[i].append(cs.residual[i])
        return cs

    def _sample_for(self, arm: Any, seconds: float, group: str) -> None:
        end = time.monotonic() + max(0.0, float(seconds))
        while True:
            self._check_cancel()
            _check_robot_state(_state_now(arm))
            self._sample_contact(arm, group=group)
            if time.monotonic() >= end:
                break
            time.sleep(min(self.params.sample_interval_s,
                           max(0.0, end - time.monotonic())))

    def _move_and_sample(self, arm: Any, target: Sequence[float], speed: float,
                         label: str) -> None:
        self._check_cancel()
        self._send_movej(arm, target, speed, label)
        start = time.monotonic()
        deadline = start + float(self.params.move_timeout_s)
        next_sample = start
        settled_since: Optional[float] = None
        while time.monotonic() < deadline:
            self._check_cancel()
            now = time.monotonic()
            st = _state_now(arm)
            _check_robot_state(st)
            if now >= next_sample:
                self._sample_contact(arm, speed=speed, group="motion")
                next_sample = now + float(self.params.sample_interval_s)
            q, dq = _q_dq(st)
            pos_ok = max(abs(q[i] - float(target[i])) for i in range(DOF)) \
                < float(self.params.pos_tol)
            vel_ok = max(abs(v) for v in dq) < float(self.params.vel_tol)
            if pos_ok and vel_ok:
                settled_since = settled_since if settled_since is not None else now
                if now - settled_since >= float(self.params.settle_s):
                    self._emit("move_done", label=label, speed=float(speed))
                    return
            else:
                settled_since = None
            time.sleep(0.02)
        raise CalibError(i18n.tr("{label}: {t:g} 秒内未到位",
                                 label=label, t=float(self.params.move_timeout_s)))

    def _cleanup(self, arm: Any) -> None:
        """中止/结束时：取消在途轨迹（若仍使能）并关闭测量用高阈值配置。"""
        try:
            st = _state_now(arm)
            if bool(getattr(st, "enabled", False)) and not int(
                    getattr(st, "joint_fault", 0) or 0) and getattr(
                    st, "mode_name", "") not in ("EMERGENCY", "ZERO_G"):
                q, _dq = _q_dq(st)
                self._send_movej(arm, q, 0.1, "calib cleanup")
        except Exception:  # noqa: BLE001 - 清理失败不影响后续高阈值关闭
            pass
        try:
            C.set_contact_config(arm, C.ContactConfig(enabled=False))
        except Exception:  # noqa: BLE001
            pass

    def _cleanup_and_emit(self, arm: Any) -> None:
        self._emit("phase", name="cleanup")
        self._cleanup(arm)

    def run(self, arm: Any) -> Dict[str, Any]:
        params = self.params
        params.validate()
        st = _state_now(arm)
        _check_robot_state(st)
        q0, _dq = _q_dq(st)
        limits = _read_limits(arm)
        plan = make_plan(q0, limits, params.amplitudes, params.limit_margin)
        _check_gravity(arm)
        _ensure_contact_ready(arm, params.speeds)
        self._emit("plan", initial_q=q0, plan=plan, limits=limits)
        measurement = C.ContactConfig(
            enabled=True,
            min_joints=C.DEFAULT_MIN_JOINTS,
            debounce_cycles=C.DEFAULT_DEBOUNCE,
            hard_debounce_cycles=C.DEFAULT_HARD_DEBOUNCE,
            leak=C.DEFAULT_LEAK,
            ko=list(C.DEFAULT_KO),
            deadband=[0.0] * DOF,
            threshold=list(MEASURE_THRESHOLD),
            hard_threshold=list(MEASURE_HARD_THRESHOLD),
        )
        self._emit("phase", name="measure_config")
        C.set_contact_config(arm, measurement)
        try:
            C.calibrate_contact(arm)
            self._emit("phase", name="static_wait")
            wait_contact_armed(arm, cancel_event=self._cancel)
            self._emit("phase", name="static_sample",
                       seconds=float(params.static_seconds))
            self._sample_for(arm, params.static_seconds, "static")
            for rep in range(int(params.repeats)):
                for speed in params.speeds:
                    for ji, (neg, pos) in enumerate(plan):
                        self._check_cancel()
                        self._emit("move", repeat=rep + 1, speed=float(speed),
                                   joint=ji + 1, direction="positive")
                        self._move_and_sample(
                            arm, pos, speed,
                            f"R{rep + 1}/S{speed:g}/J{ji + 1}/positive")
                        self._check_cancel()
                        self._emit("move", repeat=rep + 1, speed=float(speed),
                                   joint=ji + 1, direction="negative")
                        self._move_and_sample(
                            arm, neg, speed,
                            f"R{rep + 1}/S{speed:g}/J{ji + 1}/negative")
                        self._check_cancel()
                        self._emit("move", repeat=rep + 1, speed=float(speed),
                                   joint=ji + 1, direction="home")
                        self._move_and_sample(
                            arm, q0, speed,
                            f"R{rep + 1}/S{speed:g}/J{ji + 1}/home")
            result = calculate_result(
                self.static_samples, self.motion_samples, self.firmware_peak,
                params, extra={"initial_q": q0, "limits": limits})
            self._cleanup_and_emit(arm)
            self._emit("done", result=result)
            return result
        except BaseException:
            self._cleanup_and_emit(arm)
            raise
