"""空载老化引擎 —— 连续回放老化轨迹，监控线圈温度与故障，结束回零。

能力与 ``nexform-bench`` 的 ``items/arm/070_aging.py`` 对齐：

1. 读取轨迹 CSV（``t, q1..q7, dq1..dq7`` 或 ``dqd1..dqd7``），默认随包
   ``assets/trajectories/traj_aging_all.csv``（约 12.5 s/轮）；
2. 按 ``vel_max`` 自动/封顶计算回放时间倍率（速度档位语义同 bench）；
3. 先 ``movej`` 到轨迹起始位姿（容差 0.06 rad，同 bench ``move_near``）；
4. 以 ``move_js`` 按采样率持续回放轨迹；每次采样检查使能/故障/急停/零重力
   与逐关节线圈温度；支持按时长或按轮数运行；
5. 正常结束执行 ``home()``，取消/异常时用 ``movej`` 到当前实测位保持（不自动
   失能、不自动回零）。

所有运动/采样都在 SDK 所有者线程（SdkWorker 任务）中执行；进度通过 callback
交回 UI（由页面转成 Qt 信号）。
"""
from __future__ import annotations

import bisect
import csv
import math
import os
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from litetool import i18n

DOF = 7
DEFAULT_TRAJECTORY = "traj_aging_all.csv"
DEFAULT_DURATION_S = 1200.0
DEFAULT_SPEED = 1.0
DEFAULT_SAMPLE_HZ = 20.0
DEFAULT_LOG_EVERY_S = 30.0
DEFAULT_MAX_COIL_C = [85.0, 85.0, 80.0, 80.0, 75.0, 75.0, 75.0]
GRAVITY_NORM_MIN = 8.0
GRAVITY_NORM_MAX = 11.5
GRAVITY_SCALAR_ITEM = 6            # 0x2C item 6 sub 0..2 = base 系 gravity
FALLBACK_SPEED_CAP = 2.0
MIN_SAMPLE_HZ = 10.0               # firmware move_js watchdog 0.1 s
MAX_SAMPLE_HZ = 100.0
MOVE_NEAR_TOL = 0.06


class AgingError(RuntimeError):
    """老化过程错误（轨迹非法 / 状态异常 / 温度超限等）。"""


class AgingCancelled(AgingError):
    """用户取消老化。"""


def trajectories_dir() -> Optional[Path]:
    """找随包 ``assets/trajectories/``（env 覆盖 → 冻结包 → 源码树）。"""
    env = os.environ.get("LITEARM_TOOL_TRAJECTORIES")
    cands: List[Path] = []
    if env:
        cands.append(Path(env))
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            cands.append(Path(meipass) / "assets" / "trajectories")
        cands.append(Path(sys.executable).resolve().parent / "assets" / "trajectories")
    cands.append(Path(__file__).resolve().parents[1] / "assets" / "trajectories")
    for p in cands:
        if p.is_dir():
            return p
    return None


def resolve_trajectory_path(path: Optional[str] = None) -> Path:
    """把用户路径/默认名解析成存在的 CSV 文件；不存在抛 AgingError。"""
    if path:
        p = Path(str(path)).expanduser()
        if not p.is_absolute() and not p.is_file():
            root = trajectories_dir()
            if root is not None:
                cand = root / p.name
                if cand.is_file():
                    p = cand
        if not p.is_file():
            raise AgingError(i18n.tr("轨迹文件不存在：{path}", path=p))
        return p
    root = trajectories_dir()
    if root is None:
        raise AgingError(i18n.tr(
            "未找到内置轨迹目录（assets/trajectories），请重新打包或选择外部 CSV"))
    p = root / DEFAULT_TRAJECTORY
    if not p.is_file():
        raise AgingError(i18n.tr("缺少内置轨迹：{path}", path=p))
    return p


def default_trajectory_path() -> str:
    """内置轨迹路径（不存在时返回候选路径，供 UI 显示/报错）。"""
    root = trajectories_dir()
    if root is None:
        return ""
    return str(root / DEFAULT_TRAJECTORY)


class Trajectory:
    """轨迹 CSV：t + q1..q7 + dq1..dq7（或 dqd1..dqd7），线性插值。"""

    def __init__(self, path: Any):
        p = resolve_trajectory_path(str(path) if path else None)
        self.path = p
        self.name = p.name
        times: List[float] = []
        qs: List[List[float]] = []
        dqs: List[List[float]] = []
        try:
            with open(p, newline="", encoding="utf-8-sig") as fh:
                reader = csv.DictReader(fh)
                names = reader.fieldnames or []
                q_cols = [f"q{i}" for i in range(1, DOF + 1)]
                dq_cols = ([f"dq{i}" for i in range(1, DOF + 1)]
                           if all(f"dq{i}" in names for i in range(1, DOF + 1))
                           else [f"dqd{i}" for i in range(1, DOF + 1)])
                missing = []
                if "t" not in names:
                    missing.append("t")
                missing += [c for c in q_cols if c not in names]
                if any(c not in names for c in dq_cols):
                    prefix = dq_cols[0][:-1]
                    missing.append(f"{prefix}1..7")
                if missing:
                    raise AgingError(i18n.tr(
                        "轨迹 {name} 缺少列：{cols}",
                        name=self.name, cols=", ".join(missing)))
                prev_t: Optional[float] = None
                for lineno, row in enumerate(reader, start=2):
                    if row.get("t") in (None, "") or \
                            any(row.get(c) in (None, "") for c in q_cols + dq_cols):
                        raise AgingError(i18n.tr(
                            "轨迹 {name} 第 {line} 行有空值",
                            name=self.name, line=lineno))
                    t = float(row["t"])
                    q = [float(row[c]) for c in q_cols]
                    dq = [float(row[c]) for c in dq_cols]
                    if not math.isfinite(t) or \
                            any(not math.isfinite(v) for v in q + dq):
                        raise AgingError(i18n.tr(
                            "轨迹 {name} 第 {line} 行含 NaN/Inf",
                            name=self.name, line=lineno))
                    if prev_t is not None and t <= prev_t:
                        raise AgingError(i18n.tr(
                            "轨迹 {name} 时间列必须严格递增（第 {line} 行）",
                            name=self.name, line=lineno))
                    prev_t = t
                    times.append(t)
                    qs.append(q)
                    dqs.append(dq)
        except AgingError:
            raise
        except UnicodeDecodeError as e:
            raise AgingError(i18n.tr(
                "轨迹 {name} 不是 UTF-8 文本：{err}", name=self.name, err=e)) from e
        except (ValueError, csv.Error, OSError) as e:
            raise AgingError(i18n.tr(
                "轨迹 {name} 解析失败：{err}", name=self.name, err=e)) from e
        if len(times) < 2:
            raise AgingError(i18n.tr("轨迹 {name} 至少需要 2 个点", name=self.name))
        if times[-1] - times[0] <= 0.0:
            raise AgingError(i18n.tr("轨迹 {name} 时长必须 > 0", name=self.name))
        self.times = times
        self.qs = qs
        self.dqs = dqs

    @property
    def duration(self) -> float:
        return float(self.times[-1])

    def _lerp(self, values: List[List[float]], t: float) -> List[float]:
        if t <= self.times[0]:
            return list(values[0])
        if t >= self.times[-1]:
            return list(values[-1])
        index = bisect.bisect_right(self.times, t) - 1
        t0, t1 = self.times[index], self.times[index + 1]
        ratio = (t - t0) / (t1 - t0) if t1 > t0 else 0.0
        return [a + (b - a) * ratio
                for a, b in zip(values[index], values[index + 1])]

    def at(self, t: float) -> List[float]:
        return self._lerp(self.qs, t)

    def dq_at(self, t: float) -> List[float]:
        return self._lerp(self.dqs, t)

    def start(self) -> List[float]:
        return list(self.qs[0])

    def peak_dq(self) -> List[float]:
        return [max(abs(float(row[i])) for row in self.dqs)
                for i in range(DOF)]


@dataclass
class AgingParams:
    """老化参数（默认对齐 nexform-bench ``arm.aging`` criteria）。"""

    trajectory: str = ""               # 空 = 内置 traj_aging_all.csv
    duration_s: float = DEFAULT_DURATION_S
    cycles: int = 0                    # >0 时按轮数，忽略 duration_s
    speed: float = DEFAULT_SPEED       # 0 = 自动按固件 vel_max 硬件上限
    speed_cap: bool = True
    sample_hz: float = DEFAULT_SAMPLE_HZ
    log_every_s: float = DEFAULT_LOG_EVERY_S
    max_coil_c: List[float] = field(
        default_factory=lambda: list(DEFAULT_MAX_COIL_C))

    def validate(self) -> None:
        if not math.isfinite(float(self.duration_s)) \
                or float(self.duration_s) < 0.0:
            raise ValueError(i18n.tr("老化时长须为有限非负数"))
        if int(self.cycles) < 0:
            raise ValueError(i18n.tr("重复轮数须 ≥ 0"))
        if int(self.cycles) == 0 and float(self.duration_s) <= 0.0:
            raise ValueError(i18n.tr(
                "老化时长须 > 0（轮数为 0 时按时长运行）"))
        if not math.isfinite(float(self.speed)) or float(self.speed) < 0.0:
            raise ValueError(i18n.tr("回放速度须为有限非负数（0=自动）"))
        if not math.isfinite(float(self.sample_hz)) \
                or not (MIN_SAMPLE_HZ <= float(self.sample_hz) <= MAX_SAMPLE_HZ):
            raise ValueError(i18n.tr(
                "采样率须在 {lo:g}..{hi:g} Hz（固件 move_js 要求 ≥10 Hz）",
                lo=MIN_SAMPLE_HZ, hi=MAX_SAMPLE_HZ))
        if not math.isfinite(float(self.log_every_s)) \
                or float(self.log_every_s) <= 0.0:
            raise ValueError(i18n.tr("日志间隔须 > 0 s"))
        if len(self.max_coil_c) != DOF:
            raise ValueError(i18n.tr("线圈温度上限须为 {n} 个数", n=DOF))
        if any(not math.isfinite(float(v)) or float(v) <= 0.0
               for v in self.max_coil_c):
            raise ValueError(i18n.tr("线圈温度上限须为有限正数"))


def _state_now(arm: Any) -> Any:
    msg = arm.get_state(refresh=False)
    st = getattr(msg, "value", msg)
    if st is None:
        raise AgingError(i18n.tr("状态帧不可用"))
    return st


def _q_of(st: Any) -> List[float]:
    joints = getattr(st, "joints", []) or []
    if len(joints) < DOF:
        raise AgingError(i18n.tr("状态帧关节数不足 {n}", n=DOF))
    return [float(j.q) for j in joints[:DOF]]


def _read_motion_limits(arm: Any) -> List[Tuple[float, float]]:
    """读逐关节 ``(speed_limit, vel_max)``（0x0E）。

    固件 MOVE_JS 的参考斜率上限是 ``speed_limit × 全局调速器``，``dq`` 另被
    ``vel_max`` 钳位；只按 ``vel_max`` 封顶在低速全局速度下会失真。
    """
    params = getattr(arm, "params", None)
    getter = getattr(params, "get_joint_motion", None)
    if not callable(getter):
        raise AgingError(i18n.tr("当前 SDK 不支持读取逐关节速度限制（get_joint_motion）"))
    out: List[Tuple[float, float]] = []
    for index in range(DOF):
        raw = getter(index)
        val = getattr(raw, "value", raw)
        speed_limit = float(getattr(val, "speed_limit"))
        vel_max = float(getattr(val, "vel_max"))
        out.append((speed_limit, vel_max))
    if any(not math.isfinite(v) or v <= 0.0
           for pair in out for v in pair):
        raise AgingError(i18n.tr("固件 speed_limit/vel_max 非法（须为有限正数）"))
    return out


def _check_trajectory_limits(arm: Any, traj: Trajectory) -> None:
    params = arm.params.all_joint_params()
    if len(params) < DOF:
        raise AgingError(i18n.tr("无法读取 {n} 个关节参数", n=DOF))
    for i in range(DOF):
        lo = float(params[i].q_min)
        hi = float(params[i].q_max)
        qmin = min(row[i] for row in traj.qs)
        qmax = max(row[i] for row in traj.qs)
        if qmin < lo - 1e-6 or qmax > hi + 1e-6:
            raise AgingError(i18n.tr(
                "轨迹超出 J{axis} 软限位 [{lo:.3f}, {hi:.3f}]"
                "（轨迹范围 {mn:.3f}..{mx:.3f}）",
                axis=i + 1, lo=lo, hi=hi, mn=qmin, mx=qmax))


def trajectory_speed_cap(vel_limits: Sequence[float],
                         peak_dq: Sequence[float]) -> Optional[Tuple[float, int]]:
    """返回 ``(最大时间倍率, 限制关节索引)``；轨迹无运动返回 None。"""
    best: Optional[Tuple[float, int]] = None
    for index, (vel, peak) in enumerate(zip(vel_limits, peak_dq)):
        peak = float(peak)
        if peak <= 1e-6:
            continue
        ratio = float(vel) / peak
        if best is None or ratio < best[0]:
            best = (ratio, index)
    return best


def _check_robot_state(st: Any) -> None:
    mode = getattr(st, "mode_name", "")
    if mode == "EMERGENCY":
        raise AgingError(i18n.tr("机械臂处于 EMERGENCY 锁存，老化中止"))
    if mode == "ZERO_G":
        raise AgingError(i18n.tr("零重力模式下不可老化"))
    jf = int(getattr(st, "joint_fault", 0) or 0)
    if jf or bool(getattr(st, "faulted", False)):
        flags = int(getattr(st, "flags", 0) or 0)
        raise AgingError(i18n.tr(
            "老化中止：机械臂故障（joint_fault=0x{f:04X}，flags=0x{flags:04X}）",
            f=jf, flags=flags))
    if not bool(getattr(st, "enabled", False)):
        raise AgingError(i18n.tr("机械臂未使能，老化中止"))


def _check_gravity(arm: Any) -> None:
    get_ff = getattr(arm, "get_ff_scalar", None)
    if not callable(get_ff):
        raise AgingError(i18n.tr("当前 SDK 不支持读取重力向量"))
    try:
        vals = []
        for sub in range(3):
            raw = get_ff(GRAVITY_SCALAR_ITEM, sub, timeout=0.5)
            vals.append(float(getattr(raw, "value", raw)))
    except Exception as e:  # noqa: BLE001
        raise AgingError(i18n.tr("读取重力向量失败：{err}", err=e)) from e
    if any(not math.isfinite(v) for v in vals):
        raise AgingError(i18n.tr("重力向量含 NaN/Inf"))
    norm = math.sqrt(sum(v * v for v in vals))
    if not (GRAVITY_NORM_MIN <= norm <= GRAVITY_NORM_MAX):
        raise AgingError(i18n.tr(
            "重力向量模长 {norm:.3f} m/s² 异常（应在 {lo:g}..{hi:g}），"
            "请先到安装方向页检查 gravity 配置",
            norm=norm, lo=GRAVITY_NORM_MIN, hi=GRAVITY_NORM_MAX))


class AgingRunner:
    """在 SDK 所有者线程执行老化；progress 回调可跨线程发射 Qt 信号。"""

    def __init__(self, params: AgingParams,
                 progress: Optional[Callable[[Dict[str, Any]], None]] = None,
                 cancel_event: Optional[threading.Event] = None,
                 move_speed: float = 0.2, global_speed: float = 1.0):
        self.params = params
        self._progress = progress or (lambda _info: None)
        self._cancel = cancel_event or threading.Event()
        self.move_speed = float(move_speed)
        self.global_speed = float(global_speed)
        self.peak_coil_c = [0.0] * DOF
        self.current_coil_c = [0.0] * DOF
        self.rounds = 0
        self.elapsed_s = 0.0
        self._last_ui_emit = -1e9
        self._next_log_s = float(params.log_every_s)

    def cancel(self) -> None:
        self._cancel.set()

    @property
    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def _emit(self, kind: str, **info: Any) -> None:
        try:
            self._progress({"type": kind, **info})
        except Exception:  # noqa: BLE001 - 进度回调失败不能中断老化
            pass

    def _check_cancel(self) -> None:
        if self._cancel.is_set():
            raise AgingCancelled(i18n.tr("用户取消老化"))

    def _monitor_state(self, st: Any, limits: Sequence[float]) -> None:
        _check_robot_state(st)
        joints = getattr(st, "joints", []) or []
        if len(joints) < DOF:
            raise AgingError(i18n.tr("状态帧关节数不足 {n}", n=DOF))
        temps = [float(getattr(j, "t_coil", 0.0) or 0.0)
                 for j in joints[:DOF]]
        self.current_coil_c = temps
        hot: List[str] = []
        for i in range(DOF):
            if not math.isfinite(temps[i]):
                raise AgingError(i18n.tr("J{axis} 线圈温度含 NaN/Inf", axis=i + 1))
            self.peak_coil_c[i] = max(self.peak_coil_c[i], temps[i])
            if temps[i] >= float(limits[i]):
                hot.append(f"J{i + 1} {temps[i]:.1f}°C ≥ {float(limits[i]):g}°C")
        if hot:
            raise AgingError(i18n.tr("线圈温度超限：{detail}",
                                     detail="；".join(hot)))

    def _maybe_emit_tick(self, rounds: int, planned: int, elapsed: float,
                         force: bool = False) -> None:
        now = time.monotonic()
        if not force and now - self._last_ui_emit < 1.0:
            return
        self._last_ui_emit = now
        self._emit("tick", rounds=int(rounds), rounds_planned=int(planned),
                   elapsed=max(0.0, float(elapsed)),
                   peak=[round(v, 2) for v in self.peak_coil_c])

    def _maybe_log(self, rounds: int, planned: int, elapsed: float) -> None:
        if elapsed < self._next_log_s:
            return
        self._emit("log", level="INFO", message=i18n.tr(
            "第 {rounds}/{planned} 轮，{elapsed:.0f}s，最高线圈 {peak:.1f}°C",
            rounds=int(rounds), planned=int(planned),
            elapsed=float(elapsed), peak=max(self.peak_coil_c)))
        # 按固定间隔推进，避免日志被当前时间拖成不规则
        self._next_log_s += float(self.params.log_every_s)
        if self._next_log_s <= elapsed:
            self._next_log_s = elapsed + float(self.params.log_every_s)

    def _compute_speed(self, arm: Any, traj: Trajectory) -> Tuple[float, Dict[str, Any]]:
        params = self.params
        requested = float(params.speed)
        auto = requested == 0.0
        motion_limits: Optional[List[Tuple[float, float]]] = None
        effective_limits: Optional[List[float]] = None
        cap_speed: Optional[float] = None
        cap_joint: Optional[int] = None
        if params.speed_cap:
            try:
                motion_limits = _read_motion_limits(arm)
                effective_limits = [
                    min(vel_max, speed_limit * self.global_speed)
                    for speed_limit, vel_max in motion_limits]
                peak_dq = traj.peak_dq()
                cap = trajectory_speed_cap(effective_limits, peak_dq)
                if cap is None:
                    speed = 1.0 if auto else requested
                    cap_note = i18n.tr("，轨迹无运动，未封顶")
                else:
                    cap_speed, cap_joint = cap
                    speed = cap_speed if auto else min(requested, cap_speed)
                    cap_note = i18n.tr(
                        "，硬件上限 {cap:.2f}×（J{joint} 有效限速 {vel:.3f} / "
                        "峰值 {peak:.3f} rad/s）",
                        cap=cap_speed, joint=cap_joint + 1,
                        vel=effective_limits[cap_joint],
                        peak=peak_dq[cap_joint])
            except Exception as exc:  # noqa: BLE001
                speed = FALLBACK_SPEED_CAP if auto \
                    else min(requested, FALLBACK_SPEED_CAP)
                cap_note = i18n.tr("，未读到固件速度限制，保守上限 {cap:g}×",
                                   cap=FALLBACK_SPEED_CAP)
                self._emit("log", level="WARN", message=i18n.tr(
                    "读不到固件速度限制（{err}）；按保守上限 {cap:g}×，实际 {speed:g}×",
                    err=exc, cap=FALLBACK_SPEED_CAP, speed=speed))
        else:
            speed = 1.0 if auto else requested
            if auto:
                self._emit("log", level="WARN", message=i18n.tr(
                    "speed_cap=false 时 0（自动）没有硬件上限可依，按 1× 跑"))
            cap_note = i18n.tr(
                "，不按固件速度限制封顶（固件仍按 speed_limit×全局速度 钳制）")
        speed = max(speed, 1e-9)
        requested_text = i18n.tr("自动（硬件上限）") if auto \
            else f"{requested:g}×"
        self._emit("log", level="INFO", message=i18n.tr(
            "轨迹回放速度：请求 {requested}（{origin}）{cap_note}，实际 {speed:.2f}×",
            requested=requested_text, origin=i18n.tr("界面设置"),
            cap_note=cap_note, speed=speed))
        info: Dict[str, Any] = {
            "speed": float(speed), "requested_speed": requested,
            "auto_speed": bool(auto), "speed_cap": bool(params.speed_cap),
            "vel_limits": [p[1] for p in motion_limits]
            if motion_limits is not None else None,
            "speed_limits": [p[0] for p in motion_limits]
            if motion_limits is not None else None,
            "effective_limits": effective_limits,
            "global_speed": float(self.global_speed),
            "cap_speed": cap_speed, "cap_joint": cap_joint,
        }
        return speed, info

    def _move_to_start(self, arm: Any, target: Sequence[float],
                       speed: float) -> None:
        self._check_cancel()
        st = _state_now(arm)
        q_now = _q_of(st)
        err = max((abs(a - b) for a, b in zip(q_now, target)), default=0.0)
        if err <= MOVE_NEAR_TOL:
            self._emit("log", level="INFO", message=i18n.tr(
                "已在目标位姿 {err:.3f} rad 内（容差 {tol:g}），跳过 movej",
                err=err, tol=MOVE_NEAR_TOL))
            return
        try:
            arm.movej(list(target), speed=speed)
        except Exception as exc:  # noqa: BLE001 - 到位误差在容差内也继续
            q_now = _q_of(_state_now(arm))
            err = max((abs(a - b) for a, b in zip(q_now, target)), default=0.0)
            if err <= MOVE_NEAR_TOL:
                self._emit("log", level="WARN", message=i18n.tr(
                    "movej 未到位（{err:.3f} rad ≤ {tol:g}），继续",
                    err=err, tol=MOVE_NEAR_TOL))
            else:
                raise exc
        self._check_cancel()

    def _replay_round(self, arm: Any, traj: Trajectory, speed: float,
                      rounds_done: int, planned: int, t_start: float) -> None:
        period = 1.0 / max(5.0, float(self.params.sample_hz))
        duration = traj.duration / max(speed, 1e-9)
        t0 = time.monotonic()
        next_tick = t0
        while True:
            self._check_cancel()
            elapsed = time.monotonic() - t0
            if elapsed >= duration:
                break
            t_cmd = min(traj.duration, elapsed * speed)
            q_cmd = traj.at(t_cmd)
            dq_cmd = [float(v) * speed for v in traj.dq_at(t_cmd)]
            arm.move_js(q_cmd, dq_cmd)
            st = _state_now(arm)
            self._monitor_state(st, self.params.max_coil_c)
            total = time.monotonic() - t_start
            self._maybe_emit_tick(rounds_done, planned, total)
            self._maybe_log(rounds_done, planned, total)
            next_tick += period
            delay = next_tick - time.monotonic()
            if delay > 0.0:
                if self._cancel.wait(delay):
                    self._check_cancel()
            else:
                next_tick = time.monotonic()

    def _safe_hold(self, arm: Any) -> None:
        """取消/异常：停止在途轨迹并保持在当前实测位（不自动失能）。"""
        try:
            st = _state_now(arm)
            if not (bool(getattr(st, "enabled", False))
                    and int(getattr(st, "joint_fault", 0) or 0) == 0
                    and getattr(st, "mode_name", "") not in ("EMERGENCY", "ZERO_G")):
                return
            q = _q_of(st)
            try:
                arm.movej(q, speed=0.1)
            except Exception as exc:  # noqa: BLE001
                self._emit("log", level="WARN", message=i18n.tr(
                    "停止保持 movej 失败（{err}）；请确认机械臂状态", err=exc))
        except Exception:  # noqa: BLE001 - 清理失败不掩盖原始错误
            pass

    def run(self, arm: Any) -> Dict[str, Any]:
        params = self.params
        params.validate()
        if not math.isfinite(self.move_speed) \
                or not (0.0 < self.move_speed <= 1.0):
            raise AgingError(i18n.tr("起始位姿 movej 速度须在 (0, 1]"))
        if not math.isfinite(self.global_speed) \
                or not (0.0 < self.global_speed <= 1.0):
            raise AgingError(i18n.tr("全局速度须在 (0, 1]"))
        st = _state_now(arm)
        limits = [float(v) for v in params.max_coil_c]
        self._monitor_state(st, limits)
        initial_q = _q_of(st)
        _check_gravity(arm)
        traj = Trajectory(resolve_trajectory_path(params.trajectory))
        _check_trajectory_limits(arm, traj)
        speed, speed_info = self._compute_speed(arm, traj)
        one_round = max(0.1, traj.duration / max(speed, 1e-9))
        if int(params.cycles) > 0:
            rounds_planned = int(params.cycles)
        else:
            rounds_planned = max(1, int(float(params.duration_s) / one_round + 0.999))
        self._emit("plan", trajectory_name=traj.name,
                   trajectory_duration_s=traj.duration,
                   rounds_planned=int(rounds_planned), one_round_s=float(one_round),
                   speed=speed, requested_speed=float(params.speed),
                   auto_speed=bool(speed_info["auto_speed"]),
                   speed_cap=bool(params.speed_cap),
                   limits=list(limits), **{
                       k: v for k, v in speed_info.items()
                       if k not in ("speed", "requested_speed", "auto_speed",
                                    "speed_cap")})
        self._emit("log", level="INFO", message=i18n.tr(
            "老化：{name}，{duration:.2f}s/轮，计划 {rounds} 轮"
            "（时长目标 {target:g}s，倍率 {speed:.2f}×）",
            name=traj.name, duration=traj.duration, rounds=rounds_planned,
            target=float(params.duration_s), speed=speed))
        self._emit("log", level="INFO", message=i18n.tr(
            "摆到老化起始位姿：{q}",
            q=" ".join(f"{float(v):+.2f}" for v in traj.start())))

        rounds = 0
        elapsed = 0.0
        try:
            self._emit("phase", name="move_start")
            self._move_to_start(arm, traj.start(), self.move_speed)
            self._monitor_state(_state_now(arm), limits)
            if self._cancel.wait(0.5):
                self._check_cancel()
            self._monitor_state(_state_now(arm), limits)
            t_start = time.monotonic()
            self._emit("phase", name="replay")
            while True:
                self._check_cancel()
                if int(params.cycles) > 0:
                    if rounds >= int(params.cycles):
                        break
                elif time.monotonic() - t_start >= float(params.duration_s):
                    break
                self._replay_round(arm, traj, speed, rounds, rounds_planned,
                                   t_start)
                rounds += 1
                self.rounds = rounds
                st = _state_now(arm)
                self._monitor_state(st, limits)
                elapsed = time.monotonic() - t_start
                self.elapsed_s = elapsed
                self._maybe_emit_tick(rounds, rounds_planned, elapsed, force=True)
                self._maybe_log(rounds, rounds_planned, elapsed)

            elapsed = time.monotonic() - t_start
            self.elapsed_s = elapsed
            self._emit("log", level="INFO", message=i18n.tr(
                "老化结束：{rounds} 轮，{elapsed:.0f}s；峰值线圈 {peaks}",
                rounds=int(rounds), elapsed=float(elapsed),
                peaks=" ".join(f"{v:.1f}" for v in self.peak_coil_c)))
            self._check_cancel()
            self._emit("phase", name="home")
            self._emit("log", level="INFO", message=i18n.tr("回零"))
            arm.home()
            if self._cancel.wait(0.3):
                self._check_cancel()
            st = _state_now(arm)
            if not bool(getattr(st, "enabled", False)):
                raise AgingError(i18n.tr("老化结束回零后未保持使能"))
            self._monitor_state(st, limits)
            final_q = _q_of(st)
        except BaseException:
            self._emit("phase", name="cleanup")
            self._safe_hold(arm)
            raise

        passed = rounds >= rounds_planned
        result: Dict[str, Any] = {
            "trajectory": str(traj.path),
            "trajectory_name": traj.name,
            "trajectory_duration_s": round(float(traj.duration), 4),
            "rounds": int(rounds),
            "rounds_planned": int(rounds_planned),
            "duration_s": round(float(elapsed), 1),
            "peak_t_coil_c": [round(float(v), 1) for v in self.peak_coil_c],
            "max_coil_c": [float(v) for v in limits],
            "speed": float(speed),
            "requested_speed": float(params.speed),
            "auto_speed": bool(speed_info["auto_speed"]),
            "speed_cap": bool(params.speed_cap),
            "vel_limits": speed_info["vel_limits"],
            "speed_limits": speed_info["speed_limits"],
            "effective_limits": speed_info["effective_limits"],
            "global_speed": speed_info["global_speed"],
            "cap_speed": speed_info["cap_speed"],
            "cap_joint": speed_info["cap_joint"],
            "sample_hz": float(params.sample_hz),
            "log_every_s": float(params.log_every_s),
            "move_speed": float(self.move_speed),
            "cycles": int(params.cycles),
            "duration_target_s": float(params.duration_s),
            "initial_q": [float(v) for v in initial_q],
            "final_q": [float(v) for v in final_q],
            "firmware": str(getattr(arm, "firmware", "") or ""),
            "passed": bool(passed),
        }
        self._emit("done", result=result)
        return result
