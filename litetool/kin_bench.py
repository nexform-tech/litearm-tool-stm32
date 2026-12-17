"""KIN_BENCH 回执读取 —— 兼容固件 1.14.4 的第 3 帧 ``LINKS ...``。

背景：
  固件 <=1.14.3 把 KIN_BENCH 拆成连续 2 帧（耗时帧 + LINK 诊断帧）；固件 1.14.4
  起同一 ``RSP_KIN_BENCH(0x4A)`` 再追加第 3 帧 ``LINKS rxs0=... rxs6=...``，
  携带逐轴合法状态帧计数。SDK 2.5.0 仍只收 2 帧（``_KIN_BENCH_FRAMES = 2``），
  第三个 ``0x4A`` 帧会留在 SDK 的应答队列里；不处理时，连续两次 KIN_BENCH 还会
  把上一轮的第 3 帧错当成下一轮的第 1 帧。

本模块在 ``arm.diag.kin_bench()`` 之后补收一帧：
  * 新 SDK 已把 LINKS 收进 raw（raw 含 ``LINKS``）→ 直接返回，不再多等；
  * 旧 SDK 只收 2 帧 → 用 ``RSP_KIN_BENCH`` 的 ``expect`` 再等一个短窗口，
    把第 3 帧合并进 raw / link；
  * 旧固件（只有 2 帧）→ ``expect`` 超时，原样返回，不报错。

SDK 自身支持第 3 帧后，这里会因 raw 已含 ``LINKS`` 自动跳过，无需改调用方。
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any

from litearm import _protocol as P
from litearm.errors import MotionTimeoutError, TransportError

#: 第 3 帧等待窗口（第 1.14.4 固件紧跟第 2 帧发；老固件靠超时退出）
KIN_BENCH_LINKS_WAIT_S = 0.5


def read_kin_bench(arm: Any, timeout: float = 8.0, *,
                   links_wait_s: float = KIN_BENCH_LINKS_WAIT_S):
    """读 ``KIN_BENCH`` 并补收 1.14.4 的 ``LINKS`` 帧，返回与 SDK 同形状的 ``Msg``。"""
    msg = arm.diag.kin_bench(timeout=timeout)
    res = getattr(msg, "value", None)
    raw = str(getattr(res, "raw", "") or "")
    if res is None or "LINKS" in raw:
        return msg

    require = getattr(arm, "_require", None)
    if not callable(require):
        return msg
    try:
        _, payload = require().expect(
            P.RSP_KIN_BENCH, links_wait_s, "kin_bench(LINKS)",
            raise_on_err=False, echo_cmd=P.CMD_KIN_BENCH)
    except (MotionTimeoutError, TransportError):
        return msg
    except Exception:  # noqa: BLE001 - 补收是兼容性尝试，不因私有接口变化打断自检
        return msg

    extra = payload.decode(errors="replace") if payload else ""
    if not extra:
        return msg
    try:
        from litearm import parse_kin_bench
        merged = parse_kin_bench(raw + extra)
        res2 = replace(res, raw=merged.raw, timings=merged.timings, link=merged.link)
        return replace(msg, value=res2)
    except Exception:  # noqa: BLE001 - 解析失败时保留原两帧结果
        return msg
