#!/usr/bin/env python3
"""由固件真源重新生成 `presets/*.yaml`。

用法::

    python tools/gen_presets.py [--fw-dir /path/to/litearm-stm32] [--check]

`--check` 只比对不写盘 (非零退出码表示漂移), 适合挂 CI。
`templates/params_example.yaml` 与 `README.md` 含教学注释, 不由此脚本覆盖 ——
它们的数值由 `tests/test_preset_sync.py` 断言守护。
"""
from __future__ import annotations

import argparse
import copy
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from litetool import firmware_defaults as FD  # noqa: E402
from litetool import param_catalog as C  # noqa: E402

_JOINT_ORDER = ["kp", "kd", "tau_max", "q_min", "q_max", "friction", "ki", "i_max",
                "wall_stiff", "wall_damp", "wall_tau_max", "gravity_scale", "inertia_scale",
                "friction_v", "friction_fc0", "friction_fc1", "drag_gain", "kd_extra",
                # [1.14.3] 0x26 item17..31 逐关节安全/限制
                "temp_warning_c", "temp_warning_cycles", "fb_stable_frames",
                "pos_margin_rad", "pos_recover_band_rad", "overspeed_factor",
                "pos_debounce_cycles", "overspeed_debounce_cycles",
                "follow_debounce_cycles", "motor_err_debounce_cycles",
                "hold_kp_scale", "hold_kd_scale", "zg_drag_kd",
                "following_error", "jf_vel_max"]
#: 尾字段的注释 (与人工维护版保持一致)
_JOINT_COMMENT = {
    "kd_extra": "# [段③] τ 域软件微分阻尼 (腕部必须 0)",
}
_JOINT_SECTION_COMMENT = {
    "temp_warning_c": "  # ---- [1.14.3] 0x26 item17..31 逐关节安全/限制 ----",
}
#: 整数语义字段（渲染成 5 而不是 5.0，与既有预设格式一致）
_JOINT_INT_KEYS = {
    "temp_warning_cycles", "fb_stable_frames", "pos_debounce_cycles",
    "overspeed_debounce_cycles", "follow_debounce_cycles",
    "motor_err_debounce_cycles",
}
_GLOBAL_SCALARS = ["wall_margin", "fric_db", "fric_v2_eps"]
_GLOBAL_ZG = ["drag_db", "wall_fw_kd"]
_GLOBAL_MISC = ["hold_kp_gain"]
_GLOBAL_SAFETY = ["watchdog_timeout_s", "fb_stale_s", "status_rate_hz"]
_GLOBAL_MISC2 = ["friction_slew", "payload_mass"]

_HEADER = """# ============================================================
# {title}
# 本文件由 `tools/gen_presets.py` 从固件真源生成 —— **不要手改**, 改固件后重跑生成器。
# 真源: litearm-stm32/User/litearm/params/{{defaults.c, joint_limit_macros.h}}
# 一致性由 tests/test_preset_sync.py 断言 (固件仓不在场时跳过)。
# ============================================================
"""


def _num(v) -> str:
    return repr(float(v))


def render(snap: dict, *, title: str, ff_mask: int) -> str:
    out = [_HEADER.format(title=title), "joints:\n"]
    for i, j in enumerate(snap["joints"], start=1):
        out.append(f"- name: J{i}\n")
        for k in _JOINT_ORDER:
            if k in _JOINT_SECTION_COMMENT:
                out.append(f"{_JOINT_SECTION_COMMENT[k]}\n")
            c = f"          {_JOINT_COMMENT[k]}" if k in _JOINT_COMMENT else ""
            val = str(int(round(j[k]))) if k in _JOINT_INT_KEYS else _num(j[k])
            out.append(f"  {k}: {val}{c}\n")
    g = snap["global"]
    out.append("global:\n")
    for k in _GLOBAL_SCALARS:
        out.append(f"  {k}: {_num(g[k])}\n")
    out.append("  # ---- [段② 零重力] ----\n")
    for k in _GLOBAL_ZG:
        out.append(f"  {k}: {_num(g[k])}\n")
    out.append("  # ---- [段③ §6.2] ----\n")
    for k in _GLOBAL_MISC:
        out.append(f"  {k}: {_num(g[k])}\n")
    out.append("  # ---- [1.14.3] 0x28 item32..34 全局安全/通信 ----\n")
    for k in _GLOBAL_SAFETY:
        if k == "status_rate_hz":
            txt = str(int(round(g[k])))
        elif k in ("watchdog_timeout_s", "fb_stale_s"):
            txt = f"{float(g[k]):.2f}"
        else:
            txt = _num(g[k])
        out.append(f"  {k}: {txt}\n")
    for k in _GLOBAL_MISC2:
        out.append(f"  {k}: {_num(g[k])}\n")
    for k in ("gravity", "payload_com"):
        out.append(f"  {k}:\n")
        for v in g[k]:
            out.append(f"  - {_num(v)}\n")
    out.append(f"  friction_model: {int(g['friction_model'])}\n")
    out.append(f"  ff_mask: {int(ff_mask)}\n")
    motor = snap.get("motor")
    if motor:
        out.append("motor:\n")
        if motor.get("variant"):
            out.append(f"  variant: {motor['variant']}\n")
        for key in ("tau_phys_max", "speed_hw_max", "mit_q_max",
                    "mit_dq_max", "mit_tau_max"):
            out.append(f"  {key}: [{', '.join(_num(v) for v in motor[key])}]\n")
    return "".join(out)


def sync_values(text: str, snap: dict) -> str:
    """把已有 YAML 里的数值**就地**换成固件真值, 保留全部注释/行序/内联列表写法。

    用于 `templates/params_example.yaml` 这类带教学注释、不宜整体重写的文件。

    **按 YAML 段落判定** (而不是只看 key 名): `joints:` 段内才按关节号替换
    `_JOINT_ORDER` 的键, `global:` 段内才替换全局键 —— 否则 global 段里出现的同名
    键会被写成 J1 的值。block 风格数组 (`gravity:` 后跟 `- v` 行) 也会被同步,
    否则 `--check` 会假绿。
    """
    g = snap["global"]
    out: list = []
    joint, section = 0, None
    pat = re.compile(r"^(\s*)(\w+):(\s*)(\[[^\]]*\]|[^\s#]+)(\s*#.*)?$")
    lines = text.splitlines(keepends=True)
    i = 0
    while i < len(lines):
        line, body = lines[i], lines[i].rstrip("\n")
        if re.match(r"^joints:\s*$", body):
            section, i = "joints", i + 1
            out.append(line)
            continue
        if re.match(r"^global:\s*$", body):
            section, i = "global", i + 1
            out.append(line)
            continue
        m = re.match(r"^\s*-\s*name:\s*J(\d+)\b", body)      # 容忍行尾注释
        if m:
            joint, i = int(m.group(1)) - 1, i + 1
            out.append(line)
            continue
        mb = re.match(r"^(\s*)(gravity|payload_com):\s*$", body)   # block 风格数组
        if mb and section == "global" and isinstance(g.get(mb.group(2)), list):
            indent, key = mb.group(1), mb.group(2)
            vals = g[key]
            out.append(line)
            i += 1
            k = 0
            while i < len(lines) and re.match(r"^\s*-\s", lines[i]):
                out.append(f"{indent}- {_num(vals[k])}\n" if k < len(vals) else lines[i])
                k += 1
                i += 1
            continue
        mm = pat.match(body)
        if mm:
            indent, key, sp, _val, tail = mm.groups()
            if section == "joints" and key in _JOINT_ORDER:
                v = snap['joints'][joint][key]
                try:
                    keep = float(_val) == float(v)
                except (TypeError, ValueError):
                    keep = False
                if keep:
                    out.append(line)
                else:
                    out.append(f"{indent}{key}:{sp}{_num(v)}{tail or ''}\n")
                i += 1
                continue
            if section == "global" and key in g:
                v = g[key]
                newv = ("[" + ", ".join(_num(x) for x in v) + "]" if isinstance(v, list)
                        else str(int(v)) if key in ("ff_mask", "friction_model")
                        else _num(v))
                # 数值相同则保留原行 (避免 0.10 -> 0.1 / 100 -> 100.0 的纯格式漂移)
                keep = False
                if not isinstance(v, list):
                    try:
                        keep = float(_val) == float(v)
                    except (TypeError, ValueError):
                        keep = False
                if keep:
                    out.append(line)
                    i += 1
                    continue
                out.append(f"{indent}{key}:{sp}{newv}{tail or ''}\n")
                i += 1
                continue
        out.append(line)
        i += 1
    return "".join(out)


def targets(snap: dict) -> dict:
    """相对路径 -> 期望内容。"""
    tpl_path = REPO / "templates" / "params_example.yaml"
    snap48 = copy.deepcopy(snap)
    caps48 = C.MOTOR_VARIANTS["48V"]
    snap48["motor"] = caps48
    # 48V 关节的 jf_vel_max 跟随 48V 能力上限 (min(speed_hw_max, mit_dq_max))
    for j in range(C.NUM_JOINTS):
        snap48["joints"][j]["jf_vel_max"] = min(float(caps48["speed_hw_max"][j]),
                                                float(caps48["mit_dq_max"][j]))
    return {
        "presets/current_master_defaults.yaml": render(
            snap, title="当前固件出厂默认 (generated from defaults.c)", ff_mask=snap["global"]["ff_mask"]),
        "presets/se1_friction.yaml": render(
            snap, title="SE1 摩擦 v2 隔离预设: ff_mask 仅 master+friction(0x11=17), 便于单独标定摩擦",
            ff_mask=FD.FF_BITS["FF_MASTER"] | FD.FF_BITS["FF_FRICTION"]),
        "presets/48v.yaml": render(
            snap48, title="48V 整机预设: 关节/全局同 24V 出厂默认，motor 段为 48V 电机能力，jf_vel_max 按 48V 上限放开",
            ff_mask=snap["global"]["ff_mask"]),
        "templates/params_example.yaml": sync_values(tpl_path.read_text("utf-8"), snap),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fw-dir", default=None, help="litearm-stm32 固件仓路径")
    ap.add_argument("--check", action="store_true", help="只检查不写盘")
    args = ap.parse_args(argv)

    snap = FD.load_firmware_defaults(args.fw_dir)
    drift = []
    for rel, text in targets(snap).items():
        path = REPO / rel
        old = path.read_text("utf-8") if path.is_file() else None
        if old == text:
            print(f"ok      {rel}")
        elif args.check:
            drift.append(rel)
            print(f"DRIFT   {rel}")
        else:
            path.write_text(text, "utf-8")
            print(f"written {rel}")
    if drift:
        print("\n预设与固件真源不一致, 跑 `python tools/gen_presets.py` 重新生成。", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
