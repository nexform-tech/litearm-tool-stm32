"""诊断页 —— `diag.kin_bench()` 自检 + 启动原因 + 链路计数。

对应 SDK：`arm.diag.kin_bench()`、`arm.last_reset_reason`、`RobotState.seq`（丢帧差分）。
"""
from __future__ import annotations

import time
from typing import Any, Optional

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (QComboBox, QGridLayout, QPlainTextEdit, QPushButton,
                             QVBoxLayout, QWidget)

import litearm as pa

from litetool import i18n
from litetool.health import HealthMonitor
from litetool.gui.i18n_ui import TrButton, tr_items, tr_placeholder, tr_tooltip
from litetool.gui.pages.common import group, note, row
from litetool.gui.widgets import mono_label, static_label


class DiagPage(QWidget):
    bench_req = pyqtSignal()
    ik_load_start = pyqtSignal()
    ik_load_stop = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._online = False
        self._busy = False
        self._metrics = None
        self._health_mon = HealthMonitor()
        self._health_snap: Any = None
        self._health: Any = None
        self._health_ts: Optional[float] = None
        self._max_temp_c: Optional[float] = None
        self._max_temp_joint: Optional[int] = None
        self._ik_running = False
        self._ik_stats: Any = None
        self._ik_error: Optional[str] = None
        self._health_prev: Any = None

        self.btn_bench = TrButton("运行 KIN_BENCH 自检")
        tr_tooltip(
            self.btn_bench,
            "触发固件运动学/动力学单拍开销自测（固件侧最长窗口 5s，期间控制循环\n"
            "心跳监督豁免）。注意：该命令不检查载荷长度，发出即产生一次真实测量。")
        self.btn_bench.clicked.connect(self.bench_req.emit)

        # ---------------- STM32 健康快照（1.21.0+，1Hz 静默轮询） ----------------
        hgrid = QGridLayout()
        self.health_vals = {}
        for r, (key, label) in enumerate((
                ("health_status", "健康状态"),
                ("health_age", "快照年龄"),
                ("cpu_load", "控制拍负载（最近/峰值）"),
                ("cpu_total", "估算总负载（控制拍 + IK）"),
                ("cpu_overrun", "超预算（累计/新增）"),
                ("can_rx_lost", "CAN RX 丢帧 F0/F1"),
                ("can_tx_fail", "CAN TX 失败（累计/新增）"),
                ("usb_drops", "USB 应答/TX 丢弃"),
                ("usb_crc", "USB CRC / CAN 非法帧"),
                ("can_bus", "CAN 总线状态"),
                ("can_err_events", "CAN 错误事件 BO/EP/EW/PEA/PED"),
                ("uptime", "运行时间"),
                ("log_buf", "采集缓冲占用"),
                ("mem", "Flash / RAM 静态占用"),
                ("motor_temp", "最高电机温度"))):
            hgrid.addWidget(static_label(label), r // 2, (r % 2) * 2)
            lb = mono_label(260)
            self.health_vals[key] = lb
            hgrid.addWidget(lb, r // 2, (r % 2) * 2 + 1)
        g_health = group(
            "STM32 健康（0x64 只读快照）", hgrid,
            note("仅观测，不替代固件安全保护。在线期间每 1 秒后台静默查询一次（不受"
                 "页面切换/运动阻挡）；累计计数器同时显示本次新增量（+N）。"
                 "CPU 控制拍负载 = 耗时 ÷ 周期预算；温度取当前关节 t_mos/t_coil 最大值，"
                 "电机温度告警沿用 85°C。"))

        # ---------------- IK 100Hz 负载测试（固件 0x42，不执行结果） ----------------
        self.btn_ik_start = TrButton("开始 IK 100Hz 测试")
        self.btn_ik_stop = TrButton("停止 IK 测试")
        tr_tooltip(self.btn_ik_start,
                   "持续按 100Hz 调用固件后台 IK（0x42），只统计速率/延迟/失败，"
                   "不发送任何运动帧、不执行 IK 结果。\n"
                   "目标位姿与种子在启动时取一次当前位姿/关节状态。")
        tr_tooltip(self.btn_ik_stop, "停止当前 IK 负载测试（最多等待一次在途请求返回）")
        self.btn_ik_start.clicked.connect(self.ik_load_start.emit)
        self.btn_ik_stop.clicked.connect(self.ik_load_stop.emit)
        self.ik_mode = QComboBox()
        tr_items(self.ik_mode, [
            ("当前位姿（基线）", "current"),
            ("小扰动（目标每拍变化）", "small"),
            ("大扰动（压力）", "stress"),
        ])
        self.ik_mode.setCurrentIndex(1)
        tr_tooltip(self.ik_mode,
                   "当前位姿：目标=当前 TCP，IK 求解最简单（基线）。\n"
                   "小扰动：目标位姿每拍按圆周/正弦偏移 ±3cm / ±0.08rad（更接近真实跟踪负载）。\n"
                   "大扰动：±10cm / ±0.30rad（压力测试，可能部分目标不可达/变慢）。")
        ikgrid = QGridLayout()
        self.ik_vals = {}
        for r, (key, label) in enumerate((
                ("ik_status", "状态"),
                ("ik_rate", "速率 Hz（实际 / 目标）"),
                ("ik_count", "请求（成功 / 总数）"),
                ("ik_errors", "失败（IK / 忙 / 超时 / 其他）"),
                ("ik_latency", "延迟 ms（平均 / 最大 / P95）"),
                ("ik_late", "周期落后次数"),
                ("ik_elapsed", "运行时间"),
                ("ik_fw_time", "固件 IK 耗时 µs（平均 / 最大）"),
                ("ik_fw_duty", "IK 占空比 %（平均 / 最大）"),
                ("ik_total", "估算总负载（控制拍 + IK）"))):
            ikgrid.addWidget(static_label(label), r // 2, (r % 2) * 2)
            lb = mono_label(260)
            self.ik_vals[key] = lb
            ikgrid.addWidget(lb, r // 2, (r % 2) * 2 + 1)
        g_ik = group(
            "IK 100Hz 负载测试（固件 0x42，结果不执行）",
            row(self.btn_ik_start, self.btn_ik_stop, static_label("目标"), self.ik_mode),
            ikgrid,
            note("只发送固件 IK 查询请求，不会下发任何运动帧。固件 IK 在后台主循环"
                 "执行；固件 DWT 周期统计给出真实求解耗时与占空比（= 耗时 ÷ 10ms 周期），"
                 "估算总负载 = 控制拍负载 + IK 平均占空比（老化轨迹可代表下发/控制环负载）。"
                 "运行期间请勿同时执行 move_p/笛卡尔规划（共用固件后台求解槽）。"))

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
        lay.addWidget(g_health)
        lay.addWidget(g_ik)
        lay.addWidget(g_num)
        lay.addWidget(g_raw, 1)
        self._render_ik_load()
        self._refresh()

    # ---------------- 外部状态 ----------------
    def set_online(self, onl: bool):
        onl = bool(onl)
        changed = onl != self._online
        self._online = onl
        if changed:
            self._health_mon.reset()
            self._health_snap = None
            self._health = None
            self._health_ts = None
            if not onl:
                self._max_temp_c = None
                self._max_temp_joint = None
        self._render_health()
        self._render_motor_temp()
        self._refresh()

    # ---------------- STM32 健康快照 ----------------
    @property
    def health_unsupported(self) -> bool:
        return self._health_mon.unsupported

    def reset_health(self) -> None:
        self._health_mon.reset()
        self._health_snap = None
        self._health = None
        self._health_ts = None

    def set_health_snapshot(self, snap: Any, now: Optional[float] = None) -> None:
        now = time.monotonic() if now is None else now
        self._health_prev = self._health_mon.prev
        self._health_snap = snap
        self._health_ts = now
        self._health = self._health_mon.accept(snap, now, ik_active=self._ik_running)
        self._render_health(now)
        self._render_ik_load()

    def set_health_error(self, now: Optional[float] = None,
                         unsupported: bool = False) -> None:
        now = time.monotonic() if now is None else now
        if unsupported:
            self._health_mon.mark_unsupported(now)
        else:
            self._health_mon.fail(now)
        self._render_health(now)

    def update_from(self, st: Any) -> None:
        """从 100Hz 状态取当前最高电机温度（不产生任何总线访问）。"""
        if st is None:
            self._max_temp_c = None
            self._max_temp_joint = None
        else:
            best = None
            bj = None
            for j, js in enumerate(getattr(st, "joints", []) or []):
                for v in (getattr(js, "t_mos", None), getattr(js, "t_coil", None)):
                    try:
                        fv = float(v)
                    except (TypeError, ValueError):
                        continue
                    if best is None or fv > best:
                        best, bj = fv, j
            self._max_temp_c = best
            self._max_temp_joint = bj
        self._render_motor_temp()
        self._render_health()

    def health_summary(self, now: Optional[float] = None):
        """给常驻状态条用的摘要 (text, color, tooltip)；任何页面都可见。"""
        now = time.monotonic() if now is None else now
        mon = self._health_mon
        snap = self._health_snap
        a = self._health
        temp_warn = self._max_temp_c is not None and self._max_temp_c >= 85.0
        if not self._online:
            return "—", "#b0b0b0", i18n.tr("STM32 健康：未连接")
        if mon.unsupported:
            return (i18n.tr("不支持"), "#ff6b6b",
                    i18n.tr("固件不支持 STM32 健康快照（0x64），请升级到 1.21.0+"))
        if snap is None or a is None:
            return i18n.tr("等待"), "#b0b0b0", i18n.tr("等待健康快照…")
        if mon.last_ok is not None and (now - mon.last_ok) > 3.0:
            return i18n.tr("过期"), "#ffb454", i18n.tr("健康快照已过期（无应答）")
        att = bool(a.attention or temp_warn)
        pct = f"{a.total_load_pct:.1f}%"
        status = i18n.tr("注意") if att else i18n.tr("正常")
        text = i18n.tr("注意 {pct}", pct=pct) if att else i18n.tr("正常 {pct}", pct=pct)
        color = "#ffb454" if att else "#98c379"
        tip = i18n.tr(
            "STM32 健康：{status} · 总负载 {total}（控制 {ctrl} + IK {ik}） · "
            "控制拍峰值 {peak} · 详情见 参数→诊断",
            status=status, total=pct, ctrl=f"{a.cpu_last_pct:.1f}%",
            ik=f"{a.ik_duty_avg_pct:.1f}%", peak=f"{a.cpu_peak_pct:.1f}%")
        return text, color, tip

    def _render_motor_temp(self) -> None:
        lb = self.health_vals.get("motor_temp")
        if lb is None:
            return
        if self._max_temp_c is None:
            lb.setText("—")
            lb.setStyleSheet("")
            return
        j = "" if self._max_temp_joint is None else f" (J{self._max_temp_joint + 1})"
        lb.setText(f"{self._max_temp_c:.1f} °C{j}")
        lb.setStyleSheet("color:#ff6b6b;" if self._max_temp_c >= 85.0 else "")

    def _render_health(self, now: Optional[float] = None) -> None:
        if not hasattr(self, "health_vals"):
            return
        now = time.monotonic() if now is None else now
        hv = self.health_vals
        mon = self._health_mon
        snap = self._health_snap
        a = self._health
        stale = (mon.last_ok is not None and (now - mon.last_ok) > 3.0)
        temp_warn = self._max_temp_c is not None and self._max_temp_c >= 85.0
        if not self._online:
            status, color = i18n.tr("未连接"), "#b0b0b0"
        elif mon.unsupported:
            status, color = i18n.tr("固件不支持（需 1.21.0+）"), "#ff6b6b"
        elif snap is None:
            status, color = i18n.tr("等待快照…"), "#b0b0b0"
        elif stale:
            status, color = i18n.tr("已过期（无应答）"), "#ffb454"
        elif a is not None and (a.attention or temp_warn):
            status, color = i18n.tr("注意"), "#ffb454"
        else:
            status, color = i18n.tr("正常"), "#98c379"
        st_lb = hv.get("health_status")
        if st_lb is not None:
            st_lb.setText(status)
            st_lb.setStyleSheet(f"color:{color};font-weight:bold;")

        if snap is None or a is None:
            for k, lb in hv.items():
                if k not in ("health_status", "motor_temp"):
                    lb.setText("—")
                    lb.setStyleSheet("")
            if hv.get("health_age") is not None:
                hv["health_age"].setText("—")
            return

        age_s = 0.0 if self._health_ts is None else max(0.0, now - self._health_ts)
        hv["health_age"].setText(f"{age_s:.1f} s")
        hv["cpu_load"].setText(f"{a.cpu_last_pct:.1f}% / {a.cpu_peak_pct:.1f}%")
        hv["cpu_total"].setText(i18n.tr(
            "{total}%（控制拍 {ctrl}% + IK {ik}%）",
            total=f"{a.total_load_pct:.1f}", ctrl=f"{a.cpu_last_pct:.1f}",
            ik=f"{a.ik_duty_avg_pct:.1f}"))
        d = a.deltas
        hv["cpu_overrun"].setText(
            f"{int(getattr(snap, 'loop_overrun_cnt', 0))} (+{d.get('loop_overrun_cnt', 0)})")
        hv["can_rx_lost"].setText(
            f"{int(getattr(snap, 'can_rx_lost0', 0))}/{int(getattr(snap, 'can_rx_lost1', 0))}"
            f" (+{d.get('can_rx_lost0', 0)}/+{d.get('can_rx_lost1', 0)})")
        hv["can_tx_fail"].setText(
            f"{int(getattr(snap, 'can_tx_fail', 0))} (+{d.get('can_tx_fail', 0)})")
        hv["usb_drops"].setText(
            f"{int(getattr(snap, 'usb_reply_dropped', 0))}/"
            f"{int(getattr(snap, 'usb_tx_dropped', 0))}"
            f" (+{d.get('usb_reply_dropped', 0)}/+{d.get('usb_tx_dropped', 0)})")
        hv["usb_crc"].setText(
            f"{int(getattr(snap, 'usb_crc_err', 0))} / "
            f"{int(getattr(snap, 'can_rx_badlen', 0))}+{int(getattr(snap, 'can_rx_unexpected', 0))}")
        bus_txt = {
            "active": i18n.tr("正常 (Active)"),
            "error_warning": i18n.tr("警告 (Error Warning)"),
            "error_passive": i18n.tr("被动错误 (Error Passive)"),
            "bus_off": i18n.tr("离线 (Bus-Off)"),
        }.get(a.bus_state, a.bus_state)
        ecr = int(getattr(snap, "can_ecr", 0))
        hv["can_bus"].setText(
            f"{bus_txt} · TEC={ecr & 0xFF} REC={(ecr >> 8) & 0x7F}")
        ee = list(getattr(snap, "can_err_events", []) or [])
        ee = (ee + [0] * 5)[:5]
        hv["can_err_events"].setText(" ".join(str(int(x)) for x in ee))
        ups = int(getattr(snap, "uptime_ticks", 0)) / 300.0
        hv["uptime"].setText(f"{int(ups // 3600)}h {int((ups % 3600) // 60)}m {int(ups % 60)}s")
        logs = int(getattr(snap, "log_capture_samples", 0))
        logcap = int(getattr(snap, "log_capture_capacity", 0))
        lp = "—" if a.log_pct is None else f"{a.log_pct:.1f}%"
        hv["log_buf"].setText(f"{logs}/{logcap} ({lp})")
        fu = int(getattr(snap, "flash_used_bytes", 0xFFFFFFFF))
        ft = int(getattr(snap, "flash_total_bytes", 0))
        ru = int(getattr(snap, "ram_static_used_bytes", 0xFFFFFFFF))
        rt = int(getattr(snap, "ram_total_bytes", 0))
        f_txt = "—" if a.flash_pct is None else f"{fu / 1024:.1f}/{ft / 1024:.0f}K ({a.flash_pct:.1f}%)"
        r_txt = "—" if a.ram_pct is None else f"{ru / 1024:.1f}/{rt / 1024:.0f}K ({a.ram_pct:.1f}%)"
        hv["mem"].setText(f"{f_txt} · {r_txt}")
        for k, lb in hv.items():
            if k in ("health_status", "motor_temp"):
                continue
            warn = (
                (k == "cpu_overrun" and d.get("loop_overrun_cnt", 0) > 0)
                or (k in ("can_rx_lost", "can_tx_fail", "usb_drops", "usb_crc")
                    and any(d.get(f, 0) > 0 for f in (
                        "can_rx_lost0", "can_rx_lost1", "can_tx_fail",
                        "usb_reply_dropped", "usb_tx_dropped", "usb_crc_err",
                        "can_rx_badlen", "can_rx_unexpected")))
                or (k == "can_bus" and a.bus_state != "active")
                or (k == "cpu_load" and (a.cpu_last_pct >= 80.0 or a.cpu_peak_pct >= 95.0))
            )
            lb.setStyleSheet("color:#ffb454;" if warn else "")

    def set_busy(self, busy: bool):
        self._busy = busy
        self._refresh()

    # ---------------- IK 100Hz 负载测试 ----------------
    def ik_target_mode(self) -> str:
        data = self.ik_mode.currentData()
        return str(data) if data else "current"

    def set_ik_load_running(self, running: bool) -> None:
        self._ik_running = bool(running)
        if running:
            self._ik_error = None
        if self._health_snap is not None:
            # IK 占空比只在测试运行中计入总负载/注意；停止后立即按控制拍等重判
            from litetool.health import analyze as _analyze
            self._health = _analyze(self._health_prev, self._health_snap,
                                    ik_active=self._ik_running)
        self._render_ik_load()
        self._render_health()
        self._refresh()

    def update_ik_load(self, stats: Any) -> None:
        self._ik_stats = stats
        self._render_ik_load()

    def set_ik_load_error(self, msg: str) -> None:
        self._ik_error = str(msg)
        self._render_ik_load()

    def _render_ik_load(self) -> None:
        if not hasattr(self, "ik_vals"):
            return
        hv = self.ik_vals
        if self._ik_error:
            status, color = i18n.tr("失败: {err}", err=self._ik_error), "#ff6b6b"
        elif self._ik_running:
            status, color = i18n.tr("运行中"), "#98c379"
        elif self._ik_stats is not None and getattr(self._ik_stats, "attempts", 0):
            status, color = i18n.tr("已停止"), "#b0b0b0"
        else:
            status, color = i18n.tr("未运行"), "#b0b0b0"
        hv["ik_status"].setText(status)
        hv["ik_status"].setStyleSheet(f"color:{color};font-weight:bold;")
        st = self._ik_stats
        if st is None:
            for k, lb in hv.items():
                if k != "ik_status":
                    lb.setText("—")
            return
        hv["ik_rate"].setText(f"{st.achieved_hz:.1f} / {st.target_hz:.0f}")
        hv["ik_count"].setText(f"{st.ok} / {st.attempts}")
        hv["ik_errors"].setText(f"{st.ik_fail} / {st.busy} / {st.timeout} / {st.other_err}")
        hv["ik_latency"].setText(
            f"{st.lat_avg_ms:.2f} / {st.lat_max_ms:.2f} / {st.lat_p95_ms:.2f}")
        hv["ik_late"].setText(str(st.late_periods))
        hv["ik_elapsed"].setText(f"{st.elapsed_s:.1f} s")
        snap = self._health_snap
        ver = int(getattr(snap, "version", 0) or 0) if snap is not None else 0
        if ver >= 2:
            cyc_avg = int(getattr(snap, "ik_avg_cyc", 0) or 0)
            cyc_max = int(getattr(snap, "ik_max_cyc", 0) or 0)
            # 480MHz: cycles / 480 = microseconds; 100Hz period = 10ms = 4.8M cycles
            hv["ik_fw_time"].setText(
                f"{cyc_avg / 480.0:.0f} / {cyc_max / 480.0:.0f}")
            duty_avg = 100.0 * cyc_avg / 4_800_000.0
            duty_max = 100.0 * cyc_max / 4_800_000.0
            hv["ik_fw_duty"].setText(f"{duty_avg:.1f} / {duty_max:.1f}")
            ctrl = float(getattr(self._health, "cpu_last_pct", 0.0) or 0.0) \
                if self._health is not None else 0.0
            hv["ik_total"].setText(
                f"{ctrl:.1f}% + {duty_avg:.1f}% = {ctrl + duty_avg:.1f}%")
        else:
            for k in ("ik_fw_time", "ik_fw_duty", "ik_total"):
                hv[k].setText("—")

    def _refresh(self):
        self.btn_bench.setEnabled(self._online and not self._busy)
        self.btn_ik_start.setEnabled(self._online and not self._ik_running)
        self.btn_ik_stop.setEnabled(self._ik_running)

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
        self._render_motor_temp()
        self._render_health()
        self._render_ik_load()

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
