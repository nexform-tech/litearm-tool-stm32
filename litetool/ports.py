"""串口枚举 —— 板载 CDC 排最前，按 USB 接口号区分机械臂/夹爪，其余按名称排序。

SDK 的 `find_cdc_port()` 只回第一个 interface 1 的板载口（够用于自动连接）；
下拉框需要看得到全部候选，故这里另列一份。
"""
from __future__ import annotations

from typing import Dict, List, Optional

from litearm.transport import usb_interface_number

from litetool import i18n

# 板载复合 USB (gs_usb + CDC) 的 VID:PID
USB_VID = 0x1D50
USB_PID = 0x606F

# CDC 接口号：臂 = interface 1（MI_01），夹爪 = interface 3（MI_03）
_ARM_INTERFACE = 1
_GRIPPER_INTERFACE = 3

DEFAULT_BAUD = 921600          # CDC 虚拟串口忽略波特率，此处仅占位


def find_ports() -> List[Dict[str, object]]:
    """返回 [{device, description, _ours, _rank, _interface, _role}]，板载 CDC 恒排最前。

    ⚠ 标签必须**如实**：早先的实现给**每一个**串口都套上 "LiteArm STM32" 前缀
    （连 JLink 探针和 31 个不存在的 /dev/ttyS* 占位节点都是），用户照着一个
    写着 LiteArm 的条目点 [连接]，只会拿到一句超时 —— 而且完全不知道为什么。
    这里改成：板载口显式标出，其余一律用**设备自己的名字**。

    新固件的同一 VID:PID 下有机械臂（interface 1）和夹爪（interface 3）两个 CDC；
    `_role` 只对板载口有意义（``arm`` / ``gripper`` / ``unknown``），非板载口为 ``""``。
    """
    try:
        from serial.tools import list_ports
    except Exception:  # noqa: BLE001
        return []
    rows = []
    for p in list_ports.comports():
        dev = p.device
        if not dev:
            continue
        desc = (p.description or "").strip()
        ours = (p.vid == USB_VID and p.pid == USB_PID)
        if ours:
            iface: Optional[int] = usb_interface_number(p)
            if iface == _ARM_INTERFACE:
                role = "arm"
                label = i18n.tr("✔ LiteArm STM32（机械臂 CDC · MI_01）— {desc}",
                                desc=desc or dev)
            elif iface == _GRIPPER_INTERFACE:
                role = "gripper"
                label = i18n.tr("✔ LiteArm STM32（夹爪 CDC · MI_03）— {desc}",
                                desc=desc or dev)
            else:
                role = "unknown"
                label = i18n.tr("✔ LiteArm STM32（板载 CDC）— {desc}",
                                desc=desc or dev)
            rank = 0
        elif p.vid is not None:
            iface = None
            role = ""
            vid_pid = (f"{p.vid:04X}:{p.pid:04X}" if p.pid is not None
                       else f"{p.vid:04X}")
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
        rows.append({"device": dev, "description": label, "_ours": ours,
                     "_rank": rank, "_interface": iface, "_role": role})
    # 板载口最前（JLink 等其它 USB 串口不得抢占首位），板载里臂口在前、
    # 接口号未知的板载口其次（旧固件/探测失败时唯一候选按臂口处理），
    # 夹爪口再次，系统占位节点垫底
    role_order = {"arm": 0, "unknown": 1, "gripper": 2}
    rows.sort(key=lambda r: (r["_rank"], role_order.get(str(r["_role"]), 3),
                             r["device"]))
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
