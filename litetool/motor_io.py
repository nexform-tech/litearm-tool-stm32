"""Motor caps (Layer 1) 协议读写/校验 —— 固件 CMD_SET/GET_MOTOR_CAPS (0x09/0x0A)
与 CMD_GET_MOTOR_CHECK (0x1D)。

工具侧把导出配置 YAML 的 `motor` 段规范成 5×7 个 float, 通过原 SDK 私有发送入口
(`arm._cmd` / `arm._write_query` + `arm._a.expect`) 与固件交互；不新增 SDK 依赖版本。
"""
from __future__ import annotations

import math
import struct
from typing import Any, Dict, List, Optional

import litearm as pa

from litetool import i18n

CMD_SET_MOTOR_CAPS = 0x09
CMD_GET_MOTOR_CAPS = 0x0A
CMD_GET_MOTOR_CHECK = 0x1D
RSP_MOTOR_CAPS = 0x5A
RSP_MOTOR_CHECK = 0x5B

NUM_JOINTS = 7
MOTOR_KEYS = ("tau_phys_max", "speed_hw_max", "mit_q_max", "mit_dq_max", "mit_tau_max")
RID_NAMES = ("PMAX", "VMAX", "TMAX")
CHECK_STATUS_TEXT = {
    0: "未校验",
    1: "通过",
    2: "不一致",
    3: "未确认",
}


def _f32(v: Any, name: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError(i18n.tr("{name} 须为数值，实际 {value}", name=name, value=repr(v)))
    f = struct.unpack("<f", struct.pack("<f", float(v)))[0]
    if not math.isfinite(f):
        raise ValueError(i18n.tr("{name} 非有限", name=name))
    return f


def parse_motor_section(raw: Any) -> Optional[Dict[str, Any]]:
    """校验并规范化导出配置的 `motor` 段；raw 为 None 返回 None。"""
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError(i18n.tr("motor 须为对象"))
    out: Dict[str, Any] = {}
    if "variant" in raw:
        if not isinstance(raw["variant"], str):
            raise ValueError(i18n.tr("motor.variant 须为字符串"))
        out["variant"] = raw["variant"]
    for key in MOTOR_KEYS:
        arr = raw.get(key)
        if not isinstance(arr, (list, tuple)) or len(arr) != NUM_JOINTS:
            raise ValueError(i18n.tr("motor.{key} 须为长度 {n} 的数组",
                                     key=key, n=NUM_JOINTS))
        vals = [_f32(v, f"motor.{key}[{i}]") for i, v in enumerate(arr)]
        if any(v <= 0.0 for v in vals):
            raise ValueError(i18n.tr("motor.{key} 必须全部为正", key=key))
        out[key] = vals
    for i in range(NUM_JOINTS):
        if out["mit_dq_max"][i] < out["speed_hw_max"][i]:
            raise ValueError(i18n.tr("J{axis}: motor.mit_dq_max < motor.speed_hw_max",
                                     axis=i + 1))
        if out["mit_tau_max"][i] < out["tau_phys_max"][i]:
            raise ValueError(i18n.tr("J{axis}: motor.mit_tau_max < motor.tau_phys_max",
                                     axis=i + 1))
    return out


def pack_motor_caps(section: Dict[str, Any]) -> bytes:
    vals: List[float] = []
    for key in MOTOR_KEYS:
        vals.extend(float(v) for v in section[key])
    return struct.pack("<" + "f" * len(vals), *vals)


def unpack_motor_caps(payload: bytes) -> Dict[str, List[float]]:
    need = len(MOTOR_KEYS) * NUM_JOINTS * 4
    if len(payload) < need:
        raise pa.TransportError(i18n.tr(
            "RSP_MOTOR_CAPS 帧短 ({got}B, 期望 {need}B)",
            got=len(payload), need=need))
    vals = list(struct.unpack_from("<" + "f" * (len(MOTOR_KEYS) * NUM_JOINTS), payload, 0))
    out: Dict[str, List[float]] = {}
    for k, key in enumerate(MOTOR_KEYS):
        out[key] = vals[k * NUM_JOINTS:(k + 1) * NUM_JOINTS]
    return out


def read_motor_caps(arm, timeout: float = 1.0) -> Optional[Dict[str, List[float]]]:
    """读取 active motor caps；旧固件无此命令 (ERR cmd,0x00) 返回 None。"""
    try:
        arm._write_query(CMD_GET_MOTOR_CAPS, b"")
        _, p = arm._a.expect(RSP_MOTOR_CAPS, timeout, "get_motor_caps",
                             echo_cmd=CMD_GET_MOTOR_CAPS)
    except pa.CommandRejectedError as e:
        if int(getattr(e, "code", -1)) == 0:
            return None
        raise
    return unpack_motor_caps(p)


def set_motor_caps(arm, section: Dict[str, Any]) -> None:
    arm._cmd(CMD_SET_MOTOR_CAPS, pack_motor_caps(section), "set_motor_caps", timeout=2.0)


def read_motor_check(arm, timeout: float = 1.0) -> Dict[str, Any]:
    """读取最近一次 Enable 前 RID 校验缓存 (CMD_GET_MOTOR_CHECK 0x1D)."""
    arm._write_query(CMD_GET_MOTOR_CHECK, b"")
    _, p = arm._a.expect(RSP_MOTOR_CHECK, timeout, "get_motor_check",
                         echo_cmd=CMD_GET_MOTOR_CHECK)
    need = 1 + 4 + 4 + NUM_JOINTS * 3 * 4
    if len(p) < need:
        raise pa.TransportError(i18n.tr(
            "RSP_MOTOR_CHECK 帧短 ({got}B, 期望 {need}B)",
            got=len(p), need=need))
    status = p[0]
    mismatch = struct.unpack_from("<I", p, 1)[0]
    seen = struct.unpack_from("<I", p, 5)[0]
    vals = struct.unpack_from("<" + "f" * (NUM_JOINTS * 3), p, 9)
    actual = [list(vals[j * 3:(j + 1) * 3]) for j in range(NUM_JOINTS)]
    return {"status": status, "mismatch_mask": mismatch, "seen_mask": seen,
            "actual": actual}


def caps_joint_limits(section: Optional[Dict[str, Any]]) -> Optional[Dict[str, List[float]]]:
    """给 param_catalog 校验 joints 用的逐关节上限 (无 motor 段返回 None)."""
    if not section:
        return None
    return {
        "tau_phys_max": list(section["tau_phys_max"]),
        "speed_hw_max": list(section["speed_hw_max"]),
        "mit_tau_max": list(section["mit_tau_max"]),
        "mit_dq_max": list(section["mit_dq_max"]),
        "mit_q_max": list(section["mit_q_max"]),
    }


def motor_diff(old: Optional[Dict[str, Any]],
               new: Optional[Dict[str, Any]]) -> List[tuple]:
    """motor 段 diff -> `[(label, old, new)]`，供 `ParamDiffDialog` 展示。

    只列 5×7 个能力字段；`variant` 是元数据不写入固件，仅当两边都存在且不同时
    作为说明项附在末尾。
    """
    if not new:
        return []
    out: List[tuple] = []
    for key in MOTOR_KEYS:
        nv = new.get(key)
        if not nv:
            continue
        ov = old.get(key) if old else None
        for i in range(NUM_JOINTS):
            if i >= len(nv):
                continue
            lab = f"motor.{key}[J{i + 1}]"
            ovv = ov[i] if ov is not None and i < len(ov) else None
            if ovv is None or abs(float(ovv) - float(nv[i])) > 1e-6 * max(1.0, abs(float(nv[i]))):
                out.append((lab, ovv, nv[i]))
    if old and new.get("variant") and old.get("variant") \
            and old.get("variant") != new.get("variant"):
        out.append(("motor.variant", old["variant"], new["variant"]))
    return out


def check_status_text(status: int) -> str:
    return i18n.tr(CHECK_STATUS_TEXT.get(int(status), f"status {status}"))


def _expected_for(reg: int, caps: Optional[Dict[str, Any]], j: int):
    if not caps:
        return None
    key = ("mit_q_max", "mit_dq_max", "mit_tau_max")[reg]
    arr = caps.get(key)
    if arr is None or j >= len(arr):
        return None
    return float(arr[j])


def check_report_lines(check: Dict[str, Any],
                       caps: Optional[Dict[str, Any]] = None) -> List[str]:
    """把 `CMD_GET_MOTOR_CHECK` 结果格式化为逐项可读行。

    `caps` 为 active motor caps（含 `mit_q_max/mit_dq_max/mit_tau_max`）时给出期望值；
    未提供时只列实际值。
    """
    status = int(check.get("status", 0))
    mismatch = int(check.get("mismatch_mask", 0))
    seen = int(check.get("seen_mask", 0))
    actual = check.get("actual") or []
    lines: List[str] = [i18n.tr("motor 校验结果: {status}", status=check_status_text(status))]
    shown = False
    for j in range(NUM_JOINTS):
        for r in range(3):
            bit = 1 << (j * 3 + r)
            is_mis = bool(mismatch & bit)
            is_unseen = not (seen & bit)
            if not (is_mis or is_unseen):
                continue
            shown = True
            act = None
            if j < len(actual) and r < len(actual[j]):
                act = float(actual[j][r])
            exp = _expected_for(r, caps, j)
            rid = RID_NAMES[r]
            if is_unseen:
                lines.append(i18n.tr(
                    "J{axis} {rid}: 未确认 (期望 {exp})",
                    axis=j + 1, rid=rid,
                    exp=("—" if exp is None else f"{exp:.6g}")))
            else:
                lines.append(i18n.tr(
                    "J{axis} {rid}: 期望 {exp} 实际 {act}",
                    axis=j + 1, rid=rid,
                    exp=("—" if exp is None else f"{exp:.6g}"),
                    act=("—" if act is None else f"{act:.6g}")))
    if not shown and status == 1:
        lines.append(i18n.tr("7 轴 PMAX/VMAX/TMAX 全部一致"))
    return lines


# ===========================================================================
# Motor main-parameter maintenance (firmware 0.5E/0x5F/0x60 + RSP 0x61)
# ===========================================================================
CMD_MOTOR_PARAM_READ = 0x5E
CMD_MOTOR_PARAM_WRITE = 0x5F
CMD_MOTOR_PARAM_SAVE = 0x60
RSP_MOTOR_PARAM = 0x61
CMD_CAN_PASSTHROUGH = 0x62

PARAM_COUNT = 37
PARAM_F_WRITE = 0x01
PARAM_F_ADV = 0x02
PARAM_F_MANAGED = 0x04
PARAM_F_U32 = 0x08
PARAM_F_UNAVAIL = 0x10

#: (rid, name, group, unit, decimals) — order matches firmware table / records.
PARAM_DEFS = (
    (21, "PMAX", "map", "rad", 4),
    (22, "VMAX", "map", "rad/s", 4),
    (23, "TMAX", "map", "Nm", 4),
    (4, "ACC", "traj", "rad/s²", 3),
    (5, "DEC", "traj", "rad/s²", 3),
    (6, "MAX_SPD", "traj", "rad/s", 3),
    (11, "DAMP", "damp", "—", 4),
    (12, "INERTIA", "damp", "—", 5),
    (30, "GREF", "damp", "—", 4),
    (24, "I_BW", "loop", "—", 1),
    (25, "KP_ASR", "loop", "—", 3),
    (26, "KI_ASR", "loop", "—", 3),
    (27, "KP_APR", "loop", "—", 3),
    (28, "KI_APR", "loop", "—", 3),
    (31, "DETA", "loop", "—", 3),
    (32, "V_BW", "loop", "—", 2),
    (33, "IQ_CL", "loop", "—", 1),
    (34, "VL_CL", "loop", "—", 1),
    (0, "UV_VALUE", "protect", "V", 2),
    (1, "KT_VALUE", "protect", "—", 4),
    (2, "OT_VALUE", "protect", "°C", 1),
    (3, "OC_VALUE", "protect", "—", 4),
    (29, "OV_VALUE", "protect", "V", 2),
    (7, "MST_ID", "comm", "—", 0),
    (8, "ESC_ID", "comm", "—", 0),
    (9, "TIMEOUT", "comm", "50µs", 0),
    (10, "CMODE", "comm", "—", 0),
    (35, "CAN_BR", "comm", "—", 0),
    (13, "HW_VER", "id", "—", 0),
    (14, "SW_VER", "id", "—", 0),
    (15, "SN", "id", "—", 0),
    (16, "NPP", "id", "—", 0),
    (17, "RS", "id", "Ω", 5),
    (18, "LS", "id", "mH", 5),
    (19, "FLUX", "id", "Wb", 5),
    (20, "GR", "id", "—", 4),
    (36, "SUB_VER", "id", "—", 0),
)
PARAM_BY_RID = {d[0]: d for d in PARAM_DEFS}
MAP_RIDS = (21, 22, 23)
MAP_CAPS_KEYS = {21: "mit_q_max", 22: "mit_dq_max", 23: "mit_tau_max"}


def _f32_raw(v: float) -> bytes:
    f = struct.unpack("<f", struct.pack("<f", float(v)))[0]
    if not math.isfinite(f):
        raise ValueError("non-finite value")
    return struct.pack("<f", f)


def validate_param_value(rid: int, value: float) -> Optional[str]:
    """Return error text, or None if value is within firmware manual limits."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return "not a number"
    if not math.isfinite(v):
        return "non-finite value"
    if int(rid) not in PARAM_BY_RID or int(rid) not in WRITABLE_RIDS:
        return "read-only / unknown RID"
    ok = False
    if rid == 0:
        ok = v > 10.0
    elif rid == 1:
        ok = v >= 0.0
    elif rid == 2:
        ok = 80.0 <= v < 200.0
    elif rid == 3:
        ok = 0.0 < v < 1.0
    elif rid == 4:
        ok = v > 0.0
    elif rid == 5:
        ok = v < 0.0
    elif rid == 6:
        ok = v > 0.0
    elif rid in MAP_RIDS:
        ok = v > 0.0
    elif rid == 24 or rid == 33:
        ok = 100.0 <= v <= 10000.0
    elif rid in (25, 26, 27, 28):
        ok = v >= 0.0
    elif rid == 29:
        ok = v > 0.0
    elif rid == 30:
        ok = 0.0 < v <= 1.0
    elif rid == 31:
        ok = 1.0 <= v <= 30.0
    elif rid == 32:
        ok = 0.0 < v < 500.0
    elif rid == 34:
        ok = 0.0 < v <= 10000.0
    return None if ok else "out of range"


_WRITABLE_SET = frozenset(
    r for r, _n, _g, _u, _d in PARAM_DEFS
    if r in (21, 22, 23, 4, 5, 6, 30, 24, 25, 26, 27, 28,
             31, 32, 33, 34, 0, 1, 2, 3, 29))
WRITABLE_RIDS = _WRITABLE_SET


def parse_motor_params(payload: bytes, joint: int) -> Dict[str, Any]:
    """Parse RSP_MOTOR_PARAM payload [joint, count, {rid,flags,raw}...]."""
    if len(payload) < 2:
        raise pa.TransportError(f"RSP_MOTOR_PARAM too short ({len(payload)}B)")
    j = int(payload[0])
    count = int(payload[1])
    need = 2 + count * 6
    if len(payload) < need:
        raise pa.TransportError(
            f"RSP_MOTOR_PARAM short ({len(payload)}B, need {need}B)")
    params: Dict[int, Dict[str, Any]] = {}
    for i in range(count):
        off = 2 + i * 6
        rid = int(payload[off])
        flags = int(payload[off + 1])
        raw = struct.unpack_from("<I", payload, off + 2)[0]
        if flags & PARAM_F_UNAVAIL:
            value = None
        elif flags & PARAM_F_U32:
            value = int(raw)
        else:
            value = float(struct.unpack("<f", struct.pack("<I", raw))[0])
        params[rid] = {"rid": rid, "flags": flags, "raw": raw, "value": value}
    if j != int(joint):
        raise pa.TransportError(f"RSP_MOTOR_PARAM joint mismatch ({j} != {joint})")
    return {"joint": j, "count": count, "params": params}


def read_motor_params(arm, joint: int, timeout: float = 2.0) -> Dict[str, Any]:
    """0x5E: read one joint's 37 main parameters (RAM values)."""
    arm._write_query(CMD_MOTOR_PARAM_READ, bytes([int(joint)]))
    _, p = arm._a.expect(RSP_MOTOR_PARAM, timeout, "motor_param_read",
                         echo_cmd=CMD_MOTOR_PARAM_READ)
    return parse_motor_params(p, joint)


def write_motor_param(arm, joint: int, rid: int, value: float,
                      timeout: float = 1.5) -> None:
    """0x5F: write one whitelisted float RID (0x55 + 0x33 readback in firmware)."""
    err = validate_param_value(rid, value)
    if err is not None:
        raise ValueError(f"{PARAM_BY_RID.get(rid, (rid, '?'))[1]}: {err}")
    payload = bytes([int(joint), int(rid)]) + _f32_raw(value)
    arm._cmd(CMD_MOTOR_PARAM_WRITE, payload, "motor_param_write",
             timeout=timeout)


def save_motor_params(arm, axis_mask: int, timeout: float = 6.0) -> None:
    """0x60: save selected axes' RAM params to motor Flash (0xAA, ~1.5s reset)."""
    arm._cmd(CMD_MOTOR_PARAM_SAVE, bytes([int(axis_mask) & 0x7F]),
             "motor_param_save", timeout=timeout)


def set_can_passthrough(arm, on: bool, timeout: float = 1.5) -> None:
    """0x62: enable/disable DM Tool serial passthrough (RAM-only; ACK{0x62})."""
    arm._cmd(CMD_CAN_PASSTHROUGH, bytes([1 if on else 0]),
             "can_passthrough", timeout=timeout)


def param_expected_value(rid: int, caps: Optional[Dict[str, Any]],
                         joint: int) -> Optional[float]:
    """Expected PMAX/VMAX/TMAX from active motor caps; None otherwise."""
    if not caps or rid not in MAP_CAPS_KEYS:
        return None
    arr = caps.get(MAP_CAPS_KEYS[rid])
    if arr is None or joint >= len(arr):
        return None
    return float(arr[joint])


def param_value_text(rid: int, value: Any) -> str:
    """Format a parameter value using metadata decimals."""
    if value is None:
        return "—"
    d = PARAM_BY_RID.get(int(rid))
    if d is None:
        return str(value)
    if isinstance(value, int):
        return str(value)
    return f"{float(value):.{d[4]}f}"
