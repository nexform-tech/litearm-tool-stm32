English | [简体中文](README.zh-CN.md)

# LiteArm Tool STM32

Desktop host tool for the LiteArm motion-control firmware (`litearm-stm32`, STM32H723).

**All application-level interaction goes through [`litearm-python`](https://github.com/nexform-tech/litearm-python)** —
the tool no longer carries its own protocol implementation; it only provides the UI, the
operator-intent safety layer, and the tuning ledger. Transport is the onboard composite USB
device (VID:PID `1d50:606f`): the arm uses its CDC command port (USB interface 1, Windows
`MI_01`; `/dev/ttyACM*` on Linux), and on firmware ≥ 1.17.0 the gripper has its own CDC serial
port (interface 3, Windows `MI_03`, slcan) alongside the existing gs_usb interface (interface 0,
Linux `can0`). On older firmware only the arm CDC and gs_usb are present. The **one exception**
is the firmware upgrade page: the STM32 ROM bootloader is a separate USB DFU device
(`0483:DF11`), driven directly through pyusb (see [Firmware upgrade](#firmware-upgrade-usb-dfu));
it is not an application-level command and has no `litearm-python` API.

Requires `litearm-python >= 1.8.0` (adds `usb_interface_number`, used to tell the arm and gripper
CDC ports apart on firmware ≥ 1.17.0; the 1.8.0 SDK line includes the 1.12.3 fault-detail-on-demand query).

## Architecture

```text
GUI main thread ──submit(fn)──▶ task queue ──▶ SdkWorker thread ──▶ litearm.Arm ──▶ USB CDC
     ▲                                             │
     └────── 20 Hz read worker.state  ◀────────────┘   100 Hz state hook → plot ring buffer
```

**The serial port has exactly one owner.** `litearm.Arm` is designed for a single consumer:
`_Ack.expect` / `pump` / `_read_status` all pull frames from the same port. If the GUI polls
state while also sending commands (two reader threads), the state poll eats the command's ACK —
which shows up as a **random** "no reply (timeout)".

So every SDK call is funnelled through the `SdkWorker` thread in `litetool/sdk_worker.py`:
when idle it calls `get_state(refresh=True)` (the firmware pushes at 100 Hz, so this call is
itself the 100 Hz state source); when a task arrives it runs the task. The two are serialized.
The SDK is **unmodified**.

**The single private coupling** (guarded by `tests/test_sdk_hook.py`): wrapping
`Arm._a._on_status` lets frames consumed inside blocking calls such as `movej` reach the plot.
Without it the plot would freeze during motion — exactly when the waveform matters most. If the
hook cannot be attached, `_attach_state_hook()` **raises** instead of degrading silently.

## UI

Top bar (port / connect / firmware version / motion unlock / ⛔ emergency stop) + a **persistent
status strip** (mode / enabled / six safety flag lamps / dropped frames / frame rate) +
three navigation groups on the left + a collapsible log at the bottom.

| Group | Page | What it does |
| --- | --- | --- |
| Monitor | **Overview** | Per-joint state table + 100 Hz three-pane linked plot (the old "Monitor" and "Plot" pages merged; one click enlarges the plot; CSV export of the selected joints with units, temperatures and drive error codes) |
| | **3D** | Read-only digital twin: URDF + STL, base/tool axes, TCP marker; 100 Hz state smoothed to 60 Hz; LOD by default (~45k triangles); never touches the serial port |
| | **Capture** | Firmware 300 Hz control-tick capture: record / progress / read-back preview / export raw bytes / export the parsed samples as CSV |
| | **Logs** | Structured JSONL: live view / filter by level, category and text / raw-record detail / history read-back across restarts / export JSONL |
| | **Faults** | Per-axis fault reasons (`0x51` on demand when `flags` bit11 is set) + flags + `drop_hold`; all 7 axes on one screen, reason and action in separate columns |
| Operate | **Machine** | Enable / disable / reset / clear faults / home / global speed / park / read state / reset reason |
| | **Joints** | `move_j` / `move_js` / single-joint `move_mit` / whole-arm `move_mit_all`; live measured angles and [Fill from current angles]; one-click ready pose `[0, 0.5, 0, -1, 0, 0.6, 0]` (trimmed/padded to the axis count); explicit `movej` takeover. Target boxes are re-synced to the final measured position after home and Cartesian moves (a joint-page `movej` leaves a freshly typed target untouched) |
| | **Cartesian** | Read TCP / `ik` solve / `move_p` / `movel` (straight line) / base- or tool-frame jog (hold to run, release to stop) / controlled stop / one-click ready pose (the same joint-space `movej` path as the joint page) |
| | **Zero-G** | Hand-guiding (keep-alive is maintained by the SDK background thread; this tool sends no heartbeat frames) |
| | **Gripper** | LiteGrip (gripper CDC serial on all platforms, or Linux `can0`): connect / enable / open / close / grasp / zero-torque stop / telemetry / calibration / write zero |
| Tuning | **Parameters** | Joint parameters and the 0x26/0x27/0x28 feed-forward family: read back / edit and send / ff_mask / batch import-export / persist to flash / factory reset |
| | **Motion limits** | Per-joint `speed_limit / vel_max / acc_max / jerk` (`0x0D/0x0E`, RAM-only; reboot restores firmware defaults) |
| | **Tuning guide** | Formulas and symbol mapping, read-before-you-start notes, symptom→parameter quick table, expandable per-parameter details |
| | **Diagnostics** | `KIN_BENCH` self-test, reset reason, link counters (CRC / queue full / CAN failures / control-tick overruns / 1.14.4 health accounting rq/rpy/rdrop/raa4/cmu and per-axis rxs0..6), error-code text, diagnostics bundle |
| | **Activation** | Read the device license record (UID / state / customer id / issue date); online registration to activate an unactivated arm (`0x2F` / `0x3F`) |
| | **Firmware upgrade** | USB DFU (`0483:DF11`): pick and inspect an image (version / size / address range / SHA / holes), disarm and enter the ROM bootloader — or start from a board already sitting in it — flash with read-back verification, progress / cancel / result |
| | **Settings** | Interface language: follow the system / 简体中文 / English; applies immediately without restart and is remembered per machine |

### Global speed

The Machine page has one **global speed** (0..100%, applied with [Apply]) and it is the only
speed control. Every motion that carries a speed parameter sends it directly as `value/100`
(0..1.0) — `movej` (including both ready-pose buttons), `move_p`, `movel`, and jog. The Joints
and Cartesian pages have no speed fields of their own. The startup value comes from
`config.yaml`'s `default_speed` (0.2 → 20%, a slow start). The firmware's own `0x21` governor
(1.5.1+, `min(sp, value/100)`) stays in place as a hardware-side cap. Because `0x21` has no
readback and the firmware governor survives host sessions, the tool re-writes it on connect,
reset, and disable so a percentage left by a previous session cannot silently cap every move.
At 0% the tool refuses motion instead of sending a zero-speed trajectory.

### Interface language

The UI ships in Simplified Chinese and English. Switch in **Settings → Language**; the change
applies immediately (no restart) and is stored per machine with `QSettings`. The default follows
the desktop language — on Linux that honours `LANGUAGE` before `LC_ALL`/`LANG`, so a Chinese
desktop with an English terminal still starts in Chinese. `config.yaml`'s
`language: auto | zh | en` sets the deployment default, a per-machine choice wins over it, and
`--lang zh|en` overrides only the current run. SDK error-code text uses the same locale
(`litearm.describe_*`).

## Coverage: SDK public surface → UI entry

Every public method of `litearm-python` v1.8.0+ has an entry point (`tests/test_sdk_hook.py`
watches whether the SDK side of this table still exists; `tests/test_pages_sdk.py` watches
whether the UI is actually wired to it).

| SDK | UI entry |
| --- | --- |
| `connect` / `close` / `reconnect` | Top bar connect / disconnect (reconnect = disconnect then connect) |
| `firmware` / `n` / `last_reset_reason` | Top-bar firmware version, Machine page, Diagnostics page |
| `enable` / `disable` / `reset` / `clear_faults` | Machine page (the last three ask for confirmation) |
| `emergency_stop` | Top bar ⛔ emergency stop (**queue-jumping** path, see "Safety model") |
| `home` | Machine page [Home] (confirmation + Δq hint) |
| `set_speed` | Machine page global speed (0..100 integer percent; sent directly as each motion's speed parameter, see "Global speed") |
| `park` / `set_motion_mode` | Machine page [Park]. The firmware only recognizes `mode=0` (park); other values return ACK without changing the mode, so no useless knob is exposed |
| `movej` | Joints page (Δq confirmation above the threshold) |
| `move_js` | Joints page, single shot (the page states the 0.1 s watchdog semantics) |
| `send_mit` / `send_mit_all` | Joints page, single joint / whole arm, single frame |
| `move_p` | Cartesian page (pose-magnitude confirmation above the threshold) |
| `move_l` | Cartesian page [movel] and hold-to-run jog (requires firmware `LITEARM_CART_PLAN`) |
| `ik` | Cartesian page [Solve IK] (computes only, never moves; the seed may be the current measured angles) |
| `get_tcp` | Cartesian page [Read current TCP pose], Overview |
| `get_state` | 100 Hz continuous feed (status strip + overview table + plot) |
| `get_status_now` | Machine page [Read state GET_STATUS] |
| `get_state().fault_detail_available` / `get_fault_detail()` | Faults page (query `0x51` once when bit11 is set; older firmware shows "reason unavailable") |
| `describe` / `describe_fault` / `describe_exc` | Faults page / log: error code → title + cause + action; unregistered codes are never blank |
| `zero_g` / `zero_g_start` / `zero_g_stop` / `zero_g_active` / `zero_g_error` | Zero-G page (buttons follow the **actual** state; a broken keep-alive shows its reason) |
| `set_ff_mask` / `get_ff_mask` / `ff_preset` | Parameters page ff_mask checkbox group |
| `set_ff_vec` / `get_ff_vec` | Parameters page per-joint vectors (1.14.3: 1..11, 15..31; 12..14 removed) |
| `set_ff_scalar` / `get_ff_scalar` | Parameters page global scalars (1.14.3: 1..8, 11, 17, 18, 32..34; 10 and 12..16 removed) |
| `set_gravity_scale` / `set_inertia_scale` | Parameters page `gravity_scale` / `inertia_scale` vectors (named wrappers over the same 0x26 items 7/8) |
| `set_payload` / `set_gravity_vector` | Parameters page `payload_mass` / `payload_com` / `gravity` scalars (0x28 items 4/5/6) |
| `save_params` | Parameters page [Persist to flash] (confirmation; the arm must be disabled) |
| `params.get_joint_param` / `all_joint_params` | Parameters page [Refresh current] |
| `params.set_joint_param` / `set_joint_limits` | Parameters page per-joint send (limits are sent as a pair) |
| `params.set_joint_motion` / `get_joint_motion` | Motion limits page per-joint speed/vel/acc/jerk (`0x0D/0x0E`, RAM-only) |
| `params.reset_factory` | Parameters page [Factory reset] |
| `license` / `activate` | Activation page (read UID/state; online registration with read-back when unactivated) |
| `enter_dfu` | Firmware upgrade page (disarm → enter the ROM bootloader; the DfuSe engine lives in `litetool/dfu/`, not in the SDK) |
| `log.start` / `stop` / `reader` / `capture` / `dump` | Capture page |
| `LogReader.total` / `wait_for` / `read_all` / `iter_chunks` / `samples` | Capture page progress / read-back preview / full capture |
| `diag.kin_bench` | Diagnostics page [Run KIN_BENCH self-test] (collects the 1.14.4 third `LINKS` frame; compatible with old SDK/firmware) |
| `find_cdc_port` | Top-bar port drop-down (`litetool/ports.py` also lists every candidate; the onboard CDC port is always first) |

## Safety model (important)

**The firmware is the authority for every hard protection**: slew limits, soft limits, NaN and
invalid-value rejection, watchdog fail-soft, and the emergency-stop backstop all live in the
STM32 and do not depend on the host tool being online. This tool does **not** duplicate them.

The tool covers only the operator-intent layer the firmware cannot enforce:

1. **Motion unlock (one global switch).** After ticking "the arm is clear and the emergency stop
   is reachable" in the top bar, the Machine [Home] / Joints / Cartesian / Zero-G pages are
   released. **Disconnect, emergency stop, FAULT/latch, and reset** all retract the unlock.
   Ticking it while disconnected is refused.
   *Why one global switch instead of one per page*: the risk is "sending a large motion by
   mistake", which belongs to the command, not to a page; four independent switches only train
   people to tick them all reflexively.
   **The gate is enforced in `MainWindow._motion_denied()`, not in each page's `setEnabled`** —
   greyed-out buttons are only UX; every path that can reach a handler (a programmatic emit,
   a page that forgot to disable one widget, a shortcut) must be blocked here.
2. **Δq confirmation.** For `movej` / `move_js` / `move_mit` / `move_mit_all`, when the target
   differs from the current position by more than `confirm_threshold` (default 0.5 rad), every
   joint delta is listed and confirmed. `move_p` additionally confirms pose magnitude
   (0.05 m position / 0.30 rad orientation).
   **Without a baseline the command is refused, not waved through**: when no state frame has
   arrived or TCP has never been read, the input boxes still hold defaults — exactly the moment
   a slip is most likely. `move_p` automatically reads TCP once when no baseline exists.
3. **Always-available emergency stop.** The red top-bar button goes through
   `SdkWorker.emergency_now()`: the GUI thread **writes the frame directly**, without queueing
   and without waiting for an ACK. An in-flight `movej` can occupy the owner thread for over ten
   seconds, so the emergency stop must bypass the queue. That path **writes only, never reads**,
   so it is neither blocked by an in-flight command nor competing with the owner thread for
   frames.
   The cost is that it **cannot** claim "disabled": a frame sent is not a firmware action. The UI
   text strictly distinguishes "emergency-stop frame sent — visually confirm the arm has
   stopped" from "emergency stop NOT sent — use the hardware stop or cut power now".
   The emergency stop also **drops queued commands** (its meaning is "stop", not "finish what is
   in hand") and **tears down the zero-G keep-alive** (otherwise that thread would keep sending
   empty frames every 40 ms while the UI still says "dragging").
   The one in-flight command cannot be pre-empted, but its result will be rejected by the
   firmware's EMERGENCY latch — the arm will not actually move.
4. **Emergency stop / fault automatically re-locks**, and `reset` re-locks as well (an old
   unlock does not survive an emergency stop).
5. Parameters page: **[Refresh current] must succeed** before anything can be sent; writing the
   control law while the arm is enabled asks for confirmation; before a limit write every joint's
   current q is checked against the new [q_min, q_max]; persisting to flash, batch apply, and
   ff_mask changes all ask for confirmation.
   **Parameter items follow the board's measured capability**: [Refresh current] probes
   `0x2B`/`0x2C` item by item; an item the board rejects with `ERR{cmd,0x02}` is hidden and
   excluded from sending. The UI no longer guesses a firmware's feature set from a local catalog
   (the catalog supplies labels/ranges; the board answers whether an item exists). Timeouts and
   link errors are still reported as faults, never mistaken for "the board lacks this item".
6. Every motion page states its "single frame / single shot" semantics. Under the firmware's
   0.1 s watchdog, continuous `move_js` servoing requires the caller to resend at ≥10 Hz; this
   tool provides no continuous stream.
7. **Jog / movel.** Both need the firmware's cartesian planner (`LITEARM_CART_PLAN`); when the
   connect-time probe says no (or is silent), the buttons stay grey and the page says why.
   Jog steps read the **measured** TCP each time (no integration): hold a direction to keep
   stepping, release to void the chain; releasing while a step is in flight sends a controlled
   stop (`movej` to the current measured joint angles) through the same write-only bypass as the
   emergency stop. The stop frame is **not** an ACK — the log says "frame sent", never "stopped".
   The [Movej takeover] checkbox writes a `movej` bypass frame that voids an in-flight cartesian
   plan; if the in-flight command is another `movej`, the SDK still waits for its original target
   (firmware already changed course), which the UI states in the log.

## Firmware upgrade (USB DFU)

The **Firmware upgrade** page writes a `.hex` / `.bin` image through the STM32 ROM bootloader
(`0483:DF11`). It reuses studio's DfuSe engine verbatim (`litetool/dfu/engine.py`; timing comes
from upstream `dfu-flash` and must not be rewritten here).

- **Two legal starting points.** A connected arm is disarmed first, then `CMD_ENTER_DFU (0x15)`
  moves it into the bootloader. A board already sitting in the bootloader has no application
  session — connect will fail, and that is correct — so the page detects `0483:DF11` and flashes
  it directly. The page states which path is in effect.
- **Safety.** Upgrading disarms the arm: the motors release and a gravity-loaded arm will droop,
  so support it first. The software emergency stop cannot reach a board in the bootloader; use
  the hardware stop / cut power. The licence sector and the factory-calibration sector
  (`0x080C0000..0x08100000`) are never touched: an image covering them is rejected before any
  hardware action.
- **Image admission.** The summary shows version, size, address range, format, holes and SHA-256;
  an image that is not at `0x08000000`, exceeds the 1 MB flash, or covers the protected sectors
  cannot start.
- **Progress and cancel.** Phase + bytes + detail are visible; cancel takes effect between phases
  and during waits. Once the flash phase has started, cancel no longer aborts it (stopping
  mid-erase is worse than finishing), and the result/summary says so.
- **Dependencies.** `pyusb` + `libusb-package` (both in `requirements.txt` and bundled by the
  PyInstaller spec). On Windows the DFU device also needs ST's WinUSB driver. On Linux add the
  udev rule and re-plug:
  ```bash
  echo 'SUBSYSTEM=="usb", ATTR{idVendor}=="0483", ATTR{idProduct}=="df11", MODE="0666"' \
    | sudo tee /etc/udev/rules.d/49-litearm-dfu.rules
  sudo udevadm control --reload-rules && sudo udevadm trigger
  ```
- **Hardware acceptance.** The offline suite covers the engine, image rules and the whole
  pipeline with fakes. A real board must still be used for the success / cancel / unplug cases
  (see the on-hardware checklist below); the engine's protections (erase-busy floor, read-back
  verification, blank-out on failure) are exactly what those runs exercise.

## Usage

```bash
pip install -e ../litearm-python     # interaction layer (>= 1.8.0)
pip install -r requirements.txt
python3 main.py                       # a normal user is enough if the port is in the dialout group
python3 main.py --fake                # no hardware: SDK fake transport, auto-connects
python3 main.py --activation-url https://act.nexform.tech   # activation service (production by default)
python3 main.py --lang en            # this run in English (does not change the saved choice)
```

`--fake` never touches the serial port; it is for demos, training, and UI work without an arm.
The fake firmware must not be used to judge real motion or safety limits.

After launch: choose the port in the top bar → connect → the firmware version appears in the top
bar (for example `Litearm1.14.4-7J`). The connection checks the firmware naming convention
(minimum 1.5.0). The overview page refreshes from the 100 Hz stream; a 7-joint arm and a 1-joint
bench are detected from the status-frame length.

Configuration lives in [config.yaml](config.yaml) (interaction settings only, no limits).

**Single instance only.** A second launch does not open the serial port; it brings the running
window to the front and exits. The lock is a local socket (`QLocalServer`), so a crash is cleaned
up by the next launch. The second process shows a short message explaining why it is exiting.

**Link recovery.** If the status stream goes silent or raises a transport error, the tool declares
the link offline and retries automatically with exponential backoff (0.5 s → 5 s). Safety first:
it retries only the last port name (never switches to another enumerated arm board); if the port
was renamed by re-enumeration, reconnect manually. Commands queued on the old link are dropped,
and the motion unlock is never restored. Clicking **Disconnect** stops the retries — a deliberate
user action is not overridden by auto-reconnect. The gripper link does not auto-reconnect.

Structured logs go to `$XDG_STATE_HOME/litearm-tool/tool.jsonl` (`~/.local/state/...` by default;
`%LOCALAPPDATA%\litearm-tool\Logs` on Windows), 5 MB per file with five rotated backups.
`LITEARM_TOOL_LOG_DIR` overrides the directory. The **Logs** page reads the current file and its
backups, so history survives a restart; diagnostics bundles carry the path, not the contents.

**LiteGrip (optional, all platforms).** Install `requirements-gripper.txt` (it needs
`litegrip-python[serial]>=1.4.0`); without `litegrip-python` the page stays visible, states why
and disables connect. Firmware ≥ 1.17.0 exposes a dedicated gripper CDC serial port (USB
interface 3: Windows hardware ID `MI_03`, a second `/dev/ttyACM*` on Linux, same VID:PID as the
arm). The **Gripper** page lists that port first and defaults to it on every platform; entries
are labelled `Gripper serial (<device>)`. On Linux the list then adds the kernel's SocketCAN
interfaces (`/sys/class/net/*/type` = `ARPHRD_CAN` 280, e.g. `can0` from `gs_usb`), and the
editable box still accepts a typed name that is not listed. On firmware older than 1.17.0 (no
gripper serial port) the page falls back to the first Linux CAN interface.

`can0` is a Linux-only alternative and must be brought up at 1 Mbit/s
(`sudo ip link set can0 type can bitrate 1000000; sudo ip link set can0 up`). The serial port and
`can0` are two entries to the same FDCAN1 bus and the firmware allows **one active owner at a
time**: do not bring `can0` up while using the gripper serial, and do not open the serial while
`can0` is up. If `can0` already holds the bus (including NetworkManager or a boot script bringing
it up automatically), opening the gripper serial is rejected with BEL and the error tells you to
run `ip link set can0 down` first; conversely `ip link set can0 up` fails while the serial holds
the owner. Only classic CAN at 1 Mbit/s with 11-bit standard frames is supported (no CAN FD, no
29-bit extended or remote frames). If the host exits without sending `C`, the firmware keeps the
slcan owner until the serial is reopened (opening sends `C` first), the board is replugged, or USB
re-enumerates.

Channel / CAN ID / MST ID take effect on reconnect; calibration decides travel and direction, and
the SDK refuses motion until one is loaded. The default calibration file name follows the channel
string, so a renumbered COM / ttyACM port can change it; pick an explicit calibration file or set
`LITEGRIP_CALIB` when that matters.

While the motor is enabled and idle, the worker streams a zero-torque MIT frame every 20 ms. A
DM4310 otherwise self-locks a communication-loss fault (`err = 0x0D`) about 100 ms after the last
control frame; reading the status does not count as a control frame. A task is reported complete
only when the SDK result is not `ok=False` / `False` and the refreshed error code is 0 (disabled)
or 1 (enabled), and the log entry names the action. The stop button sends a zero-torque frame and
disables the motor while an action is in flight (so a running grasp stops), not an emergency stop
for the arm.

If another module named `litegrip` is earlier on `PYTHONPATH` — the runtime vendored with
`litearm-server` reports 2.2.0 — the page feature-detects what it provides. Telemetry still renders
the readings; the freshness row says unsupported when `fresh` / `data_age_s` are missing; Refresh
is disabled without `refresh_status()`, Enable is disabled when no keep-alive frame can be sent,
and one warning in the log names the missing calls.

**Linux build.** Run `./packaging/build.sh` from the repository root. It creates a clean venv,
installs `litearm-python` from the sibling checkout (or `PYLITEARM_STM32`), the runtime
dependencies, `requirements-gripper.txt` and PyInstaller, runs the offline suite, then produces
`packaging/out/litearm-tool-stm32-<version>-linux-x86_64/` and a `.tar.gz`. Like the Windows
build, the Linux and `.deb` bundles carry `litegrip-python[serial]` and `pyserial`.

**Windows build.** Run `powershell -NoProfile -ExecutionPolicy Bypass -File packaging\build-windows.ps1`
from the repository root. It creates a clean venv, installs `litearm-python` from the sibling
checkout (or `-SdkSrc`), runs the offline suite, then produces
`packaging\out\litearm-tool-stm32-<version>-windows-x86_64\` and a zip. Windows 10/11 provides the
USB CDC driver; if the port list is empty, install the STM32 VCP driver. The script also installs
`requirements-gripper.txt`, so the bundle carries `litegrip-python[serial]` and `pyserial`; the
gripper works on Windows through its CDC serial port (`MI_03`, firmware ≥ 1.17.0) with no extra
driver. The arm and gripper COM ports share the same VID:PID; the port list labels them by USB
interface (`MI_01` arm / `MI_03` gripper), the arm auto-connect only uses `MI_01`, and the
Gripper page defaults to `MI_03`. DFU (WinUSB) and 3D OpenGL acceptance remain with #19 / #17.

If the 3D viewport stays black on Windows (common over remote desktop or a virtual display), set
`scene_software_gl: true` in `config.yaml` (or `LITEARM_TOOL_SOFTWARE_GL=1`) to run the 3D page on
Qt's bundled Mesa software renderer. It is slower, but it does not need a desktop OpenGL driver.

The firmware upgrade page needs `pyusb` + `libusb-package` (installed by `requirements.txt`).
On Linux add the DFU udev rule shown in [Firmware upgrade](#firmware-upgrade-usb-dfu); on Windows
install ST's WinUSB driver for the DFU device.

**Release artifacts.** On every new tag the release workflow builds and attaches:

- `litearm-tool-stm32-<version>-linux-x86_64.tar.gz` — the portable onedir bundle;
- `litearm-tool-stm32_<version>_amd64.deb` — the same bundle under `/opt`, plus a desktop entry and
  a udev rule that grants the logged-in desktop user access (`uaccess`) to the arm CDC port and the
  STM32 DFU bootloader, so there is no `dialout` group and no re-login;
- `litearm-tool-stm32-<version>-windows-x86_64.zip` — the onedir bundle;
- a `.sha256` sidecar for each artifact.

The package job runs the offline suite before freezing, then installs and starts the `.deb` on the
build host. The archive is built on Ubuntu 22.04, so its glibc floor is 2.35; the `.deb` declares
that floor.

**Compatibility gate for dual-CDC firmware (≥ 1.17.0).** Firmware 1.17.0 exposes two CDC ports
with the same VID:PID (arm interface 1 / gripper interface 3). This tool requires
`litearm-python >= 1.8.0` (USB interface discovery) and, for gripper support,
`litegrip-python[serial] >= 1.4.0` (slcan serial transport); the gripper serial port itself needs
firmware ≥ 1.17.0. Other host packages that select the board by VID:PID — `litearm-cpp`,
`litearm-studio`, `litearm-ros2`, the vendored SDK in `litearm-teleop-isomorphic`, and
`pylitearm_stm32` (used by the firmware-repo `tools/`) — must ship a matching release, be given an
explicit port, or stay on firmware < 1.17.0; otherwise they can auto-select the gripper CDC port
as the arm. Release notes for this tool must list these minimum versions.

**Release prerequisites (external, in order).** Before this repository's CI/release pins and bundle
builds can run: (1) publish `litearm-python` 1.8.0 (tag `v1.8.0`, providing
`usb_interface_number`; the tag is the version source, the committed manifest is 1.8.0, and the
SDK release workflow rewrites the version at publish time); (2) publish `litegrip-python` 1.4.0
(slcan serial transport; the latest PyPI release does not include it yet).
`requirements-gripper.txt` stays pinned at `>=1.4.0`; the Linux and Windows build scripts install
it and fail with a clear message if 1.4.0 is unavailable.

## Code organization

```text
main.py                 Entry point (thin shell, forwards to litetool.app:main)
litetool/
  app.py                Launch entry (`python3 -m litetool` / the `litearm-tool` command)
  instance.py           Single-instance lock (local socket; second launch focuses the window)
  sdk_worker.py         ★ the only thread that owns pa.Arm + task queue + state hook + link recovery
  params_io.py          Parameter read/write shape layer over pa.Arm (pages want (ok, code))
  diagnostics.py        Error-code text / diagnostics bundle / link-counter summary
  model_io.py           HYY model and parameter import/export
  hyy_config.py         HYY configuration parsing
  ports.py              Port enumeration (onboard CDC first)
  gripper.py            LiteGrip worker (own thread; gripper CDC serial all platforms, Linux CAN fallback)
  plot_model.py         Thread-safe state ring buffer (with measured frame rate)
  checks.py             Intent-layer confirmation (Δq / pose magnitude; the only "safety" module)
  pose_math.py          Jog pose math (base/tool frames, rpy ↔ rotation matrix)
  param_catalog.py      Tuning catalog mirror + schema/diff/ff_mask + role/hint/detail
  tuning_guide.py       Tuning-guide content (formulas / symbol mapping / symptom table)
  tuning_guide_en.py     English tuning-guide content
  i18n.py               UI language state, system detection, Chinese-source tr()
  i18n_en.py            English string table (Chinese source text -> English)
  param_catalog_en.py   English parameter labels / hints / details
  firmware_defaults.py  Parses firmware defaults.c (source of truth for presets/ and consistency checks)
  settings.py           config.yaml merge (type + range validation, language default)
  csv_export.py         CSV writer for the plot window and 300 Hz capture (units in headers)
  obs.py                Structured logging (JSONL, OpenTelemetry field names, redaction)
  activation.py         Activation-service client (the only outbound network point; license/registration checks)
  license_io.py         License record (0x2F/0x3F) shape layer + read-back verdict for aggregated error 0x02
  dfu/
    engine.py           DfuSe flashing engine (verbatim from studio / upstream dfu-flash; pyusb only)
    image.py            Offline image parsing + admission rules (base / 1 MB bound / protected sectors)
    job.py              Upgrade pipeline (disarm → enter DFU → flash → detach → reconnect)
    fake.py             Fake DFU engine for offline tests and demos
    controller.py       Tool-side adapter: SdkWorker + pyusb engine + GUI-thread reconnect
  scene/
    urdf_model.py       URDF parse + binary STL + forward kinematics (no Qt/OpenGL; offline-testable)
    controller.py       Joint display smoothing (100 Hz state → 60 Hz frame)
    view.py             pyqtgraph.opengl scene widget (imported on demand)
  gui/
    bridge.py           Cross-thread Qt signal bridge (log / task result / online state)
    widgets.py          Log panel / persistent status strip / joint table / banner / left navigation
    pages/
      overview_page.py  Overview      scene_page.py   3D
      capture_page.py   Capture       fault_page.py   Faults
      machine_page.py   Machine       joint_page.py   Joints
      cart_page.py      Cartesian     zerog_page.py   Zero-G
      gripper_page.py   Gripper       log_page.py      Logs
      params_page.py    Parameters    guide_page.py   Tuning guide
      settings_page.py  Settings
      diag_page.py      Diagnostics   installation_page.py  Installation direction
      activation_page.py    Activation (read UID / online activation)
      firmware_page.py      Firmware upgrade (USB DFU)
      common.py         Shared pose/joint input widgets
      plot_pane.py      Three-pane linked plot component
    main_window.py      Main-window assembly + command gate (Δq / unlock / emergency flows)
assets/description/     3D model (decimated URDF + STL; `meshes/` full 129k, `meshes_lod/` 45k; see its README)
templates/params_example.yaml   Import template with unit and range comments
presets/                        Factory / SE1 friction presets
tests/                          Offline tests (no hardware required)
```

**Thread model**: one SDK owner thread (the only one touching `Arm`) and the GUI main thread
(20 Hz reads a snapshot to refresh the UI, 30 Hz redraws the plot). The parameters and capture
pages no longer create their own threads; everything is `submit`ted to the owner thread.

## Tests

```bash
python3 -m pytest          # 828 passed, 13 skipped (all offline, no hardware required)
```

| File | What it guards |
| --- | --- |
| `test_sdk_worker.py` | Port ownership / task queue / state hook / offline detection / dropped-frame counters / **emergency-stop bypass** |
| `test_sdk_hook.py` | The tool's private coupling to the SDK (`_a._on_status`, `_write_cmd(guarded=)`) and the public surface |
| `test_pages_sdk.py` | Page → SDK **wiring** (which SDK call each button really reaches) |
| `test_params_io.py` | Parameter read/write shape layer (including ERR code passthrough) |
| `test_params_flow.py` | Parameters-page safety gates (no send before refresh / enabled-state confirmation / out-of-range limit rejection) |
| `test_safety_ui.py` | The emergency stop never lies / dangerous commands confirm twice / unlock retracts automatically / Δq confirmation |
| `test_fault_query.py` | bit11 → `0x51` trigger / de-duplication / invalidation after clearing faults |
| `test_fault_display.py` | Fallback when an older firmware leaves `fault_reason` empty |
| `test_fault_page.py` | Faults-page layout and all 7 axes on one screen |
| `test_diagnostics.py` | Error-code text and the diagnostics bundle |
| `test_gui_smoke.py` | Build and layout regression (3 navigation groups, 18 pages, 1J bench, motion pages locked by default) |
| `test_scene_model.py` | URDF parse / STL / FK; vendored model has 9 links, 7 joints, >100k triangles |
| `test_scene_controller.py` | 100 Hz state → 60 Hz display smoothing (no steps; long gaps snap) |
| `test_activation.py` | Activation client: license parsing / registration validation / service-error mapping / internal channel token (incl. studio's config-path override); **no network** |
| `test_activation_page.py` | Activation page: record states, stale record / disconnect, consent document, submit-button gating, enabled-device gate, 0x02 + unconfirmed read-back, connect auto-read |
| `test_app_flags.py` | `--activation-url` parsing (space/`=` forms; a missing value must not swallow the next Qt argument) |
| `test_dfu_engine.py` | DfuSe engine (ported from studio): erase busy-time floor, read-back verification, blank-out protection, protected-sector `skip` / `wipe` |
| `test_dfu_image.py` | Image admission (base / 1 MB / protected sectors / HEX vs BIN) and the upgrade pipeline phases with fake hooks |
| `test_dfu_controller.py` | Tool-side adapter: disarm/enter failure mapping, port release after `enter_dfu`, udev-permission retry, prechecks |
| `test_firmware_page.py` | Firmware page with a fake engine + fake SDK: summary, from-DFU path, full pipeline, failure, cancel, reconnect RPC |
| `test_checks.py` `test_plot_model.py` `test_param_catalog.py` `test_settings.py` `test_tuning_guide.py` | Intent layer and pure data layer |
| `test_i18n.py` `test_i18n_ui.py` `test_i18n_live.py` | Language detection/fallback, source coverage, offscreen English build, and a connected fake-device language switch |
| `test_preset_sync.py` | Field-by-field comparison of `presets/` and `templates/` against firmware `defaults.c` (runs when the firmware tree is present; `LITEARM_FW_DIR` can point to it) |

## On-hardware acceptance checklist (STM32 + motors/CAN online)

> Run in order on first setup or after a change. If any step differs from the expected result,
> stop and investigate. Do not skip steps.

1. **Read-only connection** (disabled, safe):
   - [ ] Choose the port in the top bar → connect → the status dot turns green "● Online" and the firmware version appears
   - [ ] The persistent status strip shows mode=INIT, frame rate ≈ 100 Hz and dropped frames ≈ 0 (the raw seq is on the Machine page under [Read status GET_STATUS])
   - [ ] The overview table shows q/dq/tau/temperature/err per joint; unplug the serial cable → red "● Offline", all command buttons disabled
   - [ ] After the unplug the top bar shows `● Reconnecting (n)`; replug → it reconnects on the same port (and stays motion-locked); if the port name changed, reconnect manually; any command queued before the unplug was dropped
   - [ ] Press the emergency stop while disconnected → it must clearly say "emergency stop NOT sent", never "disabled"
2. **Plot**: the overview scrolls with the state; the J1–J7 channel checkboxes switch traces; "Freeze" pauses and "Clear" redraws; [Enlarge plot] collapses the state table. **Send one `movej` and confirm the plot keeps updating during the motion** (state hook).
2b. **3D**: after connecting, open the 3D page → the model matches the overview q; no 20 Hz stepping during motion/drag; unplug the serial cable → the frame freezes with a notice; 1J bench → empty state; iso/front/side/tool presets and grid/axes toggles work.
3. **Basic control** (the magnets will engage; support the arm):
   - [ ] [Home] is not clickable before unlocking; it becomes clickable after ticking the unlock
   - [ ] `enable` → ACK; `disable` / clear faults / reset / global speed take effect; set the global speed to 50% and confirm a ready pose is sent with sp=0.5
   - [ ] Emergency stop → mode=EMERGENCY, FAULT lamp on; the unlock is retracted; `enable` is refused; `reset` → back to INIT, all lamps off, still locked
4. **Motion commands** (start at 10–20%):
   - [ ] `move_j` to current + 0.1 rad → small motion, arrives
   - [ ] `move_j` with a delta > 0.5 rad → Δq confirmation; cancelling sends nothing
   - [ ] [Ready pose] fills the target with `[0, 0.5, 0, -1, 0, 0.6, 0]` and sends it through the same confirmation
   - [ ] After [Home], the Joints page target boxes show the final measured position, not the old ready pose
   - [ ] Edit a Joints target, then click [Fill from current angles] → the boxes are replaced by the latest measured angles; typing is never overwritten by the live refresh
   - [ ] Connect after a previous session set the global speed to 10%: the log shows a governor sync and motions are no longer capped at 10%
   - [ ] Cartesian page [Read current TCP pose] returns a value; [Solve IK] returns 7 numbers; a small `move_p` arrives
   - [ ] Cartesian page [Ready pose] sends the same trimmed ready pose through the `movej` gate
   - [ ] Hold a jog direction for ~1 s → several small steps; release → the arm stops and holds; [Stop jog] also holds
   - [ ] `movel` a 10 mm straight line → arrives; the page refreshes TCP after the motion
   - [ ] On firmware without `LITEARM_CART_PLAN` (or a silent probe) the jog/movel buttons stay grey and the page states why
   - [ ] Joints page `move_mit`, single frame, single joint, small magnitude
5. **Zero-G**: the arm can be hand-dragged after entering; the button and the status strip agree; after exit the joints return inside the soft limits; unplugging the cable shows "keep-alive lost" and resets the button
6. **Capture**: set n=300 → [Start recording] → wait 1 s → [Progress] should show ~300 ticks → [Read back and preview] draws three curves → [Export raw bytes…] writes a file
7. **Diagnostics**: [Run KIN_BENCH self-test] prints the raw text and counters (crc/rfd/txf, etc.; 1.14.4 also shows rq/rpy/rdrop/raa4/cmu, cmode/cmb, rxlen and per-axis rxs0..6)
8. **Parameters**: see the next section
9. **Faults page** (create a controlled fault per the acceptance plan): state-frame bit11=1 → the Faults page automatically shows the per-axis reason; clearing faults clears the reasons. Older firmware (no `0x51`) shows "reason unavailable", which does not mean "no fault".
10. **Abnormal paths**:
   - [ ] Click other buttons rapidly while a command is running → "busy", no concurrent sends
   - [ ] Enter an extreme value for `move_j` → the log shows the firmware ERR rejection, the arm does not move
11. **Gripper** (firmware ≥ 1.17.0: gripper CDC serial; Linux `can0` optional):
   - [ ] On Windows the port list shows two ports with the same VID:PID, labelled arm CDC (`MI_01`) and gripper CDC (`MI_03`); the Gripper page defaults to the gripper serial port and arm auto-connect/reconnect never selects the gripper port
   - [ ] On Linux (new firmware, with or without gs_usb) the Gripper page defaults to the gripper serial port; `can0`, when present, is still selectable; on firmware without a gripper serial port the page falls back to `can0`
   - [ ] With `can0 up`, connecting the gripper serial fails with a BEL/owner error telling you to run `ip link set can0 down`; after `can0 down` it connects, and releasing the serial lets `can0 up` work again
   - [ ] Connect → enable → leave idle for 2 s: `err` stays 1 and the status LED stays steady
   - [ ] Connect → enable → open/close; telemetry shows fresh position, force and temperatures
   - [ ] Grasp 20 N for 3 s → holds; [Stop / release] aborts the hold, drops the torque and disables the motor
   - [ ] Force a failed action (block the jaws while opening) → the log shows `[ERR]` with the action name, not `[OK]`
   - [ ] [Read calibration] shows travel and mount direction; save and reload a calibration file
   - [ ] Without `litegrip-python` the page stays visible, states why and disables connect
   - [ ] Put an older `litegrip` module first on `PYTHONPATH` → the page keeps updating, the freshness row says unsupported, and Refresh states why
12. **Firmware upgrade** (needs a test image and the arm supported):
   - [ ] Connected arm: select image → the summary matches; start → it disarms, enters the bootloader, shows phase + byte progress, and reconnects with the expected version
   - [ ] Cancel before the flash phase → nothing is written and the board returns to the application
   - [ ] Unplug during the flash → the result names the failure; re-run the upgrade (the page detects a board left in DFU) and recover it
   - [ ] Board already in the bootloader: the page shows "DFU" plus the USB location; start flashes it without a serial session

## Parameter tuning page

The read commands `0x24` / `0x2B` / `0x2C` require firmware 1.5.x (parameter readback).

| Area | Write | Read | Notes |
| --- | --- | --- | --- |
| Joint control / limits | `0x22` kp/kd/tau_max, `0x23` q_min/q_max | `0x24` | Per joint |
| Per-joint vectors | `0x26` items 1..11 + 15..31 | `0x2B` | One 7-value group at a time; 12..14 removed in 1.11.0; 16=drag_gain (1.12.0); 17..31=1.14.3 safety/limits |
| Global scalars | `0x28` items 1..8 + 11 + 17,18 + 32..34 | `0x2C` | Includes payload_mass/gravity/friction_model/drag_db/hold_kp_gain; item 10 removed in 1.12.0; 32..34=1.14.3 watchdog/fb_stale/status_rate |
| ff_mask | `0x27` u32 | `0x2C` item 9 | Checkbox group |
| Factory reset | `0x36` param_reset (requires disabled) | — | Confirmation |
| Persist | `0x25` param_save (requires disabled; rejected with `ERR{0x25,0x06}` while a CAN entry — gripper SLCAN serial or `can0`/gs_usb — owns the bus) | — | Confirmation |

⚠ **Exact 1.14.3 item sets** (the tool displays what the board actually supports; it does not
guess from a local whitelist):

- `0x26`: **1..11, 15..31** (12..14 removed)
- `0x28`: **1..8, 11, 17, 18, 32..34** (item 9 is reserved for reading `ff_mask` via `0x2C`; 10 and 12..16 removed)
- `0x2B` matches `0x26`; `0x2C` matches `0x28` (`0x2C` items 19..31 are explicitly rejected)
- 1.14.3 adds per-joint temperature/feedback/position/overspeed/tracking/hold/drag/follow-speed
  parameters (17..31) and arm-wide watchdog/fb_stale/status_rate (32..34).

Usage:

1. Connect, open the **Parameters** page, and click [Refresh current]: `0x24×7` + `0x2B` item by
   item + `0x2C` item by item are read once and populate the table (unsupported items return
   `ERR{cmd,0x02}` and are skipped automatically).
2. Double-click a cell to edit. Yellow = changed but not sent; red = out of range or failed.
   Use [Send selected rows] (kp/kd/tau_max and q_min/q_max are sent as pairs) or [Send all].
   Every write waits for an ACK; failures are marked red and logged.
3. Global scalars use the spin boxes below the table; ff_mask uses the checkbox group.
   [Send global] sends them (changes are confirmed first).
4. Batch: use `presets/` or [Import YAML/JSON…] (the template
   `templates/params_example.yaml` documents units and ranges) → a **diff preview** shows every
   old→new cell → [Apply] sends all writes in order → optionally tick "persist to flash after
   sending" (a second confirmation; the arm must first be disabled on the Machine page).
   [Export current] reads everything back to YAML in the same shape as import, so re-importing
   the same file produces an empty diff (closed loop).
5. The status line shows the latest result, ACK, or ERR. Disconnect disables the page and shows
   a notice; reconnecting restores it.

**Factory baseline** (matching firmware `defaults.c`, guarded field by field by
`tests/test_preset_sync.py`): `kp=[400,400,300,300,50,50,50]`, `ff_mask=0x1BF` (= G + inertia +
Coriolis + friction + integral; see the bit definitions below). These two numbers are the most
easily stale copies — when the firmware changes, update this page and `presets/`.

The range mirror table lives in `litetool/param_catalog.py` (pure Python, no Qt, shared by tests,
YAML, and the UI). Values follow firmware `params.c` and `flash_store.c apply_loaded`.

- Per joint: kp[0,500] kd[0,5] tau_max[0.1,120] q_min/q_max[-15,15] (min<max)
  friction[0,50] ki[0,1000] i_max[0,100] wall_stiff[0,2000] wall_damp[0,50]
  wall_tau_max[0,50] gs/is[0,20] friction_v[0,20] fc0[0,50] fc1[-50,0]
  drag_gain[0,5] (per joint since 1.12.0, 0x26 item 16)
- Global: fric_db[1e-4,0.5] wall_margin[0,0.5] friction_slew[0,500]
  payload_mass[0,20] payload_com[-1,1]×3 gravity[-50,50]×3
  friction_model{0=v1 error direction, 1=v2 SE1 velocity direction, 2=drag} fric_v2_eps[1e-3,0.5]
  drag_db[0,0.5] (0=hard sign) wall_fw_kd[0,5] hold_kp_gain[0,5]
- ff_mask bits: MASTER=0x01 G=0x02 INERTIA=0x04 CORIOLIS=0x08 FRICTION=0x10
  INTEGRAL=0x20 WALL=0x40 QUANT=0x80 VELREF=0x100

## Firmware compatibility

- **State-frame dual layout**: ≤1.4.0 = `4+21N`; 1.5.0+ = `6+21N` (tail joint_fault u16 bitmap,
  flags bit9=enabled). `litearm._protocol` identifies the layout from the frame length.
- **The SDK enforces a version gate on connect**: below 1.5.0 it refuses to connect
  (`FirmwareMismatchError`).
- **1.5.0 semantic changes** (M3/M8/L4): the emergency-stop latch can only be cleared by
  [reset]; motion commands while disabled return `ERR 0x03`; enable latch rejections return
  `ERR 0x06` (reset first, retrying is useless); the overview state column adds "dropped axis"
  (red).
- **1.5.1 (2026-09-08)**: control frequency 400→300 Hz. The host is unaffected: the state stream
  is still 100 Hz. **Speed semantics (L5 governor)**: the Machine-page slider is a global cap;
  actual speed = min(move_j's sp, slider value). The tool sends the slider percentage directly as
  the motion's speed (see "Global speed"), so the slider alone sets every motion and the firmware
  cap stays as the hardware bound. HOME no longer silently rewrites the global
  speed; `sp>1.0` is explicitly rejected by the firmware with `ERR 0x02`. The KIN_BENCH reply
  includes the LINK diagnostic line (crc/ovf/rfdrop/txfail).
- **1.5.2**: M6b motor timeout protection (`RID_TIMEOUT=9`). The monitor err column shows 13 as
  "timeout protection".
- **1.11.0 (2026-11-07)**: zero-G became a stateless law (RNEA + drag + wall); the spring-machine
  parameters `zg_kp/zg_kd/zg_damping/engage/vel_thr` were removed.
- **1.12.0 (2026-11-12)**: the drag-friction compensation ratio became **per joint**
  (`0x26` item 16); `0x28` item 10 (global `drag_gain`) was removed; flash moved to **v11**, so
  re-import the model and parameters after flashing.
- **1.12.1 (2026-11-12)**: zero-G exit / INIT hold now includes gravity feed-forward; no protocol
  change.
- **1.12.3 (2026-11-13)**: the state frame is back to **153 B**; `flags` bit11 = fault detail
  available; `CMD_GET_FAULT 0x51` added (7J = 13 B). The tool queries once when bit11 is set. The
  1.12.2 161 B transitional layout is still parsed by the SDK. Older firmware has no `0x51`, so
  the reason shows "unavailable".
- **1.14.4 (2026-12-17)**: the `KIN_BENCH` `LINK` line adds `rq/rpy/rdrop/raa4/cmu`, and a
  third `LINKS rxs0..rxs6` frame is sent. The Diagnostics page shows these counters, and the tool
  drains the third frame when the installed SDK still reads only two frames (old firmware times
  out and returns the two-frame result unchanged).
- **1.17.0 (2026-12-25)**: adds a second CDC function (interfaces 3/4) speaking standard slcan on
  the same FDCAN1 bus as the gs_usb `can0` entry, with a single-owner gate (only one entry active
  at a time). The arm CDC (interfaces 1/2) and gs_usb (interface 0) are unchanged, but the device
  now exposes two ports with VID:PID `1d50:606f`; arm auto-discovery must pick USB interface 1.
  This tool needs `litearm-python >= 1.8.0` for that (`usb_interface_number`) and
  `litegrip-python[serial] >= 1.4.0` for the gripper serial transport. Other host packages must
  sync (or be given an explicit port / stay on older firmware) — see the compatibility gate above.
  On old firmware the tool keeps working and the Gripper page falls back to Linux `can0`.
  `0x25` parameter save is rejected with `ERR{0x25,0x06}` while either CAN entry owns the bus
  (close the gripper serial / send `C`, or `ip link set can0 down` first). Entering DFU (`0x15`)
  is likewise rejected while the gripper SLCAN port owns the bus; the tool stops and closes an
  online gripper before starting an upgrade.

## Known limits

- State-frame drops are counted only on the **receive side** (seq differences); the firmware
  pushes at 100 Hz and there is no ACKed state stream.
- Plot data enters the ring buffer at the full 100 Hz (the last `plot_window_s`); redraw runs at
  30 Hz without decimation.
- Arm reconnect retries only the last port name (never switches to another board); if the port
  was renamed, reconnect manually. The gripper link needs manual reconnect after going offline
  (connecting retracts the motion unlock).
- The Parameters page always has 7 joint columns (`param_catalog.NUM_JOINTS`). On a 1J bench only
  J1 is readable; J2..J7 show "—", are locked for editing, and are excluded from sends (the
  firmware has one joint and the SDK's `_check_idx` rejects the rest).
- After a disconnect the tool no longer echoes the last frame: `SdkWorker` drops the state
  snapshot when offline/closed, leaving the status strip and table blank — showing stale telemetry
  as live data would make people believe the arm is still where it was.
- Fault reasons are queried only when `flags` bit11=1; older firmware (no `0x51`) shows "reason
  unavailable", which must not be read as "no fault".
- Cartesian jog/movel require the firmware's `LITEARM_CART_PLAN`; a 1J bench or old firmware
  disables them. A `movej` takeover voids an in-flight cartesian plan immediately, but if the
  in-flight SDK call is another `movej`, that call still waits for its original target — the
  firmware has already changed course while the owner thread finishes the old wait.
- The UI's firmware-error display is the command name + generic code meaning (`describe`); the
  per-command detail is in the SDK exception's `err_reason` message (the `str(e)` of
  `CommandRejectedError`).
- Gripper support needs `litegrip-python[serial]>=1.4.0` (and `pyserial`, already in
  `requirements.txt`). Firmware ≥ 1.17.0 exposes the gripper CDC serial port (interface 3, Windows
  `MI_03`), which works on Windows and Linux without gs_usb; Linux can instead use a SocketCAN
  interface at 1 Mbit/s, and older firmware has no gripper serial port (Linux falls back to
  `can0`). Only classic CAN 1 Mbit/s standard frames are supported. The serial port and `can0`
  are mutually exclusive (one firmware owner); a BEL error means the other entry holds the bus. An
  enabled motor is kept alive with a 20 ms zero-torque frame stream; a different `litegrip` module
  on `PYTHONPATH` that lacks the snapshot API degrades the page with a stated reason instead of
  crashing it. Changing channel / CAN ID / MST ID requires a reconnect. The default calibration
  file name follows the channel string, so a renumbered COM / ttyACM port can change it; pass an
  explicit calibration file or set `LITEGRIP_CALIB`. The zero-torque stop is not a substitute for
  the arm's emergency stop, and the gripper link does not auto-reconnect.
