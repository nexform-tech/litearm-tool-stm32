"""关节阻抗页 —— 0x1E/0x1F 配置、0x29 相位状态与 0x08 阻抗测试。

固件 1.18.0 的 opt-in 关节阻抗模式（PR #33 合入后）：
  · 0x1E 写 kp/kd/tau_contact/max_delta/vel_max（RAM-only，成功即 opt-in）
  · 0x1F 读回同一组配置（RSP 0x53，140B）
  · 0x29 读逐轴相位（RSP 0x5D：active/opt_in/masks/phase[7]）
  · 0x08 joint_follow 数据流由引擎以 20..50 Hz 连续下发
"""
from __future__ import annotations

import csv
import datetime
import json
import math
import os
import re
from typing import Any, Dict, List, Optional

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (QComboBox, QDoubleSpinBox, QHeaderView, QLabel,
                             QLineEdit, QMessageBox, QSpinBox, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QHBoxLayout,
                             QWidget)

from litetool import i18n
from litetool import impedance as IM
from litetool import impedance_io as IO
from litetool.gui.i18n_ui import (TrButton, TrCheckBox, TrLabel, tr_header,
                                  tr_placeholder, tr_tooltip, tr_items)
from litetool.gui.pages.common import group, hint, note, row, spin

#: 配置表行：(字段, 中文标签, 上限, 上限, 小数位, 固件默认, 步进)
_CFG_ROWS = (
    ("kp", "kp 刚度", 0.0, IO.KP_MAX, 2, IO.DEFAULT_KP, 5.0),
    ("kd", "kd 阻尼", 0.0, IO.KD_MAX, 2, IO.DEFAULT_KD, 0.1),
    ("tau_contact", "tau_contact 接触力矩上限", 0.01, 120.0, 2,
     IO.DEFAULT_TAU_CONTACT, 0.5),
    ("max_delta", "max_delta 几何窗口", 0.001, IO.MAX_DELTA_MAX, 3,
     IO.DEFAULT_MAX_DELTA, 0.01),
    ("vel_max", "vel_max 跟随速度上限", 0.01, IO.VEL_MAX_MAX, 2,
     IO.DEFAULT_VEL_MAX, 0.2),
)
_CFG_UNITS = {
    "kp": "Nm/rad", "kd": "Nm/(rad/s)", "tau_contact": "Nm",
    "max_delta": "rad", "vel_max": "rad/s",
}
_PHASE_SRC = {
    IO.PHASE_FREE: "自由",
    IO.PHASE_CONTACT: "受阻",
    IO.PHASE_RECOVER: "恢复",
}


def parse_float_list(text: str, n: int, name: str) -> List[float]:
    """解析逗号/空格分隔的 n 个有限浮点数；失败抛 ValueError。"""
    parts = [p for p in re.split(r"[,，\s]+", str(text or "").strip()) if p]
    if len(parts) != n:
        raise ValueError(i18n.tr("{name} 需要 {n} 个数，实际 {got}",
                                 name=name, n=n, got=len(parts)))
    try:
        vals = [float(p) for p in parts]
    except ValueError as e:
        raise ValueError(i18n.tr("{name} 含非数字", name=name)) from e
    if any(not math.isfinite(v) for v in vals):
        raise ValueError(i18n.tr("{name} 含 NaN/Inf", name=name))
    return vals


class ImpedancePage(QWidget):
    """关节阻抗配置/状态 + 多模式阻抗测试页。"""

    start_req = pyqtSignal(object)      # ImpedanceParams -> 主窗口运动闸门
    sig_progress = pyqtSignal(object)   # worker 线程进度

    def __init__(self, parent=None):
        super().__init__(parent)
        self._submit = None
        self._log = lambda *_a, **_k: None
        self._online = False
        self._busy = False
        self._ext_busy = False
        self._armed = False
        self._fault_blocked = False
        self._st = None
        self._jf_state: Optional[IO.JointFollowState] = None
        self._runner: Optional[IM.ImpedanceRunner] = None
        self._running = False
        self._stop_requested = False
        self._result: Optional[Dict[str, Any]] = None
        self._samples: List[Dict[str, Any]] = []
        self._last_tick: Optional[Dict[str, Any]] = None
        self._progress_info: Optional[Dict[str, Any]] = None
        self._status_src = ("未连接 — 连接后可用", None)

        self.status = QLabel(i18n.tr("未连接 — 连接后可用"))
        self.status.setStyleSheet("color:#61afef;")
        self.status.setWordWrap(True)
        self.hint_lbl = hint("")
        self.hint_lbl.setVisible(False)

        # ---------------- 配置区 ----------------
        self.cfg_tbl = QTableWidget(len(_CFG_ROWS), 1 + IM.DOF)
        self.cfg_tbl.verticalHeader().setVisible(False)
        self.cfg_tbl.setEditTriggers(QTableWidget.NoEditTriggers)
        self.cfg_tbl.setSelectionMode(QTableWidget.NoSelection)
        hh = self.cfg_tbl.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        for c in range(1, 1 + IM.DOF):
            hh.setSectionResizeMode(c, QHeaderView.Stretch)
        self._cfg_label_items: List[QTableWidgetItem] = []
        self.cfg_spins: List[List[QDoubleSpinBox]] = []
        for ri, (key, _label, lo, hi, dec, defaults, step) in enumerate(_CFG_ROWS):
            it = QTableWidgetItem("")
            self.cfg_tbl.setItem(ri, 0, it)
            self._cfg_label_items.append(it)
            row_spins: List[QDoubleSpinBox] = []
            for j in range(IM.DOF):
                sp = QDoubleSpinBox()
                sp.setRange(float(lo), float(hi))
                sp.setDecimals(int(dec))
                sp.setSingleStep(float(step))
                sp.setValue(float(defaults[j]))
                sp.setMinimumWidth(58)
                self.cfg_tbl.setCellWidget(ri, 1 + j, sp)
                row_spins.append(sp)
            self.cfg_spins.append(row_spins)
        self.cfg_tbl.setMinimumHeight(190)
        self.cfg_tbl.setMaximumHeight(230)
        self.btn_cfg_read = TrButton("读取配置与状态（0x1F/0x29）")
        self.btn_cfg_read.clicked.connect(self._on_cfg_read)
        self.btn_cfg_defaults = TrButton("填入固件默认")
        self.btn_cfg_defaults.clicked.connect(self._on_cfg_defaults)
        self.btn_cfg_write = TrButton("写入并启用阻抗（0x1E）")
        self.btn_cfg_write.clicked.connect(self._on_cfg_write)
        tr_tooltip(
            self.btn_cfg_write,
            "下发 0x1E 的 kp/kd/tau_contact/max_delta/vel_max（各 7 轴）。\n"
            "写入成功即 opt-in 启用固件内建关节阻抗状态机；RAM-only，"
            "跨 RESET/ENABLE 保留，上电恢复默认未启用。")
        g_cfg = group(
            "阻抗配置（0x1E/0x1F，RAM-only）",
            self.cfg_tbl,
            row(self.btn_cfg_read, self.btn_cfg_defaults, self.btn_cfg_write),
            note("0x1E 写入成功即 opt-in 启用固件内建关节阻抗（K/B=-1 哨兵生效）；"
                 "写入前校验 tau_contact ≤ 该轴 tau_max。重启/上电后恢复默认未启用。"),
        )

        # ---------------- 状态区 ----------------
        self.lbl_opt_in = QLabel("")
        self.lbl_active = QLabel("")
        self.lbl_masks = QLabel("")
        self.lbl_phases = QLabel("")
        self.lbl_flags = QLabel("")
        for lb in (self.lbl_opt_in, self.lbl_active, self.lbl_masks,
                   self.lbl_phases, self.lbl_flags):
            lb.setStyleSheet("color:#c8c8c8;")
            lb.setWordWrap(True)
        g_state = group(
            "阻抗状态（0x29 / 状态帧 flags）",
            self.lbl_opt_in, self.lbl_active, self.lbl_masks,
            self.lbl_phases, self.lbl_flags,
            note("0x29 返回 active / opt-in / contact_mask / recover_mask / "
                 "逐轴相位（自由/受阻/恢复）；状态帧 flags bit14=JF_ACTIVE、"
                 "bit15=JF_PROTECTING。"),
        )

        # ---------------- 测试参数 ----------------
        self.cb_mode = QComboBox()
        tr_items(self.cb_mode, (
            ("原位弹性阻抗体验（hold）", IM.MODE_HOLD),
            ("单关节往复受阻（sweep）", IM.MODE_SWEEP),
            ("单关节阶跃响应（step）", IM.MODE_STEP),
        ))
        self.cb_mode.currentIndexChanged.connect(lambda _i: self._refresh())
        self.spn_duration = spin(0.0, 36000.0, 0.0, 10.0, 1)
        self.spn_duration.setSuffix(" s")
        tr_tooltip(
            self.spn_duration,
            "hold/sweep 的运行时间；0 = 持续到手动停止。\n"
            "step 模式由阶跃保持时间 × 轮数决定，忽略本值。")
        self.spn_loop_hz = spin(IM.MIN_LOOP_HZ, IM.MAX_LOOP_HZ, 50.0, 5.0, 1)
        self.spn_loop_hz.setSuffix(" Hz")
        tr_tooltip(
            self.spn_loop_hz,
            "0x08 关节跟随帧下发频率。固件 0x08 看门狗 0.1 s，须 ≥10 Hz；"
            "本页限制 20..50 Hz 留余量。")
        self.cb_gain = QComboBox()
        tr_items(self.cb_gain, (
            ("固件 0x1E 配置（K/B=-1）", IM.GAIN_FIRMWARE),
            ("低增益（25/1.8，腕部 10/0.5）", IM.GAIN_LOW),
            ("双臂遥操增益（200/3，腕部 80/1.5）", IM.GAIN_TELEOP),
            ("自定义（下方 Kp/Kd）", IM.GAIN_CUSTOM),
        ))
        self.cb_gain.currentIndexChanged.connect(lambda _i: self._refresh())
        self.ed_kp = QLineEdit("200, 200, 200, 200, 80, 80, 80")
        tr_placeholder(self.ed_kp, "7 个数，kp∈[0,500]")
        self.ed_kd = QLineEdit("3, 5, 3, 3, 1.5, 1.5, 1.5")
        tr_placeholder(self.ed_kd, "7 个数，kd∈[0,5]")
        self.spn_joint = QSpinBox()
        self.spn_joint.setRange(1, IM.DOF)
        self.spn_joint.setValue(3)
        self.spn_joint.setPrefix("J")
        self.spn_sweep_amp = spin(0.01, 1.0, 0.35, 0.05, 3)
        self.spn_sweep_amp.setSuffix(" rad")
        self.spn_sweep_freq = spin(0.01, 5.0, 0.30, 0.05, 2)
        self.spn_sweep_freq.setSuffix(" Hz")
        self.spn_step_amp = spin(0.005, 1.0, 0.20, 0.02, 3)
        self.spn_step_amp.setSuffix(" rad")
        self.spn_step_hold = spin(0.1, 60.0, 2.0, 0.5, 2)
        self.spn_step_hold.setSuffix(" s")
        self.spn_step_cycles = QSpinBox()
        self.spn_step_cycles.setRange(1, 100)
        self.spn_step_cycles.setValue(1)
        self.chk_record = TrCheckBox("记录时序样本（≤20Hz，用于导出 CSV）")
        self.chk_record.setChecked(True)
        self._sweep_widgets = (self.spn_sweep_amp, self.spn_sweep_freq)
        self._step_widgets = (self.spn_step_amp, self.spn_step_hold,
                              self.spn_step_cycles)
        g_test = group(
            "阻抗测试（0x08 连续流）",
            row(TrLabel("模式"), self.cb_mode),
            row(TrLabel("持续时间"), self.spn_duration,
                TrLabel("下发频率"), self.spn_loop_hz),
            row(TrLabel("增益来源"), self.cb_gain),
            row(TrLabel("自定义 Kp（7 个数）"), self.ed_kp),
            row(TrLabel("自定义 Kd（7 个数）"), self.ed_kd),
            row(TrLabel("测试关节"), self.spn_joint),
            row(TrLabel("摆动幅度"), self.spn_sweep_amp,
                TrLabel("摆动频率"), self.spn_sweep_freq),
            row(TrLabel("阶跃幅度"), self.spn_step_amp,
                TrLabel("保持时间"), self.spn_step_hold,
                TrLabel("轮数"), self.spn_step_cycles),
            row(self.chk_record),
            note("需先写入 0x1E 启用 opt-in；0x08 流以 20..50 Hz 连续发送，"
                 "停止/取消/结束会用 movej 保持当前位姿（不自动失能）。"
                 "轨迹跟随速度由 0x1E vel_max / 关节 jf_vel_max 限制，"
                 "不受整机页全局速度缩放（全局速度 0% 仍会拒绝启动）。"),
        )

        # ---------------- 操作 ----------------
        self.btn_start = TrButton("开始阻抗测试")
        self.btn_start.setMinimumHeight(34)
        tr_tooltip(
            self.btn_start,
            "启动 0x08 阻抗测试流（需顶栏运动解锁 + 已使能 + 无轴故障 + "
            "非急停/零重力 + 已 opt-in 0x1E）。")
        self.btn_start.clicked.connect(self._on_start)
        self.btn_stop = TrButton("停止测试")
        self.btn_stop.setMinimumHeight(34)
        tr_tooltip(
            self.btn_stop,
            "请求停止测试：停止 0x08 流并用 movej 保持当前位置，不自动失能。")
        self.btn_stop.clicked.connect(self._on_stop)
        self.btn_export = TrButton("导出报告 JSON")
        self.btn_export.clicked.connect(self._on_export_json)
        self.btn_csv = TrButton("导出时序 CSV")
        self.btn_csv.clicked.connect(self._on_export_csv)
        self.progress_lbl = QLabel(i18n.tr("进度：—"))
        self.progress_lbl.setStyleSheet("color:#c8c8c8;")
        self.progress_lbl.setWordWrap(True)
        self.summary_lbl = QLabel(i18n.tr("结果：—"))
        self.summary_lbl.setStyleSheet("color:#c8c8c8;")
        self.summary_lbl.setWordWrap(True)
        g_ops = group(
            "执行与结果",
            row(self.btn_start, self.btn_stop, self.btn_export, self.btn_csv),
            row(self.progress_lbl),
            row(self.summary_lbl),
            note("测试模式：hold=原位弹性阻抗（手推体验）；sweep=单关节往复受阻；"
                 "step=单关节阶跃响应。若碰撞检测已启用，运动可能触发接触锁存；"
                 "本页不改碰撞配置。"),
        )

        # ---------------- 实时表 ----------------
        self.live_tbl = QTableWidget(IM.DOF, 9)
        tr_header(self.live_tbl, ["关节", "目标 q(rad)", "实测 q(rad)",
                                  "偏差 Δq(rad)", "实测 dq(rad/s)",
                                  "实测 τ(Nm)", "相位", "峰值偏差", "峰值力矩"])
        self.live_tbl.verticalHeader().setVisible(False)
        self.live_tbl.setEditTriggers(QTableWidget.NoEditTriggers)
        self.live_tbl.setSelectionMode(QTableWidget.NoSelection)
        lh = self.live_tbl.horizontalHeader()
        lh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        for c in range(1, 9):
            lh.setSectionResizeMode(c, QHeaderView.Stretch)
        self.live_tbl.setMinimumHeight(190)
        for j in range(IM.DOF):
            self.live_tbl.setItem(j, 0, QTableWidgetItem(f"J{j + 1}"))
            for c in range(1, 9):
                self.live_tbl.setItem(j, c, QTableWidgetItem("—"))
        g_live = group("实时遥测（关节跟随流）",
                       self.live_tbl,
                       note("实时表由 0x08 测试流按 ~10Hz 回传；峰值偏差/力矩含整个测试过程。"))

        top = QHBoxLayout()
        left = QVBoxLayout()
        left.addWidget(g_cfg)
        left.addWidget(g_state)
        left.addStretch(1)
        right = QVBoxLayout()
        right.addWidget(g_test)
        right.addWidget(g_ops)
        right.addStretch(1)
        top.addLayout(left, 1)
        top.addLayout(right, 1)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.addWidget(self.status)
        lay.addWidget(self.hint_lbl)
        lay.addLayout(top)
        lay.addWidget(g_live)
        lay.addStretch(1)

        self.sig_progress.connect(self._on_progress)
        self._render_cfg_labels()
        self._render_state()
        self._render_live_table()
        self._render_progress()
        self._render_result()
        self._refresh()

    # ================= 外部注入 =================
    def set_log(self, fn):
        self._log = fn

    def set_submit(self, fn):
        self._submit = fn
        self._busy = False
        self._refresh()

    def set_online(self, onl: bool):
        if onl != self._online:
            self._online = onl
            if not onl:
                if self._runner is not None and self._running:
                    self._runner.cancel()
                self._busy = False
                self._running = False
                self._runner = None
                self._stop_requested = False
                self._result = None
                self._samples = []
                self._last_tick = None
                self._progress_info = None
                self._jf_state = None
                self._render_live_table()
                self._render_progress()
                self._render_result()
                self._render_state()
                self._set_status("离线 — 断开或状态流静默")
            else:
                self._set_status("已连接 — 读取配置/写入 0x1E 启用后可开始阻抗测试")
            self._refresh()

    def set_busy(self, busy: bool):
        if bool(busy) != self._ext_busy:
            self._ext_busy = bool(busy)
            self._refresh()

    def set_armed(self, armed: bool):
        if bool(armed) != self._armed:
            self._armed = bool(armed)
            self._refresh()

    def set_fault_blocked(self, blocked: bool):
        if bool(blocked) != self._fault_blocked:
            self._fault_blocked = bool(blocked)
            self._refresh()

    def update_from(self, st):
        self._st = st
        if st is None:
            self.hint_lbl.setText("")
            self.hint_lbl.setVisible(False)
        else:
            msgs = []
            mode = getattr(st, "mode_name", "")
            n = len(getattr(st, "joints", []) or [])
            if n < IM.DOF:
                msgs.append(i18n.tr("阻抗测试需要 {n} 关节（当前 {got}）",
                                    n=IM.DOF, got=n))
            if mode in ("EMERGENCY", "ZERO_G"):
                msgs.append(i18n.tr("当前模式 {mode} 不可进行阻抗测试", mode=mode))
            if not bool(getattr(st, "enabled", False)):
                msgs.append(i18n.tr("机械臂未使能"))
            if int(getattr(st, "joint_fault", 0) or 0):
                msgs.append(i18n.tr("存在关节故障锁存"))
            if msgs:
                self.hint_lbl.setText(i18n.tr("⚠ {detail}", detail="；".join(msgs)))
                self.hint_lbl.setVisible(True)
            else:
                self.hint_lbl.setText("")
                self.hint_lbl.setVisible(False)
        self._render_state()
        self._refresh()

    def retranslate(self):
        source, fmt = self._status_src
        self._set_status(source, **(fmt or {}))
        self._render_cfg_labels()
        self.update_from(self._st)
        self._render_state()
        self._render_progress()
        self._render_result()
        self._render_live_table()
        self._refresh()

    # ================= 渲染 / 状态 =================
    def _set_status(self, source: str, **fmt) -> None:
        self._status_src = (source, fmt or None)
        self.status.setText(i18n.tr(source, **fmt))

    def _render_cfg_labels(self) -> None:
        for ri, (key, label, _lo, _hi, _dec, _def, _step) in enumerate(_CFG_ROWS):
            unit = _CFG_UNITS[key]
            text = i18n.tr("{label} ({unit})", label=i18n.tr(label), unit=unit)
            self._cfg_label_items[ri].setText(text)
            for j, sp in enumerate(self.cfg_spins[ri]):
                sp.setToolTip(i18n.tr("J{axis} {label} ({unit})", axis=j + 1,
                                      label=i18n.tr(label), unit=unit))

    def _render_state(self) -> None:
        st = self._jf_state
        if st is None:
            self.lbl_opt_in.setText(i18n.tr("opt-in：—"))
            self.lbl_active.setText(i18n.tr("active：—"))
            self.lbl_masks.setText(i18n.tr("contact/recover mask：—"))
            self.lbl_phases.setText(i18n.tr("逐轴相位：—"))
        else:
            yes = i18n.tr("是")
            no = i18n.tr("否")
            self.lbl_opt_in.setText(i18n.tr("opt-in：{v}", v=yes if st.opt_in else no))
            self.lbl_active.setText(i18n.tr("active：{v}", v=yes if st.active else no))
            self.lbl_masks.setText(i18n.tr(
                "contact/recover mask：0x{c:04X} / 0x{r:04X}",
                c=int(st.contact_mask), r=int(st.recover_mask)))
            if not st.active:
                self.lbl_phases.setText(i18n.tr("逐轴相位：—（会话未激活）"))
            else:
                parts = []
                for i in range(IM.DOF):
                    ph = _PHASE_SRC.get(int(st.phase[i]), str(st.phase[i]))
                    parts.append(f"J{i + 1}:{i18n.tr(ph)}")
                self.lbl_phases.setText(i18n.tr("逐轴相位：{p}",
                                                p=" · ".join(parts)))
        st_frame = self._st
        if st_frame is None:
            self.lbl_flags.setText(i18n.tr("状态帧 flags：—"))
        else:
            flags = int(getattr(st_frame, "flags", 0) or 0)
            f = IO.flags_summary(flags)
            yes = i18n.tr("是")
            no = i18n.tr("否")
            self.lbl_flags.setText(i18n.tr(
                "状态帧 flags=0x{flags:04X} · JF_ACTIVE={a} · JF_PROTECTING={p}",
                flags=flags, a=yes if f["jf_active"] else no,
                p=yes if f["jf_protecting"] else no))

    def _cfg_from_widgets(self) -> IO.ImpedanceConfig:
        cfg = IO.ImpedanceConfig(
            kp=[float(sp.value()) for sp in self.cfg_spins[0]],
            kd=[float(sp.value()) for sp in self.cfg_spins[1]],
            tau_contact=[float(sp.value()) for sp in self.cfg_spins[2]],
            max_delta=[float(sp.value()) for sp in self.cfg_spins[3]],
            vel_max=[float(sp.value()) for sp in self.cfg_spins[4]],
        )
        cfg.validate()
        return cfg

    def _fill_cfg(self, cfg: IO.ImpedanceConfig) -> None:
        vals = (cfg.kp, cfg.kd, cfg.tau_contact, cfg.max_delta, cfg.vel_max)
        for ri, vec in enumerate(vals):
            for j, v in enumerate(vec):
                self.cfg_spins[ri][j].setValue(float(v))

    def _render_live_table(self) -> None:
        tick = self._last_tick
        if not tick:
            for j in range(IM.DOF):
                for c in range(1, 9):
                    self.live_tbl.item(j, c).setText("—")
            return
        target = tick.get("target_q") or []
        q = tick.get("q") or []
        dq = tick.get("dq") or []
        tau = tick.get("tau") or []
        phases = tick.get("phases") or []
        peak_err = tick.get("peak_err") or []
        peak_tau = tick.get("peak_tau") or []
        for j in range(IM.DOF):
            def gv(seq, dec):
                return f"{float(seq[j]):.{dec}f}" if j < len(seq) else "—"
            tgt = gv(target, 4)
            act = gv(q, 4)
            if j < len(target) and j < len(q):
                dev = f"{float(target[j]) - float(q[j]):+.4f}"
            else:
                dev = "—"
            self.live_tbl.item(j, 1).setText(tgt)
            self.live_tbl.item(j, 2).setText(act)
            self.live_tbl.item(j, 3).setText(dev)
            self.live_tbl.item(j, 4).setText(gv(dq, 3))
            self.live_tbl.item(j, 5).setText(gv(tau, 3))
            if j < len(phases):
                ph = _PHASE_SRC.get(int(phases[j]), str(phases[j]))
                self.live_tbl.item(j, 6).setText(i18n.tr(ph))
            else:
                self.live_tbl.item(j, 6).setText("—")
            self.live_tbl.item(j, 7).setText(gv(peak_err, 4))
            self.live_tbl.item(j, 8).setText(gv(peak_tau, 3))

    def _render_progress(self) -> None:
        info = self._progress_info
        if not info:
            self.progress_lbl.setText(i18n.tr("进度：—"))
            return
        kind = info.get("type")
        if kind == "plan":
            mode = str(info.get("mode", ""))
            txt = i18n.tr(
                "计划：{mode} · 增益 {gain} · 下发 {hz:g} Hz",
                mode=mode, gain=str(info.get("gain_label", "")),
                hz=float(info.get("loop_hz", 0.0)))
        elif kind == "tick":
            pe = info.get("peak_err") or []
            pt = info.get("peak_tau") or []
            txt = i18n.tr(
                "运行中：{elapsed:.1f}s · 最大偏差 {err:.4f} rad · "
                "峰值力矩 {tau:.2f} Nm",
                elapsed=float(info.get("elapsed", 0.0)),
                err=max((float(v) for v in pe), default=0.0),
                tau=max((float(v) for v in pt), default=0.0))
        elif kind == "phase":
            name = str(info.get("name", ""))
            src = {"stream": "关节跟随流运行中…",
                   "hold": "测试结束，保持当前位姿…",
                   "cleanup": "停止运动并保持当前位置…"}.get(name)
            txt = i18n.tr(src) if src else i18n.tr("阻抗测试进行中…")
        elif kind == "done":
            txt = i18n.tr("阻抗测试完成")
        else:
            txt = i18n.tr("阻抗测试进行中…")
        self.progress_lbl.setText(i18n.tr("进度：{text}", text=txt))

    def _render_result(self) -> None:
        res = self._result
        if not res:
            self.summary_lbl.setText(i18n.tr("结果：—"))
            return
        m = res.get("metrics") or {}
        txt = i18n.tr(
            "模式 {mode} · {frames} 帧 / {dur:.1f}s（实测 {hz:.1f} Hz）· "
            "最大偏差 {err:.4f} rad · 峰值力矩 {tau:.2f} Nm · "
            "最大环路间隔 {gap:.3f}s · 保护采样 {prot}",
            mode=str(res.get("mode", "")), frames=int(res.get("frames_sent", 0)),
            dur=float(res.get("duration_s", 0.0)),
            hz=float(res.get("loop_hz_actual", 0.0)),
            err=float(m.get("max_abs_err", 0.0)),
            tau=float(m.get("max_abs_tau", 0.0)),
            gap=float(res.get("max_loop_gap_s", 0.0)),
            prot=int(m.get("jf_protecting_ticks", 0)))
        extra = []
        if int(m.get("contact_mask_union", 0) or 0):
            extra.append(i18n.tr("CONTACT 掩码 0x{m:04X}",
                                 m=int(m["contact_mask_union"])))
        if int(m.get("recover_mask_union", 0) or 0):
            extra.append(i18n.tr("RECOVER 掩码 0x{m:04X}",
                                 m=int(m["recover_mask_union"])))
        if res.get("mode") == IM.MODE_SWEEP:
            extra.append(i18n.tr("摆动样式 {style} / 幅值 {amp:.3f} rad",
                                 style=str(res.get("sweep_style", "")),
                                 amp=float(res.get("sweep_amp", 0.0))))
        elif res.get("mode") == IM.MODE_STEP:
            extra.append(i18n.tr("阶跃 {amp:.3f} rad × {cycles} 轮",
                                 amp=float(res.get("step_amp", 0.0)),
                                 cycles=int(res.get("step_cycles", 0))))
        if extra:
            txt += "\n" + " · ".join(extra)
        self.summary_lbl.setText(txt)

    # ================= 配置读写 =================
    def _pre_op(self, what: str) -> bool:
        if self._submit is None or not self._online:
            self._set_status("未连接")
            return False
        if self._running:
            self._set_status("测试进行中，无法{what}", what=what)
            return False
        if self._busy or self._ext_busy:
            self._set_status("忙：前一条操作或运动命令在途，已忽略 {what}",
                             what=what)
            return False
        return True

    def _on_cfg_defaults(self):
        cfg = IO.ImpedanceConfig()
        self._fill_cfg(cfg)
        self._set_status("已填入固件默认配置（尚未写入 0x1E）")
        self._refresh()

    def _on_cfg_read(self):
        if not self._pre_op(i18n.tr("读取配置/状态")):
            return
        self._busy = True
        self._set_status("执行中：读取阻抗配置与状态…")
        self._refresh()
        self._submit(
            i18n.tr("读取阻抗配置与状态（0x1F/0x29）"),
            lambda arm: (IO.get_impedance_config(arm),
                         IO.get_joint_follow_state(arm)),
            self._on_cfg_read_done)

    def _on_cfg_read_done(self, res):
        self._busy = False
        if not self._online:
            self._refresh()
            return
        if res is None or not res.ok:
            err = res.error if res is not None else i18n.tr("未执行")
            self._log(i18n.tr("[ERR] 读取阻抗配置失败：{err}", err=err))
            self._set_status("失败：{err}", err=err)
            self._refresh()
            return
        cfg, st = res.value
        self._fill_cfg(cfg)
        self._jf_state = st
        self._render_state()
        self._log(i18n.tr("[OK] 已读取阻抗配置与状态（opt-in={v}）",
                          v=i18n.tr("是") if st.opt_in else i18n.tr("否")))
        self._set_status("已读取阻抗配置与状态")
        self._refresh()

    def _on_cfg_write(self):
        if not self._pre_op(i18n.tr("写入阻抗配置")):
            return
        if self._jf_state is not None and self._jf_state.active:
            self._set_status("已拒绝 — 阻抗会话 active 中，先停止 0x08 流再写入配置")
            return
        try:
            cfg = self._cfg_from_widgets()
        except ValueError as e:
            QMessageBox.warning(self, i18n.tr("阻抗配置无效"), str(e))
            self._set_status("失败：{err}", err=e)
            return
        ok = QMessageBox.question(
            self, i18n.tr("确认写入阻抗配置"),
            i18n.tr(
                "将下发 0x1E：kp/kd/tau_contact/max_delta/vel_max（各 7 轴）。\n\n"
                "写入成功即 opt-in 启用固件内建关节阻抗状态机（RAM-only，"
                "跨 RESET/ENABLE 保留，上电恢复默认未启用）。\n"
                "确认写入？"),
            QMessageBox.Ok | QMessageBox.Cancel,
            QMessageBox.Cancel) == QMessageBox.Ok
        if not ok:
            self._set_status("已取消（未写入阻抗配置）")
            self._refresh()
            return
        self._busy = True
        self._set_status("执行中：写入阻抗配置…")
        self._refresh()

        def fn(arm):
            IO.set_impedance_config(arm, cfg)
            return (IO.get_impedance_config(arm),
                    IO.get_joint_follow_state(arm))

        self._submit(i18n.tr("写入阻抗配置（0x1E）"), fn, self._on_cfg_write_done)

    def _on_cfg_write_done(self, res):
        self._busy = False
        if not self._online:
            self._refresh()
            return
        if res is None or not res.ok:
            err = res.error if res is not None else i18n.tr("未执行")
            self._log(i18n.tr("[ERR] 写入阻抗配置失败：{err}", err=err))
            self._set_status("失败：{err}", err=err)
            self._refresh()
            return
        cfg, st = res.value
        self._fill_cfg(cfg)
        self._jf_state = st
        self._render_state()
        self._log(i18n.tr("[OK] 阻抗配置已写入 0x1E 并启用 opt-in（RAM-only）"))
        self._set_status("阻抗配置已写入 RAM 并启用（opt-in={v}）",
                         v=i18n.tr("是") if st.opt_in else i18n.tr("否"))
        self._refresh()

    # ================= 测试启动 / 进度 / 完成 =================
    def _collect_params(self) -> IM.ImpedanceParams:
        mode = str(self.cb_mode.currentData() or IM.MODE_HOLD)
        gain = str(self.cb_gain.currentData() or IM.GAIN_FIRMWARE)
        kp = list(IO.DEFAULT_KP)
        kd = list(IO.DEFAULT_KD)
        if gain == IM.GAIN_CUSTOM:
            kp = parse_float_list(self.ed_kp.text(), IM.DOF, i18n.tr("自定义 Kp"))
            kd = parse_float_list(self.ed_kd.text(), IM.DOF, i18n.tr("自定义 Kd"))
        params = IM.ImpedanceParams(
            mode=mode,
            duration_s=float(self.spn_duration.value()),
            loop_hz=float(self.spn_loop_hz.value()),
            gain_mode=gain, custom_kp=kp, custom_kd=kd,
            joint=int(self.spn_joint.value()),
            sweep_amp=float(self.spn_sweep_amp.value()),
            sweep_freq=float(self.spn_sweep_freq.value()),
            step_amp=float(self.spn_step_amp.value()),
            step_hold_s=float(self.spn_step_hold.value()),
            step_cycles=int(self.spn_step_cycles.value()),
            record=bool(self.chk_record.isChecked()),
        )
        params.validate()
        return params

    def _on_start(self):
        if not self._online:
            self._set_status("未连接")
            return
        if self._running:
            self._set_status("阻抗测试已在进行中")
            return
        if self._busy or self._ext_busy:
            self._set_status("忙：前一条操作或运动命令在途，已忽略本页操作")
            return
        if self._fault_blocked:
            self._set_status("已拒绝 — 故障/急停锁存中，先清故障或复位")
            return
        if not self._armed:
            self._set_status("已拒绝 — 阻抗测试会移动机械臂，请先勾选顶栏运动解锁")
            return
        st = self._st
        if st is None or not bool(getattr(st, "enabled", False)):
            self._set_status("须先使能机械臂后再开始阻抗测试")
            return
        n = len(getattr(st, "joints", []) or [])
        if n < IM.DOF:
            self._set_status("阻抗测试需要 {n} 关节（当前 {got}）",
                             n=IM.DOF, got=n)
            return
        if getattr(st, "mode_name", "") in ("EMERGENCY", "ZERO_G"):
            self._set_status("当前模式 {mode} 不可进行阻抗测试",
                             mode=getattr(st, "mode_name", ""))
            return
        if int(getattr(st, "joint_fault", 0) or 0):
            self._set_status("存在关节故障锁存，请先处理")
            return
        if self._jf_state is not None and not self._jf_state.opt_in:
            self._set_status("已拒绝 — 阻抗未启用（opt-in=false），请先写入 0x1E")
            return
        try:
            params = self._collect_params()
        except ValueError as e:
            QMessageBox.warning(self, i18n.tr("阻抗参数无效"), str(e))
            self._set_status("失败：{err}", err=e)
            return
        mode_src = {
            IM.MODE_HOLD: "原位弹性阻抗体验",
            IM.MODE_SWEEP: "单关节往复受阻",
            IM.MODE_STEP: "单关节阶跃响应",
        }[params.mode]
        if params.mode == IM.MODE_STEP:
            dur_txt = i18n.tr("{cycles} 轮 × 保持 {hold:g}s",
                              cycles=params.step_cycles,
                              hold=params.step_hold_s)
        else:
            dur_txt = (i18n.tr("持续 {dur:g}s", dur=params.duration_s)
                       if params.duration_s > 0
                       else i18n.tr("持续到手动停止"))
        gain_txt = {
            IM.GAIN_FIRMWARE: i18n.tr("固件 0x1E 配置（K/B=-1）"),
            IM.GAIN_LOW: i18n.tr("低增益（25/1.8，腕部 10/0.5）"),
            IM.GAIN_TELEOP: i18n.tr("双臂遥操增益（200/3，腕部 80/1.5）"),
            IM.GAIN_CUSTOM: i18n.tr("自定义"),
        }[params.gain_mode]
        mode_txt = i18n.tr(mode_src)
        if params.mode != IM.MODE_HOLD:
            mode_txt += f" (J{params.joint})"
        ok = QMessageBox.question(
            self, i18n.tr("确认开始阻抗测试"),
            i18n.tr(
                "模式：{mode}\n增益：{gain} · 下发 {hz:g} Hz · {dur}\n\n"
                "测试会以 0x08 连续流移动/保位机械臂；停止或结束时用 movej "
                "保持当前位姿（不自动失能）。若碰撞检测已启用，运动可能触发"
                "接触锁存。\n\n确认工作区无人、急停可触及？",
                mode=mode_txt, gain=gain_txt, hz=params.loop_hz, dur=dur_txt),
            QMessageBox.Ok | QMessageBox.Cancel, QMessageBox.Cancel) == QMessageBox.Ok
        if not ok:
            self._set_status("已取消（未开始阻抗测试）")
            self._refresh()
            return
        self._result = None
        self._samples = []
        self._last_tick = None
        self._progress_info = None
        self._running = True
        self._runner = None
        self._stop_requested = False
        self._render_live_table()
        self._render_result()
        self._render_progress()
        self._set_status("准备开始阻抗测试…")
        self._refresh()
        self.start_req.emit(params)

    def mark_started(self, runner: IM.ImpedanceRunner) -> None:
        self._runner = runner
        self._running = True
        self._set_status("阻抗测试进行中…")
        self._refresh()

    def start_denied(self, reason: str) -> None:
        self._running = False
        self._runner = None
        self._stop_requested = False
        self._set_status("已拒绝 — {reason}", reason=reason)
        self._refresh()

    def on_impedance_progress(self, info: Dict[str, Any]) -> None:
        try:
            self.sig_progress.emit(info)
        except Exception:  # noqa: BLE001
            pass

    def _on_progress(self, info: Dict[str, Any]) -> None:
        kind = info.get("type")
        if kind == "log":
            level = str(info.get("level") or "INFO")
            msg = str(info.get("message") or "")
            if msg:
                self._log(f"[{level}] {msg}")
            return
        if not self._running and kind in ("plan", "phase", "tick", "done"):
            return
        self._progress_info = info
        if kind == "plan":
            pass
        elif kind == "tick":
            self._last_tick = info
            self._jf_state = IO.JointFollowState(
                active=bool(info.get("state_active", False)),
                opt_in=bool(info.get("opt_in", True)),
                contact_mask=int(info.get("contact_mask", 0) or 0),
                recover_mask=int(info.get("recover_mask", 0) or 0),
                phase=list(info.get("phases") or [0] * IM.DOF))
            self._render_state()
            self._render_live_table()
        self._render_progress()

    def on_impedance_done(self, res) -> None:
        self._running = False
        self._runner = None
        self._stop_requested = False
        if not self._online:
            self._refresh()
            return
        if res is None or not res.ok:
            err = res.error if res is not None else i18n.tr("未执行")
            if isinstance(err, IM.ImpedanceCancelled):
                self._log(i18n.tr("[INFO] 阻抗测试已取消，已停止并保持当前位置"))
                self._set_status("已取消阻抗测试（已停止并保持当前位置）")
                self._render_progress()
                self._refresh()
                return
            self._log(i18n.tr("[ERR] 阻抗测试失败：{err}", err=err))
            self._set_status("失败：{err}", err=err)
            self._render_progress()
            self._refresh()
            return
        result = dict(res.value or {})
        self._samples = list(result.pop("samples", []) or [])
        self._result = result
        m = result.get("metrics") or {}
        joints_m = m.get("joints") or []
        if joints_m:
            peaks_err = [float(j.get("peak_abs_err", 0.0)) for j in joints_m]
            peaks_tau = [float(j.get("peak_abs_tau", 0.0)) for j in joints_m]
            self._last_tick = {
                **(self._last_tick or {}),
                "peak_err": peaks_err, "peak_tau": peaks_tau,
            }
        self._progress_info = {"type": "done"}
        self._render_progress()
        self._render_result()
        self._render_live_table()
        frames = int(result.get("frames_sent", 0))
        dur = float(result.get("duration_s", 0.0))
        err = float(m.get("max_abs_err", 0.0))
        tau = float(m.get("max_abs_tau", 0.0))
        self._log(i18n.tr(
            "[OK] 阻抗测试完成：{frames} 帧 / {dur:.1f}s，最大偏差 {err:.4f} rad，"
            "峰值力矩 {tau:.2f} Nm", frames=frames, dur=dur, err=err, tau=tau))
        self._set_status(
            "阻抗测试完成：{frames} 帧 / {dur:.1f}s，最大偏差 {err:.4f} rad",
            frames=frames, dur=dur, err=err)
        self._refresh()

    def _on_stop(self):
        if not self._running or self._runner is None:
            self._set_status("当前没有正在运行的阻抗测试")
            return
        if self._stop_requested:
            return
        self._stop_requested = True
        self._runner.cancel()
        self._set_status("正在停止阻抗测试…")
        self._refresh()

    def cancel_running(self) -> bool:
        """主窗口急停/失锁/断开时调用：请求停止正在运行的阻抗测试。"""
        if self._runner is not None and self._running:
            self._runner.cancel()
            self._stop_requested = True
            return True
        return False

    # ================= 导出 =================
    def _on_export_json(self):
        if self._result is None:
            self._set_status("尚无阻抗测试结果可导出")
            return
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        path = os.path.expanduser(f"~/impedance-report-{stamp}.json")
        payload = dict(self._result)
        payload["exported_at"] = datetime.datetime.now().isoformat(
            timespec="seconds")
        try:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=2)
        except (OSError, TypeError, ValueError) as e:
            self._set_status("导出失败：{err}", err=e)
            return
        self._log(i18n.tr("[OK] 阻抗报告已导出: {path}", path=path))
        self._set_status("已导出：{path}", path=path)

    def _on_export_csv(self):
        if not self._samples:
            self._set_status("尚无时序样本可导出")
            return
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        path = os.path.expanduser(f"~/impedance-samples-{stamp}.csv")
        header = ["t"]
        for pfx in ("q_cmd", "q", "dq", "tau"):
            header += [f"{pfx}{i}" for i in range(1, IM.DOF + 1)]
        header += ["jf_active", "jf_protecting", "state_active",
                   "contact_mask", "recover_mask"]
        header += [f"phase{i}" for i in range(1, IM.DOF + 1)]
        try:
            with open(path, "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(header)
                for s in self._samples:
                    vals = [s.get("t", 0.0)]
                    for pfx in ("q_cmd", "q", "dq", "tau"):
                        vals += list(s.get(pfx) or [0.0] * IM.DOF)
                    vals += [1 if s.get("jf_active") else 0,
                             1 if s.get("jf_protecting") else 0,
                             1 if s.get("state_active") else 0,
                             int(s.get("contact_mask", 0) or 0),
                             int(s.get("recover_mask", 0) or 0)]
                    vals += list(s.get("phase") or [0] * IM.DOF)
                    w.writerow(vals)
        except (OSError, TypeError, ValueError) as e:
            self._set_status("导出失败：{err}", err=e)
            return
        self._log(i18n.tr("[OK] 阻抗时序样本已导出: {path}", path=path))
        self._set_status("已导出：{path}", path=path)

    # ================= 按钮状态 =================
    def _refresh(self):
        running = self._running
        config_busy = self._busy or self._ext_busy or running
        cfg_ok = bool(self._submit is not None and self._online and not config_busy)
        self.btn_cfg_read.setEnabled(cfg_ok)
        self.btn_cfg_defaults.setEnabled(not running)
        self.btn_cfg_write.setEnabled(cfg_ok)
        self.cfg_tbl.setEnabled(not running)
        editable = not running
        self.cb_mode.setEnabled(editable)
        self.spn_loop_hz.setEnabled(editable)
        self.cb_gain.setEnabled(editable)
        custom = editable and str(self.cb_gain.currentData()) == IM.GAIN_CUSTOM
        self.ed_kp.setEnabled(custom)
        self.ed_kd.setEnabled(custom)
        mode = str(self.cb_mode.currentData() or IM.MODE_HOLD)
        self.spn_duration.setEnabled(editable and mode != IM.MODE_STEP)
        joint_ed = editable and mode in (IM.MODE_SWEEP, IM.MODE_STEP)
        self.spn_joint.setEnabled(joint_ed)
        for w in self._sweep_widgets:
            w.setEnabled(editable and mode == IM.MODE_SWEEP)
        for w in self._step_widgets:
            w.setEnabled(editable and mode == IM.MODE_STEP)
        self.chk_record.setEnabled(editable)
        st = self._st
        state_ok = bool(
            st is not None
            and len(getattr(st, "joints", []) or []) >= IM.DOF
            and bool(getattr(st, "enabled", False))
            and int(getattr(st, "joint_fault", 0) or 0) == 0
            and getattr(st, "mode_name", "") not in ("EMERGENCY", "ZERO_G"))
        self.btn_start.setEnabled(
            bool(self._online and not running and not self._ext_busy
                 and self._armed and not self._fault_blocked and state_ok))
        self.btn_stop.setEnabled(
            bool(running and self._runner is not None and not self._stop_requested))
        self.btn_export.setEnabled(self._result is not None)
        self.btn_csv.setEnabled(bool(self._samples))
