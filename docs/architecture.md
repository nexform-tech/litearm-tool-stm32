English | [简体中文](architecture.zh-CN.md)

This document describes the structure of LiteArm Tool STM32 for developers who change the GUI, command path, or parameter catalog.

# Architecture

## Context

The tool is a PyQt5 desktop application that talks to LiteArm STM32 firmware over a USB CDC serial port. It shows motor state at 100 Hz, plots recent history, dispatches control and motion commands, and edits runtime parameters.

The tool does not implement hard safety. Slew limits, soft limits, invalid-value rejection, the watchdog, and the emergency-stop fallback belong to the firmware. The tool implements only the operator-intent layer: confirmation dialogs, motion-page locking, parameter range checks, and the emergency-stop bypass.

Constraints:

- Each serial port has one owner. The arm CDC (USB interface 1) belongs to `SdkWorker`; the gripper CDC (interface 3) / Linux SocketCAN belongs to `GripperWorker`. The firmware pushes arm status at 100 Hz.
- Firmware >= 1.17.0 exposes two CDC interfaces with the same VID:PID; port roles are resolved by USB interface number, never by guessing.
- Commands are request/response with ACK and ERR frames. A queued command must never block the emergency stop.
- The parameter catalog must be usable without Qt so tests and YAML import/export share it.

## Components

| Component | Responsibility | Depends on |
|---|---|---|
| `litetool/sdk_worker.py` | Sole owner thread of `litearm.Arm`: task queue, state polling, status hook, auto-reconnect with per-session generation token | `litearm`, `plot_model`, `i18n` |
| `litetool/ports.py` | Serial enumeration; board CDC role by USB interface (arm 1 / gripper 3); reconnect/upgrade candidates that never guess across multiple boards | `litearm.transport`, `pyserial`, `i18n` |
| `litetool/gripper.py` | Optional LiteGrip owner thread: task queue, keepalive, bypass stop/release, channel enumeration, connect-error classification | `litegrip` (optional), `pyserial`, `ports`, `i18n` |
| `litetool/params_io.py`, `model_io.py`, `hyy_config.py` | Parameter/model shape layer over `litearm.Arm` and YAML files | `litearm`, `PyYAML` |
| `litetool/param_catalog.py`, `tuning_guide.py`, `*_en.py` | Parameter mirror, roles/hints/details, tuning guide (Qt-free) | Standard library, `i18n` |
| `litetool/checks.py`, `diagnostics.py`, `obs.py` | Intent confirmation/lock checks, error texts and diagnostics bundles, structured JSONL logging | Standard library |
| `litetool/plot_model.py` | Thread-safe ring buffer of recent states | Standard library |
| `litetool/dfu/*` | USB DFU (DfuSe) image/job/controller engine plus fake device for tests | `pyusb`, `libusb-package` |
| `litetool/scene/*` | 3D digital twin: URDF/STL loading, FK, view | PyQt5, `pyqtgraph`, PyOpenGL, `numpy` |
| `litetool/i18n.py`, `i18n_en.py`, `gui/i18n_ui.py`, `gui/prefs.py` | UI language state, Chinese-source `tr()` with fallback, English table, static-text registry, per-machine preferences | Standard library, PyQt5 |
| `litetool/gui/bridge.py` | Cross-thread Qt signal bridge for worker callbacks | PyQt5 |
| `litetool/gui/main_window.py` | Window assembly, navigation, top bar, emergency/lock/Δq flows, upgrade reconnect | All GUI modules |
| `litetool/gui/pages/*_page.py` | Monitor, plot, machine/joint/cartesian/zero-G, fault, parameters, motion, gripper, firmware, installation, capture, log, scene, activation, settings, diag, guide pages | PyQt5, `pyqtgraph` |

## Data flow

```text
USB CDC (interface 1) ──▶ SdkWorker thread ──▶ state hook ──▶ PlotModel ring buffer ──▶ 30 Hz plot
                                │
GUI 20 Hz tick ◀── locked state snapshot
GUI action ──▶ SdkWorker task queue ──▶ litearm.Arm ──▶ USB CDC (interface 1)

Gripper page GUI ──▶ GripperWorker task queue ──▶ LiteGrip ──▶ CDC interface 3 (slcan) / Linux can0
Gripper page GUI ◀── Qt signals (task/log/online) ── GripperWorker thread
```

Read path: `SdkWorker` is the only reader of the arm port. It polls `litearm.Arm` and forwards states through the SDK status hook to the GUI; the GUI samples a locked snapshot at 20 Hz and redraws at 30 Hz. The gripper page polls its worker's state snapshot at 10 Hz.

Write path: GUI actions submit tasks to the owner thread's queue; workers serialize commands and report results back through callbacks (arm) or queued Qt signals (gripper). Arm emergency stop and gripper stop/release use dedicated bypass paths that do not wait behind the task queue. Firmware upgrade runs the DFU engine, then asks the main window to reconnect using the last known arm port filtered by USB interface role.

## Boundaries

- This repository contains the host tool, its parameter mirror, presets, and offline tests.
- Firmware, motor control, and hard safety live in `litearm-stm32`.
- The serial protocol SDK lives in `litearm-python`.
- Hardware acceptance steps are documented in the README; they are not automated here.

## Decisions

- **USB CDC for the arm; gripper serial first, Linux can0 optional.** The firmware owns the motor CAN domain, so the arm uses the USB CDC command port. The gripper uses its own CDC serial port (slcan, USB interface 3, all platforms; firmware ≥ 1.17.0) and Linux may instead use a gs_usb SocketCAN interface (`can0`); the two entries share one CAN bus and are mutually exclusive in firmware.
- **The firmware is the safety authority.** Duplicating limits in the GUI would create two sources of truth that can disagree.
- **Single command worker.** One serial port cannot serve concurrent readers safely; serializing commands keeps ACK pairing unambiguous.
- **Pure-Python catalog.** `param_catalog.py` and `tuning_guide.py` carry no Qt imports so tests, YAML import/export, and the UI use the same definitions.
- **Automatic status-frame layout detection.** Firmware 1.4.x and 1.5.0 use different frame lengths; the decoder selects the layout from the length instead of requiring a version flag.
