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
