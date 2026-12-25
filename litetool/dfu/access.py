"""进 DFU **之前**的 udev 权限预检 —— 移植自 `nexform-bench` 的 `erase.py`。

为什么要有这一步：擦除授权扇区必须把板子推进 ROM bootloader。如果当前用户
没有 `0483:DF11` 的访问权限，板子进去之后**打不开也拉不出来**，只能断电重上电
——"板子停在 bootloader 里像坏了"。所以宁可在进去之前就拒绝。

判据是"当前用户能不能打开它"，不是"有没有这条规则"：`MODE="0666"` /
`TAG+="uaccess"` / `MODE="0660", GROUP="plugdev"` 都算授权，其余（例如
`MODE="0644"`）不算。Windows 与 root 直接放行。

空串 = 可以进 DFU；非空 = 给操作员看的、可直接执行的修复说明。
"""
from __future__ import annotations

import grp
import os
import re
import sys
from pathlib import Path

from litetool import i18n

from . import engine

#: 测试/产线可显式声明"权限已自行确认"（与 nexform-bench 同名变量的语义一致）。
DFU_ACCESS_ENV = "LITEARM_TOOL_DFU_ACCESS"

UDEV_RULE_DIRS = (
    "/etc/udev/rules.d",
    "/run/udev/rules.d",
    "/usr/lib/udev/rules.d",
    "/lib/udev/rules.d",
)

_RULE_TEXT = ('SUBSYSTEM=="usb", ATTR{idVendor}=="0483", '
              'ATTR{idProduct}=="df11", MODE="0666"')


def _fix_text() -> str:
    if i18n.language() == "en":
        return (
            "Fix (once):\n"
            f"  echo '{_RULE_TEXT}' | sudo tee /etc/udev/rules.d/99-litearm-dfu.rules\n"
            "  sudo udevadm control --reload-rules && sudo udevadm trigger\n"
            "  Then unplug and replug the board's USB so the rule takes effect.")
    return (
        "修复（只需一次）：\n"
        f"  echo '{_RULE_TEXT}' | sudo tee /etc/udev/rules.d/99-litearm-dfu.rules\n"
        "  sudo udevadm control --reload-rules && sudo udevadm trigger\n"
        "  然后给板子断电重上电（让规则作用到新插入的设备）。")


def _logical_rules(text: str):
    """把用 `\\` 续行的 udev 规则拼成逻辑行。"""
    buf = ""
    for raw in text.splitlines():
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        if s.endswith("\\"):
            buf += s[:-1] + " "
            continue
        yield buf + s
        buf = ""
    if buf:
        yield buf


def _rule_grants_access(line: str) -> bool:
    low = line.lower()
    if "uaccess" in low:
        return True
    match = re.search(r'mode\s*[:+]?=\s*"?([0-7]{3,4})', low)
    if not match:
        return False
    mode = int(match.group(1), 8)
    if mode & 0o002:                       # 其他用户可写
        return True
    group = re.search(r'group\s*[:+]?=\s*"([^"]+)"', line, re.I)
    if group and (mode & 0o020):           # 组可写，且当前用户在该组
        try:
            gid = grp.getgrnam(group.group(1)).gr_gid
        except KeyError:
            return False
        return gid in os.getgroups()
    return False


def preflight_dfu_access() -> str:
    """空串 = 当前用户能打开 `0483:DF11`，可以进 DFU。"""
    if os.environ.get(DFU_ACCESS_ENV, "").strip().lower() in (
            "1", "true", "yes", "on"):
        return ""
    if not sys.platform.startswith("linux") or os.geteuid() == 0:
        return ""
    if not engine.available():
        detail = engine.backend_status()
        if i18n.language() == "en":
            return (f"DFU backend unavailable ({detail}) — refusing to enter "
                    "the bootloader because the board could not be brought back.")
        return (f"DFU 后端不可用（{detail}）—— 无法在擦除后把板子拉出 bootloader，"
                "因此不进入 DFU。")

    matched = []
    for directory in UDEV_RULE_DIRS:
        try:
            names = sorted(os.listdir(directory))
        except OSError:
            continue
        for name in names:
            if not name.endswith(".rules"):
                continue
            try:
                text = Path(directory, name).read_text(encoding="utf-8",
                                                       errors="ignore")
            except OSError:
                continue
            for line in _logical_rules(text):
                low = line.lower()
                if "0483" in low and "df11" in low:
                    matched.append(line)
    if any(_rule_grants_access(line) for line in matched):
        return ""

    if i18n.language() == "en":
        return ("No udev permission for 0483:DF11: once the board is in DFU "
                "this user cannot open it, and it will stay in the bootloader.\n"
                + _fix_text())
    return ("缺少 0483:df11 的 udev 权限：板子进 DFU 后当前用户打不开它，"
            "会一直停在 bootloader。\n" + _fix_text())
