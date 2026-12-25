"""串口枚举 —— 板载 CDC 排最前，按 USB 接口号区分机械臂/夹爪，其余按名称排序。

SDK 的 `find_cdc_port()` 只回**唯一** interface 1 的板载口，多个臂口时返回
None（绝不猜）；下拉框需要看得到全部候选，故这里另列一份。
"""
from __future__ import annotations

import inspect
import re
from typing import Dict, List, Optional

try:  # 旧 SDK 没有这个 helper：退回"接口号未知"，不能拦在启动导入上
    from litearm.transport import usb_interface_number
except Exception:  # noqa: BLE001
    usb_interface_number = None  # type: ignore[assignment]

from litetool import i18n

# 板载复合 USB (gs_usb + CDC) 的 VID:PID
USB_VID = 0x1D50
USB_PID = 0x606F

# CDC 接口号：臂 = interface 1（MI_01），夹爪 = interface 3（MI_03）
ARM_USB_INTERFACE = 1
GRIPPER_USB_INTERFACE = 3
_ARM_INTERFACE = ARM_USB_INTERFACE
_GRIPPER_INTERFACE = GRIPPER_USB_INTERFACE

DEFAULT_BAUD = 921600          # CDC 虚拟串口忽略波特率，此处仅占位


def natural_key(name: str) -> list:
    """COM2 < COM10 / ttyACM2 < ttyACM10 —— 数字段按数值比较。

    每一段都是 ``(0, int)`` 或 ``(1, str)`` 元组：混合 int/str 的列表在
    "以数字开头的设备名" 与字母名比较时会抛 ``TypeError``。
    """
    return [(0, int(part)) if part.isdigit() else (1, part.lower())
            for part in re.split(r"(\d+)", str(name)) if part]


def accepts_windows_map(fn) -> bool:
    """探测 helper 是否支持一次枚举复用 ``windows_map=`` 参数。"""
    if not callable(fn):
        return False
    try:
        return "windows_map" in inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False


def windows_interface_map() -> Optional[dict]:
    """Windows 注册表 PortName→interface 映射（整个枚举只取一次）。

    SDK 没有对应实现或调用失败时返回 ``None``（逐口探测照常工作）。
    """
    try:
        from litearm import transport as _transport
    except Exception:  # noqa: BLE001
        return None
    for name in ("windows_port_interfaces", "_windows_port_interfaces",
                 "windows_interface_map"):
        fn = getattr(_transport, name, None)
        if not callable(fn):
            continue
        try:
            return fn()
        except Exception:  # noqa: BLE001
            return None
    return None


def probe_usb_interface(fn, port, windows_map=None) -> Optional[int]:
    """调用接口号探测；传入缓存映射时兼容不支持该参数的旧 helper。"""
    if not callable(fn):
        return None
    if windows_map is not None:
        try:
            return fn(port, windows_map=windows_map)
        except TypeError:
            pass
    return fn(port)


def find_ports() -> List[Dict[str, object]]:
    """返回 [{device, description, _ours, _rank, _interface, _role}]，板载 CDC 恒排最前。

    ⚠ 标签必须**如实**：早先的实现给**每一个**串口都套上 "LiteArm STM32" 前缀
    （连 JLink 探针和 31 个不存在的 /dev/ttyS* 占位节点都是），用户照着一个
    写着 LiteArm 的条目点 [连接]，只会拿到一句超时 —— 而且完全不知道为什么。
    这里改成：板载口显式标出，其余一律用**设备自己的名字**。

    新固件的同一 VID:PID 下有机械臂（interface 1）和夹爪（interface 3）两个 CDC；
    `_role` 只对板载口有意义（``arm`` / ``gripper`` / ``unknown``），非板载口为 ``""``。
    单个端口的接口号探测失败只把该口降为 ``unknown``，不拖垮整个枚举；
    ``comports()`` 失败时返回空列表（"没有发现端口"），让主窗口照常启动。
    """
    try:
        from serial.tools import list_ports
    except Exception:  # noqa: BLE001
        return []
    try:
        ports = list(list_ports.comports())
    except Exception:  # noqa: BLE001 - 枚举整体失败不能炸 MainWindow.__init__
        return []
    win_map = (windows_interface_map()
               if accepts_windows_map(usb_interface_number) else None)
    rows = []
    for p in ports:
        # One malformed/broken port object must not take down enumeration
        # (attribute access, formatting, etc.).
        try:
            dev = getattr(p, "device", None)
            if not dev:
                continue
            desc = (getattr(p, "description", None) or "").strip()
            vid = getattr(p, "vid", None)
            pid = getattr(p, "pid", None)
            try:
                serial = (getattr(p, "serial_number", None) or "").strip()
            except Exception:  # noqa: BLE001 - optional metadata
                serial = ""
            ours = (vid == USB_VID and pid == USB_PID)
            if ours:
                try:
                    iface: Optional[int] = probe_usb_interface(
                        usb_interface_number, p, win_map)
                except Exception:  # noqa: BLE001 - 探测失败按接口未知处理
                    iface = None
                if iface == _ARM_INTERFACE:
                    role = "arm"
                    base = i18n.tr("✔ LiteArm STM32（机械臂 CDC · MI_01）— {desc}",
                                   desc=desc or dev)
                elif iface == _GRIPPER_INTERFACE:
                    role = "gripper"
                    base = i18n.tr("✔ LiteArm STM32（夹爪 CDC · MI_03）— {desc}",
                                   desc=desc or dev)
                else:
                    role = "unknown"
                    base = i18n.tr("✔ LiteArm STM32（板载 CDC）— {desc}",
                                   desc=desc or dev)
                # Include device + unique serial so multiple boards / unknown
                # roles are distinguishable in the dropdown.
                label = f"{base} · {dev}" + (f" [{serial}]" if serial else "")
                rank = 0
            elif vid is not None:
                iface = None
                role = ""
                vid_pid = (f"{vid:04X}:{pid:04X}" if pid is not None
                           else f"{vid:04X}")
                label = i18n.tr("{desc}（VID:PID {vid_pid}）— {dev}",
                                desc=desc or i18n.tr("USB 串口"),
                                vid_pid=vid_pid, dev=dev)
                rank = 1
            else:
                # 没有 VID/PID 的是内核占位节点（典型是 ttyS0..31），不是 USB 设备
                iface = None
                role = ""
                label = i18n.tr("{dev}（系统串口，非 USB）", dev=dev)
                rank = 2
            rows.append({"device": str(dev), "description": label, "_ours": ours,
                         "_rank": rank, "_interface": iface, "_role": role,
                         "_serial": serial})
        except Exception:  # noqa: BLE001 - skip a broken port row
            continue
    # 板载口最前（JLink 等其它 USB 串口不得抢占首位），板载里臂口在前、
    # 接口号未知的板载口其次（旧固件/探测失败时唯一候选按臂口处理），
    # 夹爪口再次，系统占位节点垫底
    role_order = {"arm": 0, "unknown": 1, "gripper": 2}
    rows.sort(key=lambda r: (r["_rank"], role_order.get(str(r["_role"]), 3),
                             natural_key(str(r["device"]))))
    return rows


def arm_candidate_devices(rows: Optional[List[Dict[str, object]]] = None) -> List[str]:
    """机械臂重连/升级后的候选串口（按 ``find_ports`` 的顺序）。

    * 所有 ``_role == "arm"`` 的板载口；
    * 若整块板只枚举出**一个**板载口且接口号未知（``_role == "unknown"``，
      旧驱动/受限平台读不到 interface 号），沿用 SDK ``find_cdc_port()`` 的
      "唯一候选且接口未知"兼容规则，把它当作臂口候选。已知臂口/夹爪口同时
      在场时绝不把未知口算进来 —— 否则可能拨到夹爪口。
    """
    if rows is None:
        rows = find_ports()
    board = [r for r in rows if r.get("_role") in ("arm", "gripper", "unknown")]
    lone_unknown = len(board) == 1 and board[0].get("_role") == "unknown"
    out: List[str] = []
    for r in rows:
        dev = r.get("device")
        role = r.get("_role")
        if not dev or dev in out:
            continue
        if role == "arm" or (lone_unknown and role == "unknown"):
            out.append(str(dev))
    return out


def arm_reconnect_devices(prefer: Optional[str] = None,
                          rows: Optional[List[Dict[str, object]]] = None) -> List[str]:
    """机械臂重连/升级候选（安全优先，绝不猜别的板）。

    规则（没有 USB 序列号身份匹配时）：
    * 有上次端口时：只要它没有被明确判成夹爪口，就只重试上次端口名（含角色未知、
      非板载串口或已从枚举结果消失）；绝不自动回退到枚举到的其它臂口，避免多板
      台架上误连另一块板。端口改名后需操作员手动重连选择新端口。
    * 没有上次端口时：仅当枚举结果里恰有一个臂候选（含唯一未知板口兼容回退）才返回它，
      多块臂板时返回空。
    """
    if rows is None:
        rows = find_ports()
    arm_devs = arm_candidate_devices(rows)
    roles = {str(r["device"]): r.get("_role") for r in rows if r.get("device")}
    p = str(prefer) if prefer else ""

    if p:
        if p in arm_devs:
            return [p]
        if roles.get(p) == "gripper":
            return []
        # Unknown role (macOS / old SDK / restricted sysfs), non-board USB
        # serial, or a vanished/renamed port: retry only the old name.  Never
        # fall back to another enumerated board.
        return [p]
    # 没有上次端口时，只有唯一一个臂候选才可连（多板不猜）。
    return arm_devs if len(arm_devs) == 1 else []
