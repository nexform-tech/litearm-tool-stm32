"""关节页闸门：按钮要拦，输入框不该拦。

背景：原实现对所有控件统一 `setEnabled(can)`，未解锁时连关节数字都输不进去，
现场表现为"这个页面坏了"。
"""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PyQt5")
pytest.importorskip("pyqtgraph")
pytest.importorskip("numpy")

from litetool.gui.pages.joint_page import JointPage   # noqa: E402

_APP = None


def _page():
    global _APP
    from PyQt5.QtWidgets import QApplication
    from litetool import settings as settings_mod
    _APP = QApplication.instance() or QApplication([])
    p = JointPage(settings_mod.Settings.load(None))
    p.set_joints(7)
    return p


def test_inputs_editable_while_locked():
    p = _page()
    p.set_online(True)
    p.set_armed(False)
    p.set_busy(False)
    # 按钮受闸门
    assert not p.btn_mj.isEnabled()
    assert not p.btn_js.isEnabled()
    # 输入控件仍可编辑
    assert p.mj_row.isEnabled()
    assert p.js_q.isEnabled()
    assert p.ma_q.isEnabled()


def test_buttons_enabled_when_armed():
    p = _page()
    p.set_online(True)
    p.set_armed(True)
    p.set_busy(False)
    assert p.btn_mj.isEnabled()
    assert p.btn_js.isEnabled()


def test_fill_from_does_not_overwrite_user_edits():
    """目标输入框只在首次连接时填一次；20 Hz 状态刷新不得覆盖用户输入。"""
    from types import SimpleNamespace
    p = _page()
    p.set_online(True)
    p.fill_from(SimpleNamespace(n=7, q=[0.1 * i for i in range(7)]))
    p.mj_row.set_value([5.0] * 7)              # 用户输入
    p.fill_from(SimpleNamespace(n=7, q=[0.2 * i for i in range(7)]))
    assert p.mj_row.value() == [5.0] * 7


def test_fill_from_keeps_current_angle_live_after_seeding():
    """目标框只播种一次，但「当前角」必须每拍更新 —— 现场要能看到实测角。"""
    from types import SimpleNamespace
    p = _page()
    p.set_online(True)
    p.fill_from(SimpleNamespace(n=7, q=[0.1 * i for i in range(7)]))
    p.mj_row.set_value([5.0] * 7)              # 用户输入
    p.fill_from(SimpleNamespace(n=7, q=[0.2 * i for i in range(7)]))
    assert p.mj_row.value() == [5.0] * 7
    assert "J7 +1.200" in p.cur_lbl.text()
    p.fill_from(None)
    assert p.cur_lbl.text() == "—"


def test_fill_button_copies_the_last_measured_angles():
    """issue #54：显式按钮把最近一帧实测角灌进目标框；刷新不参与覆盖。"""
    from types import SimpleNamespace
    p = _page()
    p.set_online(True)
    assert not p.btn_fill.isEnabled(), "还没有状态帧时没有可填的角度"
    p.fill_from(SimpleNamespace(n=7, q=[0.1 * i for i in range(7)]))
    assert p.btn_fill.isEnabled()
    p.mj_row.set_value([5.0] * 7)              # 用户输入
    p.js_q.set_value([6.0] * 7)
    latest = [0.2 * i for i in range(7)]
    p.fill_from(SimpleNamespace(n=7, q=latest))
    assert p.mj_row.value() == [5.0] * 7, "状态刷新不能覆盖用户输入"
    p.btn_fill.click()
    assert p.mj_row.value() == pytest.approx(latest)
    assert p.js_q.value() == pytest.approx(latest)

    p.set_online(False)
    assert not p.btn_fill.isEnabled(), "离线后没有实测数据可填"


def test_reconnect_reseeds():
    from types import SimpleNamespace
    p = _page()
    p.set_online(True)
    p.fill_from(SimpleNamespace(n=7, q=[0.5] * 7))
    p.set_online(False)                        # 断开
    p.set_online(True)
    p.fill_from(SimpleNamespace(n=7, q=[0.3] * 7))
    assert p.mj_row.value() == [0.3] * 7


def test_buttons_disabled_when_offline():
    p = _page()
    p.set_online(False)
    p.set_armed(True)
    assert not p.btn_mj.isEnabled()
    # 离线也不影响填写
    assert p.mj_row.isEnabled()
