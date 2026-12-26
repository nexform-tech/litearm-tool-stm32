"""Runtime source of the tool's release version.

Frozen (PyInstaller) bundles do not contain this project's ``.dist-info``, so
``importlib.metadata`` alone reports ``dev`` in shipped artifacts.  The build
scripts bake the tag into ``build_version.txt`` (packaged next to ``_MEIPASS``)
and also export ``LITEARM_TOOL_VERSION``; source runs fall back to metadata.
"""
from __future__ import annotations

import os
import sys


def tool_version() -> str:
    env = (os.environ.get("LITEARM_TOOL_VERSION") or "").strip().lstrip("v")
    if env:
        return env
    if getattr(sys, "frozen", False):
        base = getattr(sys, "_MEIPASS", None)
        if base:
            try:
                with open(os.path.join(base, "build_version.txt"),
                          encoding="utf-8") as fh:
                    text = fh.read().strip().lstrip("v")
            except OSError:
                text = ""
            if text:
                return text
    try:
        from importlib.metadata import version
        return str(version("litearm-tool-stm32"))
    except Exception:  # noqa: BLE001 - source tree without dist-info
        return ""
