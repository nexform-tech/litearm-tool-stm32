"""碰撞标定页 —— 多速度档位逐关节阈值标定（固件 1.18.0 接触保护）。

流程对应固件仓 ``tools/contact_tune.py``：
  预览运动计划 → 用户确认 → 临时高阈值测量 → 静止标定 → 静止采样 →
  按速度档位列表逐轴执行 正向/负向/回起点 MoveJ 并采样残差 →
  统计并生成逐关节死区/软阈值/硬阈值建议 → 可写回 RAM 并重新静止标定。
"""
from __future__ import annotations

import datetime
import json
import os
import re
from typing import Any, Dict, List, Optional

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (QDoubleSpinBox, QHeaderView, QLabel, QLineEdit,
                             QMessageBox, QSpinBox, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QWidget)

from litetool import contact_calib as CC
from litetool import i18n
from litetool.gui.i18n_ui import (TrButton, TrLabel, tr_header, tr_placeholder,
                                  tr_tooltip)
from litetool.gui.pages.common import group, hint, note, row

_DEFAULT_SPEEDS_TEXT = "0.15, 0.35, 0.60"
_DEFAULT_AMP_TEXT = "0.25, 0.20, 0.25, 0.20, 0.35, 0.30, 0.40"
_DEFAULT_SCALE_TEXT = "1, 1, 1, 1, 1, 1, 1"
_DIRECTION_SRC = {"positive": "正向", "negative": "负向", "home": "回起点"}


def parse_float_list(text: str, n: int, name: str) -> List[float]:
    """解析逗号/空格分隔的 n 个有限浮点数；失败抛 ValueError。"""
    parts = [p for p in re.split(r"[,，\s]+", str(text or "").strip()) if p]
    if len(parts) != n:
        raise ValueError(i18n.tr("{name} 需要 {n} 个数，实际 {got}", name=name, n=n, got=len(parts)))
    try:
        vals = [float(p) for p in parts]
    except ValueError as e:
        raise ValueError(i18n.tr("{name} 含非数字", name=name)) from e
    if any(v != v for v in vals):
        raise ValueError(i18n.tr("{name} 含 NaN", name=name))
    return vals


class ContactCalibPage(QWidget):
    """多档位碰撞阈值标定页。"""

    start_req = pyqtSignal(object)      # CalibParams -> 主窗口运动闸门收口
    sig_progress = pyqtSignal(object)   # 来自 worker 线程的进度字典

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
        self._runner: Optional[CC.CalibrationRunner] = None
        self._calib_running = False
        self._result: Optional[Dict[str, Any]] = None
        self._applied = False
        self._preview: Optional[Dict[str, Any]] = None
        self._progress_info: Optional[Dict[str, Any]] = None
        self._status_src = ("未连接 — 连接后可用", None)

        self.status = QLabel(i18n.tr("未连接 — 连接后可用"))
        self.status.setStyleSheet("color:#61afef;")
        self.status.setWordWrap(True)
        self.hint_lbl = hint("")
        self.hint_lbl.setVisible(False)

        # ---------------- 参数 ----------------
        self.ed_speeds = QLineEdit(_DEFAULT_SPEEDS_TEXT)
        tr_placeholder(self.ed_speeds, "例如 0.15, 0.35, 0.60")
        tr_tooltip(
            self.ed_speeds,
            "速度档位列表（MoveJ speed 倍率，0< s <=1，逗号分隔）。\n"
            "标定将依次在每个档位下执行逐轴运动并记录残差峰值；\n"
            "建议覆盖实际任务最高速度档位。")
        self.ed_amps = QLineEdit(_DEFAULT_AMP_TEXT)
        tr_placeholder(self.ed_amps, "7 个数，例如 0.25, 0.20, ...")
        tr_tooltip(
            self.ed_amps,
            "逐关节标定行程幅度（rad，7 个数）。\n"
            "每轴执行 正向 -> 负向 -> 回起点；实际范围还会受软限位留边限制。")
        self.ed_scale = QLineEdit(_DEFAULT_SCALE_TEXT)
        tr_placeholder(self.ed_scale, "7 个数，默认全 1")
        tr_tooltip(
            self.ed_scale,
            "逐关节人工倍率（7 个数，>1 更保守降低误触，<1 提高灵敏度）。")

        self.spn_static = QDoubleSpinBox()
        self.spn_static.setRange(0.5, 60.0)
        self.spn_static.setDecimals(1)
        self.spn_static.setSingleStep(0.5)
        self.spn_static.setValue(3.0)
        self.spn_static.setSuffix(" s")
        self.spn_repeats = QSpinBox()
        self.spn_repeats.setRange(1, 5)
        self.spn_repeats.setValue(1)
        self.spn_db_margin = self._dspin(1.0, 5.0, 1.25, 2, 0.05)
        self.spn_dyn_margin = self._dspin(1.01, 10.0, 1.50, 2, 0.05)
        self.spn_hard_ratio = self._dspin(1.01, 10.0, 2.50, 2, 0.05)
        self.spn_limit_margin = self._dspin(0.0, 0.49, 0.08, 2, 0.01)

        g_params = group(
            "标定参数（多速度档位）",
            row(TrLabel("速度档位（MoveJ 倍率，逗号分隔）"), self.ed_speeds),
            row(TrLabel("逐关节幅度（rad，7 个数）"), self.ed_amps),
            row(TrLabel("静止采样"), self.spn_static,
                TrLabel("重复次数"), self.spn_repeats,
                TrLabel("死区裕量"), self.spn_db_margin,
                TrLabel("动态裕量"), self.spn_dyn_margin,
                TrLabel("硬阈值比例"), self.spn_hard_ratio,
                TrLabel("限位留边(rad)"), self.spn_limit_margin),
            row(TrLabel("逐关节人工倍率（7 个数，>1 更保守）"), self.ed_scale),
            note("标定期间临时下发高阈值（1000/2000 Nm）相当于关闭碰撞保护，"
                 "完成后恢复为关闭测量配置（不自动失能）；"
                 "将按速度档位逐关节执行 正向→负向→起点 MoveJ 并采样 0x19 残差。"
                 "开始前会检查 gravity 模长、灵敏度（等级 7/8 会把速度限制在 0.50×）"
                 "以及全局速度不低于最高档位。"),
        )

        # ---------------- 操作 ----------------
        self.btn_preview = TrButton("预览计划（不运动）")
        self.btn_preview.setMinimumHeight(34)
        tr_tooltip(self.btn_preview,
                   "只读读取当前位置与逐关节软限位，生成每轴运动目标，不移动机械臂。")
        self.btn_preview.clicked.connect(self._on_preview)
        self.btn_start = TrButton("开始多档位标定")
        self.btn_start.setMinimumHeight(34)
        tr_tooltip(
            self.btn_start,
            "按所列速度档位执行整轮标定运动（需要顶栏运动解锁 + 机械臂已使能 + "
            "物理急停可触及）。\n标定期间临时关闭碰撞保护，必须确认工作区无人。")
        self.btn_start.clicked.connect(self._on_start)
        self.btn_cancel = TrButton("取消标定")
        self.btn_cancel.setMinimumHeight(34)
        tr_tooltip(self.btn_cancel,
                   "请求停止标定：停止在途轨迹（到当前实测位）并关闭测量用高阈值配置，"
                   "不会自动失能。")
        self.btn_cancel.clicked.connect(self._on_cancel)
        self.btn_apply = TrButton("应用建议阈值并重新标定（0x16+0x17）")
        self.btn_apply.setMinimumHeight(34)
        tr_tooltip(
            self.btn_apply,
            "把建议 deadband/threshold/hard_threshold 以 enabled=1 写入 RAM，\n"
            "并重新做约 2 s 静止标定；其余字段使用默认值"
            "（min_joints=1 / debounce=3 / hard_debounce=2 / leak=1 / ko=30）。\n"
            "需要机械臂已使能；配置重启后回默认关闭。")
        self.btn_apply.clicked.connect(self._on_apply)
        self.btn_export = TrButton("导出结果 JSON")
        self.btn_export.setMinimumHeight(34)
        self.btn_export.clicked.connect(self._on_export)

        self.progress_lbl = QLabel(i18n.tr("进度：—"))
        self.progress_lbl.setStyleSheet("color:#c8c8c8;")
        self.progress_lbl.setWordWrap(True)
        self.preview_lbl = QLabel(i18n.tr("计划：尚未预览"))
        self.preview_lbl.setStyleSheet("color:#c8c8c8;")
        self.preview_lbl.setWordWrap(True)

        g_ops = group(
            "执行",
            row(self.btn_preview, self.btn_start, self.btn_cancel,
                self.btn_apply, self.btn_export),
            row(self.progress_lbl),
            row(self.preview_lbl),
            note("标定会移动机械臂并临时关闭碰撞保护；先预览计划并确认目标均在"
                 "安全行程内。标定结束或取消后会停止在途轨迹并关闭测量配置，"
                 "不会自动失能（仍由操作员在整机页决定）。"),
        )

        # ---------------- 结果 ----------------
        self.summary_lbl = QLabel(i18n.tr("结果：—"))
        self.summary_lbl.setStyleSheet("color:#c8c8c8;")
        self.summary_lbl.setWordWrap(True)
        self.tbl = QTableWidget(CC.DOF, 4)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl.setSelectionMode(QTableWidget.NoSelection)
        hh = self.tbl.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        for col in range(1, 4):
            hh.setSectionResizeMode(col, QHeaderView.Stretch)
        self.tbl.setMinimumHeight(240)

        g_result = group(
            "标定结果（逐关节 / 各速度档位峰值）",
            row(self.summary_lbl),
            self.tbl,
            note("应用建议值会写入建议 deadband/threshold/hard_threshold，"
                 "enabled=1；min_joints/debounce/leak/ko 按默认值一并下发。"
                 "阈值和模式均只保存在 RAM，重启后恢复默认关闭。"),
        )

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.addWidget(self.status)
        lay.addWidget(self.hint_lbl)
        lay.addWidget(g_params)
        lay.addWidget(g_ops)
        lay.addWidget(g_result)
        lay.addStretch(1)

        self.sig_progress.connect(self._on_progress)
        self._render_preview()
        self._render_progress()
        self._render_result()
        self._refresh()

    @staticmethod
    def _dspin(lo: float, hi: float, val: float, decimals: int,
               step: float) -> QDoubleSpinBox:
        sp = QDoubleSpinBox()
        sp.setRange(lo, hi)
        sp.setDecimals(decimals)
        sp.setSingleStep(step)
        sp.setValue(val)
        sp.setMinimumWidth(82)
        return sp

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
                if self._runner is not None and self._calib_running:
                    self._runner.cancel()
                self._busy = False
                self._calib_running = False
                self._runner = None
                self._result = None
                self._applied = False
                self._preview = None
                self._progress_info = None
                self._render_preview()
                self._render_progress()
                self._render_result()
                self._set_status("离线 — 断开或状态流静默")
            else:
                self._set_status("已连接 — 配置标定参数后先预览计划")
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

    def update_from(self, st):
        self._st = st
        if st is None:
            self.hint_lbl.setText("")
            self.hint_lbl.setVisible(False)
        else:
            msgs = []
            mode = getattr(st, "mode_name", "")
            if mode in ("EMERGENCY", "ZERO_G"):
                msgs.append(i18n.tr("当前模式 {mode} 不可标定", mode=mode))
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
        self._refresh()

    def retranslate(self):
        source, fmt = self._status_src
        self._set_status(source, **(fmt or {}))
        self.update_from(self._st)
        self._render_preview()
        self._render_progress()
        self._render_result()
        self._refresh()

    # ================= 参数 / 状态 =================
    def _set_status(self, source: str, **fmt) -> None:
        self._status_src = (source, fmt or None)
        self.status.setText(i18n.tr(source, **fmt))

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

    def _can_run(self) -> bool:
        return bool(self._submit is not None and self._online
                    and not self._busy and not self._ext_busy)

    def _collect_params(self) -> CC.CalibParams:
        speeds = self._parse_speeds(self.ed_speeds.text())
        amps = parse_float_list(self.ed_amps.text(), CC.DOF,
                                i18n.tr("逐关节幅度"))
        scale = parse_float_list(self.ed_scale.text(), CC.DOF,
                                 i18n.tr("逐关节人工倍率"))
        params = CC.CalibParams(
            speeds=speeds,
            repeats=int(self.spn_repeats.value()),
            amplitudes=amps,
            static_seconds=float(self.spn_static.value()),
            limit_margin=float(self.spn_limit_margin.value()),
            deadband_margin=float(self.spn_db_margin.value()),
            dynamic_margin=float(self.spn_dyn_margin.value()),
            joint_scale=scale,
            hard_ratio=float(self.spn_hard_ratio.value()),
        )
        params.validate()
        return params

    @staticmethod
    def _parse_speeds(text: str) -> List[float]:
        parts = [p for p in re.split(r"[,，\s]+", str(text or "").strip()) if p]
        if not parts:
            raise ValueError(i18n.tr("速度档位不能为空"))
        try:
            vals = [float(p) for p in parts]
        except ValueError as e:
            raise ValueError(i18n.tr("速度档位含非数字")) from e
        if any(v != v for v in vals):
            raise ValueError(i18n.tr("速度档位含 NaN"))
        # 去重保持顺序
        out: List[float] = []
        for v in vals:
            if v not in out:
                out.append(v)
        return out

    def _invalid_params(self, e: Exception) -> None:
        QMessageBox.warning(self, i18n.tr("标定参数无效"), str(e))
        self._set_status("标定参数无效：{err}", err=e)
        self._refresh()

    # ================= 预览 =================
    def _on_preview(self):
        if not self._pre_op(i18n.tr("预览标定计划")):
            return
        if self._calib_running:
            self._set_status("标定进行中，无法预览")
            return
        try:
            params = self._collect_params()
        except ValueError as e:
            self._invalid_params(e)
            return
        self._busy = True
        self._set_status("执行中：{what} …", what=i18n.tr("预览标定计划"))
        self._refresh()
        self._submit(
            i18n.tr("碰撞标定[{what}]", what=i18n.tr("预览标定计划")),
            lambda arm: CC.preview_plan(arm, params),
            self._on_preview_done)

    def _on_preview_done(self, res):
        self._busy = False
        if not self._online:
            self._refresh()
            return
        if res is None or not res.ok:
            err = res.error if res is not None else i18n.tr("未执行")
            self._log(i18n.tr("[ERR] 碰撞标定预览失败：{err}", err=err),
                      category="contact")
            self._preview = None
            self._render_preview()
            self._set_status("失败：{err}", err=err)
            self._refresh()
            return
        self._preview = res.value
        self._render_preview()
        self._set_status("标定计划已生成（未运动）")
        self._refresh()

    def _render_preview(self) -> None:
        p = self._preview
        if not p:
            self.preview_lbl.setText(i18n.tr("计划：尚未预览"))
            return
        q0 = p.get("initial_q") or []
        plan = p.get("plan") or []
        lines = [i18n.tr("当前位置：{q}",
                         q=" ".join(f"{float(v):+.3f}" for v in q0))]
        for i, pair in enumerate(plan):
            neg, pos = pair
            lines.append(i18n.tr(
                "J{axis}: {neg:.3f} -> {pos:.3f} -> {home:.3f} rad",
                axis=i + 1, neg=float(neg[i]), pos=float(pos[i]),
                home=float(q0[i]) if i < len(q0) else 0.0))
        self.preview_lbl.setText("\n".join(lines))

    # ================= 启动 / 进度 / 完成 =================
    def _on_start(self):
        what = i18n.tr("多档位标定")
        if not self._pre_op(what):
            return
        if self._calib_running:
            self._set_status("标定已在进行中")
            return
        if self._fault_blocked:
            self._set_status("已拒绝 — 故障/急停锁存中，先清故障或复位")
            return
        if not self._armed:
            self._set_status("已拒绝 — 标定会移动机械臂，请先勾选顶栏运动解锁")
            return
        st = self._st
        if st is None or not bool(getattr(st, "enabled", False)):
            self._set_status("须先使能机械臂后再标定")
            return
        if getattr(st, "mode_name", "") in ("EMERGENCY", "ZERO_G"):
            self._set_status("当前模式 {mode} 不可标定",
                             mode=getattr(st, "mode_name", ""))
            return
        if int(getattr(st, "joint_fault", 0) or 0):
            self._set_status("存在关节故障锁存，请先处理")
            return
        try:
            params = self._collect_params()
        except ValueError as e:
            self._invalid_params(e)
            return
        speeds = " / ".join(f"{s:g}" for s in params.speeds)
        ok = QMessageBox.question(
            self, i18n.tr("确认开始多档位标定"),
            i18n.tr(
                "将按速度档位 {speeds}（MoveJ 倍率）重复 {repeats} 次，逐关节执行 "
                "正向→负向→起点 标定运动；逐关节幅度 {amps} rad。\n\n"
                "标定期间会临时提高碰撞阈值（相当于关闭碰撞保护）并移动机械臂，"
                "必须确认工作区无人、周围无碰撞风险且物理急停可触及。\n\n"
                "确认开始标定？",
                speeds=speeds, repeats=params.repeats,
                amps=" ".join(f"{a:g}" for a in params.amplitudes)),
            QMessageBox.Ok | QMessageBox.Cancel,
            QMessageBox.Cancel) == QMessageBox.Ok
        if not ok:
            self._set_status("已取消（未开始标定）")
            self._refresh()
            return
        self._result = None
        self._applied = False
        self._progress_info = None
        self._calib_running = True
        self._runner = None
        self._render_result()
        self._render_progress()
        self._set_status("准备开始多档位标定…")
        self._refresh()
        self.start_req.emit(params)

    def mark_calib_started(self, runner: CC.CalibrationRunner) -> None:
        self._runner = runner
        self._calib_running = True
        self._set_status("标定进行中…")
        self._refresh()

    def calib_denied(self, reason: str) -> None:
        self._calib_running = False
        self._runner = None
        self._set_status("已拒绝 — {reason}", reason=reason)
        self._refresh()

    def on_calib_progress(self, info: Dict[str, Any]) -> None:
        """worker 线程回调：只做跨线程信号转发。"""
        try:
            self.sig_progress.emit(info)
        except Exception:  # noqa: BLE001
            pass

    def _on_progress(self, info: Dict[str, Any]) -> None:
        self._progress_info = info
        self._render_progress()

    def on_calib_done(self, res) -> None:
        self._calib_running = False
        self._runner = None
        if not self._online:
            self._refresh()
            return
        if res is None or not res.ok:
            err = res.error if res is not None else i18n.tr("未执行")
            if isinstance(err, CC.CalibCancelled):
                self._log(i18n.tr("[INFO] 碰撞标定已取消"), category="contact")
                self._set_status("已取消标定：已停止运动并关闭测量用高阈值配置")
                self._render_progress()
                self._refresh()
                return
            self._log(i18n.tr("[ERR] 碰撞标定失败：{err}", err=err),
                      category="contact")
            self._set_status("失败：{err}", err=err)
            self._render_progress()
            self._refresh()
            return
        self._result = res.value
        self._applied = False
        self._progress_info = {"type": "done"}
        self._render_progress()
        self._render_result()
        self._log(i18n.tr("[OK] 碰撞标定完成（未自动应用）"),
                  category="contact")
        self._set_status("标定完成：建议阈值已生成（未自动应用）")
        self._refresh()

    def _on_cancel(self):
        if self._runner is None or not self._calib_running:
            self._set_status("当前没有正在进行的标定")
            return
        self._runner.cancel()
        self._set_status("正在取消标定…")
        self._refresh()

    def cancel_running(self) -> bool:
        """主窗口急停/断开时调用：请求停止正在运行的标定。"""
        if self._runner is not None and self._calib_running:
            self._runner.cancel()
            return True
        return False

    def _render_progress(self) -> None:
        info = self._progress_info
        if not info:
            self.progress_lbl.setText(i18n.tr("进度：—"))
            return
        kind = info.get("type")
        if kind == "phase":
            name = info.get("name")
            if name == "measure_config":
                txt = i18n.tr("下发测量用高阈值配置…")
            elif name == "static_wait":
                txt = i18n.tr("等待静止标定进入 ARMED…")
            elif name == "static_sample":
                txt = i18n.tr("静止采样 {seconds:g}s…",
                              seconds=float(info.get("seconds", 0.0)))
            elif name == "cleanup":
                txt = i18n.tr("正在停止运动并关闭测量配置…")
            else:
                txt = i18n.tr("阶段：{name}", name=str(name))
        elif kind == "move":
            direction = i18n.tr(_DIRECTION_SRC.get(
                str(info.get("direction")), str(info.get("direction"))))
            txt = i18n.tr(
                "重复 {repeat} · 速度 {speed:g} · J{joint} · {direction}",
                repeat=int(info.get("repeat", 1)),
                speed=float(info.get("speed", 0.0)),
                joint=int(info.get("joint", 0)), direction=direction)
        elif kind == "move_done":
            txt = i18n.tr("速度 {speed:g} · {label} 到位",
                          speed=float(info.get("speed", 0.0)),
                          label=str(info.get("label", "")))
        elif kind == "done":
            txt = i18n.tr("标定完成")
        else:
            txt = i18n.tr("标定进行中…")
        self.progress_lbl.setText(i18n.tr("进度：{text}", text=txt))

    # ================= 应用 / 导出 =================
    def _on_apply(self):
        what = i18n.tr("应用建议阈值")
        if not self._pre_op(what):
            return
        if self._fault_blocked:
            self._set_status("已拒绝 — 故障/急停锁存中，先清故障或复位")
            return
        if self._result is None:
            self._set_status("尚无标定结果，请先完成标定")
            return
        st = self._st
        if st is None or not bool(getattr(st, "enabled", False)):
            self._set_status("须先使能机械臂后再应用建议阈值")
            return
        if int(getattr(st, "joint_fault", 0) or 0) \
                or getattr(st, "mode_name", "") in ("EMERGENCY", "ZERO_G"):
            self._set_status("已拒绝 — 需已使能、无关节故障且不在急停/零重力模式")
            return
        ok = QMessageBox.question(
            self, i18n.tr("确认应用建议阈值"),
            i18n.tr(
                "将建议 deadband / threshold / hard_threshold 以 enabled=1 写入 RAM，"
                "并重新做约 2 秒静止标定；期间会占用运动持位。\n\n"
                "确认工作区无人、外力已移除？"),
            QMessageBox.Ok | QMessageBox.Cancel,
            QMessageBox.Cancel) == QMessageBox.Ok
        if not ok:
            self._set_status("已取消（未应用建议阈值）")
            self._refresh()
            return
        self._busy = True
        self._set_status("执行中：{what} …", what=what)
        self._refresh()
        self._submit(
            i18n.tr("碰撞标定[{what}]", what=what),
            lambda arm: CC.apply_suggested(arm, self._result),
            self._on_apply_done)

    def _on_apply_done(self, res):
        self._busy = False
        if not self._online:
            self._refresh()
            return
        if res is None or not res.ok:
            err = res.error if res is not None else i18n.tr("未执行")
            self._log(i18n.tr("[ERR] 应用建议阈值失败：{err}", err=err),
                      category="contact")
            self._set_status("失败：{err}", err=err)
            self._refresh()
            return
        self._applied = True
        self._render_result()
        self._log(i18n.tr("[OK] 建议阈值已写入 RAM 并完成静止标定"),
                  category="contact")
        self._set_status("建议阈值已写入 RAM 并完成静止标定（ARMED）")
        self._refresh()

    def _on_export(self):
        if self._result is None:
            self._set_status("尚无标定结果可导出")
            return
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        path = os.path.expanduser(f"~/contact-calib-{stamp}.json")
        payload = dict(self._result)
        payload["applied_to_ram"] = bool(self._applied)
        try:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=2)
        except (OSError, TypeError, ValueError) as e:
            self._set_status("导出失败：{err}", err=e)
            return
        self._log(i18n.tr("[OK] 标定结果已导出: {path}", path=path),
                  category="contact")
        self._set_status("已导出：{path}", path=path)

    # ================= 结果渲染 =================
    def _render_result(self) -> None:
        res = self._result
        if not res:
            self.summary_lbl.setText(i18n.tr("结果：—"))
            cols = ["关节", "死区(Nm)", "软阈值(Nm)", "硬阈值(Nm)"]
            self.tbl.setColumnCount(len(cols))
            tr_header(self.tbl, cols)
            for j in range(CC.DOF):
                for col, text in enumerate([f"J{j + 1}", "—", "—", "—"]):
                    self.tbl.setItem(j, col, QTableWidgetItem(text))
            return
        speeds = res.get("speeds") or []
        cols = [i18n.tr("关节")] + [
            i18n.tr("峰值@{speed:g}", speed=float(s["speed"]))
            for s in speeds] + [
            i18n.tr("死区(Nm)"), i18n.tr("软阈值(Nm)"), i18n.tr("硬阈值(Nm)")]
        self.tbl.setColumnCount(len(cols))
        for col, text in enumerate(cols):
            self.tbl.setHorizontalHeaderItem(col, QTableWidgetItem(text))
        sg = res.get("suggested") or {}
        db = sg.get("deadband") or [0.0] * CC.DOF
        th = sg.get("threshold") or [0.0] * CC.DOF
        hard = sg.get("hard_threshold") or [0.0] * CC.DOF
        for j in range(CC.DOF):
            vals = [f"J{j + 1}"]
            for s in speeds:
                peak = (s.get("peak") or [0.0] * CC.DOF)
                vals.append(f"{float(peak[j]):.4f}")
            vals += [f"{float(db[j]):.4f}", f"{float(th[j]):.4f}",
                     f"{float(hard[j]):.4f}"]
            for col, text in enumerate(vals):
                self.tbl.setItem(j, col, QTableWidgetItem(text))
        speeds_txt = " / ".join(f"{float(s['speed']):g}" for s in speeds)
        applied_txt = i18n.tr("建议阈值已写入 RAM 并完成静止标定") \
            if self._applied else i18n.tr("建议阈值尚未写入设备")
        self.summary_lbl.setText(i18n.tr(
            "速度档位：{speeds} · 静止样本 {static_n} 帧 · 测量配置已关闭；{applied}",
            speeds=speeds_txt,
            static_n=int(((res.get("static") or [{}])[0]).get("count", 0)),
            applied=applied_txt))

    def _refresh(self):
        can = self._can_run()
        running = self._calib_running
        editable = not running
        for w in (self.ed_speeds, self.ed_amps, self.ed_scale, self.spn_static,
                  self.spn_repeats, self.spn_db_margin, self.spn_dyn_margin,
                  self.spn_hard_ratio, self.spn_limit_margin):
            w.setEnabled(editable)
        self.btn_preview.setEnabled(can and not running)
        st = self._st
        state_ok = bool(
            st is not None
            and bool(getattr(st, "enabled", False))
            and int(getattr(st, "joint_fault", 0) or 0) == 0
            and getattr(st, "mode_name", "") not in ("EMERGENCY", "ZERO_G"))
        self.btn_start.setEnabled(
            can and not running and self._armed and not self._fault_blocked
            and state_ok)
        self.btn_cancel.setEnabled(bool(running and self._runner is not None))
        self.btn_apply.setEnabled(
            can and not running and not self._fault_blocked and state_ok
            and self._result is not None)
        self.btn_export.setEnabled(self._result is not None)
