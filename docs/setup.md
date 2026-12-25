English | [简体中文](setup.zh-CN.md)

This guide installs LiteArm Tool STM32, verifies it with the offline test suite, and connects it to an arm.

# Setup

## Prerequisites

- Python 3.10 or newer. CI runs 3.12; the tests also pass on 3.13.
- `pip` and a C toolchain are not required. The GUI ships as wheels.
- A Linux user in the `dialout` group, or root, to open `/dev/ttyACM0`.
- An arm running firmware `27961a1+` if you need parameter readback (0x2B/0x2C).

## 1. Install dependencies

`litearm-python` 1.8.0 or newer is not on PyPI yet. The latest PyPI release lacks the APIs this tool uses (including `usb_interface_number`, required to tell the arm CDC port from the gripper CDC port on firmware ≥ 1.17.0). Install the pinned `v1.8.0` tag, then the remaining dependencies:

```bash
cd litearm-tool-stm32
pip install "litearm-python @ git+https://github.com/nexform-tech/litearm-python.git@v1.8.0"
pip install -r requirements.txt
```

The `v1.8.0` tag must be published from the SDK's `feat/cdc-interface-port` branch before the pinned install, CI or release build can resolve; until then, use the local editable checkout below.

Optional gripper support (all platforms; `litegrip-python[serial] >= 1.4.0`, not on PyPI before the 1.4.0 release) is a separate requirement:

```bash
pip install -r requirements-gripper.txt
```

If you work on the SDK locally, install it editable instead and skip the first command:

```bash
pip install -e ../litearm-python
```

**Do not** run `pip install -e .` in this repository. The flat layout (`presets/`, `templates/`, `litetool/`) makes setuptools package discovery fail. Tests use `pythonpath = ["."]` from `pyproject.toml` instead.

## 2. Build

There is no build step. The application runs from source:

```bash
python3 main.py
```

## 3. Verify

Run the offline suite. It needs no hardware:

```bash
QT_QPA_PLATFORM=offscreen python3 -m pytest -q
```

Expected result: `828 passed, 13 skipped` (a few skips depend on the host, e.g. `dpkg-deb` or the firmware tree).

Then start the GUI, choose the serial port, and connect. The top bar shows the firmware version, for example `Litearm1.4.0-7J`, and the status indicator turns green.

## Troubleshooting

**`ModuleNotFoundError: No module named 'litearm'`**

The SDK is not installed. Run the pinned `pip install` command from step 1. A PyPI install does not satisfy the `litearm-python>=1.8.0` requirement (the latest PyPI release lacks `usb_interface_number`).

**`Permission denied: /dev/ttyACM0`**

Add your user to the `dialout` group and log in again:

```bash
sudo usermod -aG dialout "$USER"
```

**`qt.qpa.plugin: Could not load the Qt platform plugin "xcb"`**

Run the tests headless with `QT_QPA_PLATFORM=offscreen`, or install the Qt system libraries (`libegl1`, `libgl1`, `libxkbcommon-x11-0`, `libdbus-1-3`) for a desktop session.

**Parameter page reports that readback is unsupported**

The firmware predates `27961a1`. Readback on 0x2B/0x2C is unavailable; writes still work. Update the firmware.
