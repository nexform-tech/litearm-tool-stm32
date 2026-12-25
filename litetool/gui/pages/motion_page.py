"""运动限制页 —— 逐关节 `speed_limit / vel_max / acc_max / jerk` (0x0D/0x0E)。

固件契约 (2026-12-01, litearm-stm32 `hal/usb_cmd.h`):
  · `CMD_SET_JOINT_MOTION 0x0D`  payload = idx + 4×f32 (17B)
  · `CMD_GET_JOINT_MOTION 0x0E`  payload = idx (1B) -> `RSP_JOINT_MOTION 0x58`
    应答 = idx + 4×f32 (17B)
  · 校验 (1.14.3 起): 全部有限且 >0;
    `speed_limit <= vel_max <= min(speed_hw_max, mit_dq_max)` (逐关节跟随
    active motor caps; 24V 为 6.283/6.283/5.864/5.864/20.944×3, 48V 为
    12.043/12.043/11.729/11.729/47.124×3; 不是 MIT 量化量程 `limits.dq_max`);
    `acc_max <= 1000 rad/s²`; `jerk <= 10000 rad/s³`; 任一非法整帧拒绝 (原子)。
  · **RAM-only**: 这四项不在 flash v13 的可持久化子集里, 重启回 active 默认表
    (`params_defaults_set_caps` 使其随 caps 自动区分 24V/48V)。`tau_max` 仍走 0x22,
    可在 [参数表] 页修改并 `save_params()` 保存。

本页只做「读当前 / 写全部」两件事, 不替用户决定安全值。
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Tuple

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (QAbstractItemView, QLabel, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QWidget)

from litetool import i18n
from litetool import params_io as PIO
from litetool.param_catalog import SPEED_HW_MAX
from litetool.gui.i18n_ui import TrButton, tr_header
from litetool.gui.pages.common import group, hint, note, row

#: 行 = (key, 中文标签, 单位, 下限, 上限, 小数位)。
#: speed_limit / vel_max 的上限按关节取 `SPEED_HW_MAX[j]` (见 `_parse`)，
#: 这里的 hi 只作通用显示/兜底。
ROWS: Tuple[Tuple[str, str, str, float, float, int], ...] = (
    ("speed_limit", "speed_limit 命令速度上限", "rad/s",  0.01, max(SPEED_HW_MAX), 3),
    ("vel_max",     "vel_max 安全速度包络",     "rad/s",  0.01, max(SPEED_HW_MAX), 3),
    ("acc_max",     "acc_max 加速度上限",       "rad/s²", 0.10, 1000.0, 2),
    ("jerk",        "jerk 加加速度上限",        "rad/s³", 0.10, 10000.0, 1),
)
NJOINTS = 7

_OK_BG = QColor("#ffffff")
_BAD_BG = QColor("#ffd6d6")
_NA_BG = QColor("#f2f4f6")
_NA_FG = QColor("#9aa4ae")


class MotionPage(QWidget):
    """0x0D/0x0E 的逐关节编辑器 (RAM-only)。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._online = False
        self._busy = False
        self._submit: Optional[Callable[..., Any]] = None
        self._log: Optional[Callable[[str], None]] = None
        self._synced = False
        self._status_src = "未连接"
        self._status_fmt: Dict[str, Any] = {}
        self._label_items: List[QTableWidgetItem] = []
        self._motor_caps: Optional[Dict[str, Any]] = None

        self.table = QTableWidget(len(ROWS), 1 + NJOINTS)
        tr_header(self.table, ["参数"] + [f"J{i + 1}" for i in range(NJOINTS)])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.DoubleClicked
                                   | QAbstractItemView.SelectedClicked
                                   | QAbstractItemView.EditKeyPressed)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setMinimumHeight(180)
        for ri, (_, label, unit, _, _, _) in enumerate(ROWS):
            it = QTableWidgetItem(i18n.tr(f"{label} ({unit})"))
            it.setFlags(Qt.ItemIsEnabled)
            self.table.setItem(ri, 0, it)
            self._label_items.append(it)
            for j in range(NJOINTS):
                c = QTableWidgetItem("—")
                c.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                c.setFlags(Qt.ItemIsEnabled)
                c.setBackground(_NA_BG)
                c.setForeground(_NA_FG)
                self.table.setItem(ri, 1 + j, c)
        self.table.resizeColumnsToContents()

        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setStyleSheet("color:#b0b0b0;")

        self.btn_read = TrButton("读取当前")
        self.btn_write = TrButton("写入全部")
        self.btn_read.clicked.connect(self._on_read)
        self.btn_write.clicked.connect(self._on_write)

        g = group("逐关节运动限制（RAM-only）",
                  self.table,
                  row(self.btn_read, self.btn_write),
                  self.status,
                  note("这四项只写固件 RAM：重启回编译期默认表；不会随 save_params() 持久化。"
                       "长期值请改固件 defaults.c 的逐关节表。"),
                  note("tau_max 不在这里 —— 它仍走 0x22，在 [参数表] 页修改并可保存。"),
                  note("0x08 joint-follow 使用 0x0A 的另一组 vel_max，不受本页影响。"),
                  hint("速度上限跟随当前 active motor caps（24V/48V 自动区分，48V 时 J5~J7 为 47.124 rad/s）。"
                       "vel_max 同时是超速判据（1.5×）的包络；运动中降低它可能立即触发超速锁存。"))

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.addWidget(g)
        lay.addStretch(1)
        self._render_status()

    # ---------------- 外部注入 ----------------
    def set_log(self, fn):
        self._log = fn

    def set_submit(self, fn):
        self._submit = fn
        self._synced = False
        self._busy = False
        self._refresh()

    def set_online(self, onl: bool):
        self._online = bool(onl)
        if not self._online:
            self._synced = False
            self._set_status("未连接")
        self._refresh()

    def set_busy(self, busy: bool):
        self._busy = bool(busy)
        self._refresh()

    def retranslate(self):
        """语言切换后重写表格行名与当前状态 (静态控件由 i18n_ui 统一重写)。"""
        for it, (_, label, unit, _, _, _) in zip(self._label_items, ROWS):
            it.setText(i18n.tr(f"{label} ({unit})"))
        self._render_status()

    # ---------------- 内部 ----------------
    def _render_status(self):
        self.status.setText(i18n.tr(self._status_src, **self._status_fmt))

    def _set_status(self, source: str, color: Optional[str] = None, **fmt):
        self._status_src = source
        self._status_fmt = dict(fmt)
        self._render_status()
        if color:
            self.status.setStyleSheet(f"color:{color};")

    def _refresh(self):
        can = self._online and not self._busy and self._submit is not None
        self.btn_read.setEnabled(can)
        self.btn_write.setEnabled(can and self._synced)
        self.table.setEnabled(can)

    def _log_line(self, s: str):
        if self._log is not None:
            self._log(s)

    def _cell(self, ri: int, j: int) -> QTableWidgetItem:
        return self.table.item(ri, 1 + j)

    def _set_na(self, ri: int, j: int):
        it = self._cell(ri, j)
        it.setText("—")
        it.setFlags(Qt.ItemIsEnabled)
        it.setBackground(_NA_BG)
        it.setForeground(_NA_FG)

    def _set_val(self, ri: int, j: int, v: float):
        it = self._cell(ri, j)
        it.setText(f"{float(v):.{ROWS[ri][5]}f}")
        it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsEditable | Qt.ItemIsSelectable)
        it.setBackground(_OK_BG)
        it.setForeground(QColor("#000000"))

    def _speed_hi(self, j: int) -> float:
        """0x0D speed/vel 上限: 优先 active motor caps 的 min(speed_hw, mit_dq)。"""
        caps = self._motor_caps
        if caps:
            try:
                return min(float(caps["speed_hw_max"][j]),
                           float(caps["mit_dq_max"][j]))
            except (KeyError, IndexError, TypeError, ValueError):
                pass
        return float(SPEED_HW_MAX[j])

    def _parse(self) -> Optional[Dict[int, Tuple[float, float, float, float]]]:
        """读表格 -> {关节: (sp, vm, am, jk)}; 任一项非法返回 None 并标红。"""
        out: Dict[int, Tuple[float, float, float, float]] = {}
        bad = 0
        for j in range(NJOINTS):
            # 本机没有这个关节 (台架 1J / 6J): 整列都是 "—" -> 跳过, 不发送
            if all(self._cell(ri, j).text().strip() in ("", "—")
                   for ri in range(len(ROWS))):
                continue
            vals: List[float] = []
            for ri, (key, label, unit, lo, hi, _) in enumerate(ROWS):
                it = self._cell(ri, j)
                txt = it.text().strip()
                if txt in ("", "—"):
                    self._set_na(ri, j)
                    continue
                # 0x0D 的 speed/vel 上限是逐关节硬件上限, 跟随 active motor caps。
                if key in ("speed_limit", "vel_max"):
                    hi = self._speed_hi(j)
                try:
                    v = float(txt)
                    if v != v:
                        raise ValueError
                except ValueError:
                    it.setBackground(_BAD_BG)
                    it.setToolTip(i18n.tr("{label}: 不是有效数字",
                                          label=i18n.tr(label)))
                    bad += 1
                    continue
                if not (lo <= v <= hi):
                    it.setBackground(_BAD_BG)
                    it.setToolTip(i18n.tr("{label}: 范围 [{lo}, {hi}] {unit}",
                                          label=i18n.tr(label), lo=lo, hi=hi, unit=unit))
                    bad += 1
                    continue
                it.setBackground(_OK_BG)
                it.setToolTip("")
                vals.append(v)
            if len(vals) != len(ROWS):
                bad += 1
                continue
            sp, vm, am, jk = vals
            if sp > vm:
                for ri in (1, 2):
                    self._cell(ri, j).setBackground(_BAD_BG)
                    self._cell(ri, j).setToolTip(
                        i18n.tr("speed_limit 必须 <= vel_max"))
                bad += 1
                continue
            out[j] = (sp, vm, am, jk)
        return None if bad else out

    # ---------------- 读 ----------------
    def _on_read(self):
        if self._submit is None or not self._online:
            return
        self._busy = True
        self._refresh()
        self._set_status("读取中…")

        def worker(arm):
            if not hasattr(arm.params, "get_joint_motion"):
                raise RuntimeError(i18n.tr(
                    "当前 litearm SDK 没有 get_joint_motion（0x0E）；"
                    "请升级到包含 0x0D/0x0E 的 litearm-python"))
            n = int(getattr(arm, "n", 0) or 0)
            out = {}
            for i in range(min(n, NJOINTS)):
                m = arm.params.get_joint_motion(i).value
                out[i] = (m.speed_limit, m.vel_max, m.acc_max, m.jerk)
            caps = None
            try:
                caps = PIO.read_motor_caps(arm)
            except Exception:  # noqa: BLE001 - 旧固件/无 0x0A 时退回 24V 上限
                caps = None
            return {"joints": out, "caps": caps}

        self._submit(i18n.tr("运动限制读取"), worker, self._on_read_done)

    def _on_read_done(self, res):
        self._busy = False
        self._refresh()
        if res is None or not res.ok:
            err = getattr(res, "text", i18n.tr("未执行"))
            self._set_status("读取失败: {err}", color="#ff6b6b", err=err)
            self._log_line(i18n.tr("[ERR] 运动限制读取: {err}", err=err))
            return
        raw = res.value or {}
        if isinstance(raw, dict) and "joints" in raw and isinstance(raw.get("joints"), dict):
            self._motor_caps = raw.get("caps")
            data = raw["joints"]
        else:
            data = raw
        for j in range(NJOINTS):
            if j in data:
                for ri, v in enumerate(data[j]):
                    self._set_val(ri, j, v)
            else:
                for ri in range(len(ROWS)):
                    self._set_na(ri, j)
        self._synced = True
        self._set_status("已读取 {n} 个关节（RAM 当前生效值）",
                         color="#61afef", n=len(data))
        self._refresh()
        self._log_line(i18n.tr("[OK] 运动限制读取: {n} 关节", n=len(data)))

    # ---------------- 写 ----------------
    def _on_write(self):
        if self._submit is None or not self._online:
            return
        vals = self._parse()
        if vals is None:
            self._set_status("有非法单元格（标红），未发送任何帧", color="#ff6b6b")
            return
        self._busy = True
        self._refresh()
        self._set_status("写入 {n} 个关节…", n=len(vals))

        def worker(arm):
            if not hasattr(arm.params, "set_joint_motion"):
                raise RuntimeError(i18n.tr(
                    "当前 litearm SDK 没有 set_joint_motion（0x0D）；"
                    "请升级到包含 0x0D/0x0E 的 litearm-python"))
            results = []
            for i in sorted(vals):
                sp, vm, am, jk = vals[i]
                ok, code = PIO.set_joint_motion(arm, i, sp, vm, am, jk)
                results.append((i, ok, code))
            return results

        self._submit(i18n.tr("运动限制写入"), worker, self._on_write_done)

    def _on_write_done(self, res):
        self._busy = False
        self._refresh()
        if res is None or not res.ok:
            err = getattr(res, "text", i18n.tr("未执行"))
            self._set_status("写入失败: {err}", color="#ff6b6b", err=err)
            self._log_line(i18n.tr("[ERR] 运动限制写入: {err}", err=err))
            return
        results = res.value or []
        bad = [(i, c) for (i, ok, c) in results if not ok]
        if bad:
            txt = ", ".join(f"J{i + 1}:{PIO.err_text(c)}" for i, c in bad)
            self._set_status("部分失败: {txt}", color="#ff6b6b", txt=txt)
            self._log_line(i18n.tr("[ERR] 运动限制写入失败: {txt}", txt=txt))
        else:
            self._set_status("已写入 {n} 个关节（RAM，重启回默认）",
                             color="#98c379", n=len(results))
            self._log_line(i18n.tr("[OK] 运动限制写入: {n} 关节", n=len(results)))
