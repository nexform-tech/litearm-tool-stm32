"""夹爪页 —— LiteGrip 连接、使能、开合/抓取/释放、遥测、标定与设置。

夹爪优先走板载 CDC 串口（USB interface 3，全平台可用）；旧固件或 Linux 现场
仍可回退到 SocketCAN CAN 接口（如 can0）。页面自己持有 `GripperWorker`；夹爪
链路与机械臂串口互不相干，所以本页不参与顶栏的运动解锁，也不占用
`SdkWorker` 的队列。急停/释放是**旁路**零力矩帧，不排队等长 `grasp` 走完。

线程边界：`GripperWorker` 在 `gripper-worker` 线程上运行，它只通过
`task_done` / `log_line` / `worker_online` 三个 Qt 信号回到 GUI 线程；页面
控件与 `_log_fn` 只在 GUI 线程被触碰。

未安装 `litegrip-python` 时，页面保留但连接按钮禁用，并在页头写明原因 ——
不做成"点下去没反应"。
"""
from __future__ import annotations

import logging
import time

from PyQt5.QtCore import QTimer, pyqtSignal
from PyQt5.QtWidgets import (QComboBox, QFileDialog, QLabel, QLineEdit,
                             QMessageBox, QPlainTextEdit, QPushButton,
                             QVBoxLayout, QWidget)

from litetool import i18n
from litetool.gripper import (LITEGRIP_MIN_VERSION, GripperWorker,
                              connect_error_message, list_channels,
                              list_serial_channels, serial_enumeration_status)
from litetool.gui.i18n_ui import (TrButton, TrLabel, tr_items, tr_placeholder,
                                  tr_tooltip)
from litetool.gui.pages.common import group, hint, note, row, spin
from litetool.gui.widgets import Banner, mono_label

TICK_MS = 100
_LOG_LIMIT = 500

_log = logging.getLogger(__name__)


class GripperPage(QWidget):
    #: Worker 线程 → GUI 线程的回调桥（AutoConnection：跨线程排队，同线程直调）。
    task_done = pyqtSignal(object)
    log_line = pyqtSignal(str)
    worker_online = pyqtSignal(bool, str)

    def __init__(self, settings, worker=None, parent=None):
        super().__init__(parent)
        self._settings = settings
        self._log_fn = None
        self._log_lines: list[str] = []
        self._busy = False
        self._online = False
        self._connecting = False
        self._last_connect_done = 0.0
        self._upgrading = False
        self._calib = None
        self._sdk_warned = False
        self._pending_calib_refresh = False
        self._last_serials: list[str] = []
        self._last_cans: list[str] = []
        self._serial_status = "ok"
        self._serial_error = ""
        self._no_channels = True

        self.task_done.connect(self._on_task)
        self.log_line.connect(self._append_log)
        self.worker_online.connect(self._on_worker_online)
        self._worker = worker or GripperWorker(
            log=self.log_line.emit,
            on_task=self.task_done.emit,
            on_online=self.worker_online.emit)
        self._avail, self._why = self._worker.available()

        # 不可用原因必须**顶在页头**：连接按钮灰掉时，用户只剩这一个解释入口
        # （见 issue #44 —— 原因原本只写在连接组底部的小灰字里，读起来像按钮坏了）。
        self.avail_banner = Banner()
        self.avail_banner.setVisible(False)

        # ---------------- 连接 / 身份 ----------------
        # 通道候选 = 板载夹爪串口（interface 3）+ Linux CAN 接口；串口排前，
        # 首次默认优先串口。都没有时不硬编码 can0，提示原因并允许手输。
        self.channel = QComboBox()
        self.channel.setEditable(True)
        self.channel.setInsertPolicy(QComboBox.NoInsert)
        self.channel.setFixedWidth(210)
        tr_tooltip(self.channel,
                   "已识别的夹爪串口与 CAN 接口；也可以手动输入未列出的通道名")
        self.btn_channels = TrButton("刷新")
        tr_tooltip(self.btn_channels, "重新枚举夹爪串口与 CAN 接口")
        self.btn_channels.clicked.connect(self._refresh_channels)
        self.channel_hint = QLabel("")
        self.channel_hint.setStyleSheet("color:#d8a13a;")
        self.channel_hint.setWordWrap(True)
        self.channel_hint.setVisible(False)
        self.can_id = spin(1, 127, 8, 1, decimals=0)
        self.mst_id = spin(0, 127, 0, 1, decimals=0)
        tr_tooltip(self.mst_id, "0 = 自动探测；非 0 时作为状态帧的 master ID")
        self.mount = QComboBox()
        tr_items(self.mount, [("出厂（正装）", None), ("正装模板", "normal"),
                              ("反装模板", "reverse")])
        self.calib_path = QLineEdit()
        tr_placeholder(self.calib_path,
                       "可选：标定 JSON（留空则用上面的模板/出厂标定）")
        self.btn_browse = TrButton("浏览…")
        self.btn_browse.clicked.connect(self._pick_calibration)
        self.btn_conn = TrButton("连接")
        self.btn_conn.clicked.connect(self._toggle_connect)
        self.conn_lbl = QLabel("—")
        self.conn_lbl.setStyleSheet("color:#a0a0a0;")

        g_conn = group(
            "连接与身份（更改通道 / CAN ID / MST ID 后需断开重连）",
            row(TrLabel("通道"), self.channel, self.btn_channels,
                TrLabel("CAN ID"), self.can_id,
                TrLabel("MST ID"), self.mst_id,
                TrLabel("安装"), self.mount,
                self.btn_conn),
            self.channel_hint,
            row(TrLabel("标定文件"), self.calib_path, self.btn_browse),
            self.conn_lbl,
        )

        # ---------------- 动作 ----------------
        self.btn_enable = TrButton("使能")
        self.btn_enable.clicked.connect(self._toggle_enable)
        self.btn_open = TrButton("张开")
        self.btn_open.clicked.connect(lambda: self._act("张开", self._worker.open_jaws))
        self.btn_close = TrButton("闭合")
        self.btn_close.clicked.connect(lambda: self._act("闭合", self._worker.close_jaws))
        self.force = spin(0.0, 60.0, 20.0, 1.0)
        self.hold = spin(0.5, 60.0, 3.0, 0.5)
        self.btn_grasp = TrButton("抓取")
        self.btn_grasp.clicked.connect(self._on_grasp)
        self.btn_stop = TrButton("停止 / 释放")
        tr_tooltip(
            self.btn_stop,
            "旁路发零力矩帧；若有动作在途，再失能电机以中止它（否则保力循环下一帧\n"
            "就会把力矩写回来），并丢弃排队中的动作。不代替机械臂急停。")
        self.btn_stop.clicked.connect(self._on_stop)
        self.btn_refresh = TrButton("刷新状态")
        self.btn_refresh.clicked.connect(lambda: self._act("刷新", self._worker.refresh))

        g_act = group(
            "动作",
            row(self.btn_enable, self.btn_open, self.btn_close),
            row(TrLabel("抓取力 (N)"), self.force,
                TrLabel("保持 (s)"), self.hold,
                self.btn_grasp, self.btn_stop),
            row(self.btn_refresh),
            hint("⚠ 夹爪与机械臂共用现场空间：抓取前确认手指路径上没有人。"
                 "「停止 / 释放」会发零力矩帧并中止在途动作，但不是机械臂急停。"),
        )

        # ---------------- 遥测 ----------------
        self.pos_lbl = mono_label(90)
        self.force_lbl = mono_label(90)
        self.tau_lbl = mono_label(90)
        self.temp_lbl = mono_label(130)
        self.err_lbl = mono_label(90)
        self.fresh_lbl = mono_label(150)
        g_tel = group(
            "遥测（10Hz 轮询）",
            row(TrLabel("位置 (mm)"), self.pos_lbl,
                TrLabel("夹持力 (N)"), self.force_lbl,
                TrLabel("力矩 (Nm)"), self.tau_lbl),
            row(TrLabel("温度 mos/coil (°C)"), self.temp_lbl,
                TrLabel("错误码"), self.err_lbl),
            row(TrLabel("新鲜度"), self.fresh_lbl),
        )

        # ---------------- 标定 ----------------
        self.calib_lbl = QLabel("—")
        self.calib_lbl.setStyleSheet("font-family:'DejaVu Sans Mono';")
        self.btn_calib = TrButton("读取标定")
        self.btn_calib.clicked.connect(self._act_calibration)
        self.btn_load = TrButton("加载标定…")
        self.btn_load.clicked.connect(self._load_calibration)
        self.btn_save = TrButton("保存标定…")
        self.btn_save.clicked.connect(self._save_calibration)
        self.btn_zero = TrButton("写零（不可逆）")
        tr_tooltip(self.btn_zero,
                   "把当前编码器角写为电机零位，写入电机 Flash。不可逆。")
        self.btn_zero.clicked.connect(self._on_write_zero)
        g_cal = group(
            "标定",
            self.calib_lbl,
            row(self.btn_calib, self.btn_load, self.btn_save, self.btn_zero),
            note("标定决定行程与开合方向；未标定时 SDK 拒绝一切运动。"
                 "写零会改写电机 Flash，臂/手指需支撑好。"),
        )

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumHeight(90)
        self.log_view.setStyleSheet(
            "QPlainTextEdit{background:#1e1e1e;color:#c8c8c8;"
            "font-family:'DejaVu Sans Mono';font-size:11px;}")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.addWidget(self.avail_banner)
        lay.addWidget(g_conn)
        lay.addWidget(g_act)
        lay.addWidget(g_tel)
        lay.addWidget(g_cal)
        lay.addWidget(self.log_view)
        lay.addStretch(1)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(TICK_MS)
        self._refresh_channels()
        self._render_avail()
        self._render_conn(False)
        self._refresh()

    # ---------------- 外部 ----------------
    @property
    def available(self) -> bool:
        """是否具备夹爪能力（`litegrip-python` 与 pyserial 是否可用）。"""
        return bool(self._avail)

    @property
    def unavailable_reason(self) -> str:
        """不可用的原因（已按当前界面语言翻译）；可用时为空串。"""
        return i18n.tr(self._why) if self._why else ""

    def set_log(self, fn):
        self._log_fn = fn

    def refresh_channels(self):
        """公开的重新枚举入口（升级重连/外部刷新调用）。"""
        self._refresh_channels()

    def set_upgrading(self, active: bool):
        """升级期间禁用夹爪连接/动作按钮，避免对着 bootloader 发命令。"""
        self._upgrading = bool(active)
        self._refresh()

    def shutdown(self):
        self._timer.stop()
        try:
            self._worker.close()
        except Exception:  # noqa: BLE001 - 退出不该被夹爪卡住
            pass

    def _append_log(self, msg: str):
        """GUI 线程日志槽：worker 日志经 `log_line` 信号排队到这里。"""
        text = str(msg)
        self._log_lines.append(text)
        if len(self._log_lines) > _LOG_LIMIT:
            del self._log_lines[:len(self._log_lines) - _LOG_LIMIT]
            self.log_view.clear()
            for line in self._log_lines:
                self.log_view.appendPlainText(line)
        else:
            self.log_view.appendPlainText(text)
        if self._log_fn is not None:
            self._log_fn(text)

    def _log(self, msg: str):
        # 仅在 GUI 线程调用；worker 的日志走 logger → log_line 信号。
        self._append_log(msg)

    # ---------------- 连接 ----------------
    def _item_data_for_label(self, text: str):
        """标签恰好等于某个下拉条目的显示文本时，返回该项的 userData。"""
        idx = self.channel.currentIndex()
        if (idx >= 0 and self.channel.currentText() == self.channel.itemText(idx)
                and self.channel.itemText(idx).strip() == text):
            data = self.channel.itemData(idx)
            if data is not None and str(data).strip():
                return str(data).strip()
        for i in range(self.channel.count()):
            if self.channel.itemText(i).strip() != text:
                continue
            data = self.channel.itemData(i)
            if data is not None and str(data).strip():
                return str(data).strip()
        return None

    def _current_channel(self) -> str:
        """解析下拉当前值：选中项/精确标签用 userData，手输文本用 currentText。

        可编辑 QComboBox 在用户直接敲字时仍保留旧的 currentIndex/currentData，
        所以只有文本与当前项标签一致时才信任 userData；手输文本恰好等于
        **另一个**条目的显示标签时也解析成该条目的 userData，而不是把标签当
        通道名。
        """
        text = self.channel.currentText().strip()
        if not text:
            return ""
        data = self._item_data_for_label(text)
        if data is not None:
            return data
        return text

    def _is_manual_channel(self) -> bool:
        text = self.channel.currentText().strip()
        if not text:
            return False
        return self._item_data_for_label(text) is None

    def _find_channel_item(self, channel: str) -> int:
        for i in range(self.channel.count()):
            data = self.channel.itemData(i)
            if data is not None and str(data).strip() == channel:
                return i
        return -1

    def _render_channel_hint(self) -> None:
        if self._no_channels:
            if self._serial_status == "pyserial_missing":
                text = i18n.tr(
                    '未发现夹爪串口：未安装 pyserial —— 运行 `pip install '
                    '"litegrip-python[serial]"`；也可手动输入通道名')
            elif self._serial_status == "enum_failed":
                text = i18n.tr(
                    "枚举夹爪串口失败：{err}；请检查 USB 连接或手动输入通道名",
                    err=i18n.safe_detail(self._serial_error)
                    or i18n.tr("未知错误"))
            else:
                text = i18n.tr(
                    "未发现夹爪串口或 CAN 接口；请检查 USB 连接或 CAN 驱动，"
                    "也可手动输入通道名")
            self.channel_hint.setText(text)
            self.channel_hint.setVisible(True)
            self.channel.lineEdit().setPlaceholderText(
                i18n.tr("无可用通道，可手动输入"))
        else:
            self.channel_hint.setText("")
            self.channel_hint.setVisible(False)
            self.channel.lineEdit().setPlaceholderText("")

    def _apply_channels(self, serials, cans) -> None:
        """按给定的枚举结果重建下拉标签；不触碰硬件。"""
        cur = self._current_channel()
        manual = self._is_manual_channel()
        self.channel.blockSignals(True)
        self.channel.clear()
        for dev in serials:
            self.channel.addItem(i18n.tr("夹爪串口（{device}）", device=dev), dev)
        for name in cans:
            self.channel.addItem(i18n.tr("CAN 接口（{name}）", name=name), name)

        idx = -1
        if cur and cur in list(serials) + list(cans):
            idx = self._find_channel_item(cur)
        elif cur and manual:
            # 手输的名字保留在列表中：刷新不能把手打的值吞掉。
            self.channel.addItem(cur)
            idx = self.channel.count() - 1
        if idx < 0 and self.channel.count():
            idx = 0        # 首个串口优先；无串口时就是首个 CAN 接口
        if idx >= 0:
            self.channel.setCurrentIndex(idx)
        else:
            self.channel.setCurrentIndex(-1)
            self.channel.setEditText("")
        self.channel.blockSignals(False)

        # 提示反映**真实枚举**结果，而不是合成的手输条目。
        self._no_channels = not (serials or cans)
        self._render_channel_hint()

    def _refresh_channels(self):
        """重新枚举夹爪串口与 CAN 接口，保留已选/手输的通道。

        串口（USB interface 3）排在 CAN 接口之前。首次或当前值为空时默认
        第一个夹爪串口，没有串口（旧固件）才回退第一个 CAN 接口。两者都没有
        时不硬编码 can0，只显示原因并允许手动输入。瞬时枚举失败时保留上一轮
        列表与当前选择（尤其是在连接中），不把它静默清空。
        """
        list_error = ""
        try:
            serials = [str(d) for d in (list_serial_channels() or []) if d]
        except Exception as e:  # noqa: BLE001 - 枚举异常按失败处理，不炸槽
            serials = []
            list_error = str(e)
        try:
            cans = [str(n) for n in (list_channels() or []) if n]
        except Exception as e:  # noqa: BLE001
            cans = []
            list_error = list_error or str(e)

        status, serr = ("ok", "")
        if not serials:
            try:
                status, serr = serial_enumeration_status()
            except Exception as e:  # noqa: BLE001
                status, serr = "enum_failed", str(e)
            if list_error and status == "ok":
                status, serr = "enum_failed", list_error

        transient = (not serials and not cans
                     and (status == "enum_failed" or bool(list_error)))
        if transient and (self._last_serials or self._last_cans):
            # 保留上一轮可用列表：连接中的通道选择不能被瞬时枚举失败清空。
            serials = list(self._last_serials)
            cans = list(self._last_cans)
        else:
            self._last_serials, self._last_cans = list(serials), list(cans)
        self._serial_status = status if not serials else "ok"
        self._serial_error = serr
        self._apply_channels(serials, cans)

    def _toggle_connect(self):
        if self._connecting or self._upgrading:
            return
        if self._worker.online:
            # Swallow the second click of a double-click that was queued while
            # the synchronous open() blocked the GUI thread.
            if time.monotonic() - self._last_connect_done < 0.35:
                return
            self._connecting = True
            self._refresh()
            try:
                self._worker.close()
            finally:
                self._busy = False
                self._connecting = False
                self._refresh()
            return
        top = self._current_channel()
        if not top:
            self._log(i18n.tr(
                "[WARN] 没有可用的夹爪通道；请先选择或手动输入通道名"))
            return
        self._connecting = True
        self._refresh()
        try:
            self._worker.open(
                channel=top,
                can_id=int(self.can_id.value()),
                mst_id=int(self.mst_id.value()) or None,
                mount=self.mount.currentData(),
                calibration_path=self.calib_path.text().strip() or None,
            )
        except Exception as e:  # noqa: BLE001 - 用户要看到原因
            # 可见日志/弹窗用当前语言的提示（英文界面不留中文）；原始详情只进
            # 调试日志，便于现场排查。
            _log.debug("gripper connect failed: %s", e)
            message = connect_error_message(e) or i18n.tr("未知错误")
            self._log(i18n.tr("[ERR] 夹爪连接失败: {err}", err=message))
            QMessageBox.critical(self, i18n.tr("夹爪连接失败"), message)
        finally:
            self._connecting = False
            if self._worker.online:
                self._last_connect_done = time.monotonic()
            self._refresh()

    # ---------------- 动作 ----------------
    def _toggle_enable(self):
        if not self._worker.online:
            return
        enabled = bool(getattr(self._worker.state, "is_enabled", False))
        self._busy = True
        self._refresh()
        if enabled:
            self._worker.disable(cb=self.task_done.emit)
        else:
            self._worker.enable(cb=self.task_done.emit)

    def _act(self, label: str, fn):
        if not self._worker.online:
            self._log(i18n.tr("[WARN] 夹爪未连接"))
            return
        self._busy = True
        self._refresh()
        fn(cb=self.task_done.emit)

    def _act_calibration(self):
        self._act("读取标定", self._worker.calibration)

    def _on_grasp(self):
        force = float(self.force.value())
        hold = float(self.hold.value())
        self._busy = True
        self._refresh()
        self._worker.grasp(force, hold, cb=self.task_done.emit)

    def _on_stop(self):
        ok, why = self._worker.stop_now()
        self._log((i18n.tr("[WARN] 夹爪停止: ") if ok
                   else i18n.tr("[ERR] 夹爪停止未完整生效: ")) + str(why))

    def _on_write_zero(self):
        if not self._worker.online:
            return
        if QMessageBox.warning(
                self, i18n.tr("确认写零"),
                i18n.tr("写零会把当前编码器角写为电机零位并写入电机 Flash，不可逆。\n"
                        "标定行程保持不变。确认继续？"),
                QMessageBox.Ok | QMessageBox.Cancel,
                QMessageBox.Cancel) != QMessageBox.Ok:
            return
        self._busy = True
        self._refresh()
        self._worker.write_zero(cb=self.task_done.emit)

    def _pick_calibration(self):
        path, _ = QFileDialog.getOpenFileName(self, i18n.tr("选择标定文件"), "",
                                              i18n.tr("JSON (*.json);;全部 (*)"))
        if path:
            self.calib_path.setText(path)

    def _load_calibration(self):
        if not self._worker.online:
            return
        path, _ = QFileDialog.getOpenFileName(self, i18n.tr("加载标定文件"), "",
                                              i18n.tr("JSON (*.json);;全部 (*)"))
        if not path:
            return
        self._pending_calib_refresh = True
        self._busy = True
        self._refresh()
        self._worker.load_calibration(path=path, cb=self.task_done.emit)

    def _save_calibration(self):
        if not self._worker.online:
            return
        path, _ = QFileDialog.getSaveFileName(self, i18n.tr("保存标定文件"),
                                              "litegrip_calibration.json",
                                              i18n.tr("JSON (*.json);;全部 (*)"))
        if not path:
            return
        self._busy = True
        self._refresh()
        self._worker.save_calibration(path, cb=self.task_done.emit)

    def _on_task(self, res):
        if not self._worker.online:
            # A queued Qt signal from the previous session must not touch the
            # new/offline UI state.
            self._pending_calib_refresh = False
            self._busy = False
            self._refresh()
            return
        if self._pending_calib_refresh:
            self._pending_calib_refresh = False
            if res.ok and not isinstance(res.value, dict):
                # 兼容只返回 bool 的旧 worker/SDK：再排一次 calibration() 刷新摘要。
                self._log(("[OK] " if res.ok else "[ERR] ") + res.text)
                self._worker.calibration(cb=self.task_done.emit)
                self._refresh()
                return
        self._busy = False
        self._log(("[OK] " if res.ok else "[ERR] ") + res.text)
        if res.ok and isinstance(res.value, dict):
            self._calib = res.value
            self._render_calib()
        self._refresh()

    # ---------------- 轮询 ----------------
    def _render_avail(self) -> None:
        """不可用时的页头横幅 + 禁用按钮的 tooltip（两者都随语言重写）。"""
        if self._avail:
            self.avail_banner.setVisible(False)
            self.btn_conn.setToolTip("")
            return
        why = i18n.tr(self._why)
        self.avail_banner.set_warn(i18n.tr(
            "夹爪不可用 — {why}。连接按钮已禁用。", why=why))
        self.avail_banner.setVisible(True)
        # 灰按钮自己也要能说明原因：用户最先点的就是它。
        self.btn_conn.setToolTip(i18n.tr("不可用：{why}", why=why))

    def _render_conn(self, online: bool) -> None:
        self.conn_lbl.setText(i18n.tr("● 已连接") if online
                              else i18n.tr("● 未连接"))
        self.conn_lbl.setStyleSheet(
            "color:#6fdd8b;" if online else "color:#a0a0a0;")
        if not self._avail:
            self.conn_lbl.setText(i18n.tr("● 不可用 — {why}",
                                          why=i18n.tr(self._why)))
            self.conn_lbl.setStyleSheet("color:#d8a13a;")

    def _render_calib(self) -> None:
        v = self._calib
        if v is None:
            self.calib_lbl.setText("—")
            return
        raw_mount = v.get("mount")
        if raw_mount == "normal":
            mount = i18n.tr("正装模板")
        elif raw_mount == "reverse":
            mount = i18n.tr("反装模板")
        elif raw_mount:
            mount = i18n.tr(str(raw_mount))
        else:
            mount = i18n.tr("未标定")
        self.calib_lbl.setText(i18n.tr(
            "通道 {channel} · CAN 0x{can_id:02X} · MST {mst} · 方向 {mount} · "
            "行程 {travel:.1f} mm · {state}",
            channel=v['channel'], can_id=int(v['can_id']), mst=v['mst_id'],
            mount=mount,
            travel=v['travel_mm'],
            state=i18n.tr("已标定") if v['calibrated'] else i18n.tr("未标定")))

    def _retranslate_log(self) -> None:
        """重写页内日志：能匹配翻译表的行重译，英文界面丢弃不可译中文行。"""
        self.log_view.clear()
        for line in self._log_lines:
            text = i18n.tr(line)
            if i18n.language() == "en" and i18n.has_chinese(text):
                continue
            self.log_view.appendPlainText(text)

    def retranslate(self) -> None:
        # 只按缓存枚举重建标签 —— 切语言不在 GUI 线程重跑 pyserial/注册表。
        self._apply_channels(self._last_serials, self._last_cans)
        self._retranslate_log()
        self._render_avail()
        self._render_conn(bool(self._worker.online))
        self._render_calib()
        self._tick()

    def _on_worker_online(self, _ok: bool, _why: str) -> None:
        self._tick()

    def _clear_telemetry(self) -> None:
        self._busy = False
        self._pending_calib_refresh = False
        for lb in (self.pos_lbl, self.force_lbl, self.tau_lbl,
                   self.temp_lbl, self.err_lbl, self.fresh_lbl):
            lb.setText("—")
        self._calib = None
        self._render_calib()

    def _tick(self):
        online = bool(self._worker.online)
        if online != self._online:
            self._online = online
            self._render_conn(online)
            if not online:
                self._clear_telemetry()
        st = self._worker.state if online else None
        if st is not None:
            self._render_state(st)
        self._warn_sdk_gaps()
        self._refresh()

    def _render_state(self, st) -> None:
        """遥测行必须能在任何一版 ``litegrip`` 下渲染 —— 不能每 100 ms 抛一次。"""
        try:
            pos = f"{st.position_mm:+.2f}"
            force = f"{st.force_n:+.2f}"
            tau = f"{st.torque_nm:+.3f}"
            temp = f"{st.temperature_mos}/{st.temperature_coil}"
            err = str(st.error_code)
        except (AttributeError, TypeError, ValueError):
            for lb in (self.pos_lbl, self.force_lbl, self.tau_lbl,
                       self.temp_lbl, self.err_lbl):
                lb.setText("—")
            self.fresh_lbl.setText(i18n.tr("不兼容的 litegrip-python"))
            return
        self.pos_lbl.setText(pos)
        self.force_lbl.setText(force)
        self.tau_lbl.setText(tau)
        self.temp_lbl.setText(temp)
        self.err_lbl.setText(err)
        fresh = getattr(st, "fresh", None)
        if fresh is None or not hasattr(st, "data_age_s"):
            # 另一份同名模块（litearm-server 的运行时自报 2.2.0）没有这些字段。
            self.fresh_lbl.setText(i18n.tr("不支持（litegrip-python 缺少数据新鲜度）"))
            return
        try:
            age = ("—" if st.data_age_s is None
                   else f"{float(st.data_age_s) * 1000:.0f} ms")
        except (TypeError, ValueError):
            age = "—"
        self.fresh_lbl.setText(
            i18n.tr("{state} · {age}",
                    state=i18n.tr("新帧") if fresh else i18n.tr("缓存"),
                    age=age))

    def _sdk_gaps(self) -> list:
        """当前安装缺失的夹爪能力 —— 页面据此降级并写明原因。"""
        gaps = []
        if self._worker.online:
            if not self._worker.can_keep_alive():
                gaps.append(i18n.tr("不能发送保活帧"))
            if not self._worker.supports("refresh_status"):
                gaps.append(i18n.tr("缺少 refresh_status()"))
        st = self._worker.state
        if st is not None and (getattr(st, "fresh", None) is None
                               or not hasattr(st, "data_age_s")):
            gaps.append(i18n.tr("状态快照缺少新鲜度字段"))
        return gaps

    def _warn_sdk_gaps(self) -> None:
        """不兼容的安装只提醒一次 —— 每 100 ms 刷一条日志会把界面淹没。"""
        if self._sdk_warned:
            return
        gaps = self._sdk_gaps()
        if not gaps:
            return
        self._sdk_warned = True
        self._log(i18n.tr(
            "[WARN] 已安装的 litegrip-python 不兼容：{gaps}；请安装 PyPI 的 "
            "litegrip-python>={ver}", gaps=", ".join(gaps),
            ver=LITEGRIP_MIN_VERSION))

    def _refresh(self):
        online = bool(self._worker.online)
        enabled = bool(getattr(self._worker.state, "is_enabled", False)) if online else False
        idle_ui = not self._connecting and not self._upgrading
        ready = idle_ui and not self._busy
        can = online and ready
        has_refresh = online and self._worker.supports("refresh_status")
        keepalive = online and self._worker.can_keep_alive()
        self.btn_conn.setEnabled(self._avail and idle_ui)
        if self._connecting:
            self.btn_conn.setText(i18n.tr("连接中…") if not online
                                  else i18n.tr("断开中…"))
        else:
            self.btn_conn.setText(i18n.tr("断开") if online else i18n.tr("连接"))
        # 发不出保活帧时使能必然在 ~100 ms 后自锁 0x0D：按钮不能看起来可用。
        self.btn_enable.setEnabled(can and keepalive)
        self.btn_enable.setText(i18n.tr("失能") if enabled else i18n.tr("使能"))
        if online and not keepalive:
            self.btn_enable.setToolTip(i18n.tr(
                "已安装的 litegrip-python 不能发送保活帧，使能后约 100 ms 即报通信丢失"))
        else:
            self.btn_enable.setToolTip("")
        for b in (self.btn_open, self.btn_close, self.btn_grasp,
                  self.btn_calib, self.btn_load,
                  self.btn_save, self.btn_zero):
            b.setEnabled(can)
        self.btn_refresh.setEnabled(can and has_refresh)
        self.btn_refresh.setToolTip(
            "" if not online or has_refresh else i18n.tr(
                "已安装的 litegrip-python 缺少 refresh_status()（需要 >={ver}）",
                ver=LITEGRIP_MIN_VERSION))
        self.btn_stop.setEnabled(online and not self._upgrading)  # 停止永远比其它动作可达
        self.force.setEnabled(True)
        self.hold.setEnabled(True)
        for w in (self.channel, self.btn_channels, self.can_id, self.mst_id,
                  self.mount, self.calib_path, self.btn_browse):
            w.setEnabled(not online and idle_ui)   # 身份改动要求重新连接
        if not self._avail:
            self.conn_lbl.setText(i18n.tr("● 不可用 — {why}",
                                          why=i18n.tr(self._why)))
            self.conn_lbl.setStyleSheet("color:#d8a13a;")
