"""STM32 健康快照后台轮询器。

为什么不走 SdkWorker.submit：
`movej`/`move_l` 等 SDK 调用会在所有者线程里一直等到到位（可能十几秒），
期间 SdkWorker.busy=True、任务队列阻塞；健康观测恰恰最需要在运控期间更新。
本模块用独立后台线程并发调用 `Arm.get_health()`——SDK 传输层已有写锁串行化
帧写入，读线程按应答 id 分发（`RSP_HEALTH` 专属队列），与运动等待互不干扰。
只做只读查询，不改变 SdkWorker 的所有权模型；失败由回调交给 GUI 显示过期。
"""
from __future__ import annotations

import threading
from typing import Any, Callable, Optional


class HealthPoller:
    """1Hz（可配置）后台健康快照轮询；可随时 start/stop/poke。"""

    def __init__(self, get_arm: Callable[[], Any],
                 on_result: Callable[[Any, Optional[BaseException]], None],
                 *, interval: float = 1.0, timeout: float = 0.8,
                 should_poll: Optional[Callable[[], bool]] = None):
        self._get_arm = get_arm
        self._on_result = on_result
        self._interval = max(0.05, float(interval))
        self._timeout = max(0.1, float(timeout))
        self._should_poll = should_poll or (lambda: True)
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run, name="litearm-health", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        th = self._thread
        self._thread = None
        if th is not None and th.is_alive():
            th.join(timeout=1.5)

    def poke(self) -> None:
        """立刻唤醒一轮轮询（连接建立/恢复后调用，避免等满一个周期）。"""
        self._wake.set()

    def _run(self) -> None:
        while not self._stop.is_set():
            if self._should_poll():
                arm = self._get_arm()
                if arm is not None:
                    val = None
                    err: Optional[BaseException] = None
                    try:
                        val = arm.get_health(timeout=self._timeout)
                    except Exception as e:  # noqa: BLE001 - 失败交给 GUI 降级显示
                        err = e
                    if not self._stop.is_set():
                        try:
                            self._on_result(val, err)
                        except Exception:  # noqa: BLE001 - 回调失败不能拖垮轮询线程
                            pass
            self._wake.wait(self._interval)
            self._wake.clear()
