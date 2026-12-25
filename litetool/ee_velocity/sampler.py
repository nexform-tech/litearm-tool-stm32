"""Background state sampler.

``Arm.get_state(refresh=True)`` waits for the next status frame; sampling runs
in its own thread while the motion call blocks the worker thread.  The sampler
deliberately swallows read errors: a dropped frame must not abort a motion in
progress.  ``safety.check_healthy`` decides validity afterwards.

An optional ``on_live`` callback receives throttled live samples for the GUI
(current TCP speed / temperature); it runs in the sampler thread.
"""
from __future__ import annotations

import threading
import time


class StateSampler(threading.Thread):
    """Collect ``(t_monotonic, q, dq)`` rows until ``stop()``."""

    def __init__(self, arm, on_live=None, live_hz: float = 20.0) -> None:
        super().__init__(daemon=True)
        self._arm = arm
        self._stop_evt = threading.Event()
        self._on_live = on_live
        self._live_period = (1.0 / live_hz) if live_hz and live_hz > 0 else 0.0
        self.rows: list[tuple[float, list[float], list[float]]] = []
        self.errors: int = 0
        self.max_temp_peak: float = 0.0

    def run(self) -> None:  # pragma: no cover - requires hardware or fake timing
        last_live = 0.0
        while not self._stop_evt.is_set():
            try:
                state = self._arm.get_state(refresh=True, timeout=0.3).value
                if state is None:
                    continue
                now = time.monotonic()
                q = [j.q for j in state.joints]
                dq = [j.dq for j in state.joints]
                self.rows.append((now, q, dq))
                try:
                    temp = max((float(j.t_coil) for j in state.joints), default=0.0)
                    if temp > self.max_temp_peak:
                        self.max_temp_peak = temp
                except Exception:  # noqa: BLE001
                    temp = 0.0
                if self._on_live is not None and (
                        self._live_period <= 0.0 or now - last_live >= self._live_period):
                    last_live = now
                    try:
                        self._on_live({"t": now, "q": q, "dq": dq, "temp": temp})
                    except Exception:  # noqa: BLE001 - live UI failure never aborts motion
                        pass
            except Exception:
                self.errors += 1
                time.sleep(0.001)

    def stop(self) -> list[tuple[float, list[float], list[float]]]:
        self._stop_evt.set()
        self.join(timeout=1.0)
        return self.rows
