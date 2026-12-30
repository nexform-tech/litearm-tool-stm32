"""老化测试页 —— 空载老化（回放轨迹、监控线圈温度/故障、结束回零）。

能力对齐 ``nexform-bench`` ``items/arm/070_aging.py``：默认随包轨迹
``assets/trajectories/traj_aging_all.csv``，支持按时长/按轮数、回放速度
（0=按固件 vel_max 自动硬件上限）、逐关节线圈温度上限、故障/温度监控、结束回零。
"""
from __future__ import annotations

import datetime
import json
import os
from typing import Any, Dict, List, Optional

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (QDoubleSpinBox, QFileDialog, QHeaderView, QLabel,
                             QMessageBox, QSpinBox, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QWidget)

from litetool import aging
from litetool import i18n
from litetool.gui.i18n_ui import (TrButton, TrCheckBox, TrLabel, tr_header,
                                  tr_tooltip)
from litetool.gui.pages.common import group, hint, note, row, spin

_PHASE_SRC = {
    "move_start": "摆到起始位姿…",
    "replay": "轨迹回放中…",
    "home": "老化结束，回零中…",
    "cleanup": "停止运动并保持当前位置…",
}


class AgingPage(QWidget):
    """空载老化页。"""

    start_req = pyqtSignal(object)      # AgingParams -> 主窗口运动闸门收口
    sig_progress = pyqtSignal(object)   # 来自 worker 线程的进度字典

    def __init__(self, parent=None):
        super().__init__(parent)
        self._log = lambda *_a, **_k: None
        self._online = False
        self._ext_busy = False
        self._armed = False
        self._fault_blocked = False
        self._st = None
        self._traj_path = ""               # "" = 内置轨迹
        self._runner: Optional[aging.AgingRunner] = None
        self._running = False
        self._stop_requested = False
        self._result: Optional[Dict[str, Any]] = None
        self._peak = [0.0] * aging.DOF
        self._current: List[Optional[float]] = [None] * aging.DOF
        self._progress_info: Optional[Dict[str, Any]] = None
        self._status_src = ("未连接 — 连接后可用", None)

        self.status = QLabel(i18n.tr("未连接 — 连接后可用"))
        self.status.setStyleSheet("color:#61afef;")
        self.status.setWordWrap(True)
        self.hint_lbl = hint("")
        self.hint_lbl.setVisible(False)

        # ---------------- 轨迹 ----------------
        self.traj_lbl = QLabel("")
        self.traj_lbl.setStyleSheet("color:#c8c8c8;")
        self.traj_lbl.setWordWrap(True)
        self.btn_pick = TrButton("选择轨迹 CSV…")
        tr_tooltip(
            self.btn_pick,
            "选择外部老化轨迹 CSV（列：t, q1..q7, dq1..dq7 或 dqd1..dqd7）。")
        self.btn_pick.clicked.connect(self._on_pick)
        self.btn_builtin = TrButton("恢复内置轨迹")
        tr_tooltip(self.btn_builtin,
                   "恢复使用随包内置轨迹 traj_aging_all.csv。")
        self.btn_builtin.clicked.connect(self._on_builtin)
        g_traj = group(
            "老化轨迹",
            row(self.traj_lbl),
            row(self.btn_pick, self.btn_builtin),
            note("轨迹 CSV 需包含 t、q1..q7 与 dq1..dq7（或 dqd1..dqd7）；"
                 "内置 traj_aging_all.csv 约 12.5 s/轮。"),
        )

        # ---------------- 参数 ----------------
        self.spn_duration = QDoubleSpinBox()
        self.spn_duration.setRange(1.0, 86400.0)
        self.spn_duration.setDecimals(1)
        self.spn_duration.setSingleStep(60.0)
        self.spn_duration.setValue(aging.DEFAULT_DURATION_S)
        self.spn_duration.setSuffix(" s")
        self.spn_duration.setMinimumWidth(96)
        tr_tooltip(
            self.spn_duration,
            "按时长运行的整轮目标（秒）；按轮数运行时忽略。\n"
            "时长在整轮边界检查，实际可能多出至多一轮。")
        self.spn_cycles = QSpinBox()
        self.spn_cycles.setRange(0, 10000000)
        self.spn_cycles.setValue(0)
        self.spn_cycles.setMinimumWidth(86)
        tr_tooltip(
            self.spn_cycles,
            ">0 时按精确轮数运行并忽略目标时长；0 = 按时长运行。")
        self.spn_speed = QDoubleSpinBox()
        self.spn_speed.setRange(0.0, 20.0)
        self.spn_speed.setDecimals(2)
        self.spn_speed.setSingleStep(0.05)
        self.spn_speed.setValue(aging.DEFAULT_SPEED)
        self.spn_speed.setSuffix("×")
        self.spn_speed.setMinimumWidth(86)
        tr_tooltip(
            self.spn_speed,
            "轨迹回放时间倍率：1.0 = 原始时间轴；0 = 按固件逐关节 "
            "speed_limit×全局速度 与 vel_max 自动计算上限；\n"
            "正数请求仍按有效限速封顶（可关闭封顶，仅调试）。")
        self.chk_cap = TrCheckBox("按固件速度限制封顶")
        self.chk_cap.setChecked(True)
        tr_tooltip(
            self.chk_cap,
            "按固件逐关节 speed_limit×全局速度 与 vel_max 封顶回放倍率，"
            "避免超速/跟随误差。\n读不到速度限制时按保守上限 2× 并告警。")
        self.spn_hz = QDoubleSpinBox()
        self.spn_hz.setRange(aging.MIN_SAMPLE_HZ, 50.0)
        self.spn_hz.setDecimals(1)
        self.spn_hz.setSingleStep(1.0)
        self.spn_hz.setValue(aging.DEFAULT_SAMPLE_HZ)
        self.spn_hz.setSuffix(" Hz")
        self.spn_hz.setMinimumWidth(86)
        tr_tooltip(
            self.spn_hz,
            "move_js 重发频率（Hz）。固件 0.1 s 命令看门狗要求 ≥10 Hz；默认 20 Hz。")
        self.spn_log = QDoubleSpinBox()
        self.spn_log.setRange(1.0, 3600.0)
        self.spn_log.setDecimals(1)
        self.spn_log.setSingleStep(5.0)
        self.spn_log.setValue(aging.DEFAULT_LOG_EVERY_S)
        self.spn_log.setSuffix(" s")
        self.spn_log.setMinimumWidth(86)
        tr_tooltip(self.spn_log, "老化日志输出间隔（秒）。")

        self.coil_spins: List[QDoubleSpinBox] = []
        coil_row = row(TrLabel("线圈温度上限 (°C)"))
        for j in range(aging.DOF):
            coil_row.addWidget(QLabel(f"J{j + 1}"))
            sp = spin(30.0, 150.0, aging.DEFAULT_MAX_COIL_C[j], 1.0, 1)
            sp.setMinimumWidth(64)
            sp.valueChanged.connect(lambda _v: self._apply_table())
            tr_tooltip(
                sp,
                "逐关节线圈温度 t_coil 上限（°C）；到达或超过即停止老化并报错。")
            self.coil_spins.append(sp)
            coil_row.addWidget(sp)

        g_params = group(
            "老化参数",
            row(TrLabel("目标时长"), self.spn_duration,
                TrLabel("重复轮数（0=按时长）"), self.spn_cycles,
                TrLabel("回放速度（0=自动硬件上限）"), self.spn_speed,
                self.chk_cap),
            row(TrLabel("采样率"), self.spn_hz,
                TrLabel("日志间隔"), self.spn_log),
            coil_row,
            note("轨迹回放倍率由本页控制，但固件 move_js 的参考速度仍受 "
                 "speed_limit × 全局速度与 vel_max 封顶；需要满速回放请先把整机页"
                 "全局速度调到 100%。全局速度也用于起始位姿 movej 与停止保持，"
                 "回零使用固件固定低速。"),
        )

        # ---------------- 操作 ----------------
        self.btn_start = TrButton("开始老化")
        self.btn_start.setMinimumHeight(34)
        tr_tooltip(
            self.btn_start,
            "回放老化轨迹并监控线圈温度与故障（需顶栏运动解锁 + 已使能 + "
            "无轴故障 + 非急停/零重力）。\n正常结束回零；取消/故障时停止并保持当前位置。")
        self.btn_start.clicked.connect(self._on_start)
        self.btn_stop = TrButton("停止老化")
        self.btn_stop.setMinimumHeight(34)
        tr_tooltip(
            self.btn_stop,
            "请求停止老化：停止在途轨迹并保持当前位置，不自动失能、不回零。")
        self.btn_stop.clicked.connect(self._on_stop)
        self.btn_export = TrButton("导出报告 JSON")
        self.btn_export.setMinimumHeight(34)
        self.btn_export.clicked.connect(self._on_export)
        self.progress_lbl = QLabel(i18n.tr("进度：—"))
        self.progress_lbl.setStyleSheet("color:#c8c8c8;")
        self.progress_lbl.setWordWrap(True)
        g_ops = group(
            "执行",
            row(self.btn_start, self.btn_stop, self.btn_export),
            row(self.progress_lbl),
            note("老化会连续移动机械臂；正常结束回零，取消/故障时停止并保持当前位置"
                 "（不自动失能）。若碰撞检测已启用，轨迹运动可能触发接触锁存"
                 "（本页不改碰撞配置）。"),
        )

        # ---------------- 结果 ----------------
        self.summary_lbl = QLabel(i18n.tr("结果：—"))
        self.summary_lbl.setStyleSheet("color:#c8c8c8;")
        self.summary_lbl.setWordWrap(True)
        self.tbl = QTableWidget(aging.DOF, 4)
        tr_header(self.tbl, ["关节", "当前线圈(°C)", "峰值线圈(°C)", "上限(°C)"])
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl.setSelectionMode(QTableWidget.NoSelection)
        hh = self.tbl.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        for col in range(1, 4):
            hh.setSectionResizeMode(col, QHeaderView.Stretch)
        self.tbl.setMinimumHeight(210)
        for j in range(aging.DOF):
            self.tbl.setItem(j, 0, QTableWidgetItem(f"J{j + 1}"))
            for col in range(1, 4):
                self.tbl.setItem(j, col, QTableWidgetItem("—"))
        g_result = group(
            "监控结果（逐关节线圈温度）",
            row(self.summary_lbl),
            self.tbl,
            note("报告包含轨迹、实际倍率、轮数、时长、逐关节峰值线圈温度与上限。"),
        )

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.addWidget(self.status)
        lay.addWidget(self.hint_lbl)
        lay.addWidget(g_traj)
        lay.addWidget(g_params)
        lay.addWidget(g_ops)
        lay.addWidget(g_result)
        lay.addStretch(1)

        self.sig_progress.connect(self._on_progress)
        self._set_traj_label()
        self._render_progress()
        self._render_result()
        self._apply_table()
        self._refresh()

    # ================= 外部注入 =================
    def set_log(self, fn):
        self._log = fn

    def set_online(self, onl: bool):
        if onl != self._online:
            self._online = onl
            if not onl:
                if self._runner is not None and self._running:
                    self._runner.cancel()
                self._running = False
                self._runner = None
                self._stop_requested = False
                self._result = None
                self._progress_info = None
                self._peak = [0.0] * aging.DOF
                self._current = [None] * aging.DOF
                self._render_progress()
                self._render_result()
                self._apply_table()
                self._set_status("离线 — 断开或状态流静默")
            else:
                self._set_status("已连接 — 配置老化参数后开始")
            self._refresh()

    def set_busy(self, busy: bool):
        if busy != self._ext_busy:
            self._ext_busy = busy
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
            self._current = [None] * aging.DOF
            self.hint_lbl.setText("")
            self.hint_lbl.setVisible(False)
        else:
            joints = list(getattr(st, "joints", []) or [])[:aging.DOF]
            self._current = (
                [float(getattr(j, "t_coil", 0.0) or 0.0) for j in joints]
                + [None] * max(0, aging.DOF - len(joints)))
            if self._running:
                for i, val in enumerate(self._current):
                    if val is not None:
                        self._peak[i] = max(self._peak[i], val)
            msgs = []
            mode = getattr(st, "mode_name", "")
            n_joints = len(getattr(st, "joints", []) or [])
            if n_joints < aging.DOF:
                msgs.append(i18n.tr("老化轨迹需要 {n} 关节（当前 {got}）",
                                    n=aging.DOF, got=n_joints))
            if mode in ("EMERGENCY", "ZERO_G"):
                msgs.append(i18n.tr("当前模式 {mode} 不可老化", mode=mode))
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
        self._apply_table()
        self._refresh()

    def retranslate(self):
        source, fmt = self._status_src
        self._set_status(source, **(fmt or {}))
        self._set_traj_label()
        self.update_from(self._st)
        self._render_progress()
        self._render_result()
        self._apply_table()
        self._refresh()

    # ================= 状态 / 轨迹 =================
    def _set_status(self, source: str, **fmt) -> None:
        self._status_src = (source, fmt or None)
        self.status.setText(i18n.tr(source, **fmt))

    def _set_traj_label(self) -> None:
        if self._traj_path:
            self.traj_lbl.setText(i18n.tr(
                "外部轨迹：{name}", name=os.path.basename(self._traj_path)))
            self.traj_lbl.setToolTip(self._traj_path)
        else:
            self.traj_lbl.setText(i18n.tr(
                "内置轨迹：{name}", name=aging.DEFAULT_TRAJECTORY))
            self.traj_lbl.setToolTip(aging.default_trajectory_path())

    def _on_pick(self):
        if self._running:
            return
        cur = self._traj_path or aging.default_trajectory_path()
        start_dir = os.path.dirname(cur) if cur else ""
        path, _ = QFileDialog.getOpenFileName(
            self, i18n.tr("选择老化轨迹 CSV"), start_dir,
            i18n.tr("CSV (*.csv);;所有文件 (*)"))
        if not path:
            return
        self._traj_path = path
        self._result = None
        self._peak = [0.0] * aging.DOF
        self._progress_info = None
        self._set_traj_label()
        self._render_result()
        self._render_progress()
        self._apply_table()
        self._refresh()

    def _on_builtin(self):
        if self._running:
            return
        self._traj_path = ""
        self._result = None
        self._peak = [0.0] * aging.DOF
        self._progress_info = None
        self._set_traj_label()
        self._render_result()
        self._render_progress()
        self._apply_table()
        self._refresh()

    def _collect_params(self) -> aging.AgingParams:
        params = aging.AgingParams(
            trajectory=self._traj_path,
            duration_s=float(self.spn_duration.value()),
            cycles=int(self.spn_cycles.value()),
            speed=float(self.spn_speed.value()),
            speed_cap=bool(self.chk_cap.isChecked()),
            sample_hz=float(self.spn_hz.value()),
            log_every_s=float(self.spn_log.value()),
            max_coil_c=[float(sp.value()) for sp in self.coil_spins],
        )
        params.validate()
        return params

    def _invalid_params(self, e: Exception) -> None:
        QMessageBox.warning(self, i18n.tr("老化参数无效"), str(e))
        self._set_status("失败：{err}", err=e)
        self._refresh()

    # ================= 启动 / 进度 / 完成 =================
    def _pre_op(self) -> bool:
        if not self._online:
            self._set_status("未连接")
            return False
        if self._running:
            self._set_status("老化已在进行中")
            return False
        if self._ext_busy:
            self._set_status("忙：运动/控制命令在途（MainWindow），已忽略本页操作")
            return False
        return True

    def _on_start(self):
        if not self._pre_op():
            return
        if self._fault_blocked:
            self._set_status("已拒绝 — 故障/急停锁存中，先清故障或复位")
            return
        if not self._armed:
            self._set_status("已拒绝 — 老化会移动机械臂，请先勾选顶栏运动解锁")
            return
        st = self._st
        if st is None or not bool(getattr(st, "enabled", False)):
            self._set_status("须先使能机械臂后再开始老化")
            return
        n_joints = len(getattr(st, "joints", []) or [])
        if n_joints < aging.DOF:
            self._set_status("老化轨迹需要 {n} 关节（当前 {got}）",
                             n=aging.DOF, got=n_joints)
            return
        if getattr(st, "mode_name", "") in ("EMERGENCY", "ZERO_G"):
            self._set_status("当前模式 {mode} 不可老化",
                             mode=getattr(st, "mode_name", ""))
            return
        if int(getattr(st, "joint_fault", 0) or 0):
            self._set_status("存在关节故障锁存，请先处理")
            return
        try:
            params = self._collect_params()
            traj = aging.Trajectory(
                aging.resolve_trajectory_path(params.trajectory))
        except (ValueError, aging.AgingError) as e:
            self._invalid_params(e)
            return
        count = i18n.tr("{n} 轮", n=int(params.cycles)) \
            if params.cycles > 0 else i18n.tr(
                "{duration:g} s 目标时长（整轮边界检查）",
                duration=float(params.duration_s))
        if params.speed == 0.0:
            speed_text = i18n.tr("自动（按有效限速封顶）") \
                if params.speed_cap else i18n.tr("自动（不封顶 → 1×）")
        else:
            speed_text = f"{params.speed:g}×"
        limits_text = " ".join(f"{v:g}" for v in params.max_coil_c)
        ok = QMessageBox.question(
            self, i18n.tr("确认开始老化"),
            i18n.tr(
                "将回放轨迹 {traj}：{count}，回放速度 {speed}，采样 {hz:g} Hz；"
                "逐关节线圈上限 {limits} °C。\n\n"
                "老化会连续移动机械臂并监控故障与温度；正常结束会回零。"
                "若已启用碰撞检测，轨迹运动可能触发接触锁存。\n\n"
                "确认工作区无人、急停可触及？",
                traj=traj.name, count=count, speed=speed_text,
                hz=float(params.sample_hz), limits=limits_text),
            QMessageBox.Ok | QMessageBox.Cancel,
            QMessageBox.Cancel) == QMessageBox.Ok
        if not ok:
            self._set_status("已取消（未开始老化）")
            self._refresh()
            return
        self._result = None
        self._peak = [0.0] * aging.DOF
        self._progress_info = None
        self._running = True
        self._runner = None
        self._stop_requested = False
        self._render_result()
        self._render_progress()
        self._apply_table()
        self._set_status("准备开始老化…")
        self._refresh()
        self.start_req.emit(params)

    def mark_started(self, runner: aging.AgingRunner) -> None:
        self._runner = runner
        self._running = True
        self._set_status("老化进行中…")
        self._refresh()

    def start_denied(self, reason: str) -> None:
        self._running = False
        self._runner = None
        self._stop_requested = False
        self._set_status("已拒绝 — {reason}", reason=reason)
        self._refresh()

    def on_aging_progress(self, info: Dict[str, Any]) -> None:
        """worker 线程回调：只做跨线程信号转发。"""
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
        if kind == "tick":
            peak = info.get("peak") or []
            for i in range(min(len(peak), aging.DOF)):
                self._peak[i] = max(self._peak[i], float(peak[i]))
            self._apply_table()
        self._render_progress()

    def on_aging_done(self, res) -> None:
        self._running = False
        self._runner = None
        self._stop_requested = False
        if not self._online:
            self._refresh()
            return
        if res is None or not res.ok:
            err = res.error if res is not None else i18n.tr("未执行")
            if isinstance(err, aging.AgingCancelled):
                self._log(i18n.tr("[INFO] 老化已取消，已停止并保持当前位置"))
                self._set_status("已取消老化（已停止并保持当前位置）")
                self._render_progress()
                self._apply_table()
                self._refresh()
                return
            self._log(i18n.tr("[ERR] 老化失败：{err}", err=err))
            self._set_status("失败：{err}", err=err)
            self._render_progress()
            self._apply_table()
            self._refresh()
            return
        self._result = res.value
        peak = (self._result or {}).get("peak_t_coil_c") or []
        for i in range(min(len(peak), aging.DOF)):
            self._peak[i] = float(peak[i])
        self._progress_info = {"type": "done"}
        self._render_progress()
        self._render_result()
        self._apply_table()
        rounds = int((self._result or {}).get("rounds", 0))
        planned = int((self._result or {}).get("rounds_planned", rounds))
        duration = float((self._result or {}).get("duration_s", 0.0))
        peak_max = max(self._peak) if self._peak else 0.0
        if (self._result or {}).get("passed", True):
            self._log(i18n.tr(
                "[OK] 老化完成：{rounds} 轮 / {duration:.0f}s，峰值 {peak:.1f}°C",
                rounds=rounds, duration=duration, peak=peak_max))
            self._set_status(
                "老化完成：{rounds} 轮 / {duration:.0f}s，峰值 {peak:.1f}°C",
                rounds=rounds, duration=duration, peak=peak_max)
        else:
            self._log(i18n.tr("[WARN] 老化未达标：{rounds}/{planned} 轮",
                              rounds=rounds, planned=planned))
            self._set_status("老化未达标：{rounds}/{planned} 轮",
                             rounds=rounds, planned=planned)
        self._refresh()

    def _on_stop(self):
        if not self._running or self._runner is None:
            self._set_status("当前没有正在运行的老化")
            return
        if self._stop_requested:
            return
        self._stop_requested = True
        self._runner.cancel()
        self._set_status("正在停止老化…")
        self._refresh()

    def cancel_running(self) -> bool:
        """主窗口急停/失锁/断开时调用：请求停止正在运行的老化。"""
        if self._runner is not None and self._running:
            self._runner.cancel()
            self._stop_requested = True
            return True
        return False

    def _render_progress(self) -> None:
        info = self._progress_info
        if not info:
            self.progress_lbl.setText(i18n.tr("进度：—"))
            return
        kind = info.get("type")
        if kind == "plan":
            txt = i18n.tr(
                "计划：{name} · {rounds} 轮 · 实际倍率 {speed:.2f}× · {round_s:.2f} s/轮",
                name=str(info.get("trajectory_name", "")),
                rounds=int(info.get("rounds_planned", 0)),
                speed=float(info.get("speed", 0.0)),
                round_s=float(info.get("one_round_s", 0.0)))
        elif kind == "tick":
            peak = info.get("peak") or []
            peak_max = max((float(v) for v in peak), default=0.0)
            txt = i18n.tr(
                "已完成 {rounds}/{planned} 轮 · {elapsed:.0f}s · 峰值 {peak:.1f}°C",
                rounds=int(info.get("rounds", 0)),
                planned=int(info.get("rounds_planned", 0)),
                elapsed=float(info.get("elapsed", 0.0)), peak=peak_max)
        elif kind == "phase":
            name = str(info.get("name", ""))
            src = _PHASE_SRC.get(name)
            txt = i18n.tr(src) if src else i18n.tr("老化进行中…")
        elif kind == "done":
            txt = i18n.tr("老化完成")
        else:
            txt = i18n.tr("老化进行中…")
        self.progress_lbl.setText(i18n.tr("进度：{text}", text=txt))

    # ================= 导出 / 表格 =================
    def _on_export(self):
        if self._result is None:
            self._set_status("尚无老化结果可导出")
            return
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        path = os.path.expanduser(f"~/aging-report-{stamp}.json")
        payload = dict(self._result)
        payload["exported_at"] = datetime.datetime.now().isoformat(
            timespec="seconds")
        try:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=2)
        except (OSError, TypeError, ValueError) as e:
            self._set_status("导出失败：{err}", err=e)
            return
        self._log(i18n.tr("[OK] 老化报告已导出: {path}", path=path))
        self._set_status("已导出：{path}", path=path)

    def _apply_table(self) -> None:
        have_peak = self._running or self._result is not None or any(self._peak)
        limits = (self._result or {}).get("max_coil_c") or []
        for j in range(aging.DOF):
            cur = self._current[j] if j < len(self._current) else None
            self.tbl.item(j, 1).setText(
                "—" if cur is None else f"{float(cur):.1f}")
            self.tbl.item(j, 2).setText(
                f"{float(self._peak[j]):.1f}" if have_peak else "—")
            lim = float(limits[j]) if j < len(limits) \
                else float(self.coil_spins[j].value())
            self.tbl.item(j, 3).setText(f"{lim:g}")

    def _render_result(self) -> None:
        res = self._result
        if not res:
            self.summary_lbl.setText(i18n.tr("结果：—"))
            return
        rounds = int(res.get("rounds", 0))
        planned = int(res.get("rounds_planned", rounds))
        peak = res.get("peak_t_coil_c") or self._peak
        peak_max = max((float(v) for v in peak), default=0.0)
        verdict = i18n.tr("通过") if res.get("passed", True) \
            else i18n.tr("未达标")
        self.summary_lbl.setText(i18n.tr(
            "轨迹 {name} · {speed:.2f}× · {rounds}/{planned} 轮 · "
            "{duration:.1f}s · 峰值 {peak:.1f}°C · {verdict}",
            name=str(res.get("trajectory_name", "")),
            speed=float(res.get("speed", 0.0)),
            rounds=rounds, planned=planned,
            duration=float(res.get("duration_s", 0.0)),
            peak=peak_max, verdict=verdict))

    def _refresh(self):
        running = self._running
        editable = not running
        for w in (self.btn_pick, self.btn_builtin, self.spn_duration,
                  self.spn_cycles, self.spn_speed, self.chk_cap, self.spn_hz,
                  self.spn_log, *self.coil_spins):
            w.setEnabled(editable)
        st = self._st
        state_ok = bool(
            st is not None
            and len(getattr(st, "joints", []) or []) >= aging.DOF
            and bool(getattr(st, "enabled", False))
            and int(getattr(st, "joint_fault", 0) or 0) == 0
            and getattr(st, "mode_name", "") not in ("EMERGENCY", "ZERO_G"))
        self.btn_start.setEnabled(
            bool(self._online and not running and not self._ext_busy
                 and self._armed and not self._fault_blocked and state_ok))
        self.btn_stop.setEnabled(
            bool(running and self._runner is not None and not self._stop_requested))
        self.btn_export.setEnabled(self._result is not None)
