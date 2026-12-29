"""碰撞检测（固件接触保护 0x16~0x1C）—— 协议编解码与原始查询封装。

协议对应 ``litearm-stm32`` 1.18.0（PR #33 合入后）：

* ``0x16`` 写阈值/标定参数（RAM-only，120B）
* ``0x17`` 启动静止标定（约 2 s；锁存期间拒绝）
* ``0x18`` 清除接触锁存（使能态下重新标定）
* ``0x19`` 读接触状态 -> ``RSP_CONTACT_STATE 0x5C``（64B）
* ``0x1A`` 设置响应模式/灵敏度/静止检测/自动解除（5B）
* ``0x1B`` 读模式 -> ``RSP_CONTACT_MODE 0x52``（64B，含生效阈值）
* ``0x1C`` 恢复暂停轨迹（须先 0x18 清除并标定到 ARMED）

``litearm-python`` 2.x 还没有接触保护公开 API，因此与 :mod:`litetool.imu_io`
同策略通过 SDK 的原始查询通道（``arm._write_query`` + ``arm._require().expect``）
读写；未来 SDK 若提供公开的 contact 方法，可在此处优先接入。这里只做协议
编解码与薄封装；GUI 线程约束（只能在所有者线程调用）与其它 *_io 模块一致。
"""
from __future__ import annotations

import math
import struct
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from litetool import i18n

# ---- 下行命令 / 上行应答（与固件 hal/usb_cmd.h 同值） ----
CMD_SET_CONTACT_CONFIG = 0x16
CMD_CONTACT_CALIBRATE = 0x17
CMD_CLEAR_CONTACT = 0x18
CMD_GET_CONTACT_STATE = 0x19
CMD_SET_CONTACT_MODE = 0x1A
CMD_GET_CONTACT_MODE = 0x1B
CMD_CONTACT_RESUME = 0x1C

RSP_ACK = 0x45
RSP_ERR = 0x46
RSP_CONTACT_MODE = 0x52
RSP_CONTACT_STATE = 0x5C

NJOINTS = 7
CONFIG_PAYLOAD_LEN = 120
MODE_PAYLOAD_LEN = 64
STATE_PAYLOAD_LEN = 64

# ---- 阶段 / 响应枚举（与固件 contact_guard.h 同值） ----
PHASE_DISABLED = 0
PHASE_NEEDS_CALIBRATION = 1
PHASE_CALIBRATING = 2
PHASE_ARMED = 3
PHASE_LATCHED_HOLD = 4
PHASE_LATCHED_HARD = 5

RESPONSE_HOLD = 0
RESPONSE_WARN = 1
RESPONSE_HARD_ONLY = 2

# ---- 固件默认值（__init__ 默认表；正式使用应由上层显式下发） ----
DEFAULT_KO = [30.0] * NJOINTS
DEFAULT_DEADBAND = [0.3, 0.5, 0.2, 0.2, 0.1, 0.1, 0.1]
DEFAULT_THRESHOLD = [5.15, 22.75, 1.55, 1.90, 0.35, 0.675, 0.45]
DEFAULT_HARD_THRESHOLD = [v * 2.5 for v in DEFAULT_THRESHOLD]
DEFAULT_MIN_JOINTS = 1
DEFAULT_DEBOUNCE = 3
DEFAULT_HARD_DEBOUNCE = 2
DEFAULT_LEAK = 1.0

#: 灵敏度等级系数：level 6 = 1.0 = 标定基线；0 = 关闭。
LEVEL_SCALE = (0.0, 2.0, 1.7, 1.45, 1.25, 1.12, 1.0, 0.96, 0.92)


class ContactError(RuntimeError):
    """碰撞检测读取/命令失败的基类。"""


class ContactUnsupportedError(ContactError):
    """当前固件不支持接触保护命令（旧固件回 ERR{cmd,0x00}）。"""


class ContactRejectedError(ContactError):
    """固件以 RSP_ERR 拒绝了接触保护命令。"""

    def __init__(self, code: int, cmd: int = 0):
        self.code = int(code)
        self.cmd = int(cmd)
        super().__init__(err_text(self.code, self.cmd))


class ContactProtocolError(ContactError):
    """应答长度/数值非法。"""


def err_text(code: Optional[int], cmd: int = 0) -> str:
    """把固件 RSP_ERR 码翻成界面可读文字（0x07 等码随命令语义不同）。"""
    if code is None:
        return i18n.tr("超时/无应答")
    if code == 0x07 and int(cmd) == CMD_CONTACT_RESUME:
        return i18n.tr("反馈不可信或机械臂未静止")
    if code == 0x04:
        return i18n.tr("尚未清除锁存或未标定到 ARMED（先执行 0x18）")
    if code == 0x05:
        return i18n.tr("无恢复目标或目标已失效")
    texts = {
        0x00: "固件不支持碰撞检测命令（需固件 ≥1.18.0）",
        0x01: "载荷长度或字段非法",
        0x02: "配置数值非法（NaN/越界/硬阈值不大于软阈值）",
        0x03: "机械臂未使能（标定/恢复需先使能）",
        0x06: "锁存/急停/轴故障/持位占用中，须先清除",
        0x07: "尚未下发阈值配置（先执行 0x16）",
    }
    if code in texts:
        return i18n.tr(texts[code])
    return i18n.tr("固件拒绝 code 0x{code:02X}", code=code)


def level_scale(level: int) -> float:
    """灵敏度等级 -> 阈值缩放系数；非法 level 返回 0（关闭）。"""
    try:
        lv = int(level)
    except (TypeError, ValueError):
        return 0.0
    return LEVEL_SCALE[lv] if 0 <= lv < len(LEVEL_SCALE) else 0.0


@dataclass
class ContactConfig:
    """0x16 可写的阈值/标定参数集合（不含 0x1A 模式字段）。"""

    enabled: bool = False
    min_joints: int = DEFAULT_MIN_JOINTS
    debounce_cycles: int = DEFAULT_DEBOUNCE
    hard_debounce_cycles: int = DEFAULT_HARD_DEBOUNCE
    leak: float = DEFAULT_LEAK
    ko: List[float] = field(default_factory=lambda: list(DEFAULT_KO))
    deadband: List[float] = field(default_factory=lambda: list(DEFAULT_DEADBAND))
    threshold: List[float] = field(default_factory=lambda: list(DEFAULT_THRESHOLD))
    hard_threshold: List[float] = field(
        default_factory=lambda: list(DEFAULT_HARD_THRESHOLD))

    def validate(self) -> None:
        """与固件 contact_guard_configure 的校验口径一致；失败抛 ValueError。"""
        if not (1 <= int(self.min_joints) <= NJOINTS):
            raise ValueError(i18n.tr("min_joints 须在 1..{n}", n=NJOINTS))
        vecs = (self.ko, self.deadband, self.threshold, self.hard_threshold)
        if any(len(v) != NJOINTS for v in vecs):
            raise ValueError(i18n.tr("配置向量长度须为 {n}", n=NJOINTS))
        if int(self.debounce_cycles) < 1 or int(self.hard_debounce_cycles) < 1:
            raise ValueError(i18n.tr("去抖拍数须 ≥ 1"))
        vals = [self.leak] + list(self.ko) + list(self.deadband) + \
            list(self.threshold) + list(self.hard_threshold)
        if any(not math.isfinite(float(v)) for v in vals):
            raise ValueError(i18n.tr("配置含 NaN/Inf"))
        if not (0.0 <= float(self.leak) <= 100.0):
            raise ValueError(i18n.tr("leak 须在 0..100"))
        for i in range(NJOINTS):
            if not (float(self.ko[i]) > 0.0):
                raise ValueError(i18n.tr("J{axis} ko 须 > 0", axis=i + 1))
            if float(self.deadband[i]) < 0.0:
                raise ValueError(i18n.tr("J{axis} 死区须 ≥ 0", axis=i + 1))
            if not (float(self.threshold[i]) > 0.0):
                raise ValueError(i18n.tr("J{axis} 软阈值须 > 0", axis=i + 1))
            if float(self.hard_threshold[i]) <= float(self.threshold[i]):
                raise ValueError(i18n.tr(
                    "J{axis} 硬阈值须大于软阈值", axis=i + 1))


@dataclass
class ContactMode:
    """0x1B 读回的模式层与生效阈值。"""

    response: int = RESPONSE_HOLD
    level: int = 6
    static_detect: bool = True
    auto_clear: bool = False
    auto_clear_ms: int = 300
    warn_mask: int = 0
    resume_flags: int = 0
    threshold: List[float] = field(default_factory=lambda: [0.0] * NJOINTS)
    hard_threshold: List[float] = field(default_factory=lambda: [0.0] * NJOINTS)

    @property
    def resume_available(self) -> bool:
        return bool(int(self.resume_flags) & 0x01)


@dataclass
class ContactState:
    """0x19 读回的运行时状态/残差/峰值。"""

    phase: int = PHASE_DISABLED
    enabled: bool = False
    latched: bool = False
    hard_latched: bool = False
    joint_mask: int = 0
    calibration_samples: int = 0
    residual: List[float] = field(default_factory=lambda: [0.0] * NJOINTS)
    peak: List[float] = field(default_factory=lambda: [0.0] * NJOINTS)


def default_config() -> ContactConfig:
    return ContactConfig()


def encode_contact_config(cfg: ContactConfig) -> bytes:
    cfg.validate()
    try:
        return struct.pack(
            "<4Bf7f7f7f7f",
            1 if cfg.enabled else 0,
            int(cfg.min_joints), int(cfg.debounce_cycles),
            int(cfg.hard_debounce_cycles), float(cfg.leak),
            *(float(x) for x in cfg.ko),
            *(float(x) for x in cfg.deadband),
            *(float(x) for x in cfg.threshold),
            *(float(x) for x in cfg.hard_threshold),
        )
    except struct.error as e:
        raise ValueError(i18n.tr("阈值配置序列化失败：{err}", err=e)) from e


def decode_contact_config(payload: bytes) -> ContactConfig:
    b = bytes(payload or b"")
    if len(b) != CONFIG_PAYLOAD_LEN:
        raise ContactProtocolError(i18n.tr(
            "阈值配置长度非法：{n}（应为 {want}）",
            n=len(b), want=CONFIG_PAYLOAD_LEN))
    vals = struct.unpack("<4Bf7f7f7f7f", b)
    cfg = ContactConfig(
        enabled=bool(vals[0]), min_joints=int(vals[1]),
        debounce_cycles=int(vals[2]), hard_debounce_cycles=int(vals[3]),
        leak=float(vals[4]),
        ko=list(vals[5:12]), deadband=list(vals[12:19]),
        threshold=list(vals[19:26]), hard_threshold=list(vals[26:33]))
    cfg.validate()
    return cfg


def encode_contact_mode(response: int, level: int, static_detect: bool,
                        auto_clear: bool, auto_clear_ms: int) -> bytes:
    """0x1A 载荷：response/level/flags(u8)/auto_clear_ms(u16 LE) = 5B。"""
    if int(response) not in (RESPONSE_HOLD, RESPONSE_WARN, RESPONSE_HARD_ONLY):
        raise ValueError(i18n.tr("response 非法（0..2）"))
    if not (0 <= int(level) <= 8):
        raise ValueError(i18n.tr("灵敏度 level 须在 0..8"))
    ms = int(auto_clear_ms)
    if auto_clear and not (100 <= ms <= 60000):
        raise ValueError(i18n.tr("自动解除时间须在 100..60000 ms"))
    if not (100 <= ms <= 60000):
        ms = 300
    flags = (0x01 if static_detect else 0) | (0x02 if auto_clear else 0)
    return struct.pack("<3BH", int(response), int(level), flags, ms)


def decode_contact_mode(payload: bytes) -> ContactMode:
    b = bytes(payload or b"")
    if len(b) != MODE_PAYLOAD_LEN:
        raise ContactProtocolError(i18n.tr(
            "接触模式应答长度非法：{n}（应为 {want}）",
            n=len(b), want=MODE_PAYLOAD_LEN))
    response, level, flags, auto_ms, warn_mask, resume_flags = struct.unpack_from(
        "<3BHHB", b, 0)
    th = list(struct.unpack_from("<7f", b, 8))
    hard = list(struct.unpack_from("<7f", b, 36))
    if any(not math.isfinite(v) for v in th + hard):
        raise ContactProtocolError(i18n.tr("接触模式阈值含 NaN/Inf"))
    return ContactMode(
        response=int(response), level=int(level),
        static_detect=bool(flags & 0x01), auto_clear=bool(flags & 0x02),
        auto_clear_ms=int(auto_ms), warn_mask=int(warn_mask),
        resume_flags=int(resume_flags), threshold=th, hard_threshold=hard)


def encode_contact_mode_reply(m: ContactMode) -> bytes:
    """测试替身用：按固件 RSP_CONTACT_MODE 布局编码 64B。"""
    flags = (0x01 if m.static_detect else 0) | (0x02 if m.auto_clear else 0)
    return struct.pack(
        "<3BHHB7f7f", int(m.response), int(m.level), flags,
        int(m.auto_clear_ms) & 0xFFFF, int(m.warn_mask) & 0xFFFF,
        int(m.resume_flags) & 0xFF,
        *(float(x) for x in m.threshold),
        *(float(x) for x in m.hard_threshold))


def encode_contact_state(st: ContactState) -> bytes:
    """测试替身用：按固件 RSP_CONTACT_STATE 布局编码 64B。"""
    return struct.pack(
        "<4BHH7f7f",
        int(st.phase), 1 if st.enabled else 0, 1 if st.latched else 0,
        1 if st.hard_latched else 0, int(st.joint_mask) & 0xFFFF,
        int(st.calibration_samples) & 0xFFFF,
        *(float(x) for x in st.residual), *(float(x) for x in st.peak))


def decode_contact_state(payload: bytes) -> ContactState:
    b = bytes(payload or b"")
    if len(b) != STATE_PAYLOAD_LEN:
        raise ContactProtocolError(i18n.tr(
            "接触状态应答长度非法：{n}（应为 {want}）",
            n=len(b), want=STATE_PAYLOAD_LEN))
    phase, enabled, latched, hard, mask, samples = struct.unpack_from("<4BHH", b, 0)
    residual = list(struct.unpack_from("<7f", b, 8))
    peak = list(struct.unpack_from("<7f", b, 36))
    if any(not math.isfinite(v) for v in residual + peak):
        raise ContactProtocolError(i18n.tr("接触状态残差含 NaN/Inf"))
    if int(phase) not in (PHASE_DISABLED, PHASE_NEEDS_CALIBRATION,
                          PHASE_CALIBRATING, PHASE_ARMED,
                          PHASE_LATCHED_HOLD, PHASE_LATCHED_HARD):
        raise ContactProtocolError(i18n.tr("接触阶段值非法：{phase}", phase=phase))
    return ContactState(
        phase=int(phase), enabled=bool(enabled), latched=bool(latched),
        hard_latched=bool(hard), joint_mask=int(mask),
        calibration_samples=int(samples), residual=residual, peak=peak)


def _raw_exchange(arm: Any, cmd: int, want: int, payload: bytes,
                  label: str, timeout: float) -> bytes:
    write_query = getattr(arm, "_write_query", None)
    require = getattr(arm, "_require", None)
    if not callable(write_query) or not callable(require):
        raise ContactUnsupportedError(i18n.tr(
            "当前 SDK 不支持碰撞检测查询（缺少原始查询接口）"))
    ack = require()
    try:
        write_query(cmd, payload)
        kind, pl = ack.expect(want, timeout, label,
                              raise_on_err=False, echo_cmd=cmd)
    except ContactError:
        raise
    except Exception as e:  # noqa: BLE001 - 超时/链路统一换成可读错误
        raise ContactError(i18n.tr("碰撞检测通信失败：{err}", err=e)) from e
    if kind == "ERR":
        p = bytes(pl or b"")
        code = int(p[1]) if len(p) >= 2 else 0xFF
        if code == 0x00:
            raise ContactUnsupportedError(err_text(0x00))
        raise ContactRejectedError(code, cmd)
    return bytes(pl or b"")


def get_contact_state(arm: Any, timeout: float = 0.6) -> ContactState:
    pl = _raw_exchange(arm, CMD_GET_CONTACT_STATE, RSP_CONTACT_STATE,
                       b"", "get_contact_state", timeout)
    return decode_contact_state(pl)


def get_contact_mode(arm: Any, timeout: float = 0.6) -> ContactMode:
    pl = _raw_exchange(arm, CMD_GET_CONTACT_MODE, RSP_CONTACT_MODE,
                       b"", "get_contact_mode", timeout)
    return decode_contact_mode(pl)


def set_contact_config(arm: Any, cfg: ContactConfig,
                       timeout: float = 1.5) -> None:
    pl = encode_contact_config(cfg)
    _raw_exchange(arm, CMD_SET_CONTACT_CONFIG, RSP_ACK, pl,
                  "set_contact_config", timeout)


def set_contact_mode(arm: Any, response: int, level: int, static_detect: bool,
                     auto_clear: bool, auto_clear_ms: int,
                     timeout: float = 1.0) -> None:
    pl = encode_contact_mode(response, level, static_detect, auto_clear,
                             auto_clear_ms)
    _raw_exchange(arm, CMD_SET_CONTACT_MODE, RSP_ACK, pl,
                  "set_contact_mode", timeout)


def calibrate_contact(arm: Any, timeout: float = 1.5) -> None:
    _raw_exchange(arm, CMD_CONTACT_CALIBRATE, RSP_ACK, b"",
                  "contact_calibrate", timeout)


def clear_contact(arm: Any, timeout: float = 1.5) -> None:
    _raw_exchange(arm, CMD_CLEAR_CONTACT, RSP_ACK, b"",
                  "contact_clear", timeout)


def resume_contact(arm: Any, timeout: float = 1.5) -> None:
    _raw_exchange(arm, CMD_CONTACT_RESUME, RSP_ACK, b"",
                  "contact_resume", timeout)


def read_bundle(arm: Any, *, include_mode: bool = True,
                timeout: float = 0.6) -> Dict[str, Any]:
    """顺序读取状态（及可选模式）。必须逐帧请求-应答，不可流水线。"""
    out: Dict[str, Any] = {"state": get_contact_state(arm, timeout)}
    if include_mode:
        out["mode"] = get_contact_mode(arm, timeout)
    return out


def effective_thresholds(threshold: List[float], hard_threshold: List[float],
                         level: int) -> Tuple[List[float], List[float]]:
    """按固件 level_scale 计算生效阈值（供本地回显/测试对照）。"""
    s = level_scale(level)
    return ([v * s for v in threshold], [v * s for v in hard_threshold])
