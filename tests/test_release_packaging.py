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
    # The bundle name carries no architecture, so the default would follow the
    # host (`dpkg --print-architecture`). Pin it: this test is about the package
    # layout, and must pass on an arm64 build host too.
    _run("bash", "packaging/build-deb.sh",
         "--bundle", str(bundle), "--version", "1.2.3", "--outdir", str(out),
         "--arch", "amd64")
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


@pytest.mark.skipif(shutil.which("dpkg-deb") is None,
                    reason="dpkg-deb is only present on Debian/Ubuntu hosts")
def test_deb_arch_follows_the_aarch64_bundle_name(tmp_path):
    """build.sh names the arm64 bundle `linux-aarch64`; the .deb must say arm64."""
    bundle = tmp_path / "litearm-tool-stm32-1.2.3-linux-aarch64"
    bundle.mkdir()
    (bundle / "litearm-tool").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    os.chmod(bundle / "litearm-tool", 0o755)
    (bundle / "config.yaml").write_text("temp_alert_c: 85.0\n", encoding="utf-8")
    out = tmp_path / "out"
    _run("bash", "packaging/build-deb.sh",
         "--bundle", str(bundle), "--version", "1.2.3", "--outdir", str(out),
         "--glibc", "2.35")
    deb = out / "litearm-tool-stm32_1.2.3_arm64.deb"
    assert deb.is_file()
    info = _run("dpkg-deb", "--info", str(deb)).stdout
    assert "Architecture: arm64" in info
    assert "libc6 (>= 2.35)" in info


@pytest.mark.skipif(shutil.which("dpkg-deb") is None,
                    reason="dpkg-deb is only present on Debian/Ubuntu hosts")
def test_deb_declares_the_glibc_floor_found_in_the_bundle(tmp_path):
    """The floor comes from the bundle, not from a hardcoded 2.35.

    A 24.04 build (glibc 2.39) must not produce a .deb that promises 2.35:
    it would install on 22.04 and then fail with `GLIBC_2.39 not found`.
    """
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "litearm-tool").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    os.chmod(bundle / "litearm-tool", 0o755)
    (bundle / "config.yaml").write_text("temp_alert_c: 85.0\n", encoding="utf-8")
    # Stand-in for a bundled ELF: the detector reads version strings, and the
    # size filter skips small files, so pad it past 64 KiB. 2.9 is the trap:
    # numerically 2.9 > 2.35, so a numeric sort would report the weaker floor.
    (bundle / "libfake.so").write_bytes(
        b"\0" * (70 * 1024) + b"\0GLIBC_2.9\0GLIBC_2.35\0GLIBC_2.39\0")
    out = tmp_path / "out"
    _run("bash", "packaging/build-deb.sh",
         "--bundle", str(bundle), "--version", "1.2.3", "--outdir", str(out),
         "--arch", "amd64")
    info = _run("dpkg-deb", "--info", str(out / "litearm-tool-stm32_1.2.3_amd64.deb")).stdout
    assert "libc6 (>= 2.39)" in info


def test_build_script_maps_aarch64_to_a_stable_bundle_name():
    """The bundle name is the contract release.yml and the docs rely on."""
    script = (ROOT / "packaging" / "build.sh").read_text(encoding="utf-8")
    assert re.search(r"aarch64\|arm64\)\s*ARCH=aarch64", script)
    assert re.search(r"x86_64\|amd64\)\s*ARCH=x86_64", script)
