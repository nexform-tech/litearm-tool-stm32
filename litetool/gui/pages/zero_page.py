"""电机编码器标零页 —— 固件 `CMD_MOTOR_ZERO 0x0C`。

- 7 轴任选（默认全选）；`None/全选` → mask 0x7F。
- **须先失能**：固件要求失能；本页不代劳 `disable()`（失能会让臂掉力，
  必须先托住/垫好，由用户在整机页决定）。
- **不可逆**：旧零点被覆盖；执行前二次确认 + 写 q 快照。
- 零点必须落在该轴 `[q_min, q_max]` 内（工具预检 + 固件 `ERR{0x0C,0x06}` 兜底）。
- 不进运动解锁组：标零不动臂，安全性由「失能 + 预检 + 确认」承担。
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import List, Optional

from PyQt5.QtWidgets import (QCheckBox, QGridLayout, QHBoxLayout, QLabel,
                             QMessageBox, QPushButton, QVBoxLayout, QWidget)

from litetool import i18n
from litetool.gui.i18n_ui import TrButton, TrLabel, tr_tooltip
from litetool.gui.pages.common import group, hint, note, row
from litetool.gui.widgets import Banner


class MotorZeroPage(QWidget):
    """7 轴电机编码器标零。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._online = False
        self._busy = False
        self._local_busy = False
        self._st = None
        self._submit = None
        self._log = lambda _m: None
        self._firmware = ""
        self._limits = None          # list[(q_min,q_max)] 或 None(未知)
        self._snapshot_dir = Path.home() / "litearm-zero-snapshots"
        self._boxes: List[QCheckBox] = []
        self._q_labels: List[QLabel] = []
        self._n = -1                  # 当前机型关节数（1J 台架 / 7J 整臂）
        self._last_gate = None        # 门禁签名：100Hz update_from 不重刷 banner/样式
        self._pending_axes = None     # 在途标零的轴（执行后回读 q 用）
        self._build()

    # ------------------------------------------------------------------ UI
    def _build(self):
        self.banner = Banner()
        self.banner.set_locked(True, i18n.tr("未连接 — 连接后才可操作"))

        self.btn_refresh = TrButton("刷新关节限位")
        tr_tooltip(self.btn_refresh,
                   "经 SDK 读回各轴 q_min/q_max；标零前必须知道 0 是否在限位内。")
        self.btn_refresh.clicked.connect(self._refresh_limits)

        self.btn_zero = TrButton("标零并写入电机 Flash")
        self.btn_zero.setMinimumHeight(40)
        tr_tooltip(self.btn_zero,
                   "把所选电机当前位姿设为编码器零点并写入电机 Flash。\n"
                   "不可逆；须先失能；臂必须已在机械零位并固定。")
        self.btn_zero.clicked.connect(self._execute)

        sel = QHBoxLayout()
        sel.setSpacing(10)
        for i in range(7):
            cb = QCheckBox(f"J{i + 1}")
            cb.setChecked(True)
            cb.toggled.connect(self._refresh)
            self._boxes.append(cb)
            sel.addWidget(cb)
        sel.addStretch(1)

        qrow = QHBoxLayout()
        qrow.setSpacing(10)
        for i in range(7):
            lb = QLabel("—")
            lb.setMinimumWidth(64)
            lb.setStyleSheet("color:#8a97a4;")
            self._q_labels.append(lb)
            qrow.addWidget(TrLabel(f"J{i + 1} q"))
            qrow.addWidget(lb)
        qrow.addStretch(1)

        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setStyleSheet("color:#b0b0b0;")

        self.lbl_fw = QLabel(i18n.tr("固件: —"))
        self.lbl_fw.setStyleSheet("color:#8a97a4;")

        g = group(
            "电机编码器标零（CMD 0x0C）",
            row(TrLabel("轴"), sel),
            row(qrow),
            row(self.btn_refresh, self.btn_zero),
            self.status,
            self.lbl_fw,
            hint("⚠ 不可逆：电机 Flash 里的旧零点被覆盖，唯一回退是机械零位重新标定。"),
            hint("⚠ 须先失能（失能会掉力）；请先托住/垫好臂，并确认臂在机械零位。"),
            note("标零 = 把电机当前位姿设为 0；各轴可任选，默认全选。"),
            note("标零后 q 语义整体平移：URDF/软限位/重力/IK 都以新零点为准。"),
            note("固件延迟 ACK 约 2.0~2.5s；报错/超时后不要自动重试。"),
        )

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.addWidget(self.banner)
        lay.addWidget(g)
        lay.addStretch(1)

    # ------------------------------------------------------- 外部状态注入
    def set_submit(self, fn):
        self._submit = fn
        self._refresh()

    def set_log(self, fn):
        self._log = fn

    def set_snapshot_dir(self, path):
        self._snapshot_dir = Path(path)

    def set_online(self, onl: bool):
        self._online = bool(onl)
        if not onl:
            self._limits = None
            self._local_busy = False     # 断线时在途回调可能不再到达 -> 清忙态
        self._last_gate = None
        self._refresh()

    def set_busy(self, busy: bool):
        self._busy = bool(busy)
        self._refresh()

    def set_firmware(self, fw: str, *, force: bool = False):
        fw = fw or ""
        if not force and fw == self._firmware:
            return
        self._firmware = fw
        self.lbl_fw.setText(i18n.tr("固件: {fw}", fw=fw or "—"))

    def set_joints(self, n: int):
        """按当前机型启用 J1..Jn；1J 台架下 J2..J7 禁用且取消勾选。"""
        n = int(n)
        if n == self._n:
            return
        self._n = n
        for i, cb in enumerate(self._boxes):
            ok = i < n
            cb.setEnabled(ok)
            if not ok:
                cb.setChecked(False)
        for i, lb in enumerate(self._q_labels):
            if i >= n:
                lb.setText("—")
        self._last_gate = None
        self._refresh()

    def update_from(self, st):
        self._st = st
        if st is not None:
            if getattr(st, "n", 0) != self._n:
                self.set_joints(st.n)
            q = getattr(st, "q", None)
            if q is not None:
                for i, lb in enumerate(self._q_labels):
                    if i < len(q):
                        lb.setText(f"{float(q[i]):+.3f}")
        self._refresh()
        return

    def retranslate(self):
        self.set_firmware(self._firmware, force=True)
        self._last_gate = None
        self._refresh()

    # ------------------------------------------------------------- 门禁
    def _selected_axes(self) -> List[int]:
        return [i for i, cb in enumerate(self._boxes) if cb.isChecked()]

    def _faulted(self) -> bool:
        st = self._st
        return bool(st is not None and getattr(st, "faulted", False))

    def _enabled(self) -> bool:
        st = self._st
        return bool(st is not None and getattr(st, "enabled", False))

    def _limit_problem(self, axes: List[int]) -> Optional[str]:
        """返回第一条预检失败文案；None = 全部通过（或限位未知由上层处理）。"""
        if self._limits is None:
            return None
        for i in axes:
            if i >= len(self._limits):
                return i18n.tr("J{axis} 限位未读到", axis=i + 1)
            lo, hi = self._limits[i]
            if not (lo <= 0.0 <= hi):
                return i18n.tr(
                    "J{axis} 的 0 不在软限位 [{lo:+.3f}, {hi:+.3f}] 内 — "
                    "标零后该轴立即越限", axis=i + 1, lo=lo, hi=hi)
        return None

    def _refresh(self):
        axes = self._selected_axes()
        can_submit = bool(self._submit is not None and self._online
                          and not self._busy and not self._local_busy)
        self.btn_refresh.setEnabled(can_submit)
        for i, cb in enumerate(self._boxes):
            cb.setEnabled(i < self._n and not self._local_busy)

        ready = False
        if not self._online:
            key = ("offline",)
            locked, text = True, i18n.tr("未连接 — 连接后才可操作")
            status = ""
        elif self._st is None:
            key = ("wait",)
            locked, text = True, i18n.tr("等待状态帧 — 收到臂状态后才可标零")
            status = i18n.tr("尚未收到状态帧，无法确认使能/故障/当前 q。")
        elif self._enabled():
            key = ("enabled",)
            locked, text = True, i18n.tr("须先失能 — 失能会掉力，请先托住/垫好臂")
            status = i18n.tr("当前已使能。请先在整机页 disable；本页不代劳失能。")
        elif self._faulted():
            key = ("fault",)
            locked, text = True, i18n.tr("FAULT / 急停锁存中 — 先 [清故障] 或 [复位]")
            status = i18n.tr("故障锁存期间拒绝标零。")
        elif not axes:
            key = ("noaxes",)
            locked, text = True, i18n.tr("至少选择一个轴")
            status = ""
        elif self._limits is None:
            key = ("nolimits",)
            locked, text = True, i18n.tr("限位未知 — 先 [刷新关节限位]")
            status = i18n.tr("未读回 q_min/q_max，无法预检「0 是否在限位内」。")
        else:
            problem = self._limit_problem(axes)
            if problem:
                key = ("problem", problem)
                locked, text = True, problem
                status = problem
            else:
                key = ("ready", tuple(axes))
                locked, text = False, i18n.tr(
                    "就绪 — 已选 {axes}；标零会覆盖电机 Flash",
                    axes=self._axes_text(axes))
                status = i18n.tr("已选 {axes}；0 在每个所选轴的限位内。",
                                 axes=self._axes_text(axes))
                ready = can_submit

        self.btn_zero.setEnabled(ready)
        # 100Hz update_from 会每拍调用本函数；只有门禁签名变化才重刷横幅/样式，
        # 否则 Banner 每 3.3ms 重设 stylesheet 会造成无谓重绘/闪烁。
        if key != self._last_gate:
            self._last_gate = key
            if locked:
                self.banner.set_locked(True, text)
            else:
                self.banner.set_ok(text)
            self.status.setText(status)

    @staticmethod
    def _axes_text(axes: List[int]) -> str:
        return ", ".join(f"J{i + 1}" for i in axes)

    # --------------------------------------------------------- 刷新限位
    def _refresh_limits(self):
        if self._submit is None or not self._online:
            return
        self._local_busy = True
        self._refresh()

        def work(arm):
            n = arm.n
            return [arm.params.get_joint_param(i).value for i in range(n)]

        try:
            self._submit(i18n.tr("读取关节限位"), work, self._on_limits)
        except Exception as exc:                       # noqa: BLE001
            self._local_busy = False
            self._log(i18n.tr("[ERR] 提交读取限位任务失败: {err}", err=exc))
            self._refresh()

    def _on_limits(self, res):
        self._local_busy = False
        if not res.ok:
            self._limits = None
            self._log(i18n.tr("[ERR] 读关节限位失败: {err}", err=res.text))
            self._refresh()
            return
        try:
            self._limits = [(float(jp.q_min), float(jp.q_max)) for jp in res.value]
        except Exception as exc:                       # noqa: BLE001
            self._limits = None
            self._log(i18n.tr("[ERR] 限位数据形状异常: {err}", err=exc))
            self._refresh()
            return
        self._log(i18n.tr("[OK] 已读取 {n} 轴限位", n=len(self._limits)))
        self._refresh()

    # ------------------------------------------------------------- 执行
    def _confirm(self, axes: List[int], q_before: List[float]) -> bool:
        qs = ", ".join(f"J{i + 1}={q:+.3f}" for i, q in zip(axes, q_before))
        reply = QMessageBox.warning(
            self, i18n.tr("确认标零"),
            i18n.tr(
                "将把以下轴的当前位姿设为编码器零点，并写入电机 Flash：\n"
                "{axes}\n\nq 快照: {qs}\n\n"
                "① 不可逆：旧零点被覆盖\n"
                "② 臂必须处于机械零位并固定\n"
                "③ 标零后 q 语义整体平移\n\n确认继续？",
                axes=self._axes_text(axes), qs=qs),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        return reply == QMessageBox.Yes

    def _snapshot(self, axes: List[int], q_before: List[float]) -> Optional[Path]:
        try:
            self._snapshot_dir.mkdir(parents=True, exist_ok=True)
            stamp = time.strftime("%Y%m%d_%H%M%S")
            # Windows 的 time_ns() 分辨率粗，两次调用可能相同 ⇒ 用 uuid 保证唯一
            path = self._snapshot_dir / (
                f"motor_zero_{stamp}_{uuid.uuid4().hex[:8]}.json")
            mask = 0
            for i in axes:
                mask |= 1 << i
            payload = {
                "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "firmware": self._firmware,
                "axis_mask": mask,
                "axes": [i + 1 for i in axes],
                "q_before": [round(float(v), 6) for v in q_before],
                "limits": {f"J{i + 1}": [round(self._limits[i][0], 6),
                                         round(self._limits[i][1], 6)]
                           for i in axes if self._limits is not None},
            }
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                            encoding="utf-8")
            return path
        except Exception as exc:                       # noqa: BLE001
            self._log(i18n.tr("[WARN] 标零快照写入失败: {err}", err=exc))
            return None

    def _execute(self):
        if not self.btn_zero.isEnabled():
            return
        axes = self._selected_axes()
        st = self._st
        q = list(getattr(st, "q", []) or [])
        q_before = [float(q[i]) if i < len(q) else 0.0 for i in axes]

        if not self._confirm(axes, q_before):
            return
        snap = self._snapshot(axes, q_before)
        if snap is not None:
            self._log(i18n.tr("[INFO] 标零快照: {path}", path=snap))

        self._pending_axes = list(axes)
        self._local_busy = True
        self._refresh()

        def work(arm):
            arm.motor_zero(axes, timeout=5.0)
            return arm.get_state(refresh=True).value

        try:
            self._submit(i18n.tr("标零 {axes}", axes=self._axes_text(axes)),
                         work, self._on_zero_done)
        except Exception as exc:                       # noqa: BLE001
            self._local_busy = False
            self._log(i18n.tr("[ERR] 提交标零任务失败: {err}", err=exc))
            self._refresh()

    def _on_zero_done(self, res):
        self._local_busy = False
        axes = list(self._pending_axes or [])
        self._pending_axes = None
        if res.ok:
            st = res.value
            if st is not None:
                self.update_from(st)
                q = list(getattr(st, "q", []) or [])
                bad = [i + 1 for i in axes
                       if i < len(q) and abs(float(q[i])) > 0.05]
                if bad:
                    self._log(i18n.tr(
                        "[WARN] 标零 ACK 但 q 未归零: {axes}；请刷新状态或断电重启复核",
                        axes=", ".join(f"J{i}" for i in bad)))
            self._log(i18n.tr("[OK] 标零完成（ACK）；请断电重启后回读 q≈0 验证 Flash"))
        else:
            code = getattr(res.error, "code", None)
            self._log(i18n.tr("[ERR] 标零失败: {err}", err=res.text))
            if code == 0x00:
                QMessageBox.information(
                    self, i18n.tr("固件不支持"),
                    i18n.tr("固件不支持 CMD_MOTOR_ZERO 0x0C（需 ≥1.14.0）。"))
            elif code == 0x05:
                QMessageBox.warning(
                    self, i18n.tr("标零被中断"),
                    i18n.tr("标零被安全事件中止；可能有轴已临时改零但未存 Flash。\n"
                            "请重新执行，或断电恢复。"))
            elif code == 0x06:
                QMessageBox.warning(
                    self, i18n.tr("零点越限"),
                    i18n.tr("零点不在所选轴的软限位内；请先调整限位或机械零位。"))
        self._refresh()
