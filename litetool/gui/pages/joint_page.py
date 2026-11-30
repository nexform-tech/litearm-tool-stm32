"""关节页 —— 关节空间的运动命令：movej / move_js / move_mit / move_mit_all。

对应 SDK：`movej` `move_js` `send_mit` `send_mit_all`（`home` 在整机页）。
本页只取值发信号；Δq 确认与解锁由 MainWindow 收口。
"""
from __future__ import annotations

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QGridLayout, QLabel,
                             QPushButton, QVBoxLayout, QWidget)

from litetool.gui.i18n_ui import TrButton, TrCheckBox, TrLabel, tr_tooltip
from litetool.gui.pages.common import (JointRow, LockBanner, group, hint, note,
                                       row, spin)

#: 就绪姿态（与 studio 同名常量）。按当前轴数裁剪，缺的补 0。
READY_POSE = (0.0, 0.5, 0.0, -1.0, 0.0, 0.6, 0.0)


class JointPage(QWidget):
    #: 速度不再由本页携带 —— 主窗口统一下发整机页的全局速度（issue #54）。
    movej = pyqtSignal(list)                                         # qs
    #: 显式接管：写一条 movej 旁路帧，作废在途的笛卡尔规划（点动/直线）。
    movej_takeover = pyqtSignal(list)
    move_js = pyqtSignal(list, list, object)                         # q, dq, tau_ff|None
    mit_one = pyqtSignal(int, float, float, float, float, float)     # idx,q,dq,kp,kd,tau
    mit_all = pyqtSignal(list, list, list, list, list)               # q,dq,kp,kd,tau

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self._settings = settings
        self._online = False
        self._busy = False
        self._armed = False
        self._fault_blocked = False
        self._seeded = False        # 目标输入框是否已用实测位填过一次
        self._cur_q = None          # 最近一帧实测关节角（[填入当前角] 用）
        self._n = 0

        # ---------------- movej ----------------
        self.mj_row = JointRow()
        #: 实测角只读显示 —— 目标输入框是**指令**，不能拿来做遥测（见 `fill_from`）。
        self.cur_lbl = QLabel("—")
        self.cur_lbl.setWordWrap(True)
        self.cur_lbl.setStyleSheet("color:#61afef;")
        #: 显式回填：只在点击时把最近一帧实测角写进目标框，不参与 20Hz 刷新。
        self.btn_fill = TrButton("填入当前角")
        tr_tooltip(
            self.btn_fill,
            "把最近一帧实测关节角复制到本页的目标输入框"
            "（move_j / move_js / 整臂 MIT 的 q）。\n"
            "只在点击时写入 —— 状态刷新不会覆盖你正在输入的数字。")
        self.btn_fill.clicked.connect(self._fill_targets)
        self.btn_mj = TrButton("下发 movej")
        self.btn_mj.clicked.connect(self._emit_mj)
        self.btn_ready = TrButton("就绪姿态")
        tr_tooltip(
            self.btn_ready,
            "把目标填成就绪姿态 [0, 0.5, 0, -1, 0, 0.6, 0]（按轴数裁剪/补 0）\n"
            "并立即下发 movej。仍走运动解锁与 Δq 确认。")
        self.btn_ready.clicked.connect(self._emit_ready)
        self.sup_cb = TrCheckBox("接管在途运动")
        tr_tooltip(
            self.sup_cb,
            "勾选后直接写一条 movej 旁路帧：固件会作废在途的笛卡尔规划（点动/直线），\n"
            "不必等它走完。\n"
            "⚠ 若在途的是另一条 movej，SDK 要等原目标超时/到位才返回；\n"
            "接管帧本身已经发出，固件会改走新目标。")
        self.sup_cb.toggled.connect(lambda _=None: self._refresh())
        # 就绪姿态单独一行压在关节输入上方：原来挤在速度/接管/下发中间，
        # 现场反馈"根本找不到"（issue #42）。
        g_mj = group("move_j —— 关节轨迹（绝对角 rad，固件 S 曲线自完成 + 到位静止保持）",
                     row(TrLabel("当前角（实测）"), self.cur_lbl, self.btn_fill),
                     row(self.btn_ready),
                     self.mj_row,
                     row(self.sup_cb, self.btn_mj),
                     note("运动速度由整机页的全局速度控制。"
                          "上面的输入框是目标角（指令），不会自动跟随实测；"
                          "需要时点 [填入当前角]。"))

        # ---------------- move_js ----------------
        self.js_q = JointRow()
        self.js_dq = JointRow()
        self.js_tau = JointRow()
        self.js_use_tau = TrCheckBox("带 tau_ff 前馈")
        self.btn_js = TrButton("单发 move_js")
        self.btn_js.clicked.connect(self._emit_js)
        g_js = group("move_js —— 连续伺服透传（单发）",
                     self.js_q, row(TrLabel("dq (rad/s)")), self.js_dq,
                     row(self.js_use_tau), self.js_tau,
                     row(self.btn_js),
                     hint("⚠ 固件 0.1s 看门狗：连续伺服须以 ≥10Hz 重发，"
                          "否则 0.1s 后掉 fail-soft 持位。本页只做单发。"))

        # ---------------- move_mit 单关节 ----------------
        self.mm_idx = QComboBox()
        self.mm_spins = {}
        mm = QGridLayout()
        mm.addWidget(TrLabel("关节"), 0, 0)
        mm.addWidget(self.mm_idx, 0, 1)
        fields = (("q (rad)", -6.28, 6.28, 0.0),
                  ("dq (rad/s)", -30.0, 30.0, 0.0),
                  ("kp", 0.0, 500.0, settings.mit_kp_default),
                  ("kd", 0.0, 5.0, settings.mit_kd_default),
                  ("tau (Nm)", -120.0, 120.0, settings.mit_tau_default))
        for c, (lab, lo, hi, val) in enumerate(fields, start=2):
            mm.addWidget(TrLabel(lab), 0, c)
            sp = spin(lo, hi, val)
            self.mm_spins[lab.split()[0]] = sp
            mm.addWidget(sp, 1, c)
        self.btn_mm = TrButton("下发 move_mit 单帧")
        self.btn_mm.clicked.connect(self._emit_mit)
        mm.addWidget(self.btn_mm, 1, len(fields) + 2)
        g_mm = group("move_mit —— 单关节 MIT 透传（单帧，无保活）", mm)

        # ---------------- move_mit_all ----------------
        self.ma_q = JointRow()
        self.ma_dq = JointRow()
        self.ma_tau = JointRow()
        self.ma_kp = spin(0.0, 500.0, settings.mit_kp_default)
        self.ma_kd = spin(0.0, 5.0, settings.mit_kd_default)
        self.btn_ma = TrButton("下发整臂 MIT 单帧")
        self.btn_ma.clicked.connect(self._emit_mit_all)
        g_ma = group("move_mit_all —— 整臂 MIT 透传（单帧）",
                     self.ma_q, row(TrLabel("dq")), self.ma_dq,
                     row(TrLabel("kp(统一)"), self.ma_kp, TrLabel("kd(统一)"), self.ma_kd),
                     row(TrLabel("tau")), self.ma_tau,
                     row(self.btn_ma),
                     note("kp/kd 对全部关节统一；要逐关节不同请用单关节 move_mit。"))

        self.banner = LockBanner()

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.addWidget(self.banner)
        lay.addWidget(g_mj)
        lay.addWidget(g_js)
        lay.addWidget(g_mm)
        lay.addWidget(g_ma)
        lay.addStretch(1)

    # ---------------- 关节数 ----------------
    def set_joints(self, n: int):
        if n == self._n:
            return
        self._n = n
        for r in (self.mj_row, self.js_q, self.js_dq, self.js_tau,
                  self.ma_q, self.ma_dq, self.ma_tau):
            r.set_joints(n)
        self.mm_idx.clear()
        self.mm_idx.addItems([f"J{j + 1}" for j in range(n)])

    # ---------------- 外部状态 ----------------
    def set_online(self, onl: bool):
        self._online = onl
        if not onl:
            self._seeded = False        # 下次连接重新带入当前姿态
            self._cur_q = None
        self._refresh()

    def set_busy(self, busy: bool):
        self._busy = busy
        self._refresh()

    def set_armed(self, armed: bool):
        self._armed = armed
        self._refresh()

    def set_fault_blocked(self, blocked: bool):
        self._fault_blocked = blocked
        self._refresh()

    def _refresh(self):
        ready = self.banner.set_gate(
            online=self._online,
            can_move=self._armed and not self._fault_blocked,
            fault_blocked=self._fault_blocked)
        can = ready and not self._busy
        for b in (self.btn_ready, self.btn_js, self.btn_mm, self.btn_ma):
            b.setEnabled(can and self._n > 0)
        # 接管是**在忙的时候**才用得上的入口：勾了接管，movej 按钮就不能被忙态禁用。
        self.sup_cb.setEnabled(ready)
        self.btn_mj.setEnabled((can or (ready and self.sup_cb.isChecked())) and self._n > 0)
        # 回填是输入动作，不是运动：有实测数据就可用，与解锁/忙态无关。
        self.btn_fill.setEnabled(self._cur_q is not None)
        # ⚠ **输入控件始终可编辑**：填目标角/参数不是危险动作，运动闸门只拦
        # "执行"（按钮）。原实现把它们一起禁掉，导致"没解锁时连数字都输不进去"
        # —— 用户看到的不是"需要解锁"，而是"这个页面坏了"。
        for w in (self.mj_row, self.js_q, self.js_dq, self.js_tau,
                  self.ma_q, self.ma_dq, self.ma_tau, self.mm_idx,
                  self.js_use_tau, self.ma_kp, self.ma_kd):
            w.setEnabled(True)
        for sp in self.mm_spins.values():
            sp.setEnabled(True)

    # ---------------- 取值 ----------------
    def _emit_ready(self):
        target = [READY_POSE[i] if i < len(READY_POSE) else 0.0
                  for i in range(self._n)]
        self.mj_row.set_value(target)      # 让操作员看见将要下发的目标
        self.movej.emit(target)

    def _emit_mj(self):
        qs = self.mj_row.value()
        if self.sup_cb.isChecked():
            self.movej_takeover.emit(qs)
        else:
            self.movej.emit(qs)

    def _emit_js(self):
        tau = self.js_tau.value() if self.js_use_tau.isChecked() else None
        self.move_js.emit(self.js_q.value(), self.js_dq.value(), tau)

    def _emit_mit(self):
        i = self.mm_idx.currentIndex()
        if i < 0:
            return
        g = self.mm_spins
        self.mit_one.emit(i, g["q"].value(), g["dq"].value(),
                          g["kp"].value(), g["kd"].value(), g["tau"].value())

    def _emit_mit_all(self):
        n = self._n
        self.mit_all.emit(self.ma_q.value(), self.ma_dq.value(),
                          [self.ma_kp.value()] * n, [self.ma_kd.value()] * n,
                          self.ma_tau.value())

    def set_targets_from_q(self, qs):
        """用**一条成功运动后的最终实测位**重填目标框。

        与 `fill_from` 的周期播种不同：这是运动收尾，臂已经停在新位置，旧目标
        再留着会让下一次 [下发 movej] 重放一个过期点位 —— "回零后仍显示就绪
        姿态"就是这个现象。用户正在输入时不会被触发（只在任务成功回调里调用）。
        """
        qs = list(qs or [])
        if not qs:
            return
        self.mj_row.set_value(qs)
        self.js_q.set_value(qs)
        self.ma_q.set_value(qs)
        self._seeded = True

    # ---------------- 便捷：把当前实测角灌进目标输入 ----------------
    def _fill_targets(self):
        """显式按钮：把最近一帧实测角写进目标框。

        类比笛卡尔页的 [读取当前 TCP 位姿] → [填入下方目标位姿]。只在点击时
        覆盖，避免 20 Hz 刷新把用户敲进去的数字冲掉。
        """
        if self._cur_q:
            self.set_targets_from_q(self._cur_q)

    def fill_from(self, st):
        """刷新顶部**实测角**；目标输入框只在**首次**收到状态时填一次。

        ⚠ 这些框是**指令**，不是遥测。原实现每 50 ms 无条件覆写 —— 用户敲进去的
        数字还没松开键盘就被实测值盖掉，表现是"根本无法输入"（现场实测）。
        实测角因此单独显示在只读的「当前角」里；目标值只由用户或 [填入当前角]
        显式决定。
        """
        if st is None or st.n == 0:
            self._cur_q = None
            self.cur_lbl.setText("—")
            self.btn_fill.setEnabled(False)
            return
        self._cur_q = list(st.q)
        self.btn_fill.setEnabled(True)
        self.cur_lbl.setText("  ".join(
            f"J{i + 1} {q:+.3f}" for i, q in enumerate(st.q)))
        if self._seeded:
            return
        qs = st.q
        self.mj_row.set_value(qs)
        self.js_q.set_value(qs)
        self.ma_q.set_value(qs)
        self._seeded = True
