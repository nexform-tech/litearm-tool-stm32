#!/usr/bin/env bash
# 一键打出 litearm-tool-stm32 的自包含包：
#   x86_64 → PyInstaller onedir 目录 + tar.gz；
#   aarch64 → **单个可执行文件**（onefile，交付要求），不打包 tar.gz。
#
#   ./packaging/build.sh                 # 产物在 packaging/out/
#   PYTHON=/usr/bin/python3 ./packaging/build.sh
#   BUILD_VENV=/tmp/bv ./packaging/build.sh
#
# 产出的包**不需要目标机装 Python 或任何依赖** —— 解包双击/命令行即可运行。
#
# ⚠ 三条硬约束 (2026-09-16 实测踩过, 别改):
#
#  1. **必须在干净 venv 里打, 且 SDK 必须非可编辑安装。**
#     开发机的 litearm-python 平时是 `pip install -e`, 装的是一个自定义 finder;
#     PyInstaller 的模块图常常跟不进去 -> 打出来的包运行期 ModuleNotFoundError。
#     这里显式用 venv + `pip install <源码路径>` 避开。
#
#  2. **conda 环境里不能直接打**: conda 装了个过时的 `pathlib` backport,
#     PyInstaller 启动时会直接拒绝 (The 'pathlib' package is an obsolete backport...)。
#     新建的 venv 不继承 site-packages, 天然绕开。
#
#  3. **glibc 上限 = 本打包机的 glibc**。当前是 Ubuntu 22.04 / glibc 2.35 ——
#     产物的最低要求就是 glibc 2.35。要在更老的机器上跑, 得在那台上打。
#
#  ## aarch64 (arm64) 与 x86_64 的区别
#
# PyPI 上 **没有 Linux aarch64 的 PyQt5 wheel**, `PyQt5-Qt5` 连 sdist 都没有
# (`pip install PyQt5` 在 aarch64 上必然失败)。所以 aarch64 改用发行版的
# `python3-pyqt5`, 并让构建 venv 以 `--system-site-packages` 建 —— 干净 venv 的
# 第 1 条约束仍成立: SDK 依旧在 venv 里非可编辑安装, 只是 PyQt5 由系统提供。
#
#   sudo apt install python3-venv python3-pyqt5 python3-pyqt5.qtsvg
#   ./packaging/build.sh          # 产物: ...-linux-aarch64（单文件）
#
# 构建机必须是 **与 apt PyQt5 同一 minor 版本的系统 python**; 换解释器 (pyenv 等)
# 会导入不了 PyQt5, 脚本会直接报错。`PYQT_MODE=pip|apt` 可强制来源；
# `ONEFILE=0|1|auto` 可改交付形态（auto: aarch64=1, 其它=0）。
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${OUT:-$ROOT/packaging/out}"
PYTHON="${PYTHON:-python3}"
SDK_SRC="${PYLITEARM_STM32:-$ROOT/../litearm-python}"
PKG_NAME="litearm-tool-stm32"
# 发布构建用 tag 的版本（`LITEARM_TOOL_VERSION`），本地构建回落到 manifest。
# manifest 的版本号是占位/开发版本，release 的唯一版本来源是 tag。
VERSION="${LITEARM_TOOL_VERSION:-$(sed -n 's/^version *= *"\(.*\)"/\1/p' "$ROOT/pyproject.toml" | head -1)}"
VERSION="${VERSION#v}"
# 产物名沿用 `uname -m` 的写法 (x86_64 / aarch64); Debian 包里的架构名由
# build-deb.sh 映射成 amd64 / arm64。
ARCH="$(uname -m)"
case "$ARCH" in
  x86_64|amd64) ARCH=x86_64 ;;
  aarch64|arm64) ARCH=aarch64 ;;
esac
BUILD_VENV="${BUILD_VENV:-/tmp/litearm-tool-build-venv-$ARCH}"
BUNDLE="$PKG_NAME-$VERSION-linux-$ARCH"

# 交付形态：aarch64 默认单文件（交付要求：只有一个二进制），x86_64 默认 onedir。
# ONEFILE=0|1|auto 可覆盖。
ONEFILE="${ONEFILE:-auto}"
if [ "$ONEFILE" = auto ]; then
  case "$ARCH" in
    aarch64) ONEFILE=1 ;;
    *)       ONEFILE=0 ;;
  esac
fi
case "$ONEFILE" in
  0|1) ;;
  *) echo "✗ ONEFILE 只能是 auto / 0 / 1（当前: $ONEFILE）"; exit 1 ;;
esac

# PyQt5 来源。PyPI 没有 Linux aarch64 的 PyQt5 / PyQt5-Qt5 wheel, 只能走 apt。
PYQT_MODE="${PYQT_MODE:-auto}"
if [ "$PYQT_MODE" = auto ]; then
  case "$ARCH" in
    aarch64) PYQT_MODE=apt ;;
    *)       PYQT_MODE=pip ;;
  esac
fi
case "$PYQT_MODE" in
  pip|apt) ;;
  *) echo "✗ PYQT_MODE 只能是 auto / pip / apt（当前: $PYQT_MODE）"; exit 1 ;;
esac

say() { printf '\n\033[1m== %s ==\033[0m\n' "$*"; }

say "环境"
echo "仓库      : $ROOT"
echo "版本      : $VERSION"
echo "架构      : $ARCH"
echo "交付形态  : $([ "$ONEFILE" = 1 ] && echo '单文件 (onefile)' || echo '目录 (onedir)')"
echo "PyQt5 来源: $PYQT_MODE$([ "$PYQT_MODE" = apt ] && echo ' (发行版 python3-pyqt5)')"
echo "SDK 源码  : $SDK_SRC"
echo "构建 venv : $BUILD_VENV"
echo "解释器    : $($PYTHON -c 'import sys; print(sys.version.split()[0], sys.executable)')"

[ -f "$SDK_SRC/pyproject.toml" ] || {
  echo "✗ 找不到 SDK 源码: $SDK_SRC (用 PYLITEARM_STM32= 指定)"; exit 1; }

say "1/6 备好干净 venv"
mkdir -p "$OUT"
VENV_ARGS=()
# apt 模式下 PyQt5 在 /usr/lib/python3/dist-packages, venv 必须继承系统 site-packages。
[ "$PYQT_MODE" = apt ] && VENV_ARGS+=(--system-site-packages)
if [ ! -x "$BUILD_VENV/bin/python" ]; then
  rm -rf "$BUILD_VENV"
  "$PYTHON" -m venv "${VENV_ARGS[@]}" "$BUILD_VENV" || {
    echo "✗ 建 venv 失败。Ubuntu 系统 python 需先装 python3-venv:"
    echo "    sudo apt install python3-venv"; exit 1; }
fi
VPY="$BUILD_VENV/bin/python"
# 复用已有 venv 时可能来自另一种模式 (没有继承 dist-packages) —— 明确失败, 别让它
# 到 "import PyQt5" 才报一个看不出原因的 ModuleNotFoundError。
if [ "$PYQT_MODE" = apt ] && ! "$VPY" -c \
     'import sys; sys.exit(0 if any(p.endswith("dist-packages") for p in sys.path) else 1)'; then
  echo "✗ 构建 venv 没有继承系统 site-packages, 看不到 apt 的 python3-pyqt5。"
  echo "    rm -rf \"$BUILD_VENV\" 后重跑。"; exit 1
fi

say "2/6 装 SDK (非可编辑) + 运行期依赖 + PyInstaller"
"$VPY" -m pip install -q --upgrade pip
"$VPY" -m pip install -q "$SDK_SRC"
# apt 模式下不装 PyQt5; 其余依赖照常走 pip (与 x86_64 包同一版本集合)。
PYQT_PIP=()
[ "$PYQT_MODE" = pip ] && PYQT_PIP+=("PyQt5>=5.15")
"$VPY" -m pip install -q "${PYQT_PIP[@]}" "pyqtgraph>=0.13" "PyOpenGL>=3.1" \
                           "numpy>=1.21" "PyYAML>=6.0" "pyserial>=3.5" \
                           "pyusb>=1.2" "libusb-package>=1.0" pyinstaller
if ! "$VPY" - <<'PY'
import sys
import PyQt5.QtCore as c, pyqtgraph, numpy, yaml, serial, litearm as s
print(f"  Python {sys.version.split()[0]} | PyQt5 {c.QT_VERSION_STR} | "
      f"pyqtgraph {pyqtgraph.__version__} | numpy {numpy.__version__} | "
      f"SDK {getattr(s, '__version__', '?')}")
PY
then
  echo "✗ 构建环境导入 PyQt5 失败。aarch64 上 PyQt5 来自发行版:"
  echo "    sudo apt install python3-pyqt5 python3-pyqt5.qtsvg"
  echo "  且 venv 必须由与 apt 包同一 minor 版本的系统 python3 建。"
  exit 1
fi

say "3/6 在构建环境里跑全量测试 (证明这个环境是完备的, 再冻结它)"
# 装 pytest 只为这道闸; 测试全离线, 不需要硬件。
"$VPY" -m pip install -q pytest
( cd "$ROOT" && "$VPY" -m pytest -q ) || { echo "✗ 测试未过 —— 拒绝打包"; exit 1; }

say "4/6 PyInstaller 构建 ($([ "$ONEFILE" = 1 ] && echo onefile || echo onedir))"
rm -rf "$OUT/dist" "$OUT/build"
LITEARM_ONEFILE="$ONEFILE" "$VPY" -m PyInstaller --clean --noconfirm \
      --distpath "$OUT/dist" --workpath "$OUT/build" \
      "$ROOT/packaging/litearm-tool.spec" >"$OUT/pyinstaller.log" 2>&1 || {
  echo "✗ 构建失败, 见 $OUT/pyinstaller.log"; tail -20 "$OUT/pyinstaller.log"; exit 1; }
echo "  日志: $OUT/pyinstaller.log"

say "5/6 组装交付产物"
if [ "$ONEFILE" = 1 ]; then
  BIN="$OUT/$BUNDLE"
  rm -rf "$BIN"          # 同版本先打过 onedir 时这里是个目录
  cp "$OUT/dist/litearm-tool" "$BIN"
  chmod 755 "$BIN"
  say "完成"
  echo "二进制: $BIN   ($(du -h "$BIN" | cut -f1))"
  echo
  echo "现场用法: chmod +x $(basename "$BIN") && ./$(basename "$BIN")"
  echo "配置    : 随包基线已打进二进制；要覆盖时用 LITEARM_TOOL_CONFIG=<config.yaml>，"
  echo "          或把 config.yaml 放在启动目录。"
  echo "⚠ 串口权限: 用户需在 dialout 组 (sudo usermod -aG dialout \$USER, 重新登录)"
  echo "⚠ 单文件每次启动会先解压到 /tmp（首启数秒）；/tmp 挂 noexec 的机器改用 ONEFILE=0。"
  exit 0
fi

say "5/6 组装交付目录 (用户可见文件与可执行文件同级)"
STAGE="$OUT/$BUNDLE"
rm -rf "$STAGE"; mkdir -p "$STAGE"
cp -a "$OUT/dist/litearm-tool/." "$STAGE/"
# config.yaml / presets / templates / docs 放在**可执行文件同级**: 现场可直接看/改。
# (litetool/app.py::config_path 的冻结候选优先取这一份; 找不到才回落到 _internal 里的基线)
cp "$ROOT/config.yaml" "$STAGE/"
for d in presets templates docs; do
  [ -d "$ROOT/$d" ] && cp -a "$ROOT/$d" "$STAGE/"
done
cp "$ROOT/packaging/README-运行说明.md" "$STAGE/" 2>/dev/null || true

say "6/6 打包 tar.gz"
TAR="$OUT/$BUNDLE.tar.gz"
tar -C "$OUT" -czf "$TAR" "$BUNDLE"
SIZE="$(du -sh "$STAGE" | cut -f1)"

say "完成"
echo "目录 : $STAGE   ($SIZE)"
echo "压缩 : $TAR   ($(du -h "$TAR" | cut -f1))"
echo
echo "现场用法: tar xzf $(basename "$TAR") && cd $BUNDLE && ./litearm-tool"
echo "⚠ 串口权限: 用户需在 dialout 组 (sudo usermod -aG dialout \$USER, 重新登录)"
