"""发布打包脚本的离线测试 —— checksums 与 Debian 包结构。"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _run(*args, **kwargs):
    return subprocess.run(args, cwd=ROOT, capture_output=True, text=True,
                          check=True, **kwargs)


def test_checksums_writes_one_sidecar_per_artifact(tmp_path):
    (tmp_path / "a.tar.gz").write_bytes(b"alpha")
    (tmp_path / "b.zip").write_bytes(b"beta")
    _run(sys.executable, "packaging/checksums.py", str(tmp_path))
    assert (tmp_path / "a.tar.gz.sha256").read_text().split()[0] == \
        hashlib.sha256(b"alpha").hexdigest()
    assert (tmp_path / "b.zip.sha256").read_text().split()[0] == \
        hashlib.sha256(b"beta").hexdigest()


def test_windows_build_script_keeps_a_utf8_bom():
    """Windows PowerShell 5.1 reads BOM-less UTF-8 as ANSI; this script has Chinese."""
    data = (ROOT / "packaging" / "build-windows.ps1").read_bytes()
    assert data.startswith(b"\xef\xbb\xbf")


@pytest.mark.skipif(shutil.which("dpkg-deb") is None,
                    reason="dpkg-deb is only present on Debian/Ubuntu hosts")
def test_deb_contains_the_launcher_desktop_entry_and_udev_rule(tmp_path):
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "litearm-tool").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    os.chmod(bundle / "litearm-tool", 0o755)
    (bundle / "config.yaml").write_text("temp_alert_c: 85.0\n", encoding="utf-8")
    out = tmp_path / "out"
    _run("bash", "packaging/build-deb.sh",
         "--bundle", str(bundle), "--version", "1.2.3", "--outdir", str(out))
    deb = out / "litearm-tool-stm32_1.2.3_amd64.deb"
    assert deb.is_file()

    contents = _run("dpkg-deb", "--contents", str(deb)).stdout
    for path in (
        "./usr/bin/litearm-tool",
        "./usr/share/applications/litearm-tool.desktop",
        "./usr/share/icons/hicolor/256x256/apps/litearm-tool.png",
        "./lib/udev/rules.d/49-litearm.rules",
        "./etc/litearm-tool/config.yaml",
        "./opt/litearm-tool/litearm-tool",
    ):
        assert path in contents, path

    info = _run("dpkg-deb", "--info", str(deb)).stdout
    assert "Package: litearm-tool-stm32" in info
    assert "Version: 1.2.3" in info


def test_dependency_versions_agree_on_litearm_1_8_0():
    """pyproject 下限、CI pin、release pin 必须指向同一个 SDK 版本。"""
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    release = (ROOT / ".github" / "workflows" / "release.yml").read_text(
        encoding="utf-8")

    floor = re.search(r'"litearm-python>=\s*(\d+\.\d+\.\d+)"', pyproject)
    assert floor and floor.group(1) == "1.8.0", floor
    pins = re.findall(r"litearm-python\.git@v(\d+\.\d+\.\d+)", ci)
    assert pins and set(pins) == {"1.8.0"}, pins
    refs = re.findall(r"ref:\s*v(\d+\.\d+\.\d+)", release)
    assert refs and set(refs) == {"1.8.0"}, refs
    for text in (pyproject, ci, release):
        assert not re.search(r"2\.6\.0", text)
    assert re.search(r'requires-python\s*=\s*">=3\.10"', pyproject)
    assert "litegrip-python[serial]>=1.4.0" in (
        ROOT / "requirements-gripper.txt").read_text(encoding="utf-8")


def test_linux_build_installs_the_gripper_requirements():
    """Linux 包与 Windows 包一样自带 litegrip-python[serial] / pyserial。"""
    script = (ROOT / "packaging" / "build.sh").read_text(encoding="utf-8")
    assert "requirements-gripper.txt" in script
    assert "litegrip" in script
    # 运行期依赖复用 requirements.txt，不再手抄重复清单。
    assert '-r "$ROOT/requirements.txt"' in script
    assert '"PyQt5>=5.15"' not in script
    # 安装 SDK 后立刻断言接口号 helper 存在，并给出可操作的版本提示。
    assert "from litearm.transport import usb_interface_number" in script
    assert "1.8.0" in script


def test_windows_build_installs_requirements_and_asserts_sdk_helper():
    script = (ROOT / "packaging" / "build-windows.ps1").read_text(
        encoding="utf-8")
    assert "requirements-gripper.txt" in script
    assert "requirements.txt" in script
    assert "from litearm.transport import usb_interface_number" in script
    assert "1.8.0" in script
    assert "1.4.0" in script


def test_spec_gates_windows_serial_backend_and_keeps_posix():
    spec = (ROOT / "packaging" / "litearm-tool.spec").read_text(encoding="utf-8")
    assert 'sys.platform == "win32"' in spec
    assert "serial.tools.list_ports_windows" in spec
    assert "serial.tools.list_ports_posix" in spec
