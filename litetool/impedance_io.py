"""关节阻抗 / joint_follow 协议层（固件 1.18.0：0x1E / 0x1F / 0x29 / 0x08）。

固件 ``litearm-stm32`` 1.18.0（PR #33 合入后）：

* ``0x1E`` 写阻抗配置（140B = kp/kd/tau_contact/max_delta/vel_max 各 7×f32 LE），
  成功即显式 opt-in 启用 0x08 固件内建关节阻抗（RAM-only；跨 RESET/ENABLE 保留，
  上电恢复默认未启用）
* ``0x1F`` 读配置 -> ``RSP_IMPEDANCE_CONFIG 0x53``（140B 同布局）
* ``0x29`` 读逐轴相位 -> ``RSP_JOINT_FOLLOW_STATE 0x5D``（13B）：
  active u8 + opt_in u8 + contact_mask u16 + recover_mask u16 + phase[7] u8
* ``0x08`` 关节跟随数据流（SDK ``arm.joint_follow(q, dq, kp, kd)``）：
  kp/kd < 0 的轴在 opt-in 后使用 0x1E 配置默认刚度/阻尼，否则用帧内值。

``litearm-python`` 2.x 还没有 0x1E/0x1F/0x29 的公开 API，这里沿用
:mod:`litetool.contact_io` 的原始查询通道封装；只在 SDK 所有者线程调用。
"""
from __future__ import annotations

import math
import struct
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from litetool import i18n

CMD_JOINT_FOLLOW = 0x08
CMD_SET_IMPEDANCE_CONFIG = 0x1E
CMD_GET_IMPEDANCE_CONFIG = 0x1F
CMD_GET_JOINT_FOLLOW_STATE = 0x29

RSP_ACK = 0x45
RSP_ERR = 0x46
RSP_IMPEDANCE_CONFIG = 0x53
RSP_JOINT_FOLLOW_STATE = 0x5D

NJOINTS = 7
CONFIG_PAYLOAD_LEN = 20 * NJOINTS      # 140B
STATE_PAYLOAD_LEN = 6 + NJOINTS        # 13B

#: 状态帧 flags（固件 litearm.h）；SDK FLAG_NAMES 只覆盖 bit0..5
FLAG_JF_ACTIVE_BIT = 14
FLAG_JF_PROTECTING_BIT = 15
FLAG_JF_ACTIVE = 1 << FLAG_JF_ACTIVE_BIT
FLAG_JF_PROTECTING = 1 << FLAG_JF_PROTECTING_BIT

PHASE_FREE = 0
PHASE_CONTACT = 1
PHASE_RECOVER = 2
PHASE_NAMES = {PHASE_FREE: "FREE", PHASE_CONTACT: "CONTACT",
               PHASE_RECOVER: "RECOVER"}

#: 固件编译期默认（control_loop.c s_jf_cfg_default）；上电为 RAM 初值但未 opt-in
DEFAULT_KP = [200.0, 200.0, 200.0, 200.0, 80.0, 80.0, 80.0]
DEFAULT_KD = [3.0, 5.0, 3.0, 3.0, 1.5, 1.5, 1.5]
DEFAULT_TAU_CONTACT = [12.0, 12.0, 5.0, 5.0, 2.0, 2.0, 2.0]
DEFAULT_MAX_DELTA = [0.20, 0.20, 0.20, 0.20, 0.25, 0.25, 0.25]
DEFAULT_VEL_MAX = [2.8, 3.4, 5.0, 5.0, 10.0, 8.0, 13.0]

KP_MAX = 500.0
KD_MAX = 5.0
TAU_CONTACT_MAX = 120.0
MAX_DELTA_MAX = 0.50
VEL_MAX_MAX = 20.0


class ImpedanceError(RuntimeError):
    """阻抗协议读写/命令失败的基类。"""


class ImpedanceUnsupportedError(ImpedanceError):
    """当前固件不支持对应命令（ERR{cmd,0x00}）。"""


class ImpedanceRejectedError(ImpedanceError):
    """固件以 RSP_ERR 拒绝了命令。"""

    def __init__(self, code: int, cmd: int = 0):
        self.code = int(code)
        self.cmd = int(cmd)
        super().__init__(err_text(self.code, self.cmd))


class ImpedanceProtocolError(ImpedanceError):
    """应答长度/数值非法。"""


def err_text(code: Optional[int], cmd: int = 0) -> str:
    """把固件 RSP_ERR 码翻成界面可读文字（按命令语义区分）。"""
    if code is None:
        return i18n.tr("超时/无应答")
    if code == 0x00:
        return i18n.tr("固件不支持阻抗/关节跟随命令（需固件 ≥1.18.0）")
    if int(cmd) == CMD_SET_IMPEDANCE_CONFIG:
        return i18n.tr("阻抗配置非法（任意轴 NaN/越界或 tau_contact > tau_max）")
    if int(cmd) == CMD_GET_IMPEDANCE_CONFIG:
        return i18n.tr("0x1F 载荷须为空")
    if int(cmd) == CMD_GET_JOINT_FOLLOW_STATE:
        return i18n.tr("0x29 载荷须为空")
    if int(cmd) == CMD_JOINT_FOLLOW:
        texts = {
            0x01: "joint_follow 载荷长度不足（需 16×N 字节）",
            0x02: "joint_follow q/dq/kp/kd 含非有限值",
            0x03: "机械臂未使能或处于急停锁存，无法进入关节跟随",
            0x04: "零重力拖动进行中，拒绝关节跟随",
            0x06: "掉线刚性持位/故障锁存中，拒绝关节跟随",
        }
        if code in texts:
            return i18n.tr(texts[code])
    if code == 0x01:
        return i18n.tr("载荷长度或字段非法")
    if code == 0x02:
        return i18n.tr("配置数值非法（NaN/越界）")
    if code == 0x03:
        return i18n.tr("机械臂未使能（先使能）")
    if code == 0x06:
        return i18n.tr("锁存/急停/故障/持位占用中，须先清除")
    return i18n.tr("固件拒绝 code 0x{code:02X}", code=code)


@dataclass
class ImpedanceConfig:
    """0x1E/0x1F 的关节阻抗配置（5×7 向量）。"""

    kp: List[float] = field(default_factory=lambda: list(DEFAULT_KP))
    kd: List[float] = field(default_factory=lambda: list(DEFAULT_KD))
    tau_contact: List[float] = field(
        default_factory=lambda: list(DEFAULT_TAU_CONTACT))
    max_delta: List[float] = field(
        default_factory=lambda: list(DEFAULT_MAX_DELTA))
    vel_max: List[float] = field(default_factory=lambda: list(DEFAULT_VEL_MAX))

    def validate(self) -> None:
        """按固件 ctrl_impedance_set_config 的口径校验；失败抛 ValueError。"""
        for name, vec in (("kp", self.kp), ("kd", self.kd),
                          ("tau_contact", self.tau_contact),
                          ("max_delta", self.max_delta),
                          ("vel_max", self.vel_max)):
            if len(vec) != NJOINTS:
                raise ValueError(i18n.tr("{name} 须为 {n} 个数",
                                         name=name, n=NJOINTS))
            if any(not math.isfinite(float(v)) for v in vec):
                raise ValueError(i18n.tr("{name} 含 NaN/Inf", name=name))
        for i in range(NJOINTS):
            if not (0.0 <= float(self.kp[i]) <= KP_MAX):
                raise ValueError(i18n.tr(
                    "J{axis} kp 须在 0..{hi:g}", axis=i + 1, hi=KP_MAX))
            if not (0.0 <= float(self.kd[i]) <= KD_MAX):
                raise ValueError(i18n.tr(
                    "J{axis} kd 须在 0..{hi:g}", axis=i + 1, hi=KD_MAX))
            if not (0.0 < float(self.tau_contact[i]) <= TAU_CONTACT_MAX):
                raise ValueError(i18n.tr(
                    "J{axis} tau_contact 须在 (0, {hi:g}]", axis=i + 1,
                    hi=TAU_CONTACT_MAX))
            if not (0.0 < float(self.max_delta[i]) <= MAX_DELTA_MAX):
                raise ValueError(i18n.tr(
                    "J{axis} max_delta 须在 (0, {hi:g}]", axis=i + 1,
                    hi=MAX_DELTA_MAX))
            if not (0.0 < float(self.vel_max[i]) <= VEL_MAX_MAX):
                raise ValueError(i18n.tr(
                    "J{axis} vel_max 须在 (0, {hi:g}]", axis=i + 1,
                    hi=VEL_MAX_MAX))


def encode_impedance_config(cfg: ImpedanceConfig) -> bytes:
    cfg.validate()
    return struct.pack(
        f"<{5 * NJOINTS}f",
        *(float(v) for v in cfg.kp),
        *(float(v) for v in cfg.kd),
        *(float(v) for v in cfg.tau_contact),
        *(float(v) for v in cfg.max_delta),
        *(float(v) for v in cfg.vel_max),
    )


def decode_impedance_config(payload: bytes) -> ImpedanceConfig:
    b = bytes(payload or b"")
    if len(b) != CONFIG_PAYLOAD_LEN:
        raise ImpedanceProtocolError(i18n.tr(
            "阻抗配置应答长度非法：{n}（应为 {want}）",
            n=len(b), want=CONFIG_PAYLOAD_LEN))
    vals = struct.unpack(f"<{5 * NJOINTS}f", b)
    cfg = ImpedanceConfig(
        kp=list(vals[0:7]), kd=list(vals[7:14]),
        tau_contact=list(vals[14:21]), max_delta=list(vals[21:28]),
        vel_max=list(vals[28:35]))
    try:
        cfg.validate()
    except ValueError as e:
        raise ImpedanceProtocolError(str(e)) from e
    return cfg


@dataclass
class JointFollowState:
    """0x29 -> RSP_JOINT_FOLLOW_STATE(0x5D) 的逐轴阻抗相位。"""

    active: bool = False
    opt_in: bool = False
    contact_mask: int = 0
    recover_mask: int = 0
    phase: List[int] = field(default_factory=lambda: [0] * NJOINTS)

    @property
    def phase_names(self) -> List[str]:
        return [PHASE_NAMES.get(int(p), str(p)) for p in self.phase]


def decode_joint_follow_state(payload: bytes) -> JointFollowState:
    b = bytes(payload or b"")
    if len(b) != STATE_PAYLOAD_LEN:
        raise ImpedanceProtocolError(i18n.tr(
            "关节跟随状态应答长度非法：{n}（应为 {want}）",
            n=len(b), want=STATE_PAYLOAD_LEN))
    active, opt_in, contact_mask, recover_mask = struct.unpack_from("<BBHH", b, 0)
    phases = [int(x) for x in b[6:6 + NJOINTS]]
    if any(p not in (PHASE_FREE, PHASE_CONTACT, PHASE_RECOVER) for p in phases):
        raise ImpedanceProtocolError(i18n.tr("关节跟随相位值非法"))
    return JointFollowState(
        active=bool(active), opt_in=bool(opt_in),
        contact_mask=int(contact_mask), recover_mask=int(recover_mask),
        phase=phases)


def encode_joint_follow_state(st: JointFollowState) -> bytes:
    """测试替身用：按固件 RSP_JOINT_FOLLOW_STATE(0x5D) 布局编码 13B。"""
    return struct.pack(
        "<BBHH7B", 1 if st.active else 0, 1 if st.opt_in else 0,
        int(st.contact_mask) & 0xFFFF, int(st.recover_mask) & 0xFFFF,
        *(int(p) & 0xFF for p in st.phase))


def _raw_exchange(arm: Any, cmd: int, want: int, payload: bytes,
                  label: str, timeout: float) -> bytes:
    write_query = getattr(arm, "_write_query", None)
    require = getattr(arm, "_require", None)
    if not callable(write_query) or not callable(require):
        raise ImpedanceUnsupportedError(i18n.tr(
            "当前 SDK 不支持阻抗原始查询通道（缺少原始查询接口）"))
    ack = require()
    try:
        write_query(cmd, payload)
        kind, pl = ack.expect(want, timeout, label,
                              raise_on_err=False, echo_cmd=cmd)
    except ImpedanceError:
        raise
    except Exception as e:  # noqa: BLE001
        raise ImpedanceError(i18n.tr("阻抗通信失败：{err}", err=e)) from e
    if kind == "ERR":
        p = bytes(pl or b"")
        code = int(p[1]) if len(p) >= 2 else 0xFF
        if code == 0x00:
            raise ImpedanceUnsupportedError(err_text(0x00))
        raise ImpedanceRejectedError(code, cmd)
    return bytes(pl or b"")


def get_impedance_config(arm: Any, timeout: float = 0.6) -> ImpedanceConfig:
    pl = _raw_exchange(arm, CMD_GET_IMPEDANCE_CONFIG, RSP_IMPEDANCE_CONFIG,
                       b"", "get_impedance_config", timeout)
    return decode_impedance_config(pl)


def set_impedance_config(arm: Any, cfg: ImpedanceConfig,
                         timeout: float = 1.5) -> None:
    cfg.validate()
    # 固件另要求 tau_contact <= 该轴 tau_max（来自 0x24 关节参数）；先本地核对
    params = getattr(arm, "params", None)
    getter = getattr(params, "all_joint_params", None)
    if callable(getter):
        try:
            jps = getter()
        except Exception:  # noqa: BLE001 - 读不到参数交给固件裁决
            jps = None
        if jps is not None and len(jps) >= NJOINTS:
            for i in range(NJOINTS):
                tau_max = float(jps[i].tau_max)
                if float(cfg.tau_contact[i]) > tau_max:
                    raise ValueError(i18n.tr(
                        "J{axis} tau_contact {val:g} 超过该轴 tau_max {lim:g}",
                        axis=i + 1, val=float(cfg.tau_contact[i]), lim=tau_max))
    pl = encode_impedance_config(cfg)
    _raw_exchange(arm, CMD_SET_IMPEDANCE_CONFIG, RSP_ACK, pl,
                  "set_impedance_config", timeout)


def get_joint_follow_state(arm: Any,
                           timeout: float = 0.6) -> JointFollowState:
    pl = _raw_exchange(arm, CMD_GET_JOINT_FOLLOW_STATE,
                       RSP_JOINT_FOLLOW_STATE, b"",
                       "get_joint_follow_state", timeout)
    return decode_joint_follow_state(pl)


def flags_summary(flags: int) -> Dict[str, Any]:
    """从状态帧 flags 解出阻抗相关两位（供 UI/引擎共用）。"""
    flags = int(flags or 0)
    return {
        "jf_active": bool(flags & FLAG_JF_ACTIVE),
        "jf_protecting": bool(flags & FLAG_JF_PROTECTING),
    }
