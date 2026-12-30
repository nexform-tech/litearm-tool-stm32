"""电机参数页 —— 电机主参数读写/保存（固件 0x5E / 0x5F / 0x60，RSP 0x61）。

只读写电机内部 RID 参数（RAM），页面维护“未保存”标记；只有点保存（0x60）
才发 `0xAA` 触发电机 Flash 持久化（约 1.5s 自复位）。修改 PMAX/VMAX/TMAX
后需与当前固件 caps 一致，否则使能前 RID 校验会返回 0x09。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox,
                             QHeaderView, QLabel, QMessageBox, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QWidget)

from litetool import i18n
from litetool import motor_io as MIO
from litetool.gui.i18n_ui import TrButton, TrLabel, tr_header
from litetool.gui.pages.common import group, hint, note, row

NJOINTS = MIO.NUM_JOINTS
_GROUP_TEXT = {
    "map": "映射/限幅",
    "traj": "轨迹",
    "damp": "阻尼/惯量",
    "loop": "控制环路",
    "protect": "保护/电气参量",
    "comm": "通信/模式",
    "id": "身份/诊断",
}
_COLS = ("RID", "分组", "名称", "当前值", "输入值", "caps 目标", "单位", "权限")


def _fmt(rid: int, value: Any) -> str:
    return MIO.param_value_text(rid, value)


def _err_text(info: Any) -> str:
    if info is None:
        return i18n.tr("超时/无应答")
    if isinstance(info, str):
        return i18n.safe_detail(info) or i18n.tr("失败")
    table = {
        0: "固件不支持该命令",
        1: "载荷长度错误",
        2: "参数非法",
        3: "忙",
        4: "须先失能",
        5: "写入/回读失败或中止",
        6: "数值越界",
    }
    return i18n.tr(table.get(int(info), f"code 0x{int(info):02X}"))


class MotorParamsPage(QWidget):
    """电机主参数维护页（单轴读取/改动写入/按轴 0xAA 保存/caps 对齐辅助）。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._online = False
        self._busy = False
        self._submit = None
        self._log = lambda *_a, **_k: None
        self._snap: Dict[int, Dict[int, Dict[str, Any]]] = {}
        self._caps: Optional[Dict[str, Any]] = None
        self._unsaved: Dict[int, set] = {j: set() for j in range(NJOINTS)}
        self._cooldown = False
        self._status_src = "未连接 — 连接后可读写电机参数"
        self._status_fmt: Dict[str, Any] = {}
        self._pt_state: Optional[bool] = None
        self._pt_status_src = "直通状态：未知（未连接）"
        self._pt_status_fmt: Dict[str, Any] = {}

        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setStyleSheet("color:#b0b0b0;")

        self.joint_cb = QComboBox()
        self.save_cbs: List[QCheckBox] = []
        self._init_static_items()

        self.btn_read = TrButton("读取当前轴")
        self.btn_read_all = TrButton("读取全部轴")
        self.btn_write = TrButton("写入改动（0x5F）")
        self.btn_save = TrButton("保存到电机 Flash（0x60）")
        self.btn_align = TrButton("按固件 caps 对齐")
        self.btn_pt_on = TrButton("开启直通（0x62 0x01）")
        self.btn_pt_off = TrButton("关闭直通（0x62 0x00）")
        self.btn_read.clicked.connect(self._on_read_current)
        self.btn_read_all.clicked.connect(self._on_read_all)
        self.btn_write.clicked.connect(self._on_write)
        self.btn_save.clicked.connect(self._on_save)
        self.btn_align.clicked.connect(self._on_align)
        self.btn_pt_on.clicked.connect(lambda: self._on_passthrough(True))
        self.btn_pt_off.clicked.connect(lambda: self._on_passthrough(False))
        self.joint_cb.currentIndexChanged.connect(self._on_joint_changed)
        self._cd_timer = QTimer(self)
        self._cd_timer.setSingleShot(True)
        self._cd_timer.timeout.connect(self._end_cooldown)
        self.lbl_unsaved = QLabel()
        self.lbl_unsaved.setWordWrap(True)
        self.pt_status = QLabel()
        self.pt_status.setWordWrap(True)
        self.pt_status.setStyleSheet("color:#b0b0b0;")

        self.table = QTableWidget(len(MIO.PARAM_DEFS), len(_COLS))
        tr_header(self.table, list(_COLS))
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.DoubleClicked
                                   | QAbstractItemView.SelectedClicked
                                   | QAbstractItemView.EditKeyPressed)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setMinimumHeight(220)
        self.table.setMaximumHeight(460)
        hh = self.table.horizontalHeader()
        for c in (0, 1, 2, 3, 4, 5, 6, 7):
            hh.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.Stretch)
        self._rows: Dict[int, int] = {}
        self._group_items: List[QTableWidgetItem] = []
        self._perm_items: List[QTableWidgetItem] = []
        for ri, (rid, name, grp, unit, _dec) in enumerate(MIO.PARAM_DEFS):
            self._rows[rid] = ri
            for c in range(len(_COLS)):
                it = QTableWidgetItem("")
                it.setTextAlignment(Qt.AlignCenter if c in (0, 1, 5, 6, 7)
                                    else Qt.AlignLeft | Qt.AlignVCenter)
                self.table.setItem(ri, c, it)
            rid_it = self.table.item(ri, 0)
            grp_it = self.table.item(ri, 1)
            name_it = self.table.item(ri, 2)
            perm_it = self.table.item(ri, 7)
            self._group_items.append(grp_it)
            self._perm_items.append(perm_it)
            rid_it.setText(str(rid))
            rid_it.setFlags(Qt.ItemIsEnabled)
            name_it.setText(name)
            name_it.setFlags(Qt.ItemIsEnabled)
            grp_it.setFlags(Qt.ItemIsEnabled)
            perm_it.setFlags(Qt.ItemIsEnabled)
        self.table.itemChanged.connect(self._on_item_changed)

        g_read = group(
            "电机主参数（0x5E/0x5F/0x60）",
            row(TrLabel("关节"), self.joint_cb, self.btn_read,
                self.btn_read_all, self.btn_write),
            self.table,
            self.lbl_unsaved,
            row(TrLabel("保存轴"), *self.save_cbs),
            row(self.btn_save, self.btn_align),
            self.status,
            note("读取是电机 RAM 当前值；写入 0x5F 只改 RAM（固件 0x55 写 + 0x33 回读），"
                 "保存 0x60 才会写入电机 Flash。修改 PMAX/VMAX/TMAX 后需与固件 caps 一致，"
                 "否则使能前校验会报 0x09。"),
            note("0xAA 会保存电机全部 RAM 参数并触发电机自复位约 1.5s；"
                 "期间请勿使能。未保存前断电，修改会丢失。"),
            hint("只写有变化的项；高级保护参数写入前会二次确认。"),
            hint("读写/保存须在失能态；使能中固件会拒绝（0x04/0x03）。"),
        )
        g_pt = group(
            "达妙上位机直通模式（0x62）",
            row(self.btn_pt_on, self.btn_pt_off),
            self.pt_status,
            note("开启后固件把第二个串口（/dev/ttyACM1）交给达妙上位机 DM Tool（CAN 模式）；"
                 "主串口保持在线，可随时 [关闭直通]。"),
            note("开启要求：未使能、非急停锁存，且没有保存/标零/参数/检查/擦写或 gs_usb 占用；"
                 "关闭无条件成功。"),
            note("直通标志仅在 RAM，复位/重上电、失能/急停/复位命令都会退出透传；"
                 "退出后下次使能会重新校验电机参数。"),
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.addWidget(g_read)
        lay.addWidget(g_pt)
        lay.addStretch(1)
        self._render_labels()
        self._update_unsaved_label()
        self._render_pt_status()
        self._refresh()

    def _init_static_items(self):
        for j in range(NJOINTS):
            self.joint_cb.addItem(f"J{j + 1}")
        for j in range(NJOINTS):
            cb = QCheckBox(f"J{j + 1}")
            self.save_cbs.append(cb)

    # ---------------- 外部注入 ----------------
    def set_log(self, fn):
        self._log = fn

    def set_submit(self, fn):
        self._submit = fn
        self._busy = False
        self._refresh()

    def set_online(self, onl: bool):
        onl = bool(onl)
        changed = onl != self._online
        self._online = onl
        if changed:
            self._snap.clear()
            self._caps = None
            self._unsaved = {j: set() for j in range(NJOINTS)}
            self._cooldown = False
            self._cd_timer.stop()
            self._render_joint(self._cur_joint())
        if not self._online:
            self._busy = False
            self._status_src = "未连接 — 连接后可读写电机参数"
            self._status_fmt = {}
            self._pt_state = None
            self._set_pt_status("直通状态：未知（未连接）", color="#b0b0b0")
        else:
            self._status_src = "已连接 — 先读取当前轴参数再修改/写入"
            self._status_fmt = {}
            self._pt_state = None
            self._set_pt_status("直通状态：未知（连接后未操作；复位/重上电会自动关闭）",
                                color="#b0b0b0")
        self._render_status()
        self._refresh()

    def set_busy(self, busy: bool):
        self._busy = bool(busy)
        self._refresh()

    def retranslate(self):
        tr_header(self.table, list(_COLS))
        self._render_labels()
        self._update_unsaved_label()
        self._render_status()
        self._render_pt_status()

    # ---------------- 内部 ----------------
    def _log_line(self, s: str):
        self._log(s)

    def _render_status(self):
        self.status.setText(i18n.tr(self._status_src, **self._status_fmt))

    def _set_status(self, source: str, color: Optional[str] = None, **fmt):
        self._status_src = source
        self._status_fmt = dict(fmt)
        self._render_status()
        if color:
            self.status.setStyleSheet(f"color:{color};")

    def _render_pt_status(self):
        self.pt_status.setText(i18n.tr(self._pt_status_src, **self._pt_status_fmt))

    def _set_pt_status(self, source: str, color: Optional[str] = None, **fmt):
        self._pt_status_src = source
        self._pt_status_fmt = dict(fmt)
        self._render_pt_status()
        if color:
            self.pt_status.setStyleSheet(f"color:{color};")

    def _pt_err_text(self, code: Optional[int]) -> str:
        if code is None:
            return i18n.tr("超时/无应答")
        table = {
            0: "固件不支持直通模式（0x62），请升级到 1.20.0+",
            1: "载荷长度错误",
            2: "参数非法",
            3: "忙：保存/标零/参数/检查/擦写进行中，或 gs_usb 正占用",
            4: "须先失能（使能中不能开启直通）",
            5: "急停锁存中，须先复位",
        }
        return i18n.tr(table.get(int(code), f"code 0x{int(code):02X}"))

    def _perm_text(self, rid: int) -> str:
        if rid in MIO.MAP_RIDS:
            return i18n.tr("可写")
        if rid in (9, 10):
            return i18n.tr("固件管理")
        if rid in (0, 1, 2, 3, 29):
            return i18n.tr("高级可写")
        if rid in MIO.WRITABLE_RIDS:
            return i18n.tr("可写")
        return i18n.tr("只读")

    def _render_labels(self):
        for ri, (rid, _name, grp, unit, _dec) in enumerate(MIO.PARAM_DEFS):
            self._group_items[ri].setText(i18n.tr(_GROUP_TEXT.get(grp, grp)))
            self._perm_items[ri].setText(self._perm_text(rid))
            self.table.item(ri, 6).setText(unit)

    def _cur_joint(self) -> int:
        return max(0, int(self.joint_cb.currentIndex()))

    def _refresh(self):
        can = (self._online and not self._busy and not self._cooldown
               and self._submit is not None)
        self.btn_read.setEnabled(can)
        self.btn_read_all.setEnabled(can)
        has_snap = self._cur_joint() in self._snap
        self.btn_write.setEnabled(can and has_snap)
        self.btn_save.setEnabled(can and bool(self._snap))
        self.btn_align.setEnabled(can and has_snap and self._caps is not None)
        self.btn_pt_on.setEnabled(can)
        self.btn_pt_off.setEnabled(can)
        self.joint_cb.setEnabled(not self._busy and not self._cooldown)
        for cb in self.save_cbs:
            cb.setEnabled(not self._busy and not self._cooldown)

    def _update_unsaved_label(self):
        parts = []
        for j in range(NJOINTS):
            if self._unsaved.get(j):
                names = [MIO.PARAM_BY_RID[r][1] for r in sorted(self._unsaved[j]) if r in MIO.PARAM_BY_RID]
                parts.append(f"J{j + 1}: {', '.join(names)}")
        txt = "; ".join(parts) if parts else i18n.tr("无")
        self.lbl_unsaved.setText(i18n.tr("未保存: {rids}", rids=txt))

    def _render_joint(self, j: int):
        self.table.blockSignals(True)
        snap = self._snap.get(j)
        for ri, (rid, _name, _grp, _unit, _dec) in enumerate(MIO.PARAM_DEFS):
            cur_it = self.table.item(ri, 3)
            in_it = self.table.item(ri, 4)
            tgt_it = self.table.item(ri, 5)
            writable = rid in MIO.WRITABLE_RIDS and snap is not None
            rec = snap.get(rid) if snap is not None else None
            if rec is None:
                cur_it.setText("—")
                in_it.setText("—")
                in_it.setFlags(Qt.ItemIsEnabled)
                in_it.setBackground(QColor("#f2f4f6"))
            else:
                val = rec.get("value")
                cur_it.setText(_fmt(rid, val))
                if rid in MIO.WRITABLE_RIDS:
                    in_it.setText("—" if val is None else _fmt(rid, val))
                    in_it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsEditable
                                   if writable else Qt.ItemIsEnabled)
                    in_it.setBackground(QColor("#ffffff"))
                else:
                    in_it.setText("—")
                    in_it.setFlags(Qt.ItemIsEnabled)
                    in_it.setBackground(QColor("#f2f4f6"))
            cur_it.setFlags(Qt.ItemIsEnabled)
            tgt = MIO.param_expected_value(rid, self._caps, j)
            tgt_it.setText("—" if tgt is None else _fmt(rid, tgt))
            tgt_it.setFlags(Qt.ItemIsEnabled)
            if rid in MIO.WRITABLE_RIDS and snap is not None:
                if rid in self._unsaved.get(j, set()):
                    in_it.setBackground(QColor("#fff3bf"))
                elif rid in MIO.MAP_RIDS and tgt is not None and rec is not None \
                        and rec.get("value") is not None \
                        and abs(float(rec["value"]) - float(tgt)) > 1e-4 * max(1.0, abs(float(tgt))):
                    tgt_it.setBackground(QColor("#ffd6d6"))
                else:
                    tgt_it.setData(Qt.BackgroundRole, None)
            else:
                tgt_it.setData(Qt.BackgroundRole, None)
            if rec is None:
                cur_it.setBackground(QColor("#f2f4f6"))
            else:
                cur_it.setBackground(QColor("#ffffff"))
        self.table.blockSignals(False)
        self._update_unsaved_label()
        self._refresh()

    def _on_joint_changed(self, _idx: int):
        self._render_joint(self._cur_joint())

    def _on_item_changed(self, _item):
        # 编辑输入值时不改快照；仅刷新未保存显示（实际写入前仍按当前值比对）
        self._update_unsaved_label()

    def _parse_changed(self, j: int) -> Tuple[Optional[List[Tuple[int, float]]], Optional[str]]:
        snap = self._snap.get(j)
        if snap is None:
            return None, i18n.tr("尚未读取当前轴参数")
        out: List[Tuple[int, float]] = []
        bad = False
        for ri, (rid, _name, _grp, _unit, _dec) in enumerate(MIO.PARAM_DEFS):
            if rid not in MIO.WRITABLE_RIDS:
                continue
            it = self.table.item(ri, 4)
            txt = (it.text() or "").strip()
            cur = snap.get(rid, {}).get("value")
            if txt == "—" and cur is None:
                continue
            if txt in ("", "—"):
                it.setBackground(QColor("#ffd6d6"))
                bad = True
                continue
            try:
                v = float(txt)
            except ValueError:
                it.setBackground(QColor("#ffd6d6"))
                bad = True
                continue
            changed = cur is None or abs(float(v) - float(cur)) > 1e-6 * max(1.0, abs(float(cur)))
            if not changed:
                it.setToolTip("")
                continue
            err = MIO.validate_param_value(rid, v)
            if err is not None:
                it.setBackground(QColor("#ffd6d6"))
                it.setToolTip(f"{MIO.PARAM_BY_RID[rid][1]}: {err}")
                bad = True
                continue
            it.setToolTip("")
            out.append((rid, v))
        if bad:
            return None, i18n.tr("有非法输入（标红），未发送任何帧")
        return out, None

    def _on_read_current(self):
        self._start_read([self._cur_joint()])

    def _on_read_all(self):
        self._start_read(list(range(NJOINTS)))

    def _start_read(self, joints: List[int]):
        if self._submit is None or not self._online:
            return
        self._busy = True
        self._set_status("读取中…")
        self._refresh()

        def worker(arm):
            caps = None
            try:
                caps = MIO.read_motor_caps(arm)
            except Exception as e:  # noqa: BLE001 - 老固件返回 ERR cmd,0x00
                if int(getattr(e, "code", -1)) == 0:
                    caps = None
                else:
                    raise
            out = {}
            for j in joints:
                try:
                    out[j] = MIO.read_motor_params(arm, j)["params"]
                except Exception as e:  # noqa: BLE001
                    code = int(getattr(e, "code", -1))
                    if code == 0:
                        raise RuntimeError(i18n.tr(
                            "固件不支持电机参数读写命令（0x5E~0x60）；请升级固件"))
                    if code == 5:
                        raise RuntimeError(i18n.tr(
                            "读取电机参数失败：无应答或被安全事件中止（0x05）"))
                    raise
            return caps, out

        self._submit(i18n.tr("读取电机参数"), worker, lambda res: self._on_read_done(res, joints))

    def _on_read_done(self, res, joints: List[int]):
        self._busy = False
        if res is None or not res.ok:
            err = getattr(res, "text", i18n.tr("未执行"))
            self._set_status("读取失败: {err}", color="#ff6b6b", err=err)
            self._log_line(i18n.tr("[ERR] 读取电机参数: {err}", err=err))
            self._refresh()
            return
        caps, out = res.value
        self._caps = caps
        for j, params in out.items():
            self._snap[j] = params
        if len(joints) == 1:
            j = joints[0]
            self.save_cbs[j].setChecked(True)
            self._render_joint(j)
            self._set_status("已读取 J{axis}（37 项 RAM 值）", color="#61afef", axis=j + 1)
        else:
            for j in joints:
                self.save_cbs[j].setChecked(True)
            self._render_joint(self._cur_joint())
            self._set_status("已读取 {n} 个轴（37 项 RAM 值）", color="#61afef", n=len(joints))
        self._log_line(i18n.tr("[OK] 读取电机参数: {n} 个轴", n=len(joints)))
        self._refresh()

    def _on_write(self):
        if self._submit is None or not self._online:
            return
        j = self._cur_joint()
        changed, err = self._parse_changed(j)
        if changed is None:
            self._set_status(err or "", color="#ff6b6b")
            return
        if not changed:
            self._set_status("没有可写的改动（先读取当前轴，再修改输入值）", color="#ffb454")
            return
        adv = [rid for rid, _v in changed if rid in (0, 1, 2, 3, 29)]
        if adv:
            names = ", ".join(MIO.PARAM_BY_RID[r][1] for r in adv)
            ans = QMessageBox.question(
                self, i18n.tr("确认写入"),
                i18n.tr("将写入高级保护/电气参数：{names}\n确认继续？", names=names))
            if ans != QMessageBox.Yes:
                return
        self._busy = True
        self._set_status("正在写入 {n} 项…", n=len(changed))
        self._refresh()

        def worker(arm):
            results = []
            for rid, v in changed:
                try:
                    MIO.write_motor_param(arm, j, rid, v)
                    results.append((rid, v, True, None))
                except Exception as e:  # noqa: BLE001
                    code = getattr(e, "code", None)
                    results.append((rid, v, False, code if code is not None else str(e)))
            return results

        self._submit(i18n.tr("写入电机参数"), worker,
                     lambda res: self._on_write_done(res, j))

    def _on_write_done(self, res, j: int):
        self._busy = False
        if res is None or not res.ok:
            err = getattr(res, "text", i18n.tr("未执行"))
            self._set_status("写入失败: {err}", color="#ff6b6b", err=err)
            self._log_line(i18n.tr("[ERR] 写入电机参数: {err}", err=err))
            self._refresh()
            return
        results = res.value or []
        ok_n = 0
        bad = []
        failed_texts = {}
        snap = self._snap.setdefault(j, {})
        for rid, v, ok, info in results:
            if not ok and rid in self._rows:
                failed_texts[rid] = self.table.item(self._rows[rid], 4).text()
            if ok:
                ok_n += 1
                old = snap.get(rid, {"rid": rid, "flags": MIO.PARAM_F_WRITE, "raw": 0})
                import struct
                old = dict(old)
                old["value"] = v
                old["raw"] = struct.unpack("<I", struct.pack("<f", float(v)))[0]
                old["flags"] = int(old.get("flags", MIO.PARAM_F_WRITE)) & ~MIO.PARAM_F_UNAVAIL
                snap[rid] = old
                self._unsaved.setdefault(j, set()).add(rid)
            else:
                bad.append((rid, info))
        self._render_joint(j)
        for rid, txt in failed_texts.items():
            it = self.table.item(self._rows[rid], 4)
            it.setText(txt)
            it.setBackground(QColor("#ffd6d6"))
        if bad:
            txt = ", ".join(f"{MIO.PARAM_BY_RID.get(rid, (rid, str(rid)))[1]}:{_err_text(info)}"
                            for rid, info in bad)
            self._set_status("部分失败: {txt}", color="#ff6b6b", txt=txt)
            self._log_line(i18n.tr("[ERR] 写入电机参数失败: {txt}", txt=txt))
        else:
            self._set_status("写入完成：成功 {ok} 项（RAM 未保存）", color="#98c379", ok=ok_n)
            self._log_line(i18n.tr("[OK] 写入电机参数: {n} 项（RAM）", n=ok_n))
        self._refresh()

    def _selected_save_mask(self) -> int:
        mask = 0
        for j, cb in enumerate(self.save_cbs):
            if cb.isChecked():
                mask |= 1 << j
        return mask

    def _start_cooldown(self):
        self._cooldown = True
        self._cd_timer.start(1600)
        self._refresh()

    def _end_cooldown(self):
        self._cooldown = False
        self._refresh()

    def _on_save(self):
        if self._submit is None or not self._online:
            return
        mask = self._selected_save_mask()
        if mask == 0:
            self._set_status("请至少勾选一个保存轴", color="#ffb454")
            return
        ans = QMessageBox.question(
            self, i18n.tr("确认保存"),
            i18n.tr("0xAA 将保存所选轴的全部电机 RAM 参数，并触发电机自复位约 1.5s。\n"
                    "期间请勿使能。确认保存？"))
        if ans != QMessageBox.Yes:
            return
        self._busy = True
        self._set_status("正在保存电机参数…")
        self._refresh()
        self._submit(i18n.tr("保存电机参数到 Flash"),
                     lambda arm: MIO.save_motor_params(arm, mask),
                     lambda res: self._on_save_done(res, mask))

    def _on_save_done(self, res, mask: int):
        self._busy = False
        if res is None or not res.ok:
            err = getattr(res, "text", i18n.tr("未执行"))
            self._set_status("保存失败: {err}", color="#ff6b6b", err=err)
            self._log_line(i18n.tr("[ERR] 保存电机参数: {err}", err=err))
            self._refresh()
            return
        for j in range(NJOINTS):
            if mask & (1 << j):
                self._unsaved[j] = set()
        self._render_joint(self._cur_joint())
        self._set_status("已保存电机 Flash（mask=0x{mask:02X}）；电机自复位约 1.5s，之后可重新读取",
                         color="#98c379", mask=mask)
        self._log_line(i18n.tr("[OK] 保存电机参数: mask=0x{mask:02X}", mask=mask))
        self._start_cooldown()

    def _on_align(self):
        if self._submit is None or not self._online:
            return
        j = self._cur_joint()
        snap = self._snap.get(j)
        if snap is None or self._caps is None:
            self._set_status("请先读取当前轴参数与固件 caps", color="#ffb454")
            return
        writes: List[Tuple[int, float]] = []
        for rid in MIO.MAP_RIDS:
            exp = MIO.param_expected_value(rid, self._caps, j)
            if exp is None:
                continue
            cur = snap.get(rid, {}).get("value")
            if cur is None or abs(float(cur) - float(exp)) > 1e-4 * max(1.0, abs(float(exp))):
                writes.append((rid, float(exp)))
        if not writes:
            self._set_status("没有需要按 caps 对齐的 PMAX/VMAX/TMAX", color="#61afef")
            return
        lines = "\n".join(f"{MIO.PARAM_BY_RID[r][1]} -> {v:.6g}" for r, v in writes)
        ans = QMessageBox.question(
            self, i18n.tr("确认对齐"),
            i18n.tr("将按当前固件 caps 写入以下参数并保存到电机 Flash（0x60）：\n"
                    "{lines}\n\n0xAA 会保存全部 RAM 参数并自复位约 1.5s，确认继续？",
                    lines=lines))
        if ans != QMessageBox.Yes:
            return
        self._busy = True
        self._set_status("正在按 caps 对齐…")
        self._refresh()

        def worker(arm):
            results = []
            for rid, v in writes:
                try:
                    MIO.write_motor_param(arm, j, rid, v)
                    results.append((rid, v, True, None))
                except Exception as e:  # noqa: BLE001
                    code = getattr(e, "code", None)
                    results.append((rid, v, False, code if code is not None else str(e)))
            ok_all = all(ok for _r, _v, ok, _i in results)
            saved = False
            if ok_all:
                MIO.save_motor_params(arm, 1 << j)
                saved = True
            return results, saved

        self._submit(i18n.tr("按 caps 对齐电机参数"), worker,
                     lambda res: self._on_align_done(res, j))

    def _on_align_done(self, res, j: int):
        self._busy = False
        if res is None or not res.ok:
            err = getattr(res, "text", i18n.tr("未执行"))
            self._set_status("对齐失败: {err}", color="#ff6b6b", err=err)
            self._log_line(i18n.tr("[ERR] 按 caps 对齐电机参数: {err}", err=err))
            self._refresh()
            return
        results, saved = res.value
        snap = self._snap.setdefault(j, {})
        ok_n = 0
        bad = []
        for rid, v, ok, info in results:
            if ok:
                ok_n += 1
                import struct
                old = dict(snap.get(rid, {"rid": rid, "flags": MIO.PARAM_F_WRITE, "raw": 0}))
                old["value"] = v
                old["raw"] = struct.unpack("<I", struct.pack("<f", float(v)))[0]
                old["flags"] = int(old.get("flags", MIO.PARAM_F_WRITE)) & ~MIO.PARAM_F_UNAVAIL
                snap[rid] = old
                if not saved:
                    self._unsaved.setdefault(j, set()).add(rid)
            else:
                bad.append((rid, info))
        if saved:
            self._unsaved[j] = set()
        self._render_joint(j)
        if bad:
            txt = ", ".join(f"{MIO.PARAM_BY_RID.get(rid, (rid, str(rid)))[1]}:{_err_text(info)}"
                            for rid, info in bad)
            self._set_status("部分失败: {txt}", color="#ff6b6b", txt=txt)
        elif saved:
            self._set_status("已对齐并保存 {n} 项（caps 目标）；电机自复位约 1.5s",
                             color="#98c379", n=ok_n)
        else:
            self._set_status("已写入 {n} 项（未保存）", color="#98c379", n=ok_n)
        if saved:
            self._start_cooldown()
        else:
            self._refresh()

    def _on_passthrough(self, on: bool):
        if self._submit is None or not self._online:
            return
        self._busy = True
        self._set_pt_status("正在开启直通…" if on else "正在关闭直通…",
                            color="#b0b0b0")
        self._refresh()
        self._submit(i18n.tr("开启直通模式") if on else i18n.tr("关闭直通模式"),
                     lambda arm: MIO.set_can_passthrough(arm, on),
                     lambda res: self._on_passthrough_done(res, on))

    def _on_passthrough_done(self, res, on: bool):
        self._busy = False
        if res is None or not res.ok:
            err_obj = getattr(res, "error", None)
            code = getattr(err_obj, "code", None)
            if code is not None:
                detail = self._pt_err_text(int(code))
            else:
                detail = getattr(res, "text", i18n.tr("未执行"))
            if on:
                self._set_pt_status("开启直通失败: {err}", color="#ff6b6b", err=detail)
            else:
                self._set_pt_status("关闭直通失败: {err}", color="#ff6b6b", err=detail)
            self._log_line(i18n.tr("[ERR] {text}",
                                   text=i18n.tr("开启直通失败: {err}" if on else
                                                "关闭直通失败: {err}", err=detail)))
            self._refresh()
            return
        self._pt_state = bool(on)
        if on:
            self._set_pt_status(
                "直通已开启：在达妙上位机打开第二个串口（CAN 模式）；"
                "主串口可随时关闭（失能/急停/复位也会退出）",
                color="#61afef")
            self._log_line(i18n.tr("[OK] 直通模式已开启（0x62 0x01）"))
        else:
            self._set_pt_status("直通已关闭", color="#98c379")
            self._log_line(i18n.tr("[OK] 直通模式已关闭（0x62 0x00）"))
        self._refresh()
