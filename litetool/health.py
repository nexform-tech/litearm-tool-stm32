"""STM32 健康快照分析 —— 增量、占用率与“注意”判定的纯 Python 层。

固件 1.21.0 的 `CMD_GET_HEALTH 0x64` 返回开机累计计数器；本模块负责：
- 与上一次快照差分（32 位回绕 / 重启检测），把“累计值”变成“当前是否还在丢”；
- 计算 CPU 控制拍负载、Flash/RAM/采集缓冲占用率；
- CAN PSR 总线状态解码；
- 给出仅用于界面提示的 `attention`（不参与任何安全决策）。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional

UNAVAILABLE = 0xFFFFFFFF

#: 需要计算每秒/每次新增量的累计计数器。
COUNTER_FIELDS = (
    "loop_overrun_cnt",
    "can_rx_lost0", "can_rx_lost1", "can_tx_fail",
    "usb_reply_dropped", "usb_tx_dropped", "usb_crc_err",
    "can_rx_badlen", "can_rx_unexpected",
)


def wrap_delta(new: Any, old: Any) -> int:
    """32 位无符号计数器的差值（回绕安全）。"""
    return (int(new) - int(old)) & 0xFFFFFFFF


def bus_state_from_psr(psr: Any) -> str:
    """FDCAN PSR -> 可读状态键（与固件 gsusb_bus_state 同口径）。"""
    p = int(psr or 0)
    if p & 0x80:
        return "bus_off"
    if p & 0x20:
        return "error_passive"
    if p & 0x40:
        return "error_warning"
    return "active"


def _pct(used: Any, total: Any) -> Optional[float]:
    try:
        u = int(used)
        t = int(total)
    except (TypeError, ValueError):
        return None
    if u == UNAVAILABLE or t <= 0:
        return None
    return 100.0 * u / t


@dataclass
class HealthAnalysis:
    deltas: Dict[str, int] = field(default_factory=dict)
    cpu_last_pct: float = 0.0
    cpu_peak_pct: float = 0.0
    bus_state: str = "active"
    flash_pct: Optional[float] = None
    ram_pct: Optional[float] = None
    log_pct: Optional[float] = None
    link_delta: int = 0
    ik_duty_avg_pct: float = 0.0
    ik_duty_max_pct: float = 0.0
    total_load_pct: float = 0.0
    attention: bool = False


def analyze(prev: Any, snap: Any, *, ik_active: bool = True) -> HealthAnalysis:
    """对比上一次快照（None 表示首次），输出派生指标与注意标记。

    `ik_active=False` 时不把固件 IK 统计计入总负载/注意（固件窗口平均会保留
    上一次测试的历史值，停止 IK 测试后不应让健康状态一直“注意”）。
    """
    deltas: Dict[str, int] = {}
    for f in COUNTER_FIELDS:
        new = getattr(snap, f, 0)
        old = getattr(prev, f, 0) if prev is not None else new
        deltas[f] = wrap_delta(new, old)

    budget = int(getattr(snap, "loop_budget_cyc", 0) or 0)
    last = int(getattr(snap, "loop_last_cyc", 0) or 0)
    peak = int(getattr(snap, "loop_max_cyc", 0) or 0)
    cpu_last = (100.0 * last / budget) if budget > 0 else 0.0
    cpu_peak = (100.0 * peak / budget) if budget > 0 else 0.0

    bus = bus_state_from_psr(getattr(snap, "can_psr", 0))
    flash_pct = _pct(getattr(snap, "flash_used_bytes", UNAVAILABLE),
                     getattr(snap, "flash_total_bytes", 0))
    ram_pct = _pct(getattr(snap, "ram_static_used_bytes", UNAVAILABLE),
                   getattr(snap, "ram_total_bytes", 0))
    log_pct = _pct(getattr(snap, "log_capture_samples", 0),
                   getattr(snap, "log_capture_capacity", 0))

    link_delta = sum(deltas[f] for f in COUNTER_FIELDS
                     if f != "loop_overrun_cnt")
    # 固件 IK 耗时（480MHz DWT cycle）按 100Hz（10ms=4.8M cycle）折算占空比；
    # 估算总负载 = 控制拍负载（TIM3）+ IK 主循环占空比（两者时间不重叠可近似相加）。
    ik_avg = int(getattr(snap, "ik_avg_cyc", 0) or 0) if ik_active else 0
    ik_max = int(getattr(snap, "ik_max_cyc", 0) or 0) if ik_active else 0
    ik_duty_avg = 100.0 * ik_avg / 4_800_000.0
    ik_duty_max = 100.0 * ik_max / 4_800_000.0
    total_load = cpu_last + ik_duty_avg
    attention = bool(
        deltas["loop_overrun_cnt"] > 0
        or cpu_last >= 80.0 or cpu_peak >= 95.0
        or total_load >= 80.0
        or link_delta > 0
        or bus != "active"
        or (flash_pct is not None and flash_pct >= 85.0)
        or (ram_pct is not None and ram_pct >= 85.0)
    )
    return HealthAnalysis(
        deltas=deltas,
        cpu_last_pct=cpu_last,
        cpu_peak_pct=cpu_peak,
        bus_state=bus,
        flash_pct=flash_pct,
        ram_pct=ram_pct,
        log_pct=log_pct,
        link_delta=link_delta,
        ik_duty_avg_pct=ik_duty_avg,
        ik_duty_max_pct=ik_duty_max,
        total_load_pct=total_load,
        attention=attention,
    )


class HealthMonitor:
    """保存上一次快照；重启（uptime 回退）或 reset() 后重新开始差分。"""

    def __init__(self):
        self.prev: Any = None
        self.last_ok: Optional[float] = None
        self.failures: int = 0
        self.unsupported: bool = False

    def reset(self) -> None:
        self.prev = None
        self.last_ok = None
        self.failures = 0
        self.unsupported = False

    def accept(self, snap: Any, now: float, *, ik_active: bool = True) -> HealthAnalysis:
        prev = self.prev
        if prev is not None and int(getattr(snap, "uptime_ticks", 0)) < int(
                getattr(prev, "uptime_ticks", 0)):
            prev = None       # MCU 重启：累计计数从 0 重新开始
        res = analyze(prev, snap, ik_active=ik_active)
        self.prev = snap
        self.last_ok = now
        self.failures = 0
        self.unsupported = False
        return res

    def fail(self, now: float) -> None:
        self.failures += 1

    def mark_unsupported(self, now: float) -> None:
        self.unsupported = True
        self.failures += 1
