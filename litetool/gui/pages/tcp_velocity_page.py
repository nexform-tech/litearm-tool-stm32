"""TCP 速度压力页 —— 末端 TCP 速度测量、实时显示与同步 PTP 往返压力测试。

限制全部来自设备实时值（0x0A motor caps / 0x0E motion / 0x24 q limits），
不写死 24V 或 48V。运动任务由主窗口经运动闸门后提交到 SdkWorker。
"""
from __future__ import annotations

import threading
import time
from collections import deque
from typing import Any, Callable, Dict, List, Optional

import pyqtgraph as pg
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox,
                             QFileDialog, QGridLayout, QLabel, QLineEdit,
                             QMessageBox, QSpinBox, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QWidget)

from litetool import i18n
from litetool.ee_velocity import measure as VMEASURE
from litetool.ee_velocity import runner as VRUNNER
from litetool.ee_velocity.analysis import write_csv
from litetool.gui.i18n_ui import (TrButton, TrCheckBox, TrLabel, tr_header,
                                  tr_items, tr_tooltip)
from litetool.gui.pages.common import LockBanner, group, hint, note, row, spin

_LIMIT_ROWS = (
    ("speed_limit", "speed_limit"),
    ("vel_max", "vel_max"),
    ("acc_max", "acc_max"),
    ("jerk", "jerk"),
    ("q_min", "q_min"),
    ("q_max", "q_max"),
    ("speed_hw_max", "speed_hw_max"),
    ("mit_dq_max", "mit_dq_max"),
)
_CAPS_KEYS = ("speed_hw_max", "mit_dq_max")


def _parse_floats(text: str, what: str) -> List[float]:
    parts = [p.strip() for p in text.replace("，", ",").split(",") if p.strip()]
    try:
        return [float(p) for p in parts]
    except ValueError as e:
        raise ValueError(i18n.tr("{what} 不是有效的数字列表", what=what)) from e


class TcpVelocityPage(QWidget):
    #: 运行测试请求（由主窗口走运动闸门与二次确认后提交）
    run_req = pyqtSignal(dict)
    #: 运行中进度（worker 线程 emit，Qt 自动排队到 GUI 线程）
    progress = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._online = False
        self._busy = False
        self._armed = False
        self._fault_blocked = False
        self._submit: Optional[Callable[..., Any]] = None
        self._log: Optional[Callable[[str], None]] = None
        self._limits: Optional[dict] = None
        self._prepared: Optional[dict] = None
        self._candidates: List[dict] = []
        self._candidate_kind = ""
        self._results: List[Any] = []
        self._running = False
        self.cancel_event = threading.Event()
        self._plot_t: deque = deque(maxlen=600)
        self._plot_jac: deque = deque(maxlen=600)
        self._plot_fd: deque = deque(maxlen=600)
        self._status_src = ""
        self._status_fmt: dict = {}
        self._build_ui()
        self.progress.connect(self._on_progress)
        self._refresh()

    # ================= 界面 =================
    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(6)
        self.banner = LockBanner()
        lay.addWidget(self.banner)

        # ---- 准备：实时限制 + FK 对拍 ----
        self.btn_prepare = TrButton("读取设备限制 / FK 对拍")
        self.btn_prepare.clicked.connect(self._on_prepare)
        self.prep_lbl = QLabel("—")
        self.prep_lbl.setWordWrap(True)
        self.limits_table = QTableWidget(len(_LIMIT_ROWS), 8)
        tr_header(self.limits_table, ["参数"] + [f"J{i + 1}" for i in range(7)])
        self.limits_table.verticalHeader().setVisible(False)
        self.limits_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        for ri, (_key, label) in enumerate(_LIMIT_ROWS):
            it = QTableWidgetItem(label)
            it.setFlags(Qt.ItemIsEnabled)
            self.limits_table.setItem(ri, 0, it)
            for j in range(7):
                c = QTableWidgetItem("—")
                c.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                c.setFlags(Qt.ItemIsEnabled)
                self.limits_table.setItem(ri, 1 + j, c)
        self.limits_table.resizeColumnsToContents()
        g_prep = group(
            "当前设备限制 / 运动学对拍（只读，来自 0x0A / 0x0E / 0x24）",
            row(self.btn_prepare, self.prep_lbl),
            self.limits_table,
            note("所有搜索、速度校验和压力测试都使用这里读到的当前设备限制；"
                 "不写死 24V/48V。修改运动限制后重新读取即可生效。"),
        )
        lay.addWidget(g_prep)

        # ---- 实时 TCP 速度 ----
        self.live_lbl = QLabel("—")
        self.live_lbl.setStyleSheet(
            "color:#61afef;font-family:'DejaVu Sans Mono';font-size:14px;")
        self.live_calc = TrLabel(
            "计算方式：雅可比法 v_tcp = ||Jv(q) · dq||（frame=flange，取世界对齐几何雅可比前 3 行）；"
            "FK 差分 v_fd[i] = ||(p(q[i+1]) − p(q[i−1])) / (t[i+1] − t[i−1])||。"
            "两套结果互相对照；每段显示 frames / duration / eff_hz / FK 对拍误差。")
        self.live_calc.setWordWrap(True)
        self.live_calc.setStyleSheet("color:#c8c8c8;")
        self.plot = pg.PlotWidget()
        self.plot.setMinimumHeight(190)
        self.plot.setLabel("bottom", "t (s)")
        self.plot.setLabel("left", "TCP speed (m/s)")
        self.plot.showGrid(x=True, y=True, alpha=0.3)
        self.curve_jac = self.plot.plot([], [], pen=pg.mkPen("#61afef", width=2),
                                        name="Jacobian")
        self.curve_fd = self.plot.plot([], [], pen=pg.mkPen("#e5c07b", width=2),
                                       name="FK diff")
        self.plot.addLegend()
        g_live = group("实时 TCP 速度（雅可比法 / FK 差分）",
                       self.live_lbl, self.live_calc, self.plot)
        lay.addWidget(g_live)

        # ---- 场景参数 ----
        self.scenario = QComboBox()
        tr_items(self.scenario, [
            ("单轴扫描", "axes"),
            ("组合扫描", "combo"),
            ("随机大行程", "random"),
            ("指定目标多倍率验证", "verify"),
            ("同步 PTP 极限往返压力", "sync_repeat"),
            ("move_js 直通（实验）", "direct_drive"),
        ])
        self.scenario.currentIndexChanged.connect(self._sync_fields)
        self.speed = spin(0.05, 1.0, 0.3, 0.05, 2)
        self.high_ok = TrCheckBox("确认工作空间已清空、急停可及（>0.5 倍率必需）")

        self.axes_edit = QLineEdit("all")
        self.travel = spin(0.05, 3.0, 0.8, 0.05, 2)
        self.extend_cb = TrCheckBox("追加水平姿态与 J1 摆动（--extend）")
        self.random_n = QSpinBox()
        self.random_n.setRange(1, 100)
        self.random_n.setValue(8)
        self.seed = QSpinBox()
        self.seed.setRange(0, 999999)
        self.seed.setValue(11)
        self.target_edit = QLineEdit("0,0,0,0,0,0,0")
        self.speeds_edit = QLineEdit("0.5,1.0")
        self.start_edit = QLineEdit(",".join(f"{v:g}" for v in VMEASURE.TOP_START))
        self.delta_edit = QLineEdit(",".join(f"{v:g}" for v in VMEASURE.TOP_DELTA))
        self.repeat = QSpinBox()
        self.repeat.setRange(1, 200)
        self.repeat.setValue(3)
        self.pause = spin(0.0, 10.0, 0.4, 0.1, 2)
        self.temp_limit = spin(20.0, 120.0, 75.0, 1.0, 1)
        self.search_top = QSpinBox()
        self.search_top.setRange(1, 20)
        self.search_top.setValue(5)
        self.search_n = QSpinBox()
        self.search_n.setRange(500, 500000)
        self.search_n.setSingleStep(1000)
        self.search_n.setValue(20000)
        self.btn_search_sync = TrButton("搜索同步 PTP 候选")
        self.btn_search_sync.clicked.connect(lambda: self._on_search("sync"))
        self.btn_search_opt = TrButton("离线最优姿态搜索")
        self.btn_search_opt.clicked.connect(lambda: self._on_search("optimal"))
        self.cand_table = QTableWidget(0, 4)
        self.cand_table.setHorizontalHeaderLabels(
            ["#", "predicted m/s", "start", "delta / signs"])
        self.cand_table.verticalHeader().setVisible(False)
        self.cand_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.cand_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.cand_table.setMaximumHeight(130)
        self.btn_use_cand = TrButton("填入选中候选")
        self.btn_use_cand.clicked.connect(self._use_candidate)
        self.cand_lbl = QLabel("—")
        self.pose_edit = QLineEdit("0,0,0,0,0,0,0")
        self.signs_edit = QLineEdit("1,-1,1,-1,1,-1,-1")
        self.ramp = spin(0.05, 3.0, 0.30, 0.05, 2)
        self.margin = spin(0.02, 0.6, 0.25, 0.01, 2)
        self.max_s = spin(0.1, 10.0, 2.0, 0.1, 2)
        self.stop_s = spin(0.02, 1.0, 0.12, 0.01, 2)

        grid = QGridLayout()
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(4)
        grid.addWidget(TrLabel("场景"), 0, 0)
        grid.addWidget(self.scenario, 0, 1)
        grid.addWidget(TrLabel("速度倍率 (0..1)"), 0, 2)
        grid.addWidget(self.speed, 0, 3)
        grid.addWidget(self.high_ok, 0, 4)
        grid.addWidget(TrLabel("单轴 轴列表 / 行程"), 1, 0)
        grid.addWidget(self.axes_edit, 1, 1)
        grid.addWidget(self.travel, 1, 2)
        grid.addWidget(self.extend_cb, 1, 3)
        grid.addWidget(TrLabel("随机 次数 / seed"), 2, 0)
        grid.addWidget(self.random_n, 2, 1)
        grid.addWidget(self.seed, 2, 2)
        grid.addWidget(TrLabel("指定目标 q(7)"), 3, 0)
        grid.addWidget(self.target_edit, 3, 1)
        grid.addWidget(TrLabel("倍率列表"), 3, 2)
        grid.addWidget(self.speeds_edit, 3, 3)
        grid.addWidget(TrLabel("同步PTP 起点 q(7)"), 4, 0)
        grid.addWidget(self.start_edit, 4, 1)
        grid.addWidget(TrLabel("行程 delta(7)"), 4, 2)
        grid.addWidget(self.delta_edit, 4, 3)
        grid.addWidget(TrLabel("往返次数 / 暂停(s) / 温度上限(°C)"), 5, 0)
        hb = row(self.repeat, self.pause, self.temp_limit)
        grid.addLayout(hb, 5, 1, 1, 4)
        grid.addWidget(TrLabel("直通 pose(7) / signs(7)"), 6, 0)
        grid.addWidget(self.pose_edit, 6, 1)
        grid.addWidget(self.signs_edit, 6, 2)
        grid.addWidget(TrLabel("ramp / margin / max_s / stop_s"), 7, 0)
        grid.addLayout(row(self.ramp, self.margin, self.max_s, self.stop_s), 7, 1, 1, 4)
        grid.addWidget(TrLabel("搜索 top / 随机采样数"), 8, 0)
        grid.addLayout(row(self.search_top, self.search_n), 8, 1)
        grid.addLayout(row(self.btn_search_sync, self.btn_search_opt), 8, 2, 1, 3)
        grid.addWidget(self.cand_table, 9, 0, 1, 4)
        grid.addLayout(row(self.btn_use_cand, self.cand_lbl), 10, 0, 1, 4)
        g_scene = group("场景与参数", grid,
                        note("同步 PTP 候选搜索和离线姿态搜索使用当前设备限制；"
                             "历史最快路径仅作参考预设。"),
                        hint("⚠ >50% 倍率必须勾选确认；运行前自动把全局调速器复位 100%，"
                             "结束后恢复。开始前请确认工作空间清空、急停可及。"))
        lay.addWidget(g_scene)

        self.btn_run = TrButton("开始测试 / 压力")
        self.btn_run.clicked.connect(self._on_run)
        self.btn_stop = TrButton("停止（当前动作结束后）")
        self.btn_stop.clicked.connect(self._on_stop)
        self.btn_export = TrButton("导出 CSV")
        self.btn_export.clicked.connect(self._on_export)
        self.status_lbl = TrLabel("—")
        self.status_lbl.setWordWrap(True)
        lay.addLayout(row(self.btn_run, self.btn_stop, self.btn_export))
        lay.addWidget(self.status_lbl)

        # ---- 结果 & 过程数据 ----
        self.res_table = QTableWidget(0, 8)
        self.res_table.setHorizontalHeaderLabels(
            ["label", "frames", "duration_s", "eff_hz", "dq_peak (rad/s)",
             "tcp_jac (m/s)", "tcp_fd (m/s)", "jac-fd"])
        self.res_table.verticalHeader().setVisible(False)
        self.res_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.res_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.res_table.itemSelectionChanged.connect(self._show_process)
        self.res_table.setMaximumHeight(160)
        self.proc_table = QTableWidget(0, 17)
        self.proc_table.setHorizontalHeaderLabels(
            ["t_s"] + [f"q{i + 1}" for i in range(7)]
            + [f"dq{i + 1}" for i in range(7)] + ["tcp_jac", "tcp_fd"])
        self.proc_table.verticalHeader().setVisible(False)
        self.proc_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.proc_table.setMaximumHeight(220)
        self.summary_lbl = QLabel("—")
        self.summary_lbl.setWordWrap(True)
        self.summary_lbl.setStyleSheet("color:#98c379;")
        g_res = group("测试结果 / 过程数据",
                      self.res_table, self.summary_lbl, self.proc_table,
                      note("选中结果行可查看该段逐帧 q / dq / TCP 速度（雅可比与 FK 差分）；"
                           "完整数据用 [导出 CSV]"))
        lay.addWidget(g_res)
        lay.addStretch(1)
        self._sync_fields()

    # ================= 外部注入 =================
    def set_log(self, fn):
        self._log = fn

    def set_submit(self, fn):
        self._submit = fn
        self._busy = False
        self._refresh()

    def set_online(self, onl: bool):
        self._online = bool(onl)
        if not self._online:
            self._running = False
            self.cancel_event.set()
        self._refresh()

    def set_busy(self, busy: bool):
        self._busy = bool(busy)
        self._refresh()

    def set_armed(self, armed: bool):
        self._armed = bool(armed)
        self._refresh()

    def set_fault_blocked(self, blocked: bool):
        self._fault_blocked = bool(blocked)
        self._refresh()

    def _log_line(self, text: str):
        if self._log is not None:
            self._log(text)

    def _refresh(self):
        can = self._online and not self._busy
        ready = self.banner.set_gate(
            online=self._online, can_move=self._armed,
            fault_blocked=self._fault_blocked)
        self.btn_prepare.setEnabled(can and not self._running)
        self.btn_search_sync.setEnabled(can and not self._running)
        self.btn_search_opt.setEnabled(can and not self._running)
        self.btn_use_cand.setEnabled(bool(self._candidates) and not self._running)
        self.btn_run.setEnabled(ready and not self._busy and not self._running)
        self.btn_stop.setEnabled(self._running)
        self.btn_export.setEnabled(bool(self._results) and not self._running)
        self.scenario.setEnabled(can and not self._running)

    def _sync_fields(self):
        sc = self.scenario.currentData()
        for w in (self.axes_edit, self.travel, self.extend_cb):
            w.setEnabled(sc == "axes")
        for w in (self.random_n, self.seed):
            w.setEnabled(sc == "random")
        for w in (self.target_edit, self.speeds_edit):
            w.setEnabled(sc == "verify")
        for w in (self.start_edit, self.delta_edit, self.repeat, self.pause,
                  self.temp_limit, self.btn_search_sync, self.btn_use_cand):
            w.setEnabled(sc == "sync_repeat")
        for w in (self.pose_edit, self.signs_edit, self.ramp, self.margin,
                  self.max_s, self.stop_s):
            w.setEnabled(sc == "direct_drive")
        self.btn_search_opt.setEnabled(self._online and not self._busy and sc == "direct_drive")

    def retranslate(self):
        self.status_lbl.setText(i18n.tr(self._status_src, **self._status_fmt)
                                if self._status_src else "—")
        self._refresh()

    # ================= 准备 =================
    def _on_prepare(self):
        if self._submit is None or not self._online:
            return
        self._busy = True
        self._refresh()
        self.status_lbl.setText(i18n.tr("读取设备限制 / FK 对拍…"))
        self._submit(i18n.tr("TCP测试读取限制"), VRUNNER.prepare,
                     self._on_prepare_done)

    def _on_prepare_done(self, res):
        self._busy = False
        self._refresh()
        if res is None or not res.ok:
            err = getattr(res, "text", i18n.tr("未执行"))
            self.status_lbl.setText(i18n.tr("读取失败: {err}", err=err))
            self._log_line(i18n.tr("[ERR] TCP测试[准备] {err}", err=err))
            return
        val = res.value or {}
        self._prepared = val
        self._limits = val.get("limits")
        self._show_limits(self._limits)
        self.prep_lbl.setText(i18n.tr(
            "固件 {fw} · {n} 关节 · 状态 {state} · FK 对拍误差 {err:.2f} mm",
            fw=val.get("firmware", "?"), n=val.get("n", 0),
            state=i18n.tr("已使能") if val.get("enabled") else i18n.tr("未使能"),
            err=float(val.get("fk_error_mm", float("nan")))))
        self.status_lbl.setText(i18n.tr("设备限制读取完成"))
        self._log_line(i18n.tr("[OK] TCP测试[准备] 固件 {fw}, FK 对拍 {err:.2f} mm",
                              fw=val.get("firmware", "?"),
                              err=float(val.get("fk_error_mm", float("nan")))))

    def _show_limits(self, limits: Optional[dict]):
        if not limits:
            return
        caps = limits.get("caps") or {}
        for ri, (key, _label) in enumerate(_LIMIT_ROWS):
            vals = None
            if key in _CAPS_KEYS:
                vals = caps.get(key) if isinstance(caps, dict) else None
            else:
                vals = limits.get(key)
            for j in range(7):
                it = self.limits_table.item(ri, 1 + j)
                if vals is not None and j < len(vals):
                    it.setText(f"{float(vals[j]):.3f}")
                else:
                    it.setText("—")

    # ================= 搜索 =================
    def _on_search(self, kind: str):
        if self._submit is None or not self._online:
            return
        opts = {"top": int(self.search_top.value()),
                "n_random": int(self.search_n.value())}
        self._busy = True
        self._refresh()
        self.status_lbl.setText(i18n.tr("离线搜索中…"))
        fn = (VRUNNER.search_sync if kind == "sync" else VRUNNER.search_optimal)
        self._submit(i18n.tr("TCP测速搜索"),
                     lambda arm, f=fn, o=opts: f(arm, o),
                     lambda res, k=kind: self._on_search_done(res, k))

    def _on_search_done(self, res, kind: str):
        self._busy = False
        self._refresh()
        if res is None or not res.ok:
            err = getattr(res, "text", i18n.tr("未执行"))
            self.status_lbl.setText(i18n.tr("搜索失败: {err}", err=err))
            self._log_line(i18n.tr("[ERR] TCP测试[搜索] {err}", err=err))
            return
        val = res.value or {}
        self._candidates = list(val.get("candidates") or [])
        self._candidate_kind = kind
        if val.get("limits"):
            self._limits = val["limits"]
            self._show_limits(self._limits)
        self._fill_candidates()
        self.status_lbl.setText(i18n.tr(
            "搜索完成: {n} 个候选，耗时 {t:.2f} s",
            n=len(self._candidates), t=float(val.get("elapsed_s", 0.0))))
        self._log_line(i18n.tr("[OK] TCP测试[搜索] {kind}: {n} 候选",
                              kind=kind, n=len(self._candidates)))

    def _fill_candidates(self):
        self.cand_table.setRowCount(0)
        for i, c in enumerate(self._candidates):
            r = self.cand_table.rowCount()
            self.cand_table.insertRow(r)
            self.cand_table.setItem(r, 0, QTableWidgetItem(str(i)))
            self.cand_table.setItem(r, 1, QTableWidgetItem(f"{float(c.get('predicted', 0.0)):.3f}"))
            if "delta" in c:
                self.cand_table.setItem(r, 2, QTableWidgetItem(
                    ",".join(f"{v:.4g}" for v in c.get("start", []))))
                self.cand_table.setItem(r, 3, QTableWidgetItem(
                    ",".join(f"{v:.4g}" for v in c.get("delta", []))))
            else:
                self.cand_table.setItem(r, 2, QTableWidgetItem(
                    ",".join(f"{v:.4g}" for v in c.get("start", []))))
                self.cand_table.setItem(r, 3, QTableWidgetItem(
                    ",".join(str(int(v)) for v in c.get("signs", []))))
        self.btn_use_cand.setEnabled(bool(self._candidates) and not self._running)

    def _use_candidate(self):
        row = self.cand_table.currentRow()
        if row < 0 or row >= len(self._candidates):
            return
        c = self._candidates[row]
        if "delta" in c:
            self.start_edit.setText(",".join(f"{v:.6g}" for v in c["start"]))
            self.delta_edit.setText(",".join(f"{v:.6g}" for v in c["delta"]))
            self.cand_lbl.setText(i18n.tr("已填入候选 #{n}", n=row))
        else:
            self.pose_edit.setText(",".join(f"{v:.6g}" for v in c["start"]))
            self.signs_edit.setText(",".join(str(int(v)) for v in c.get("signs", [])))
            self.cand_lbl.setText(i18n.tr("已填入姿态候选 #{n}", n=row))

    # ================= 运行 =================
    def _on_run(self):
        if not self._online:
            return
        speed = float(self.speed.value())
        if speed > 0.5 and not self.high_ok.isChecked():
            QMessageBox.warning(
                self, i18n.tr("需要高速确认"),
                i18n.tr("速度倍率 > 0.5 前请勾选：确认工作空间已清空、急停可及。"))
            return
        sc = self.scenario.currentData()
        payload: Dict[str, Any] = {"scenario": sc, "speed": speed}
        try:
            if sc == "axes":
                txt = self.axes_edit.text().strip().lower()
                if txt in ("", "all"):
                    payload["axes"] = []
                else:
                    payload["axes"] = [int(x) for x in txt.split(",") if x.strip()]
                payload["travel"] = float(self.travel.value())
                payload["extend"] = bool(self.extend_cb.isChecked())
            elif sc == "random":
                payload["n"] = int(self.random_n.value())
                payload["seed"] = int(self.seed.value())
            elif sc == "verify":
                payload["target"] = _parse_floats(self.target_edit.text(), i18n.tr("target"))
                payload["speeds"] = _parse_floats(self.speeds_edit.text(), i18n.tr("speeds"))
            elif sc == "sync_repeat":
                payload["start"] = _parse_floats(self.start_edit.text(), i18n.tr("start"))
                payload["delta"] = _parse_floats(self.delta_edit.text(), i18n.tr("delta"))
                payload["repeat"] = int(self.repeat.value())
                payload["pause"] = float(self.pause.value())
                payload["temp_limit"] = float(self.temp_limit.value())
            elif sc == "direct_drive":
                payload["pose"] = _parse_floats(self.pose_edit.text(), i18n.tr("pose"))
                payload["signs"] = _parse_floats(self.signs_edit.text(), i18n.tr("signs"))
                payload["ramp"] = float(self.ramp.value())
                payload["margin"] = float(self.margin.value())
                payload["max_s"] = float(self.max_s.value())
                payload["stop_s"] = float(self.stop_s.value())
        except ValueError as e:
            QMessageBox.critical(self, i18n.tr("参数错误"), str(e))
            return
        self.run_req.emit(payload)

    def begin_run(self):
        """由主窗口在确认后调用：清空上一轮结果并进入运行态。"""
        self._running = True
        self._busy = True
        self.cancel_event.clear()
        self._results = []
        self._plot_t.clear(); self._plot_jac.clear(); self._plot_fd.clear()
        self.curve_jac.setData([], [])
        self.curve_fd.setData([], [])
        self.res_table.setRowCount(0)
        self.proc_table.setRowCount(0)
        self.summary_lbl.setText("—")
        self.live_lbl.setText("—")
        self.status_lbl.setText(i18n.tr("运行中…"))
        self._refresh()

    def run_worker(self, payload: dict):
        return lambda arm: VRUNNER.run_scenario(
            arm, payload, progress=self.progress.emit, cancel=self.cancel_event)

    def _on_stop(self):
        self.cancel_event.set()
        self.btn_stop.setEnabled(False)
        self.status_lbl.setText(i18n.tr("已请求停止：当前动作结束后停止"))

    def _on_run_done(self, res):
        self._running = False
        self._busy = False
        self._refresh()
        if res is None or not res.ok:
            err = getattr(res, "text", i18n.tr("未执行"))
            self.status_lbl.setText(i18n.tr("运行失败: {err}", err=err))
            self._log_line(i18n.tr("[ERR] TCP测试[运行] {err}", err=err))
            return
        val = res.value or {}
        results = list(val.get("results") or [])
        self._results = results
        if val.get("limits"):
            self._limits = val["limits"]
            self._show_limits(self._limits)
        self._fill_results()
        msg = ""
        if val.get("aborted"):
            msg = i18n.tr("测试中止: {msg}", msg=val.get("message", ""))
            self.status_lbl.setText(msg)
            self._log_line(i18n.tr("[WARN] TCP测试[运行] {msg}", msg=msg))
        else:
            self.status_lbl.setText(i18n.tr(
                "测试完成: {n} 段，耗时 {t:.2f} s · FK 对拍 {err:.2f} mm",
                n=len(results), t=float(val.get("elapsed_s", 0.0)),
                err=float(val.get("fk_error_mm", float("nan")))))
            self._log_line(i18n.tr("[OK] TCP测试[运行] {n} 段", n=len(results)))
        if val.get("message") and not val.get("aborted"):
            self._log_line(i18n.tr("[WARN] TCP测试[运行] {msg}", msg=val["message"]))
        self._refresh()

    def _fill_results(self):
        self.res_table.setRowCount(0)
        for r in self._results:
            row_i = self.res_table.rowCount()
            self.res_table.insertRow(row_i)
            dq = ",".join(f"{x:.2f}" for x in r.dq_peak)
            vals = [r.label, str(r.frames), f"{r.duration_s:.3f}",
                    f"{r.eff_hz:.1f}", dq, f"{r.tcp_jac_peak:.4f}",
                    f"{r.tcp_fd_peak:.4f}",
                    f"{r.tcp_jac_peak - r.tcp_fd_peak:+.4f}"]
            for ci, v in enumerate(vals):
                self.res_table.setItem(row_i, ci, QTableWidgetItem(v))
        if self._results:
            best = max(self._results, key=lambda r: r.tcp_jac_peak)
            self.summary_lbl.setText(i18n.tr(
                "最大 TCP 速度: {jac:.3f} m/s ({label}) · FK 差分 {fd:.3f} m/s",
                jac=best.tcp_jac_peak, label=best.label, fd=best.tcp_fd_peak))
            self.res_table.selectRow(0)
            self._show_process()
        else:
            self.summary_lbl.setText("—")

    def _show_process(self):
        self.proc_table.setRowCount(0)
        row_i = self.res_table.currentRow()
        if row_i < 0 or row_i >= len(self._results):
            return
        r = self._results[row_i]
        if r.times is None or r.q is None or r.dq is None:
            return
        n = min(len(r.times), 3000)
        self.proc_table.setRowCount(n)
        for i in range(n):
            self.proc_table.setItem(i, 0, QTableWidgetItem(f"{r.times[i]:.4f}"))
            for j in range(min(7, r.q.shape[1])):
                self.proc_table.setItem(i, 1 + j, QTableWidgetItem(f"{r.q[i, j]:.4f}"))
            for j in range(min(7, r.dq.shape[1])):
                self.proc_table.setItem(i, 8 + j, QTableWidgetItem(f"{r.dq[i, j]:.4f}"))
            self.proc_table.setItem(i, 15, QTableWidgetItem(f"{r.v_jac[i]:.4f}"))
            self.proc_table.setItem(i, 16, QTableWidgetItem(f"{r.v_fd[i]:.4f}"))

    def _on_progress(self, p: dict):
        if not isinstance(p, dict):
            return
        phase = p.get("phase")
        if phase == "live":
            t = float(p.get("t", 0.0))
            vj = float(p.get("v_jac", 0.0))
            vf = float(p.get("v_fd", 0.0))
            if not self._plot_t:
                self._t0 = t
            self._plot_t.append(t - getattr(self, "_t0", t))
            self._plot_jac.append(vj)
            self._plot_fd.append(vf)
            self.curve_jac.setData(list(self._plot_t), list(self._plot_jac))
            self.curve_fd.setData(list(self._plot_t), list(self._plot_fd))
            dq = p.get("dq") or []
            dq_peak = max((abs(float(x)) for x in dq), default=0.0)
            self.live_lbl.setText(i18n.tr(
                "实时 Jac: {vj:.3f} m/s · FD: {vf:.3f} m/s · 峰值: {peak:.3f} m/s · "
                "最大|dq|: {dq:.3f} rad/s · 温度: {temp:.1f}°C · {label}",
                vj=vj, vf=vf, peak=float(p.get("max_tcp", vj)), dq=dq_peak,
                temp=float(p.get("temp", 0.0)), label=p.get("label", "")))
        elif phase == "leg":
            self.status_lbl.setText(i18n.tr(
                "压力进度 {done}/{total} · {label} · TCP {jac:.3f} m/s",
                done=p.get("done", 0), total=p.get("total", 0),
                label=p.get("label", ""), jac=float(p.get("tcp_jac", 0.0))))
        elif phase == "start":
            self.status_lbl.setText(i18n.tr(
                "开始 {sc} · 倍率 {sp:.2f} · FK 对拍 {err:.2f} mm",
                sc=p.get("scenario", ""), sp=float(p.get("speed", 0.0)),
                err=float(p.get("fk_error_mm", float("nan")))))
        elif phase == "search":
            self.status_lbl.setText(i18n.tr("离线搜索中…"))

    # ================= 导出 =================
    def _on_export(self):
        if not self._results:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, i18n.tr("导出过程数据 CSV"), "tcp_velocity.csv",
            i18n.tr("CSV 文件 (*.csv);;所有文件 (*)"))
        if not path:
            return
        try:
            n = write_csv(path, [(r.label, r) for r in self._results])
            self.status_lbl.setText(i18n.tr("已导出 {n} 行到 {path}", n=n, path=path))
            self._log_line(i18n.tr("[OK] TCP测试[导出] {n} 行 -> {path}", n=n, path=path))
        except Exception as e:  # noqa: BLE001
            self.status_lbl.setText(i18n.tr("导出失败: {err}", err=e))
            self._log_line(i18n.tr("[ERR] TCP测试[导出] {err}", err=e))
