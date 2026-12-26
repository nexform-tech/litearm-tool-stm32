"""LiteGrip 夹爪会话 —— 独立设备，不与机械臂串口共用。

设计参照 `SdkWorker`，但夹爪有自己的线程与任务队列：

* GUI 只投任务、只读状态快照；所有 `LiteGrip` 调用都在夹爪线程上执行；
* 空闲时按 `poll_s` 取状态（`get_state(wait=True)` 最多等 50 ms）；
* 空闲且使能时按 `keepalive_s`（默认 20 ms）持续发零力矩 MIT 控制帧 —— DM4310
  在最后一帧控制帧后约 100 ms 自锁通信丢失故障（`err=0x0D`），状态帧不能代替
  控制帧；
* 急停/释放走**旁路** `stop()`：零力矩帧，不排队等一条长 `grasp` 走完；
* 通道：Linux 可用 SocketCAN（`can0` 等，旧固件）；新固件的板载夹爪 CDC 串口
  （`interface 3`，Windows 为 `COMx`）在所有平台可用。

`litegrip` 是可选依赖（`requirements-gripper.txt`）。没装时构造本类不会失败，
`available()` 会给出原因，页面据此禁用连接。
"""
from __future__ import annotations

import queue
import re
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional

from litetool import i18n
from litetool.ports import (GRIPPER_USB_INTERFACE, USB_PID, USB_VID,
                            accepts_windows_map, natural_key,
                            probe_usb_interface, usb_interface_number,
                            windows_interface_map)

__all__ = ["GripperWorker", "GripperTaskResult", "GripperUnavailable",
           "list_channels", "list_serial_channels", "connect_error_message",
           "serial_enumeration_status", "LITEGRIP_MIN_VERSION"]

#: ``ARPHRD_CAN``, the ``type`` value ``/sys/class/net/<dev>/type`` reports for a
#: SocketCAN interface. Enumerating through this rather than trying ``can0``,
#: ``can1``, ``can2`` is what lets a machine whose adapter the driver called
#: ``can3``, or ``vcan0``, be configured without editing code.
ARPHRD_CAN = 280

#: Where the kernel keeps the per-interface attributes. Overridable so the
#: enumeration can be tested against a fake tree instead of the test machine's
#: real interfaces.
SYS_CLASS_NET = "/sys/class/net"

#: 板载复合 USB (gs_usb + CDC) 的 VID:PID / 夹爪接口号 —— 统一来自 ports.py。
#: 夹爪 CDC 是 interface 3（MI_03）；机械臂是 interface 1，绝不混入。

#: 空闲保活帧的间隔。DM4310 在最后一帧**控制帧**后约 100 ms 自锁通信丢失故障
#: （`err = 0x0D`，见 litegrip-python 的 trajectory.py / gripper.py）；20 ms 留
#: 5 倍余量。状态帧（`0xCC` 刷新）不是控制帧，救不了这个故障。
KEEPALIVE_S = 0.02

#: 工具要求的最低 litegrip-python 版本（slcan 串口 transport；用户提示单一来源）。
LITEGRIP_MIN_VERSION = "1.4.0"

#: 使能状态下状态帧超过这么久没有更新就判离线（DM4310 正常 100 Hz 应答）。
STALE_OFFLINE_S = 1.0

_natural_key = natural_key


def list_channels(sys_class_net: str = SYS_CLASS_NET) -> list:
    """Every CAN interface the kernel knows about, sorted by name.

    Reads ``/sys/class/net/*/type`` and keeps the entries whose value is
    ``ARPHRD_CAN`` (280). A missing or unreadable ``/sys/class/net`` returns an
    empty list rather than raising: a machine with no CAN support has no
    channels, which is a fact the UI shows rather than an error to handle.
    """
    root = Path(sys_class_net)
    try:
        entries = sorted(root.iterdir())
    except OSError:
        return []
    out = []
    for entry in entries:
        try:
            value = (entry / "type").read_text(encoding="ascii").strip()
        except OSError:
            continue
        try:
            if int(value) == ARPHRD_CAN:
                out.append(entry.name)
        except ValueError:
            continue
    return out


def serial_enumeration_status() -> tuple:
    """串口枚举后端状态：``("ok", "")`` / ``("pyserial_missing", err)`` /
    ``("enum_failed", err)``。

    页面用它在"没有发现通道"时区分"没插夹爪"与"pyserial 没装/枚举报错"，
    给出可执行的提示而不是笼统地让人查 USB。
    """
    try:
        from serial.tools import list_ports
    except Exception as e:  # noqa: BLE001 - pyserial 缺失
        return "pyserial_missing", str(e)
    try:
        list_ports.comports()
    except Exception as e:  # noqa: BLE001 - 枚举失败
        return "enum_failed", str(e)
    return "ok", ""


def list_serial_channels() -> list[str]:
    """板载夹爪 CDC 串口（interface 3）的设备名，按名称自然排序。

    只认 VID:PID ``1D50:606F`` 且 USB 接口号为 3 的端口：同 VID:PID 的
    interface 1 是机械臂 CDC，绝不列成夹爪通道。单个端口的接口号探测抛异常
    只跳过该口，不影响其它已收集的合法端口；pyserial 未安装或枚举整体出错
    时返回空列表（页面回退到 Linux CAN 接口或手输）。
    """
    try:
        from serial.tools import list_ports
    except Exception:  # noqa: BLE001 - pyserial 缺失按没有串口处理
        return []
    try:
        rows = list(list_ports.comports())
    except Exception:  # noqa: BLE001 - 枚举失败按没有串口处理
        return []
    win_map = (windows_interface_map()
               if accepts_windows_map(usb_interface_number) else None)
    out = []
    for p in rows:
        try:
            if (getattr(p, "vid", None) != USB_VID
                    or getattr(p, "pid", None) != USB_PID):
                continue
            if probe_usb_interface(usb_interface_number, p,
                                   win_map) != GRIPPER_USB_INTERFACE:
                continue
        except Exception:  # noqa: BLE001 - 单个口探测失败不丢弃其它口
            continue
        dev = getattr(p, "device", None)
        if dev:
            out.append(dev)
    return sorted(out, key=_natural_key)


def connect_error_message(err: BaseException) -> str:
    """把 litegrip/slcan 常见的 ``ConnectError`` / ``ImportError`` 转成可执行提示。

    英文界面不能把中文失败原因整句丢掉变成 "Unknown error"：这里识别
    litegrip 的真实异常文案（pyserial 缺失、标定模板缺失、非法通道、BEL 占用、
    其它 BEL、slcan 写超时/读回包失败/握手超时、串口打不开、SocketCAN 不可用），
    返回当前语言的提示；其它异常沿用 ``safe_detail``，英文界面下若详情含中文则
    退回带异常类名的通用可操作提示。原始异常文本由调用方写调试日志。
    """
    raw = str(err or "")
    low = raw.lower()

    # 1) pyserial 缺失（ImportError）—— 最容易被英文 safe_detail 整句丢掉
    if ("pyserial" in low or "litegrip-python[serial]" in low
            or (isinstance(err, ImportError) and "serial" in low)):
        return i18n.tr(
            '缺少 pyserial —— 运行 `pip install "litegrip-python[serial]"`'
            '（或 `pip install "pyserial>=3.5"`）')
    # 2) 标定文件/模板不可用（模板路径或 JSON 内容非法）
    if ("标定模板" in raw or "calibration template" in low
            or ("标定" in raw and "读不出来" in raw)
            or "标定文件" in raw
            or ("calibration file" in low)
            or "未知的标定模板" in raw):
        return i18n.tr(
            "夹爪标定文件/模板不可用 —— 检查标定文件路径/JSON 字段，或先完成标定")
    # 3) 非法串口通道（例如空的 `slcan:`）
    if ("缺少端口名" in raw or "malformed channel" in low
            or "empty serial port" in low):
        return i18n.tr(
            "通道格式不正确 —— 串口通道需写成 `COM5`、`/dev/ttyACM1` 或 `slcan:COM5`")
    # 4) 开启总线被拒（BEL）：can0 占用 / 固件启动或保存参数窗口
    if ("ip link set can0 down" in raw or "被占用" in raw
            or ("in use" in low and "can" in low)
            or ("occupied" in low and "can" in low)
            or "启动" in raw or "保存参数" in raw or "0x25" in raw):
        if sys.platform == "win32":
            return i18n.tr(
                "夹爪总线尚未就绪或 CAN 入口被占用 —— 等待约 2 秒后重试；"
                "确认选的是夹爪串口（USB interface 3 / MI_03）")
        return i18n.tr(
            "CAN 入口正被占用，或固件正在启动/保存参数 —— "
            "Linux 可先执行 `ip link set can0 down`；等待 2 秒后重试")
    # 5) 其它 BEL（C/S8 被固件拒绝）—— 不是占用，别误导去动 can0
    if re.search(r"\bbel\b", low):
        return i18n.tr(
            "夹爪固件拒绝了握手（BEL）—— 确认选的是夹爪串口，"
            "并检查固件版本（≥ 1.17.0 支持串口入口）")
    # 6) slcan 握手写失败/写超时
    if ("握手失败" in raw or "发送超时" in raw
            or ("slcan" in low and ("write timeout" in low
                                    or "send timeout" in low
                                    or "send failed" in low))):
        return i18n.tr(
            "向夹爪串口发送失败或超时 —— 检查端口连接/是否被占用，"
            "并确认选的是夹爪串口（USB interface 3 / MI_03）")
    # 7) slcan 读取回包失败
    if ("读取回包失败" in raw or "read reply failed" in low
            or ("slcan" in low and "read" in low and "fail" in low)):
        return i18n.tr(
            "读取夹爪串口回包失败 —— 检查连接与端口，"
            "并确认选的是夹爪串口（USB interface 3 / MI_03）")
    # 8) slcan 握手超时 / 错选机械臂口
    if ("握手超时" in raw or "没有回包" in raw
            or "确认选的是夹爪串口" in raw
            or ("slcan" in low and ("timeout" in low or "handshake" in low))):
        return i18n.tr(
            "等待夹爪串口回包超时 —— 确认选的是夹爪串口（USB interface 3 / "
            "MI_03），不是机械臂串口（interface 1 / MI_01）")
    # 9) 串口打不开
    if ("无法打开串口" in raw or "无法打开夹爪串口" in raw
            or "无法初始化串口" in raw
            or ("串口" in raw and "不可用" in raw)
            or "could not open" in low or "cannot open" in low):
        return i18n.tr("无法打开夹爪串口 —— 检查通道名、权限以及是否被占用")
    # 10) SocketCAN 不可用（can0 未 up / 无 gs_usb / 非 Linux 无 PF_CAN）
    if ("CAN 接口" in raw or "can interface" in low
            or "network is down" in low or "no such device" in low
            or "pf_can" in low or "af_can" in low or "socketcan" in low
            or ("can" in raw and "不可用" in raw)
            or ("can" in low and ("not found" in low or "not supported" in low))):
        return i18n.tr(
            "CAN 接口不可用（未启动 / 无 gs_usb / 平台不支持）—— "
            "改用夹爪串口，或在 Linux 执行 `ip link set can0 up`")
    detail = i18n.safe_detail(err)
    if detail:
        return detail
    if raw.strip():
        return i18n.tr("连接失败（{kind}）—— 请查看日志获取详情",
                       kind=type(err).__name__)
    return ""




def task_error_message(err: BaseException) -> str:
    """Translate common litegrip task failures for the active UI language."""
    raw = str(err or "")
    low = raw.lower()
    if i18n.language() != "en":
        return i18n.safe_detail(err) or raw or i18n.tr("未预期错误")
    if "已按停止" in raw or "aborted" in low or "stopped" in low:
        return i18n.tr("已按停止/释放中止")
    if any(m in raw for m in ("标定文件", "缺少必需字段", "必须是一个 JSON 对象",
                              "不是数值", "不是有限数", "行程为 0",
                              "rad_to_mm", "未知的标定模板")):
        return i18n.tr("标定文件无效 —— 检查标定 JSON 字段与路径")
    if "尚未标定" in raw or ("标定" in raw and ("load_calibration" in raw
                                              or "zero()" in raw)):
        return i18n.tr("夹爪尚未标定 —— 请先加载标定或执行 zero()")
    if "未使能" in raw:
        return i18n.tr("夹爪未使能 —— 请先调用 enable()")
    if "未连接" in raw:
        return i18n.tr("夹爪未连接")
    if "无反馈" in raw or "没有反馈" in raw:
        return i18n.tr("电机无反馈 —— 检查 24V 供电与串口/CAN 连接")
    if ("故障" in raw or "使能" in raw) and ("失败" in raw or "无法" in raw):
        return i18n.tr("夹爪使能/故障错误 —— 检查电机供电与故障状态")
    if "发送超时" in raw:
        return i18n.tr("串口发送超时 —— 帧可能已部分发出")
    if "发送不完整" in raw:
        return i18n.tr("串口发送不完整 —— 帧可能已部分发出")
    if "发送失败" in raw:
        return i18n.tr("串口发送失败 —— 检查串口连接")
    if "读取失败" in raw or "读取回包失败" in raw:
        return i18n.tr("串口读取失败 —— 检查串口连接")
    if "握手" in raw or "slcan" in low:
        return i18n.tr("夹爪串口握手失败 —— 检查所选端口")
    detail = i18n.safe_detail(err)
    if detail:
        return detail
    return i18n.tr("夹爪操作失败（{kind}）", kind=type(err).__name__)


def _sdk_supports_slcan() -> bool:
    try:
        from litegrip import can as lgcan
        return (hasattr(lgcan, "SlcanTransport")
                or hasattr(lgcan, "is_serial_channel"))
    except Exception:  # noqa: BLE001
        return False


def _looks_serial_channel(channel: str) -> bool:
    text = str(channel or "").strip().lower()
    return (text.startswith(("slcan:", "/dev/", "\\\\.\\"))
            or bool(re.match(r"^com\d+$", text)))


class GripperUnavailable(RuntimeError):
    """夹爪 SDK 不可用（未安装/装载失败）。"""


@dataclass
class GripperTaskResult:
    name: str
    ok: bool
    value: Any = None
    error: Optional[BaseException] = None

    @property
    def text(self) -> str:
        name = i18n.tr(self.name)
        if i18n.language() == "en" and i18n.has_chinese(name):
            # 动态标题（「夹爪抓取 20N/3s」）没有固定译文；英文界面用通用名，
            # 不留中文。中文界面保留动作名 —— 以前这里把所有中文标题都折成
            # 「夹爪任务」，日志因此分不出跑的是哪条动作。
            name = i18n.tr("夹爪任务")
        if self.ok:
            return i18n.tr("{name} 完成", name=name)
        return i18n.tr("{name} 失败: {err}", name=name,
                       err=task_error_message(self.error))


def _result_failure(value: Any) -> Optional[str]:
    """SDK 用**返回值**报告失败时的说明；成功返回 ``None``。

    LiteGrip 1.x 的 ``open`` / ``close`` / ``grasp`` / ``enable`` /
    ``write_zero`` 返回带 ``ok`` 的结果对象，``refresh_status`` / ``disable``
    返回裸 ``bool`` —— 普通失败都不抛异常。只看"没抛"会把失败记成完成。
    """
    ok = getattr(value, "ok", None)
    if ok is False:
        state = getattr(value, "state", None)
        code = getattr(state, "error_code", None)
        if code is not None:
            return i18n.tr("SDK 返回 ok=False（err={code}）", code=code)
        return i18n.tr("SDK 返回 ok=False")
    if isinstance(value, bool) and not value:
        return i18n.tr("SDK 返回 False")
    return None


def _state_fault_code(st: Any) -> Optional[int]:
    """状态里的真实故障码（error_code ∉ {0=失能, 1=使能}）；无故障返回 None。"""
    try:
        code = int(getattr(st, "error_code", 0))
    except (TypeError, ValueError):
        return None
    return code if code not in (0, 1) else None


def _refresh_status(grip: Any) -> bool:
    """任务形式的状态刷新：缺 API 时给出原因，而不是 ``AttributeError``。"""
    fn = getattr(grip, "refresh_status", None)
    if not callable(fn):
        raise GripperUnavailable(i18n.tr(
            "已安装的 litegrip-python 缺少 refresh_status()（需要 >={ver}）",
            ver=LITEGRIP_MIN_VERSION))
    return fn()


def availability() -> tuple:
    """`(可用, 原因)` —— 页面在构造时显示原因，不靠用户猜。

    检查 `litegrip` 与串口后端 `pyserial` 能否导入；不再按平台拒绝（新固件
    夹爪走 CDC 串口，Windows 同样可用）。
    """
    try:
        import litegrip  # noqa: F401
    except Exception as e:  # noqa: BLE001 - 未安装/装载失败都按不可用
        # 技术原因不带中文：页面会把它嵌进已翻译的"不可用"提示里；
        # 这里若先翻译/格式化，切语言时就再也匹配不回源串。
        return False, f"litegrip-python: {e}"
    try:
        import serial  # noqa: F401
    except Exception as e:  # noqa: BLE001 - 串口 transport 需要 pyserial
        return False, (f'pyserial is not installed (needed by litegrip serial): '
                       f'{e}; install with pip install "litegrip-python[serial]"')
    return True, ""


def _state_enabled(st: Any) -> bool:
    """状态快照是否表示"已使能"（旧版快照没有 ``is_enabled`` 时退回错误码）。"""
    flag = getattr(st, "is_enabled", None)
    if flag is not None:
        return bool(flag)
    return getattr(st, "error_code", 0) == 1


def _state_stale(st: Any, timeout_s: float) -> bool:
    """使能状态下状态帧长时间未更新（拔线时旧 SDK 的 get_state 不抛异常）。"""
    fresh = getattr(st, "fresh", None)
    age = getattr(st, "data_age_s", None)
    if fresh is None or age is None or fresh:
        return False
    try:
        return float(age) > float(timeout_s)
    except (TypeError, ValueError):
        return False


def _calibration_summary(grip: Any) -> dict:
    c = grip.config
    return {
        "channel": grip.channel, "can_id": grip.can_id, "mst_id": grip.mst_id,
        "calibrated": bool(c.calibrated), "mount": c.mount,
        "closed_rad": float(c.pos_closed_rad),
        "open_rad": float(c.pos_open_rad),
        "travel_mm": abs(float(c.pos_open_rad) - float(c.pos_closed_rad))
        * float(c.rad_to_mm),
    }


def _guarded(fn: Callable[..., Any]) -> Callable[..., Any]:
    """用户回调抛异常不能杀死所有者线程或阻断调用方。"""
    def wrapped(*args):
        try:
            fn(*args)
        except Exception:  # noqa: BLE001
            pass
    return wrapped


class _RunToken:
    """一次 ``open()`` 的世代令牌 —— 旧线程只能碰自己那一代的状态。

    为什么不能共用一个 ``Event``：``close()`` 的 join 有上限（在途 SDK 调用
    不可抢占），旧线程可能还卡在动作/``initialize()`` 里。旧实现 ``open()`` 对
    同一个 Event 调 ``clear()``，等于把旧线程重新唤醒，与新线程共享队列/状态
    （与 SdkWorker 的 issue #43 同类）。现在每次 open 新建 token + 独立任务队列；
    ``close()`` / ``_go_offline()`` 只 set 本代 token，``_loop/_run/_publish``
    都核对 `token is self._token`，旧线程永远无法消费新会话的任务。
    """

    __slots__ = ("stop", "interrupted", "force_disable", "busy", "abortable",
                 "grip", "tasks", "errors")

    def __init__(self, grip: Any) -> None:
        self.stop = threading.Event()
        self.interrupted = threading.Event()
        self.force_disable = threading.Event()
        self.busy = threading.Event()
        self.abortable = False
        self.grip = grip
        self.tasks: "queue.Queue[tuple]" = queue.Queue()
        self.errors = 0


class GripperWorker:
    """夹爪的所有者线程。GUI 只投任务、只读 `state`。"""

    def __init__(self, *, factory: Optional[Callable[..., Any]] = None,
                 log: Optional[Callable[[str], None]] = None,
                 on_state: Optional[Callable[[Any], None]] = None,
                 on_task: Optional[Callable[[GripperTaskResult], None]] = None,
                 on_online: Optional[Callable[[bool, str], None]] = None,
                 poll_s: float = 0.1, keepalive_s: float = KEEPALIVE_S,
                 close_join_s: float = 3.0):
        self._factory = factory
        self._log = _guarded(log if log is not None else (lambda m: None))
        self._on_state = _guarded(on_state if on_state is not None
                                  else (lambda st: None))
        self._on_task = _guarded(on_task if on_task is not None
                                 else (lambda r: None))
        self._on_online = _guarded(on_online if on_online is not None
                                   else (lambda ok, why: None))
        self._poll_s = max(0.02, float(poll_s))
        # 20 ms 的 5 倍余量是给 100 ms 故障窗留的；间隔再大就失去意义。
        self._keepalive_s = min(0.05, max(0.005, float(keepalive_s)))
        self._keepalive_warn_at = 0.0
        self._close_join_s = max(0.0, float(close_join_s))

        self._grip: Any = None
        self._thread: Optional[threading.Thread] = None
        self._token: Optional[_RunToken] = None
        self._lock = threading.Lock()
        self._state: Any = None
        self._online = False

    # ================= 可用性 / 生命周期 =================
    def available(self) -> tuple:
        if self._factory is not None:
            return True, ""
        return availability()

    @property
    def state(self) -> Any:
        with self._lock:
            return self._state

    @property
    def online(self) -> bool:
        return self._online

    @property
    def busy(self) -> bool:
        with self._lock:
            token = self._token
            return bool(token is not None and token.busy.is_set())

    @property
    def grip(self) -> Any:
        """**仅供只读/无阻塞调用**（读缓存属性等）。写命令一律走 `submit()`。"""
        with self._lock:
            return self._grip

    def supports(self, name: str) -> bool:
        """已连接对象是否提供该方法 —— 用来适配安装路径上的不同 `litegrip`。

        `PYTHONPATH` 上可能先命中另一份同名模块（litearm-server 自带的运行时
        自报 2.2.0），它没有 `refresh_status` / 新鲜度字段。页面据此降级并写明
        原因，而不是每个 tick 抛一次 `AttributeError`。
        """
        grip = self.grip
        return grip is not None and callable(getattr(grip, name, None))

    def can_keep_alive(self) -> bool:
        """能否在空闲时发保活帧：`send_mit_frame`，或旧接口 `stop()`。"""
        return self.supports("send_mit_frame") or self.supports("stop")

    def _make(self, *, channel: str, can_id: int, mst_id: Optional[int]) -> Any:
        if self._factory is not None:
            return self._factory(channel=channel, can_id=can_id, mst_id=mst_id)
        from litegrip import LiteGrip
        return LiteGrip(channel=channel, can_id=can_id, mst_id=mst_id)

    def open(self, *, channel: str = "can0", can_id: int = 0x08,
             mst_id: Optional[int] = None, mount: Optional[str] = None,
             calibration_path: Optional[str] = None) -> None:
        """连接并加载标定。失败原样抛出（页面显示原因）。

        `calibration_path` 优先；否则 `mount`（`normal` / `reverse`）；
        都没有时加载 SDK 附带**出厂标定**（正装）。未标定的夹爪不允许运动，
        SDK 自己会拒绝。
        """
        ok, why = self.available()
        if not ok:
            raise GripperUnavailable(why)
        if (self._factory is None and _looks_serial_channel(channel)
                and not _sdk_supports_slcan()):
            raise GripperUnavailable(i18n.tr(
                "已安装的 litegrip-python 缺少串口(slcan)支持 —— 请升级到 >={ver}",
                ver=LITEGRIP_MIN_VERSION))
        self.close()
        grip = self._make(channel=channel, can_id=int(can_id),
                          mst_id=None if not mst_id else int(mst_id))
        calib_loaded = True
        try:
            grip.connect()
            if calibration_path:
                res = grip.load_calibration(path=str(calibration_path))
            elif mount:
                res = grip.load_calibration(template=str(mount))
            else:
                res = grip.load_calibration()
            calib_loaded = res is not False
        except Exception:
            try:
                grip.disconnect()
            except Exception:  # noqa: BLE001
                pass
            raise
        token = _RunToken(grip)
        th = threading.Thread(target=self._loop, args=(token,),
                              name="gripper-worker", daemon=True)
        with self._lock:
            self._grip = grip
            self._state = None
            self._token = token
            self._online = True
            self._thread = th
        try:
            th.start()
        except BaseException:
            with self._lock:
                if self._token is token:
                    self._token = None
                    self._grip = None
                    self._online = False
                    self._thread = None
            try:
                grip.disconnect()
            except Exception:  # noqa: BLE001
                pass
            raise
        fw = self._firmware_of(grip)
        if not calib_loaded:
            self._log(i18n.tr(
                "[WARN] 未加载标定（LITEGRIP_CALIB/标定文件不可用）；"
                "夹爪已连接但运动前需先加载标定或执行 zero()"))
        self._on_online(True, i18n.tr("夹爪已连接 {channel}（{fw}）",
                                      channel=channel, fw=fw) if fw
                        else i18n.tr("夹爪已连接 {channel}", channel=channel))
        self._log(i18n.tr("[OK] 夹爪已连接 {channel} CAN ID=0x{can_id:02X}",
                          channel=channel, can_id=int(can_id)))

    def close(self) -> None:
        """停线程 → 丢弃排队任务 → 断开（SDK 默认先失能）。"""
        with self._lock:
            token, self._token = self._token, None
            grip, self._grip = self._grip, None
            th, self._thread = self._thread, None
            was_online = self._online
            self._online = False
            self._state = None
            if token is not None:
                token.stop.set()
        if token is not None:
            # 排队命令属于旧会话；重连后绝不能执行。
            self.drop_pending(i18n.tr("已断开"), token=token)
        if th is not None and th is not threading.current_thread() and th.is_alive():
            th.join(timeout=self._close_join_s)
        if grip is not None:
            try:
                grip.disconnect()
            except Exception as e:  # noqa: BLE001 - 关闭失败不该阻断退出
                self._log(i18n.tr("[WARN] 夹爪断开出错: {err}", err=e))
        if was_online:
            self._on_online(False, i18n.tr("夹爪已断开"))

    @staticmethod
    def _firmware_of(grip: Any) -> str:
        try:
            fn = getattr(grip, "get_info", None)
            info = fn() if callable(fn) else getattr(grip, "info", None)
            for attr in ("firmware_version", "firmware"):
                val = getattr(info, attr, "") if info is not None else ""
                if val:
                    return str(val)
        except Exception:  # noqa: BLE001 - firmware display is best effort
            pass
        return ""

    # ================= 任务 =================
    def submit(self, name: str, fn, on_done=None, *,
               abortable: bool = True, check_fault: bool = True) -> None:
        with self._lock:
            token = self._token
            connected = token is not None and self._grip is not None
            if connected:
                token.tasks.put((name, fn, on_done, abortable, check_fault))
        if not connected:
            res = GripperTaskResult(name, False,
                                    error=GripperUnavailable(i18n.tr("夹爪未连接")))
            try:
                (on_done or self._on_task)(res)
            except Exception:  # noqa: BLE001 - GUI 回调出错不能拖垮调用方
                pass

    def stop_now(self) -> tuple:
        """**旁路**停止/释放：零力矩帧，动作在途时再失能，并丢弃排队任务。

        * 能通过 ``send_mit_frame`` 中断的运动/抓取任务：置 ``interrupted``；
          若在途的 ``enable``/``write_zero``/``zero`` 循环仍把电机重新使能，任务
          结束后再强制失能并复核；
        * 本地标定读写任务不可中断（不置 interrupted，结果按实际完成上报）；
        * 空闲且已失能时把 SDK ``stop()`` 的 ``False`` 视为“无需释放”，不误报；
        * 排队任务一律丢弃并补失败回调。
        """
        with self._lock:
            grip, token = self._grip, self._token
            if grip is None or token is None:
                return False, i18n.tr("夹爪未连接")
            busy = token.busy.is_set()
            abortable = bool(busy and getattr(token, "abortable", True))
            if busy:
                token.force_disable.set()
            if abortable:
                token.interrupted.set()
        dropped = self.drop_pending(i18n.tr("停止/释放"), token=token)
        with self._lock:
            if token is not self._token or self._grip is not grip:
                return False, i18n.tr("夹爪未连接")
            if token.busy.is_set():
                busy = True
                token.force_disable.set()
                if getattr(token, "abortable", True):
                    abortable = True
                    token.interrupted.set()

        enabled = getattr(grip, "is_enabled", None)
        if enabled is None:
            st = self.state
            enabled = getattr(st, "is_enabled", None)
        if enabled is None:
            enabled = True

        requested = False
        if busy and abortable:
            req = getattr(grip, "request_stop", None)
            if callable(req):
                try:
                    req()
                    requested = True
                except Exception:  # noqa: BLE001
                    pass

        failures = []
        stopped_zero = False
        try:
            res = grip.stop()
            if res is False:
                if not enabled and not busy:
                    # Already disabled: no torque to release; not an error.
                    pass
                else:
                    failures.append(i18n.tr(
                        "零力矩帧未发出: SDK stop() 返回 False"))
            else:
                stopped_zero = True
        except Exception as e:  # noqa: BLE001 - 失败必须如实上报
            failures.append(i18n.tr(
                "零力矩帧发送失败: {err}", err=task_error_message(e)))
        if busy:
            try:
                res = grip.disable()
                if res is False:
                    failures.append(i18n.tr(
                        "失能失败（在途动作可能继续）: SDK disable() 返回 False"))
            except Exception as e:  # noqa: BLE001
                failures.append(i18n.tr(
                    "失能失败（在途动作可能继续）: {err}",
                    err=task_error_message(e)))
        if failures:
            extra = (i18n.tr(" · 已丢弃 {n} 条排队任务", n=dropped)
                     if dropped else "")
            return False, "；".join(failures) + extra
        if not enabled and not busy and not stopped_zero:
            extra = (i18n.tr(" · 已丢弃 {n} 条排队任务", n=dropped)
                     if dropped else "")
            return True, i18n.tr("夹爪未使能，无需释放") + extra
        if busy and abortable:
            extra = i18n.tr(" · 已失能并中止在途动作")
        elif busy:
            extra = i18n.tr(" · 本地标定/不可中断任务将继续完成，已尽力失能")
        else:
            extra = ""
        if dropped:
            extra += i18n.tr(" · 已丢弃 {n} 条排队任务", n=dropped)
        return True, i18n.tr("零力矩帧已发出") + extra

    def drop_pending(self, reason: str = "", token: Optional[_RunToken] = None) -> int:
        """丢掉尚未开始的夹爪任务，返回条数。每条都补一次失败回调。"""
        reason = reason or i18n.tr("停止")
        if token is None:
            with self._lock:
                token = self._token
        if token is None:
            return 0
        n = 0
        while True:
            with self._lock:
                try:
                    item = token.tasks.get_nowait()
                except queue.Empty:
                    return n
                name, _fn, on_done = item[0], item[1], item[2]
            n += 1
            res = GripperTaskResult(
                name, False,
                error=RuntimeError(i18n.tr("任务已被丢弃（{reason}）", reason=reason)))
            try:
                (on_done or self._on_task)(res)
            except Exception:  # noqa: BLE001 - GUI 回调出错不能拖垮调用方
                pass

    # ---- 常用动作（页面用） ----
    def enable(self, cb=None) -> None:
        self.submit(i18n.tr("夹爪使能"), lambda g: g.enable(), cb)

    def disable(self, cb=None) -> None:
        self.submit(i18n.tr("夹爪失能"), lambda g: g.disable(), cb)

    def open_jaws(self, speed: Optional[float] = None, cb=None) -> None:
        self.submit(i18n.tr("夹爪张开"), lambda g: g.open(speed), cb)

    def close_jaws(self, speed: Optional[float] = None, cb=None) -> None:
        self.submit(i18n.tr("夹爪闭合"), lambda g: g.close(speed), cb)

    def grasp(self, force_n: Optional[float], hold_s: float, cb=None) -> None:
        self.submit(i18n.tr("夹爪抓取 {force}N/{hold}s", force=force_n, hold=hold_s),
                    lambda g: g.grasp(force_n, hold_s), cb)

    def write_zero(self, cb=None) -> None:
        self.submit(i18n.tr("夹爪写零（不可逆）"), lambda g: g.write_zero(), cb)

    def zero(self, cb=None) -> None:
        self.submit(i18n.tr("夹爪两端标定"), lambda g: g.zero(), cb)

    def save_calibration(self, path: Optional[str], cb=None) -> None:
        self.submit(i18n.tr("保存标定"), lambda g: g.save_calibration(path), cb,
                    abortable=False, check_fault=False)

    def load_calibration(self, *, path: Optional[str] = None,
                         mount: Optional[str] = None, cb=None) -> None:
        def fn(g):
            if path:
                res = g.load_calibration(path=str(path))
            elif mount:
                res = g.load_calibration(template=str(mount))
            else:
                res = g.load_calibration()
            if _result_failure(res) is not None:
                return res
            # 成功后顺带返回摘要，页面无需再排队一次 calibration()。
            return _calibration_summary(g)
        self.submit(i18n.tr("加载标定"), fn, cb,
                    abortable=False, check_fault=False)

    def refresh(self, cb=None) -> None:
        self.submit(i18n.tr("刷新夹爪状态"), _refresh_status, cb,
                    abortable=False, check_fault=False)

    def calibration(self, cb=None) -> None:
        """读回当前标定的摘要（给页面显示行程/方向/是否已标定）。"""
        self.submit(i18n.tr("读取标定"), _calibration_summary, cb,
                    abortable=False, check_fault=False)

    # ================= 所有者线程 =================
    def _take(self, token: Optional[_RunToken] = None):
        """在当前世代令牌下取一条任务并**原子地**标记 busy（与 stop_now 同锁）。"""
        with self._lock:
            token = token or self._token
            if token is None or token is not self._token or token.stop.is_set():
                return None
            try:
                item = token.tasks.get_nowait()
            except queue.Empty:
                return None
            token.busy.set()
            token.abortable = bool(item[3]) if len(item) > 3 else True
            return item

    def _loop(self, token: Optional[_RunToken] = None) -> None:
        token = token or self._token
        if token is None:
            return
        next_keepalive = 0.0
        enabled = False
        while not token.stop.is_set():
            item = self._take(token)
            if item is not None:
                # 使能时先补一帧保活，再跑任务：连续的任务不能饿死 100 ms 故障窗。
                if enabled and token is self._token:
                    self._keepalive(token)
                    next_keepalive = time.monotonic() + self._keepalive_s
                self._run(*item, token=token)
                self._publish_once(token)
                if token.stop.is_set() or token is not self._token:
                    return
                enabled = _state_enabled(self.state)
                next_keepalive = time.monotonic() + self._keepalive_s
                continue
            if token.stop.is_set():
                return
            grip = token.grip
            if enabled and time.monotonic() >= next_keepalive:
                self._keepalive(token)
                next_keepalive = time.monotonic() + self._keepalive_s
            try:
                st = grip.get_state(wait=True)
            except Exception as e:  # noqa: BLE001 - 连续失败判离线
                if token.stop.is_set() or token is not self._token:
                    return
                token.errors += 1
                self._log(i18n.tr("[WARN] 夹爪状态读取失败: {err}", err=e))
                if token.errors >= 3:
                    self._go_offline(e, token=token)
                    return
            else:
                if token.stop.is_set() or token is not self._token:
                    return
                token.errors = 0
                with self._lock:
                    if token is self._token:
                        self._state = st
                self._on_state(st)
                enabled = _state_enabled(st)
                if _state_stale(st, STALE_OFFLINE_S):
                    self._go_offline(
                        i18n.tr("状态流静默 >{timeout:.1f}s",
                                timeout=STALE_OFFLINE_S),
                        token=token)
                    return
            delay = self._poll_s
            if enabled:
                # 保活必须赶在 100 ms 故障窗之前；不能被 0.1 s 的轮询间隔拖后。
                delay = min(delay, max(0.0, next_keepalive - time.monotonic()))
            if token.stop.wait(delay):
                return

    def _warn_keepalive(self, err: Any) -> None:
        now = time.monotonic()
        if now - self._keepalive_warn_at < 1.0:
            return
        self._keepalive_warn_at = now
        if err is None:
            err = i18n.tr("SDK 返回 False")
        self._log(i18n.tr("[WARN] 夹爪保活帧发送失败: {err}", err=err))

    def _keepalive(self, token_or_grip: Any) -> None:
        """空闲时的一帧零力矩 MIT 控制帧 —— 正是压住通信丢失自锁的那一帧。

        优先 `send_mit_frame`（新版接口）；没有它时退回 `stop()`，两者发的都是
        ``q/kp/kd = 0`` 的控制帧。发送失败（异常或明确 ``False``）限频记日志、
        不拖垮线程；持续失败由状态新鲜度判离线。
        """
        if isinstance(token_or_grip, _RunToken):
            if token_or_grip is not self._token:
                return
            grip = token_or_grip.grip
        else:
            grip = token_or_grip
        send = getattr(grip, "send_mit_frame", None)
        try:
            if callable(send):
                res = send(q=0.0, kp=0.0, kd=0.0)
                if res is False:
                    self._warn_keepalive(getattr(grip, "last_send_error", None))
                return
            stop = getattr(grip, "stop", None)
            if callable(stop):
                res = stop()
                if res is False:
                    self._warn_keepalive(getattr(grip, "last_send_error", None))
        except Exception as e:  # noqa: BLE001 - 保活失败必须可见，但不能停线程
            self._warn_keepalive(e)

    def _publish_once(self, token: Optional[_RunToken] = None) -> None:
        token = token or self._token
        if token is None or token is not self._token:
            return
        grip = token.grip
        try:
            st = grip.get_state(wait=False)
        except Exception:  # noqa: BLE001 - 任务后的顺手刷新失败不算离线
            return
        if token is not self._token:
            return
        with self._lock:
            if token is self._token:
                self._state = st
        self._on_state(st)

    def _run(self, name: str, fn, on_done, abortable: bool = True,
             check_fault: bool = True,
             token: Optional[_RunToken] = None) -> None:
        token = token or self._token
        if token is None:
            return
        with self._lock:
            if token is not self._token:
                return
            token.busy.set()
            token.abortable = bool(abortable)
        value = None
        error: Optional[BaseException] = None
        try:
            value = fn(token.grip)
            failure = _result_failure(value)
            if failure is not None:
                error = RuntimeError(failure)
            elif check_fault and abortable:
                # 返回值说成功还不够：故障可能在动作收尾时刚刚锁存。
                st = self._read_state_after_task(token)
                code = _state_fault_code(st)
                if code is not None:
                    error = RuntimeError(i18n.tr(
                        "任务后电机故障 err=0x{code:02X}（{code}）", code=code))
        except BaseException as e:  # noqa: BLE001 - 全部报给 GUI
            error = e
        finally:
            token.busy.clear()
            token.abortable = False
        force_disable = token.force_disable.is_set()
        token.force_disable.clear()
        if token is not self._token:
            return
        if token.interrupted.is_set() and abortable:
            token.interrupted.clear()
            # A non-motion task (enable/write_zero/zero) may have re-enabled the
            # motor after stop_now() disabled it.  Force a final disable and
            # verify; never claim "disabled" without checking.
            grip = token.grip
            try:
                if getattr(grip, "is_enabled", False):
                    res = grip.disable()
                    if res is False or getattr(grip, "is_enabled", False):
                        error = RuntimeError(i18n.tr("停止后仍无法确认失能"))
            except Exception as exc:  # noqa: BLE001
                error = error or exc
            detail = ""
            if error is not None:
                detail = f"（{task_error_message(error)}）"
            res = GripperTaskResult(
                name, False,
                error=RuntimeError(i18n.tr("已按停止/释放中止{detail}", detail=detail)))
            if on_done is None:
                self._log(f"[ERR] {res.text}")
            try:
                (on_done or self._on_task)(res)
            except Exception:  # noqa: BLE001
                pass
            return
        if force_disable and not (token.interrupted.is_set() and abortable):
            grip = token.grip
            try:
                if getattr(grip, "is_enabled", False):
                    res_d = grip.disable()
                    if res_d is False or getattr(grip, "is_enabled", False):
                        error = RuntimeError(i18n.tr("停止后仍无法确认失能"))
            except Exception as exc:  # noqa: BLE001
                error = error or exc
        res = GripperTaskResult(name, error is None, value=value, error=error)
        if token.stop.is_set() and res.ok:
            res = GripperTaskResult(name, False,
                                    error=RuntimeError(i18n.tr("夹爪已断开")))
        # 有自定义回调（页面统一经信号）时由回调方记一次；没有时 worker 兜底。
        if on_done is None:
            self._log(f"[{'OK' if res.ok else 'ERR'}] {res.text}")
        try:
            (on_done or self._on_task)(res)
        except Exception:  # noqa: BLE001 - GUI 回调出错不能拖垮线程
            pass

    def _read_state_after_task(self, token: Optional[_RunToken] = None) -> Any:
        """任务结束后取一帧最新状态：先 ``0xCC`` 刷新，再等状态帧。

        动作返回时总线通常已经安静，直接 ``get_state`` 只会读到旧缓存；刷新请求
        让电机说一次话（不驱动手指），随后固件立刻给出真实错误码。没有
        ``refresh_status`` 的旧 SDK 退回普通读取，读不到就返回 None。
        """
        token = token or self._token
        if token is None or token is not self._token:
            return None
        grip = token.grip
        if grip is None:
            return None
        refresh = getattr(grip, "refresh_status", None)
        if callable(refresh):
            try:
                refresh()
            except Exception:  # noqa: BLE001 - 状态读不到不能把成功的动作判失败
                pass
        try:
            return grip.get_state(wait=True)
        except Exception:  # noqa: BLE001
            return None

    def _go_offline(self, why: Any, token: Optional[_RunToken] = None) -> None:
        with self._lock:
            if token is not None and token is not self._token:
                return
            if token is not None:
                token.stop.set()
            grip, self._grip = self._grip, None
            self._token = None
            self._online = False
            self._state = None
        if token is not None:
            self.drop_pending(i18n.tr("已离线"), token=token)
        if grip is not None:
            try:
                grip.disconnect()
            except Exception:  # noqa: BLE001
                pass
        if isinstance(why, BaseException):
            why_text = i18n.safe_detail(why) or i18n.tr("链路异常")
        else:
            why_text = str(why)
            if i18n.language() == "en" and i18n.has_chinese(why_text):
                why_text = i18n.tr("链路异常")
        self._log(i18n.tr("[ERR] 夹爪离线: {why}", why=why_text))
        self._on_online(False, why_text)
