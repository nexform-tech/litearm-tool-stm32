"""碰撞检测页 —— 固件接触保护（0x16~0x1C）的配置、标定与状态监视。

固件协议（litearm-stm32 1.18.0）：
  0x16 写阈值/标定参数（120B, RAM-only）
  0x17 启动静止标定（约 2s，锁存期间拒绝）
  0x18 清除锁存（使能态下重新标定）
  0x19 读状态（RSP_CONTACT_STATE 0x5C, 64B）
  0x1A 写响应模式/灵敏度/静止检测/自动解除（5B）
  0x1B 读模式（RSP_CONTACT_MODE 0x52, 64B，含生效阈值）
  0x1C 恢复碰撞前暂停的有限轨迹（需运动解锁与先 0x18 清除并标定到 ARMED）

说明：固件没有 0x16 配置回读。读取 0x1B 只能回填模式层与生效阈值；死区、
ko、leak 等参数按本页控件当前值随 0x16 整体下发（RAM-only，重启恢复默认关闭）。
"""
from __future__ import annotations

import math
import time
from typing import List, Optional

from PyQt5.QtCore import QTimer, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (QComboBox, QDoubleSpinBox, QGridLayout,
                             QHeaderView, QLabel, QMessageBox, QSpinBox,
                             QTableWidget, QTableWidgetItem, QVBoxLayout,
                             QWidget)

from litetool import contact_io as C
from litetool import i18n
from litetool.gui.i18n_ui import (TrButton, TrCheckBox, TrLabel, tr_header,
                                  tr_items, tr_tooltip)
from litetool.gui.pages.common import group, hint, note, row

_PHASE_SRC = {
    C.PHASE_DISABLED: "未启用",
    C.PHASE_NEEDS_CALIBRATION: "需要标定",
    C.PHASE_CALIBRATING: "标定中",
    C.PHASE_ARMED: "已武装（监测中）",
    C.PHASE_LATCHED_HOLD: "碰撞锁存（柔顺持位）",
    C.PHASE_LATCHED_HARD: "硬阈值锁存（柔顺持位）",
}
_RESPONSE_SRC = {
    C.RESPONSE_HOLD: "锁存柔顺持位 (hold)",
    C.RESPONSE_WARN: "仅告警 (warn)",
    C.RESPONSE_HARD_ONLY: "仅硬阈值 (hard-only)",
}


class ContactPage(QWidget):
    """碰撞检测：状态监视 + 模式/阈值配置 + 标定/清除/恢复。"""

    sig_read_done = pyqtSignal(object)
    sig_action_done = pyqtSignal(object)
    resume_req = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._submit = None
        self._log = lambda *_a, **_k: None
        self._online = False
        self._active = False
        self._armed = False
        self._fault_blocked = False
        self._busy = False
        self._ext_busy = False
        self._st = None
        self._state: Optional[C.ContactState] = None
        self._mode: Optional[C.ContactMode] = None
        self._last_latched = False
        self._poll_inflight = False
        self._poll_n = 0
        self._last_poll_err = None
        self._last_action_what = ""
        self._last_action_kind = ""
        self._pending_mode = None
        self._recover_pending = False
        self._recover_deadline = 0.0
        self._recover_armed_ticks = 0
        self._status_src = ("未连接 — 连接后可用", None)

        # ---------------- 状态 ----------------
        self.status = QLabel(i18n.tr("未连接 — 连接后可用"))
        self.status.setStyleSheet("color:#61afef;")
        self.status.setWordWrap(True)
        self.hint_lbl = hint("")
        self.hint_lbl.setVisible(False)

        self.lbl_phase = QLabel(i18n.tr("阶段：{phase}", phase=i18n.tr("—")))
        self.lbl_phase.setStyleSheet("font-size:14px;font-weight:bold;color:#c8c8c8;")
        self.lbl_detail = QLabel("—")
        self.lbl_detail.setStyleSheet("color:#b0b0b0;")
        self.lbl_detail.setWordWrap(True)
        self.lbl_mode = QLabel(i18n.tr("模式：—"))
        self.lbl_mode.setStyleSheet("color:#b0b0b0;")
        self.lbl_mode.setWordWrap(True)
        self.lbl_frame = QLabel(i18n.tr("状态帧接触标志：—"))
        self.lbl_frame.setStyleSheet("color:#b0b0b0;")

        self.btn_read = TrButton("读取状态与模式（0x19/0x1B）")
        self.btn_read.setMinimumHeight(32)
        tr_tooltip(self.btn_read, "读取接触状态 0x19 与模式/生效阈值 0x1B（只读查询）")
        self.btn_read.clicked.connect(self._on_read_all)

        self.btn_live = TrButton("实时刷新（4Hz）")
        self.btn_live.setCheckable(True)
        self.btn_live.setChecked(True)
        self.btn_live.setMinimumHeight(32)
        tr_tooltip(
            self.btn_live,
            "开启后每 250 ms 查询一次 0x19 接触状态（约每 1 s 顺带读一次 0x1B 模式）；\n"
            "只读查询。离开本页或断开连接后自动停止。")
        self.btn_live.toggled.connect(self._on_live_toggled)

        self.tbl = QTableWidget(C.NJOINTS, 6)
        tr_header(self.tbl, ["关节", "生效阈值(Nm)", "硬阈值(Nm)",
                             "残差(Nm)", "峰值(Nm)", "触发"])
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl.setSelectionMode(QTableWidget.NoSelection)
        hh = self.tbl.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        for col in range(1, 6):
            hh.setSectionResizeMode(col, QHeaderView.Stretch)
        self.tbl.setMinimumHeight(240)

        g_state = group(
            "状态与接触残差",
            row(self.btn_read, self.btn_live),
            row(self.lbl_phase),
            row(self.lbl_detail),
            row(self.lbl_mode),
            row(self.lbl_frame),
            self.tbl,
            note("使能碰撞保护后：普通阈值触发柔顺锁存（保持使能，不切断动力）；"
                 "硬阈值或保持位移窗升级为硬锁存。响应模式与灵敏度由下方 0x1A 单独设置。"),
        )

        # ---------------- 模式 ----------------
        self.cmb_response = QComboBox()
        tr_items(self.cmb_response, [
            (_RESPONSE_SRC[C.RESPONSE_HOLD], C.RESPONSE_HOLD),
            (_RESPONSE_SRC[C.RESPONSE_WARN], C.RESPONSE_WARN),
            (_RESPONSE_SRC[C.RESPONSE_HARD_ONLY], C.RESPONSE_HARD_ONLY),
        ])
        self.cmb_response.setMinimumWidth(190)
        self.spn_level = QSpinBox()
        self.spn_level.setRange(0, 8)
        self.spn_level.setValue(6)
        tr_tooltip(
            self.spn_level,
            "灵敏度：0=关闭，1~5 更迟钝，6=标定基线，7~8 略灵敏（会限制 MoveJ 速度）")
        self.chk_static = TrCheckBox("静止状态也检测")
        self.chk_static.setChecked(True)
        self.chk_auto_clear = TrCheckBox("安静后自动解除")
        self.spn_auto_ms = QSpinBox()
        self.spn_auto_ms.setRange(100, 60000)
        self.spn_auto_ms.setSingleStep(50)
        self.spn_auto_ms.setValue(300)
        self.spn_auto_ms.setSuffix(" ms")
        self.chk_auto_clear.toggled.connect(
            lambda on: self.spn_auto_ms.setEnabled(bool(on)))
        self.spn_auto_ms.setEnabled(False)
        self.btn_apply_mode = TrButton("下发模式（0x1A）")
        self.btn_apply_mode.setMinimumHeight(32)
        tr_tooltip(
            self.btn_apply_mode,
            "写 0x1A：响应模式/灵敏度/静止检测/自动解除（RAM-only）。\n"
            "锁存期间固件会拒绝（须先 0x18 清除）。")
        self.btn_apply_mode.clicked.connect(self._on_apply_mode)

        g_mode = group(
            "接触保护模式（0x1A 写 / 0x1B 读）",
            row(TrLabel("响应模式"), self.cmb_response, TrLabel("灵敏度 level"),
                self.spn_level),
            row(self.chk_static, self.chk_auto_clear, TrLabel("自动解除时间"),
                self.spn_auto_ms),
            row(self.btn_apply_mode),
            note("灵敏度 level：0=关闭，6=标定基线，7~8 略灵敏（会限制 MoveJ 速度）；"
                 "更改模式不重新标定。"),
        )

        # ---------------- 阈值配置 ----------------
        self.chk_enabled = TrCheckBox("启用碰撞保护")
        self.spn_min_joints = QSpinBox()
        self.spn_min_joints.setRange(1, C.NJOINTS)
        self.spn_min_joints.setValue(C.DEFAULT_MIN_JOINTS)
        self.spn_debounce = QSpinBox()
        self.spn_debounce.setRange(1, 50)
        self.spn_debounce.setValue(C.DEFAULT_DEBOUNCE)
        self.spn_hard_debounce = QSpinBox()
        self.spn_hard_debounce.setRange(1, 50)
        self.spn_hard_debounce.setValue(C.DEFAULT_HARD_DEBOUNCE)
        self.spn_leak = self._dspin(0.0, 100.0, C.DEFAULT_LEAK, 2, 0.1)
        self.spn_ko = self._dspin(0.1, 1000.0, C.DEFAULT_KO[0], 1, 1.0)

        grid = QGridLayout()
        for col, text in enumerate(["关节", "死区(Nm)", "软阈值(Nm)", "硬阈值(Nm)"]):
            grid.addWidget(TrLabel(text), 0, col)
        self._dead_spins: List[QDoubleSpinBox] = []
        self._th_spins: List[QDoubleSpinBox] = []
        self._hard_spins: List[QDoubleSpinBox] = []
        for j in range(C.NJOINTS):
            grid.addWidget(QLabel(f"J{j + 1}"), j + 1, 0)
            d = self._dspin(0.0, 1000.0, C.DEFAULT_DEADBAND[j], 4, 0.01)
            t = self._dspin(0.0, 1000.0, C.DEFAULT_THRESHOLD[j], 4, 0.01)
            h = self._dspin(0.0, 1000.0, C.DEFAULT_HARD_THRESHOLD[j], 4, 0.01)
            grid.addWidget(d, j + 1, 1)
            grid.addWidget(t, j + 1, 2)
            grid.addWidget(h, j + 1, 3)
            self._dead_spins.append(d)
            self._th_spins.append(t)
            self._hard_spins.append(h)

        self.btn_defaults = TrButton("恢复默认阈值（仅控件）")
        self.btn_defaults.setMinimumHeight(32)
        self.btn_defaults.clicked.connect(self._on_reset_defaults)
        self.btn_apply_cfg = TrButton("下发阈值配置（0x16）")
        self.btn_apply_cfg.setMinimumHeight(32)
        tr_tooltip(
            self.btn_apply_cfg,
            "写 0x16 阈值/标定参数（120B, RAM-only）。\n"
            "不修改模式层 response/level/static/auto_clear；\n"
            "使能态下发 enabled=1 会冻结当前运动并做约 2s 静止标定。")
        self.btn_apply_cfg.clicked.connect(self._on_apply_cfg)

        g_cfg = group(
            "阈值与标定参数（0x16，RAM-only）",
            row(self.chk_enabled, TrLabel("最小触发关节数"), self.spn_min_joints,
                TrLabel("去抖拍数（10ms/拍）"), self.spn_debounce,
                TrLabel("硬阈值去抖拍数"), self.spn_hard_debounce),
            row(TrLabel("泄漏系数 leak"), self.spn_leak,
                TrLabel("观测器增益 ko（全部关节）"), self.spn_ko),
            grid,
            row(self.btn_defaults, self.btn_apply_cfg),
            note("固件不提供 0x16 配置回读：读取 0x1B 只能回填模式层与生效阈值"
                 "（按 level 反算）；死区/ko/leak 按本页数值随 0x16 整体下发。"
                 "配置仅保存在 RAM，重启恢复默认关闭。"),
        )

        # ---------------- 操作 ----------------
        self.btn_recover = TrButton("解除锁存并自动恢复（0x18→标定→0x1C）")
        self.btn_recover.setMinimumHeight(34)
        tr_tooltip(
            self.btn_recover,
            "一键恢复：清除碰撞锁存 0x18 → 等待约 2 s 静止标定 → 自动以 ≤25% 速度\n"
            "从当前实测位置恢复碰撞前目标 0x1C。需要顶栏运动解锁；\n"
            "硬接触后固件已销毁恢复目标，此时请用 [清除锁存并重标定]。")
        self.btn_recover.clicked.connect(self._on_recover)
        self.btn_calibrate = TrButton("启动标定（0x17）")
        self.btn_calibrate.setMinimumHeight(34)
        tr_tooltip(
            self.btn_calibrate,
            "写 0x17：启动约 2 s 静止偏置标定；期间占用运动持位。\n"
            "须已使能且先成功下发过 0x16；锁存期间会被固件拒绝（先 0x18）。")
        self.btn_calibrate.clicked.connect(self._on_calibrate)
        self.btn_clear = TrButton("清除锁存并重标定（0x18）")
        self.btn_clear.setMinimumHeight(34)
        tr_tooltip(self.btn_clear,
                   "写 0x18：清除碰撞锁存；使能态下会重新做静止标定。")
        self.btn_clear.clicked.connect(self._on_clear)
        self.btn_resume = TrButton("恢复暂停轨迹（0x1C）")
        self.btn_resume.setMinimumHeight(34)
        tr_tooltip(
            self.btn_resume,
            "写 0x1C：恢复碰撞前保存的有限轨迹（速度 ≤25%，从当前实测位重新规划）。\n"
            "须先 0x18 清除并标定到 ARMED；需要顶栏运动解锁。")
        self.btn_resume.clicked.connect(self.resume_req.emit)

        g_ops = group(
            "操作",
            row(self.btn_recover, self.btn_calibrate, self.btn_clear,
                self.btn_resume),
            note("普通碰撞锁存后优先用 [解除锁存并自动恢复]：清除锁存 → 等待约 2 s "
                 "静止标定 → 自动恢复原轨迹（需顶栏运动解锁且目标仍有效）。"
                 "标定/清除锁存会冻结或占用机械臂，执行前确认工作区无人、外力已移除；"
                 "恢复轨迹会移动机械臂。"),
        )

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.addWidget(self.status)
        lay.addWidget(self.hint_lbl)
        lay.addWidget(g_state)
        lay.addWidget(g_mode)
        lay.addWidget(g_cfg)
        lay.addWidget(g_ops)
        lay.addStretch(1)

        self._timer = QTimer(self)
        self._timer.setInterval(250)
        self._timer.timeout.connect(self._poll_tick)
        self.sig_read_done.connect(self._on_read_done)
        self.sig_action_done.connect(self._on_action_done)
        self._render_state()
        self._render_mode()
        self._render_frame()
        self._refresh()

    @staticmethod
    def _dspin(lo: float, hi: float, val: float, decimals: int,
               step: float) -> QDoubleSpinBox:
        sp = QDoubleSpinBox()
        sp.setRange(lo, hi)
        sp.setDecimals(decimals)
        sp.setSingleStep(step)
        sp.setValue(val)
        sp.setMinimumWidth(92)
        return sp

    # ================= 外部注入 =================
    def set_log(self, fn):
        self._log = fn

    def set_submit(self, fn):
        self._submit = fn
        self._busy = False
        self._poll_inflight = False
        self._refresh()

    def set_online(self, onl: bool):
        if onl != self._online:
            self._online = onl
            if not onl:
                self._state = None
                self._mode = None
                self._busy = False
                self._poll_inflight = False
                self._last_poll_err = None
                self._last_latched = False
                self._pending_mode = None
                self._recover_pending = False
                self._recover_armed_ticks = 0
                self._timer.stop()
                self._render_state()
                self._render_mode()
                self._set_status("离线 — 断开或状态流静默")
            else:
                self._set_status("已连接 — 尚未读取碰撞状态，请点击 [读取状态与模式]")
                if self._active and (self.btn_live.isChecked()
                                     or self._recover_pending):
                    self._timer.start()
            self._refresh()

    def set_busy(self, busy: bool):
        if busy != self._ext_busy:
            self._ext_busy = busy
            self._refresh()

    def set_armed(self, armed: bool):
        self._armed = bool(armed)
        self._refresh()

    def set_fault_blocked(self, blocked: bool):
        if blocked != self._fault_blocked:
            self._fault_blocked = bool(blocked)
            self._refresh()

    def set_active(self, active: bool):
        """主窗口切页通知：只有可见时运行实时轮询。"""
        self._active = bool(active)
        if self._active and self._online and (self.btn_live.isChecked()
                                              or self._recover_pending):
            self._timer.start()
            self._poll_tick()
        else:
            self._timer.stop()
        self._refresh()

    def update_from(self, st):
        self._st = st
        self._render_frame()
        if st is None:
            self.hint_lbl.setVisible(False)
            self._refresh()
            return
        flags = int(getattr(st, "flags", 0) or 0)
        contact_bits = flags & ((1 << 12) | (1 << 13))
        if getattr(st, "mode_name", "") == "EMERGENCY":
            self.hint_lbl.setText(i18n.tr(
                "⚠ 急停锁存中 —— 仅可读取；碰撞配置写入已禁用，先到整机页复位"))
            self.hint_lbl.setVisible(True)
        elif contact_bits:
            self.hint_lbl.setText(i18n.tr(
                "⚠ 状态帧报告接触锁存（flags=0x{flags:04X}）—— "
                "确认外力移除后执行 [清除锁存并重标定]", flags=flags))
            self.hint_lbl.setVisible(True)
        else:
            self.hint_lbl.setVisible(False)
        self._refresh()

    def retranslate(self):
        source, fmt = self._status_src
        self._set_status(source, **(fmt or {}))
        self._render_state()
        self._render_mode()
        self._render_frame()
        self._refresh()

    # ================= 渲染 =================
    def _set_status(self, source: str, **fmt) -> None:
        self._status_src = (source, fmt or None)
        self.status.setText(i18n.tr(source, **fmt))

    def _render_frame(self) -> None:
        st = self._st
        if st is None:
            self.lbl_frame.setText(i18n.tr("状态帧接触标志：—"))
            return
        flags = int(getattr(st, "flags", 0) or 0)
        bits = []
        if flags & (1 << 12):
            bits.append("CONTACT_LATCHED")
        if flags & (1 << 13):
            bits.append("CONTACT_EXCURSION")
        self.lbl_frame.setText(i18n.tr(
            "状态帧接触标志：{bits}",
            bits=", ".join(bits) if bits else i18n.tr("无")))

    def _render_state(self) -> None:
        st = self._state
        mode = self._mode
        if st is None:
            self.lbl_phase.setText(i18n.tr("阶段：{phase}", phase=i18n.tr("—")))
            self.lbl_detail.setText(i18n.tr("尚未读取碰撞状态"))
            self.lbl_phase.setStyleSheet(
                "font-size:14px;font-weight:bold;color:#c8c8c8;")
            for j in range(C.NJOINTS):
                self._set_row(j, "—", "—", "—", "—", False)
            return
        phase_txt = i18n.tr(_PHASE_SRC[st.phase]) if st.phase in _PHASE_SRC else str(st.phase)
        self.lbl_phase.setText(i18n.tr("阶段：{phase}", phase=phase_txt))
        color = "#ff6b6b" if st.latched or st.hard_latched else (
            "#ffd166" if st.phase in (C.PHASE_NEEDS_CALIBRATION,
                                      C.PHASE_CALIBRATING) else "#6fdd8b")
        if st.phase == C.PHASE_DISABLED:
            color = "#8a97a4"
        self.lbl_phase.setStyleSheet(
            f"font-size:14px;font-weight:bold;color:{color};")
        self.lbl_detail.setText(i18n.tr(
            "使能={enabled} 锁存={latched} 硬锁存={hard} 触发轴=0x{mask:04X} "
            "标定样本={samples}/200",
            enabled=bool(st.enabled), latched=bool(st.latched),
            hard=bool(st.hard_latched), mask=int(st.joint_mask),
            samples=int(st.calibration_samples)))
        for j in range(C.NJOINTS):
            th = f"{mode.threshold[j]:.3f}" if mode is not None else "—"
            hard = f"{mode.hard_threshold[j]:.3f}" if mode is not None else "—"
            triggered = bool(int(st.joint_mask) & (1 << j))
            self._set_row(j, th, hard, f"{st.residual[j]:+.4f}",
                          f"{st.peak[j]:.4f}", triggered)

    def _set_row(self, j: int, th: str, hard: str, res: str, peak: str,
                 triggered: bool) -> None:
        vals = [f"J{j + 1}", th, hard, res, peak, "●" if triggered else ""]
        bg = QColor("#4a2222") if triggered else QColor(0, 0, 0, 0)
        for col, text in enumerate(vals):
            item = QTableWidgetItem(text)
            if triggered:
                item.setBackground(bg)
            self.tbl.setItem(j, col, item)

    def _render_mode(self) -> None:
        m = self._mode
        if m is None:
            self.lbl_mode.setText(i18n.tr("模式：—"))
            return
        resp = i18n.tr(_RESPONSE_SRC[m.response]) if m.response in _RESPONSE_SRC else str(m.response)
        self.lbl_mode.setText(i18n.tr(
            "模式：{response} · level={level} · 静止检测={static} · "
            "自动解除={auto}（{ms} ms） · 可恢复={resume}",
            response=resp, level=int(m.level),
            static=i18n.tr("是") if m.static_detect else i18n.tr("否"),
            auto=i18n.tr("是") if m.auto_clear else i18n.tr("否"),
            ms=int(m.auto_clear_ms),
            resume=i18n.tr("是") if m.resume_available else i18n.tr("否")))

    def _apply_state(self, st: C.ContactState) -> None:
        latched = bool(st.latched or st.hard_latched)
        if latched and not self._last_latched:
            self._log(i18n.tr(
                "[WARN] 碰撞锁存：phase={phase} 触发轴=0x{mask:04X}",
                phase=i18n.tr(_PHASE_SRC[st.phase]) if st.phase in _PHASE_SRC else str(st.phase),
                mask=int(st.joint_mask)), category="contact",
                event="contact.latched",
                fields={"phase": int(st.phase), "mask": int(st.joint_mask)})
        self._last_latched = latched
        self._state = st
        self._render_state()
        self._refresh()

    def _apply_mode(self, m: C.ContactMode, *, sync_controls: bool = True) -> None:
        self._mode = m
        if sync_controls:
            self.cmb_response.setCurrentIndex(
                max(0, self.cmb_response.findData(int(m.response))))
            self.spn_level.setValue(int(m.level))
            self.chk_static.setChecked(bool(m.static_detect))
            self.chk_auto_clear.setChecked(bool(m.auto_clear))
            self.spn_auto_ms.setValue(int(m.auto_clear_ms))
            scale = C.level_scale(int(m.level))
            if scale > 0.0:
                for j in range(C.NJOINTS):
                    self._th_spins[j].setValue(float(m.threshold[j]) / scale)
                    self._hard_spins[j].setValue(
                        float(m.hard_threshold[j]) / scale)
        self._render_mode()
        self._render_state()
        self._refresh()

    # ================= 状态与模式读取 =================
    def _can_run(self) -> bool:
        return bool(self._submit is not None and self._online
                    and not self._busy and not self._ext_busy)

    def _pre_op(self, what: str) -> bool:
        if self._submit is None or not self._online:
            self._set_status("未连接")
            return False
        if self._busy:
            self._set_status("忙：前一条操作仍在执行，已忽略 {what}", what=what)
            return False
        if self._ext_busy:
            self._set_status("忙：运动/控制命令在途（MainWindow），已忽略本页操作")
            return False
        return True

    def _start(self, what: str, fn, sig, kind: str = "") -> None:
        if not self._pre_op(what):
            return
        self._busy = True
        self._last_action_what = what
        self._last_action_kind = kind
        self._set_status("执行中：{what} …", what=what)
        self._refresh()
        self._submit(i18n.tr("碰撞检测[{what}]", what=what), fn,
                     lambda res: self._unpack(res, what, sig))

    def _unpack(self, res, what, sig) -> None:
        self._busy = False
        if res is None or not res.ok:
            err = res.error if res is not None else i18n.tr("未执行")
            self._log(i18n.tr("[ERR] 碰撞检测[{what}] 失败：{err}",
                              what=what, err=err), category="contact")
            sig.emit(None)
            self._set_status("失败：{err}", err=err)
            self._refresh()
            return
        sig.emit(res.value if res.value is not None else True)

    def _on_action_done(self, val):
        if val is None:
            self._refresh()
            return
        what = self._last_action_what
        self._log(i18n.tr("[OK] 碰撞检测[{what}] 完成", what=what),
                  category="contact")
        if self._last_action_kind == "mode":
            self._set_status("已下发碰撞模式（0x1A）")
            if self._pending_mode is not None and self._mode is not None:
                response, level, static, auto, ms = self._pending_mode
                self._mode.response = response
                self._mode.level = level
                self._mode.static_detect = static
                self._mode.auto_clear = auto
                self._mode.auto_clear_ms = ms
                cfg = self._collect_config()
                eff_th, eff_hard = C.effective_thresholds(
                    cfg.threshold, cfg.hard_threshold, level)
                self._mode.threshold = eff_th
                self._mode.hard_threshold = eff_hard
                self._render_mode()
                self._render_state()
                if level == 0 and self._state is not None:
                    self._state.phase = C.PHASE_DISABLED
                    self._state.enabled = False
                    self._state.latched = False
                    self._state.hard_latched = False
                    self._state.joint_mask = 0
                    self._state.calibration_samples = 0
                    self._render_state()
            self._pending_mode = None
        elif self._last_action_kind == "calibrate":
            self._set_status("标定已启动（约 2 s，保持静止）")
        elif self._last_action_kind == "clear":
            self._set_status("已清除碰撞锁存并请求重新标定")
        else:
            self._set_status("完成：{what}", what=what)
        self._refresh()

    def _on_read_all(self):
        self._start(i18n.tr("读取状态与模式"),
                    lambda arm: C.read_bundle(arm, include_mode=True),
                    self.sig_read_done)

    def _on_read_done(self, val):
        if val is None:
            self._refresh()
            return
        if isinstance(val, dict):
            st = val.get("state")
            mode = val.get("mode")
            if st is not None:
                self._apply_state(st)
            if mode is not None:
                self._apply_mode(mode)
            self._set_status("已读取碰撞状态与模式")
            self._maybe_continue_recover()
        self._refresh()

    # ---------------- 实时轮询 ----------------
    def _on_live_toggled(self, on: bool):
        if on and self._active and self._online:
            self._timer.start()
            self._poll_tick()
        elif self._recover_pending and self._active and self._online:
            self._timer.start()
        else:
            self._timer.stop()
        self._refresh()

    def _poll_tick(self):
        if not (self._active and self._online
                and (self.btn_live.isChecked() or self._recover_pending)):
            return
        if self._recover_pending and time.monotonic() > self._recover_deadline:
            self._cancel_recover("自动恢复超时：标定未完成，请手动处理")
            return
        if not self._can_run() or self._poll_inflight:
            return
        include_mode = self._recover_pending or (
            self._state is not None
            and (self._state.latched or self._state.hard_latched)) or (
            self._poll_n % 4 == 0)
        self._poll_n += 1
        self._poll_inflight = True
        self._submit(i18n.tr("碰撞状态刷新"),
                     lambda arm: C.read_bundle(arm, include_mode=include_mode),
                     self._on_poll_done)

    def _on_poll_done(self, res):
        self._poll_inflight = False
        if res is not None and res.ok and isinstance(res.value, dict):
            st = res.value.get("state")
            mode = res.value.get("mode")
            if st is not None:
                self._apply_state(st)
            if mode is not None:
                self._apply_mode(mode, sync_controls=False)
            if self._last_poll_err is not None:
                self._set_status("碰撞状态刷新已恢复")
            self._last_poll_err = None
            self._maybe_continue_recover()
            return
        err = res.error if res is not None else i18n.tr("未执行")
        if isinstance(err, C.ContactUnsupportedError):
            self._recover_pending = False
            self.btn_live.setChecked(False)
            self._timer.stop()
            self._set_status("失败：{err}", err=err)
            self._log(i18n.tr("[ERR] 碰撞检测刷新失败：{err}", err=err),
                      category="contact")
            self._refresh()
            return
        text = str(err)
        if text != self._last_poll_err:
            self._last_poll_err = text
            self._set_status("碰撞状态刷新失败：{err}", err=err)
            self._log(i18n.tr("[WARN] 碰撞状态刷新失败：{err}", err=err),
                      category="contact")
        self._refresh()

    # ================= 模式下发 =================
    def _on_apply_mode(self):
        if not self._pre_op(i18n.tr("下发模式")):
            return
        if self._fault_blocked:
            self._set_status("已拒绝 — 故障/急停锁存中，先清故障或复位")
            return
        response = int(self.cmb_response.currentData() or 0)
        level = int(self.spn_level.value())
        static = bool(self.chk_static.isChecked())
        auto = bool(self.chk_auto_clear.isChecked())
        ms = int(self.spn_auto_ms.value())
        try:
            C.encode_contact_mode(response, level, static, auto, ms)
        except ValueError as e:
            QMessageBox.warning(self, i18n.tr("配置无效"), str(e))
            self._set_status("配置无效：{err}", err=e)
            return
        st = self._st
        if st is None or bool(getattr(st, "enabled", False)):
            ok = QMessageBox.question(
                self, i18n.tr("确认下发碰撞模式"),
                i18n.tr(
                    "当前机械臂已使能或状态未知。下发模式会立即改变碰撞检测响应"
                    "（level=0 关闭检测；level 7~8 会限制 MoveJ 速度）。\n\n确认下发？"),
                QMessageBox.Ok | QMessageBox.Cancel,
                QMessageBox.Cancel) == QMessageBox.Ok
            if not ok:
                self._set_status("已取消（未下发模式）")
                self._refresh()
                return
        self._busy = True
        what = i18n.tr("下发模式")
        self._last_action_what = what
        self._last_action_kind = "mode"
        self._pending_mode = (response, level, static, auto, ms)
        self._set_status("执行中：{what} …", what=what)
        self._refresh()
        self._submit(
            i18n.tr("碰撞检测[{what}]", what=what),
            lambda arm: C.set_contact_mode(arm, response, level, static,
                                           auto, ms),
            lambda res: self._unpack(res, what, self.sig_action_done))

    # ================= 阈值配置下发 =================
    def _collect_config(self) -> C.ContactConfig:
        return C.ContactConfig(
            enabled=bool(self.chk_enabled.isChecked()),
            min_joints=int(self.spn_min_joints.value()),
            debounce_cycles=int(self.spn_debounce.value()),
            hard_debounce_cycles=int(self.spn_hard_debounce.value()),
            leak=float(self.spn_leak.value()),
            ko=[float(self.spn_ko.value())] * C.NJOINTS,
            deadband=[float(s.value()) for s in self._dead_spins],
            threshold=[float(s.value()) for s in self._th_spins],
            hard_threshold=[float(s.value()) for s in self._hard_spins],
        )

    def _on_reset_defaults(self):
        self.spn_min_joints.setValue(C.DEFAULT_MIN_JOINTS)
        self.spn_debounce.setValue(C.DEFAULT_DEBOUNCE)
        self.spn_hard_debounce.setValue(C.DEFAULT_HARD_DEBOUNCE)
        self.spn_leak.setValue(C.DEFAULT_LEAK)
        self.spn_ko.setValue(C.DEFAULT_KO[0])
        for j in range(C.NJOINTS):
            self._dead_spins[j].setValue(C.DEFAULT_DEADBAND[j])
            self._th_spins[j].setValue(C.DEFAULT_THRESHOLD[j])
            self._hard_spins[j].setValue(C.DEFAULT_HARD_THRESHOLD[j])
        self._set_status("已恢复默认阈值（仅控件，尚未下发）")

    def _on_apply_cfg(self):
        if not self._pre_op(i18n.tr("下发阈值配置")):
            return
        if self._fault_blocked:
            self._set_status("已拒绝 — 故障/急停锁存中，先清故障或复位")
            return
        cfg = self._collect_config()
        try:
            cfg.validate()
        except ValueError as e:
            QMessageBox.warning(self, i18n.tr("配置无效"), str(e))
            self._set_status("配置无效：{err}", err=e)
            return
        if cfg.enabled:
            st = self._st
            if st is None or bool(getattr(st, "enabled", False)):
                ok = QMessageBox.question(
                    self, i18n.tr("确认启用碰撞保护"),
                    i18n.tr(
                        "当前机械臂已使能或状态未知。启用碰撞保护会冻结当前运动并做约 2 秒"
                        "静止标定；期间机械臂被持位并拒绝运动命令。\n\n"
                        "确认工作区无人、机械臂静止且无外力？"),
                    QMessageBox.Ok | QMessageBox.Cancel,
                    QMessageBox.Cancel) == QMessageBox.Ok
                if not ok:
                    self._set_status("已取消（未下发阈值配置）")
                    self._refresh()
                    return
        else:
            st = self._st
            if st is None or bool(getattr(st, "enabled", False)):
                ok = QMessageBox.question(
                    self, i18n.tr("确认修改碰撞保护"),
                    i18n.tr(
                        "当前机械臂已使能或状态未知。下发会立即修改碰撞保护参数"
                        "（若关闭启用开关，将解除保护）。\n\n确认下发？"),
                    QMessageBox.Ok | QMessageBox.Cancel,
                    QMessageBox.Cancel) == QMessageBox.Ok
                if not ok:
                    self._set_status("已取消（未下发阈值配置）")
                    self._refresh()
                    return
        self._busy = True
        self._set_status("执行中：{what} …", what=i18n.tr("下发阈值配置"))
        self._refresh()
        self._submit(
            i18n.tr("碰撞检测[{what}]", what=i18n.tr("下发阈值配置")),
            lambda arm: C.set_contact_config(arm, cfg),
            lambda res: self._on_cfg_done(res, cfg))

    def _on_cfg_done(self, res, cfg: C.ContactConfig) -> None:
        self._busy = False
        if res is None or not res.ok:
            err = res.error if res is not None else i18n.tr("未执行")
            self._log(i18n.tr("[ERR] 碰撞检测[{what}] 失败：{err}",
                              what=i18n.tr("下发阈值配置"), err=err),
                      category="contact")
            self._set_status("失败：{err}", err=err)
            self._refresh()
            return
        # 本地回显生效阈值（固件无 0x16 回读；等下一次 0x1B 再校准）
        level = self._mode.level if self._mode is not None else int(self.spn_level.value())
        eff_th, eff_hard = C.effective_thresholds(cfg.threshold,
                                                  cfg.hard_threshold, level)
        if self._mode is not None:
            self._mode.threshold = eff_th
            self._mode.hard_threshold = eff_hard
        if not cfg.enabled and self._state is not None:
            self._state.phase = C.PHASE_DISABLED
            self._state.enabled = False
            self._state.latched = False
            self._state.hard_latched = False
            self._state.joint_mask = 0
            self._state.calibration_samples = 0
            self._last_latched = False
        self._log(i18n.tr("[OK] 碰撞检测[{what}] 完成",
                          what=i18n.tr("下发阈值配置")), category="contact")
        self._set_status("已下发阈值配置（0x16，RAM-only，重启回默认）")
        self._render_state()
        if cfg.enabled and self._st is not None and getattr(self._st, "enabled", False):
            self._set_status("已下发阈值配置；机械臂已使能，固件开始约 2s 静止标定")
        self._refresh()

    # ================= 操作 =================
    def _on_recover(self):
        what = i18n.tr("解除锁存并恢复")
        if not self._pre_op(what):
            return
        if self._fault_blocked:
            self._set_status("已拒绝 — 故障/急停锁存中，先清故障或复位")
            return
        st = self._state
        if st is None:
            self._set_status("请先读取碰撞状态与模式")
            return
        if not (st.latched or st.hard_latched):
            self._set_status("当前未处于碰撞锁存")
            return
        if self._mode is None or not self._mode.resume_available:
            self._set_status("没有可恢复的轨迹目标（硬接触后请清除锁存并重新下发运动）")
            return
        if not self._armed:
            self._set_status("已拒绝 — 恢复会移动机械臂，请先勾选顶栏运动解锁")
            return
        ok = QMessageBox.question(
            self, i18n.tr("确认解除锁存并恢复"),
            i18n.tr(
                "将执行：清除碰撞锁存 0x18 → 等待约 2 秒静止标定 → "
                "自动以 ≤25% 速度从当前实测位置恢复碰撞前目标 0x1C。\n\n"
                "确认外力已移除、工作区无人且机械臂静止？"),
            QMessageBox.Ok | QMessageBox.Cancel,
            QMessageBox.Cancel) == QMessageBox.Ok
        if not ok:
            self._set_status("已取消（未解除锁存并恢复）")
            self._refresh()
            return
        self._busy = True
        self._set_status("执行中：{what} …", what=what)
        self._refresh()
        self._submit(
            i18n.tr("碰撞检测[{what}]", what=what),
            lambda arm: C.clear_contact(arm),
            self._on_recover_clear_done)

    def _on_recover_clear_done(self, res):
        self._busy = False
        what = i18n.tr("解除锁存并恢复")
        if res is None or not res.ok:
            err = res.error if res is not None else i18n.tr("未执行")
            self._log(i18n.tr("[ERR] 碰撞检测[{what}] 失败：{err}",
                              what=what, err=err), category="contact")
            self._set_status("失败：{err}", err=err)
            self._refresh()
            return
        self._log(i18n.tr("[OK] 碰撞检测[{what}] 清除锁存完成，等待标定后自动恢复",
                          what=what), category="contact")
        self._recover_pending = True
        self._recover_armed_ticks = 0
        self._recover_deadline = time.monotonic() + 12.0
        self._set_status("已清除锁存，等待静止标定完成（约 2 s）后自动恢复…")
        if self._active and self._online:
            self._timer.start()
        self._refresh()
        self._poll_tick()

    def _cancel_recover(self, source: str, **fmt) -> None:
        self._recover_pending = False
        self._recover_armed_ticks = 0
        if not self.btn_live.isChecked():
            self._timer.stop()
        self._set_status(source, **fmt)
        self._refresh()

    def _maybe_continue_recover(self) -> None:
        if not self._recover_pending:
            return
        if time.monotonic() > self._recover_deadline:
            self._cancel_recover("自动恢复超时：标定未完成，请手动处理")
            return
        st = self._state
        mode = self._mode
        if st is None:
            return
        if st.latched or st.hard_latched:
            return
        if st.phase in (C.PHASE_NEEDS_CALIBRATION, C.PHASE_DISABLED):
            self._cancel_recover("标定未完成，已停止自动恢复，请手动处理")
            return
        if st.phase != C.PHASE_ARMED:
            self._recover_armed_ticks = 0
            return
        if mode is None:
            return          # 等模式帧到达再判断是否有恢复目标
        if not mode.resume_available:
            self._cancel_recover(
                "锁存已清除，但无可恢复目标（目标已失效）；请重新下发运动")
            return
        robot = self._st
        if robot is None:
            return
        dqs = [abs(float(getattr(j, "dq", 0.0) or 0.0))
               for j in (getattr(robot, "joints", []) or [])]
        if dqs and any(not math.isfinite(d) or d > 0.05 for d in dqs):
            self._recover_armed_ticks = 0
            self._set_status("标定完成，等待机械臂静止后自动恢复…")
            return
        self._recover_armed_ticks += 1
        if self._recover_armed_ticks < 2:
            return
        if self._fault_blocked:
            self._cancel_recover(
                "故障/急停锁存中，已停止自动恢复，请先清故障或复位")
            return
        if not self._armed:
            self._cancel_recover(
                "已清除锁存；运动未解锁，已停止自动恢复，"
                "请勾选解锁后点击 [恢复暂停轨迹（0x1C）]")
            return
        self._recover_pending = False
        self._recover_armed_ticks = 0
        if not self.btn_live.isChecked():
            self._timer.stop()
        self._log(i18n.tr("[OK] 标定完成，自动恢复暂停轨迹（0x1C）"),
                  category="contact")
        self._set_status("标定完成，正在自动恢复暂停轨迹（0x1C）…")
        self._refresh()
        self.resume_req.emit()

    def _on_calibrate(self):
        if not self._pre_op(i18n.tr("启动标定")):
            return
        if self._fault_blocked:
            self._set_status("已拒绝 — 故障/急停锁存中，先清故障或复位")
            return
        st = self._st
        if st is None or not bool(getattr(st, "enabled", False)):
            self._set_status("须先使能机械臂后再标定")
            return
        if self._state is not None and self._state.latched:
            self._set_status("已拒绝 — 锁存中请先 [清除锁存并重标定]")
            return
        ok = QMessageBox.question(
            self, i18n.tr("确认启动标定"),
            i18n.tr(
                "启动接触保护静止标定约 2 秒，期间会占用运动持位并拒绝运动命令。\n\n"
                "确认机械臂静止、无外力且周围安全？"),
            QMessageBox.Ok | QMessageBox.Cancel,
            QMessageBox.Cancel) == QMessageBox.Ok
        if not ok:
            self._set_status("已取消（未启动标定）")
            self._refresh()
            return
        self._start(i18n.tr("启动标定"),
                    lambda arm: C.calibrate_contact(arm),
                    self.sig_action_done, kind="calibrate")

    def _on_clear(self):
        if not self._pre_op(i18n.tr("清除锁存并重标定")):
            return
        if self._fault_blocked:
            self._set_status("已拒绝 — 故障/急停锁存中，先清故障或复位")
            return
        ok = QMessageBox.question(
            self, i18n.tr("确认清除碰撞锁存"),
            i18n.tr(
                "清除碰撞锁存会恢复运动能力；若机械臂处于使能态，会重新做静止标定。\n\n"
                "确认外力已移除、机械臂周围安全？"),
            QMessageBox.Ok | QMessageBox.Cancel,
            QMessageBox.Cancel) == QMessageBox.Ok
        if not ok:
            self._set_status("已取消（未清除锁存）")
            self._refresh()
            return
        self._start(i18n.tr("清除锁存并重标定"),
                    lambda arm: C.clear_contact(arm),
                    self.sig_action_done, kind="clear")

    def mark_busy(self, what: str) -> None:
        """主窗口受理 0x1C 等跨页动作时，把本页置忙态。"""
        self._busy = True
        self._set_status("执行中：{what} …", what=what)
        self._refresh()

    def on_resume_done(self, res, what: str) -> None:
        self._busy = False
        if res is None or not res.ok:
            err = res.error if res is not None else i18n.tr("未执行")
            self._log(i18n.tr("[ERR] 碰撞检测[{what}] 失败：{err}",
                              what=what, err=err), category="contact")
            self._set_status("失败：{err}", err=err)
            self._refresh()
            return
        self._log(i18n.tr("[OK] 碰撞检测[{what}] 完成", what=what),
                  category="contact")
        self._set_status("已恢复暂停轨迹（0x1C）")
        self._refresh()

    # ================= 按钮状态 =================
    def _refresh(self):
        can = self._can_run()
        self.btn_read.setEnabled(can)
        self.btn_live.setEnabled(self._submit is not None and self._online)
        write_ok = can and not self._fault_blocked and not self._recover_pending
        self.btn_apply_mode.setEnabled(write_ok)
        self.btn_apply_cfg.setEnabled(write_ok)
        self.btn_defaults.setEnabled(can)
        self.btn_calibrate.setEnabled(write_ok)
        self.btn_clear.setEnabled(write_ok)
        st = self._state
        mode = self._mode
        latched = bool(st is not None and (st.latched or st.hard_latched))
        have_resume = bool(mode is not None and mode.resume_available)
        self.btn_recover.setEnabled(bool(
            write_ok and self._armed and latched and have_resume))
        can_resume = bool(
            write_ok and self._armed and have_resume and st is not None
            and st.phase == C.PHASE_ARMED and not st.latched
            and not st.hard_latched)
        self.btn_resume.setEnabled(can_resume)
