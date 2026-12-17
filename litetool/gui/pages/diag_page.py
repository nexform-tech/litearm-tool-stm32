"""诊断页 —— `diag.kin_bench()` 自检 + 启动原因 + 链路计数。

对应 SDK：`arm.diag.kin_bench()`、`arm.last_reset_reason`、`RobotState.seq`（丢帧差分）。
"""
from __future__ import annotations

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (QGridLayout, QPlainTextEdit, QPushButton,
                             QVBoxLayout, QWidget)

import litearm as pa

from litetool import i18n
from litetool.gui.i18n_ui import TrButton, tr_placeholder, tr_tooltip
from litetool.gui.pages.common import group, note, row
from litetool.gui.widgets import mono_label, static_label


class DiagPage(QWidget):
    bench_req = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._online = False
        self._busy = False
        self._metrics = None

        self.btn_bench = TrButton("运行 KIN_BENCH 自检")
        tr_tooltip(
            self.btn_bench,
            "触发固件运动学/动力学单拍开销自测（固件侧最长窗口 5s，期间控制循环\n"
            "心跳监督豁免）。注意：该命令不检查载荷长度，发出即产生一次真实测量。")
        self.btn_bench.clicked.connect(self.bench_req.emit)

        grid = QGridLayout()
        self.vals = {}
        for r, (key, label) in enumerate((
                ("crc_errors", "固件累计 CRC 坏帧"),
                ("reply_dropped", "应答 FIFO 队满丢弃"),
                ("can_tx_fail", "CAN 发送失败"),
                ("loop_max_kcycle", "控制拍峰值 (kcycle)"),
                ("loop_overruns", "控制拍超预算次数"),
                ("reg_req", "寄存器请求 rq"),
                ("reg_reply", "合法回执 rpy"),
                ("struct_reject", "结构拒收 rdrop"),
                ("save_ack4", "4B 0xAA 应答 raa4"),
                ("cmode_unseen", "CMODE 未回读 cmu"),
                ("cmode_mask", "CMODE MIT 位图"),
                ("cmode_heal", "CMODE 补写 cmb"),
                ("bad_len", "非 8B 坏帧 rxlen"),
                ("rxs_axes", "逐轴状态帧 rxs0..6"),
                ("drops", "上位机接收侧丢帧"),
                ("fps", "状态帧率 (Hz)"),
                ("firmware", "固件版本"),
                ("n_joints", "关节数"),
                ("reset_reason", "上次启动原因"),
                ("fault", "当前故障原因"))):
            grid.addWidget(static_label(label), r // 2, (r % 2) * 2)
            lb = mono_label(420 if key == "rxs_axes" else 150)
            self.vals[key] = lb
            grid.addWidget(lb, r // 2, (r % 2) * 2 + 1)
        g_num = group("链路与运行计数", grid,
                      note("CRC/队满/CAN 失败来自固件侧计数器（KIN_BENCH 回执里的 LINK 行）；"
                           "丢帧是上位机按 seq 差分算的接收侧数字。"
                           "1.14.4 新增 rq/rpy/rdrop/raa4/cmu 与逐轴 rxs0..6（未收到时显示 —）。"))

        self.raw = QPlainTextEdit()
        self.raw.setReadOnly(True)
        tr_placeholder(self.raw,
                       "KIN_BENCH 原文（含逐项计时与 LINK 诊断行）会显示在这里")
        g_raw = group("KIN_BENCH 回执原文", self.raw)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.addLayout(row(self.btn_bench))
        lay.addWidget(g_num)
        lay.addWidget(g_raw, 1)

    # ---------------- 外部状态 ----------------
    def set_online(self, onl: bool):
        self._online = onl
        self._refresh()

    def set_busy(self, busy: bool):
        self._busy = busy
        self._refresh()

    def _refresh(self):
        self.btn_bench.setEnabled(self._online and not self._busy)

    def set_metrics(self, *, drops, fps, firmware, n_joints, reset_reason,
                    fault="—"):
        self._metrics = dict(drops=drops, fps=fps, firmware=firmware,
                             n_joints=n_joints, reset_reason=reset_reason,
                             fault=fault)
        for key, val in (("drops", drops), ("fps", f"{fps:.0f}"),
                         ("firmware", firmware or "—"), ("n_joints", n_joints),
                         ("reset_reason", "—" if reset_reason is None else reset_reason),
                         ("fault", fault or i18n.tr("无"))):
            self.vals[key].setText(str(val))

    def retranslate(self):
        if self._metrics is not None:
            self.set_metrics(**self._metrics)

    def set_bench(self, res):
        """res: `litearm.KinBenchResult`。"""
        self.raw.setPlainText(res.raw)
        link = dict(getattr(res, "link", {}) or {})

        def lv(key):
            return str(link[key]) if key in link else "—"

        cmode = link.get("cmode")
        rxs = " ".join(f"J{i + 1}:{link[f'rxs{i}']}"
                       for i in range(7) if f"rxs{i}" in link)
        for key, val in (("crc_errors", res.crc_errors),
                         ("reply_dropped", res.reply_dropped),
                         ("can_tx_fail", res.can_tx_fail),
                         ("loop_max_kcycle", res.loop_max_kcycle),
                         ("loop_overruns", res.loop_overruns),
                         ("reg_req", lv("rq")),
                         ("reg_reply", lv("rpy")),
                         ("struct_reject", lv("rdrop")),
                         ("save_ack4", lv("raa4")),
                         ("cmode_unseen", lv("cmu")),
                         ("cmode_mask", f"0x{int(cmode):02X}" if cmode is not None else "—"),
                         ("cmode_heal", lv("cmb")),
                         ("bad_len", lv("rxlen")),
                         ("rxs_axes", rxs or "—")):
            self.vals[key].setText(str(val))

    def set_bench_error(self, msg):
        try:
            msg = pa.describe_exc(msg, locale=i18n.sdk_locale()).title
        except Exception:  # noqa: BLE001
            msg = str(msg)
        self.raw.setPlainText(i18n.tr("失败：{msg}", msg=msg))
