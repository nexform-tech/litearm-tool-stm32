"""固件 IK 100Hz 负载测试器。

只调用固件后台 IK（`Arm.ik()` / `CMD_GET_IK 0x42`），**从不发送任何运动帧**
（不调用 movej/move_p/home 等）。目标位姿在启动时取一次当前工具 TCP，种子取
当前关节状态；之后按目标频率（默认 100Hz）持续请求并统计：
  - 实际速率、请求/成功数；
  - IK 失败、忙（ERR{0x42,0x05}）、超时、其它错误；
  - 单次往返延迟（平均/最大/近 N 次 P95）；
  - 周期落后次数（一次请求耗时超过 10ms 周期即记一次，并立刻发下一条，
    从而真实反映固件主循环能否支撑 100Hz IK）。
"""
from __future__ import annotations

import math
import time
import threading
from collections import deque
from dataclasses import dataclass, replace
from typing import Any, Callable, Optional

import litearm as pa


@dataclass
class IkLoadStats:
    target_hz: float = 100.0
    elapsed_s: float = 0.0
    attempts: int = 0
    ok: int = 0
    ik_fail: int = 0
    busy: int = 0
    timeout: int = 0
    other_err: int = 0
    lat_last_ms: float = 0.0
    lat_avg_ms: float = 0.0
    lat_max_ms: float = 0.0
    lat_p95_ms: float = 0.0
    achieved_hz: float = 0.0
    late_periods: int = 0


class IkLoadWorker:
    """后台 IK 负载测试线程；on_event(payload) 在轮询线程调用，交给 Qt 信号转发。"""

    #: 目标位姿模式 -> (位置幅度 m, 姿态幅度 rad)
    TARGET_MODES = {
        "current": (0.0, 0.0),
        "small": (0.03, 0.08),
        "stress": (0.10, 0.30),
    }

    def __init__(self, arm: Any, *, rate: float = 100.0, timeout: float = 1.0,
                 target_mode: str = "current",
                 on_event: Optional[Callable[[dict], None]] = None):
        self._arm = arm
        self._rate = max(1.0, float(rate))
        self._timeout = max(0.05, float(timeout))
        self._target_mode = target_mode if target_mode in self.TARGET_MODES else "current"
        self._on_event = on_event
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._stats = IkLoadStats(target_hz=self._rate)
        self._lat = deque(maxlen=1000)

    def is_running(self) -> bool:
        return self._running

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._running = True
        self._thread = threading.Thread(
            target=self._run, name="litearm-ik-load", daemon=True)
        self._thread.start()

    def stop(self, join: bool = False) -> None:
        self._stop.set()
        th = self._thread
        if join and th is not None and th.is_alive():
            th.join(timeout=min(2.0, self._timeout + 0.5))

    def _emit(self, done: bool = False, error: Optional[BaseException] = None) -> None:
        if self._on_event is None:
            return
        try:
            self._on_event({
                "worker": self,
                "done": bool(done),
                "error": error,
                "stats": replace(self._stats),
            })
        except Exception:  # noqa: BLE001 - GUI 回调失败不能拖垮测试线程
            pass

    def _make_seed(self, st: Any) -> Optional[list]:
        if st is None:
            return None
        q = list(getattr(st, "q", []) or [])
        if len(q) == 7:
            return [float(v) for v in q]
        seed = [0.0] * 7
        ax = getattr(self._arm, "bench_model_axis", None)
        if q and ax is not None and 0 <= int(ax) < 7:
            seed[int(ax)] = float(q[0])
        return seed

    def _target_pose(self, base: list, idx: int) -> list:
        amp_p, amp_r = self.TARGET_MODES[self._target_mode]
        if amp_p <= 0.0 and amp_r <= 0.0:
            return base
        th = 2.0 * math.pi * (idx % 32) / 32.0
        return [
            base[0] + amp_p * math.cos(th),
            base[1] + amp_p * math.sin(th),
            base[2] + 0.5 * amp_p * math.sin(2.0 * th),
            base[3] + amp_r * math.sin(th),
            base[4] + 0.5 * amp_r * math.cos(th),
            base[5] + amp_r * math.sin(2.0 * th),
        ]

    def _publish(self) -> None:
        if self._lat:
            vals = sorted(self._lat)
            idx = min(len(vals) - 1, max(0, int(round(0.95 * (len(vals) - 1)))))
            self._stats.lat_p95_ms = vals[idx]

    def _run(self) -> None:
        stats = self._stats
        error: Optional[BaseException] = None
        t_start = time.monotonic()
        try:
            pose = self._arm.get_tool_tcp(timeout=0.6).value
            if pose is None:
                raise pa.TransportError("IK 负载测试：读不到当前 TCP 位姿")
            pose = [float(v) for v in pose]
            st = self._arm.get_state(refresh=True, timeout=0.6).value
            seed = self._make_seed(st)
            if self._stop.is_set():
                return
            period = 1.0 / self._rate
            t_start = time.monotonic()
            next_due = t_start
            last_emit = t_start
            call_idx = 0
            while not self._stop.is_set():
                now = time.monotonic()
                if now < next_due:
                    if self._stop.wait(next_due - now):
                        break
                t0 = time.perf_counter()
                try:
                    target = self._target_pose(pose, call_idx)
                    call_idx += 1
                    q = self._arm.ik(target, seed, timeout=self._timeout)
                    stats.ok += 1
                    if seed is None and q is not None and len(q) == 7:
                        # 台架/非 7 轴场景：SDK 首次自行取种子；之后用解固定种子，
                        # 避免每次请求额外读状态帧干扰 100Hz 负载测量。
                        seed = [float(v) for v in q]
                except pa.IKError:
                    stats.ik_fail += 1
                except pa.CommandRejectedError as e:
                    if getattr(e, "cmd", None) == 0x42 and getattr(e, "code", None) == 0x05:
                        stats.busy += 1
                    else:
                        stats.other_err += 1
                except pa.MotionTimeoutError:
                    stats.timeout += 1
                except Exception:  # noqa: BLE001 - 链路/帧错误归其它并继续统计
                    stats.other_err += 1
                t1 = time.perf_counter()
                lat_ms = (t1 - t0) * 1000.0
                stats.attempts += 1
                stats.lat_last_ms = lat_ms
                self._lat.append(lat_ms)
                stats.lat_avg_ms = sum(self._lat) / len(self._lat)
                if lat_ms > stats.lat_max_ms:
                    stats.lat_max_ms = lat_ms
                self._publish()
                now_end = time.monotonic()
                stats.elapsed_s = max(0.0, now_end - t_start)
                stats.achieved_hz = (stats.attempts / stats.elapsed_s
                                     if stats.elapsed_s > 0 else 0.0)
                next_due += period
                if now_end > next_due:
                    stats.late_periods += 1
                    next_due = now_end
                if now_end - last_emit >= 0.25:
                    last_emit = now_end
                    self._emit()
        except Exception as e:  # noqa: BLE001 - 初始化失败交给 GUI 显示原因
            error = e
        finally:
            if stats.attempts and stats.elapsed_s <= 0:
                stats.elapsed_s = max(0.0, time.monotonic() - t_start)
                stats.achieved_hz = (stats.attempts / stats.elapsed_s
                                     if stats.elapsed_s > 0 else 0.0)
            self._running = False
            self._emit(done=True, error=error)
