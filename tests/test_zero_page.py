"""标零页单元测试 —— 7 轴选择、失能门禁、限位预检、确认/快照、错误提示。"""
import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PyQt5")
pytest.importorskip("pyqtgraph")
pytest.importorskip("numpy")

from PyQt5.QtWidgets import QApplication, QMessageBox     # noqa: E402

import litearm as pa                                      # noqa: E402
from litetool.gui.pages.zero_page import MotorZeroPage     # noqa: E402
from litetool.sdk_worker import TaskResult                 # noqa: E402
from tests.fake_arm import FakeArm, make_state             # noqa: E402


def _page(tmp_path, n=7):
    app = QApplication.instance() or QApplication([])
    page = MotorZeroPage()
    fake = FakeArm(n=n)
    fake.enabled = False

    def submit(name, fn, on_done=None):
        try:
            res = TaskResult(name=name, ok=True, value=fn(fake))
        except BaseException as exc:                       # noqa: BLE001
            res = TaskResult(name=name, ok=False, error=exc)
        if on_done is not None:
            on_done(res)

    page.set_submit(submit)
    page.set_log(lambda _m: None)
    page.set_snapshot_dir(tmp_path)
    page.set_online(True)
    page.set_firmware("Litearm1.14.0-7J")
    page.update_from(make_state(n=n, flags=0, q=[0.1] * n))
    page._confirm = lambda axes, q: True
    return page, fake, app


def _calls(arm, name):
    return [c for c in arm.calls if c[0] == name]


def test_default_selects_all_seven_and_ready(tmp_path):
    page, fake, app = _page(tmp_path)
    assert [cb.isChecked() for cb in page._boxes] == [True] * 7
    page._refresh_limits()
    assert page._limits is not None and len(page._limits) == 7
    assert page.btn_zero.isEnabled(), page.status.text()


def test_enabled_blocks_execute(tmp_path):
    page, fake, app = _page(tmp_path)
    page._refresh_limits()
    page.update_from(make_state(n=7, flags=1 << 9, q=[0.1] * 7))
    assert not page.btn_zero.isEnabled()
    assert "失能" in page.banner.text()


def test_zero_outside_limits_blocks_execute(tmp_path):
    page, fake, app = _page(tmp_path)
    fake.params.q_min[0] = 0.1
    fake.params.q_max[0] = 0.2
    page._refresh_limits()
    assert not page.btn_zero.isEnabled()
    assert "0 不在" in page.status.text()


def test_execute_all_axes_and_snapshot(tmp_path):
    page, fake, app = _page(tmp_path)
    page._refresh_limits()
    page._execute()
    calls = _calls(fake, "motor_zero")
    assert len(calls) == 1
    assert calls[0][1] == (list(range(7)), 5.0)
    files = list(tmp_path.glob("motor_zero_*.json"))
    assert len(files) == 1
    snap = json.loads(files[0].read_text(encoding="utf-8"))
    assert snap["axis_mask"] == 0x7F
    assert snap["axes"] == [1, 2, 3, 4, 5, 6, 7]


def test_execute_subset_mask(tmp_path):
    page, fake, app = _page(tmp_path)
    page._refresh_limits()
    page._boxes[1].setChecked(False)
    page._boxes[2].setChecked(False)
    page._execute()
    calls = _calls(fake, "motor_zero")
    assert calls[-1][1] == ([0, 3, 4, 5, 6], 5.0)


def test_old_firmware_shows_unsupported(tmp_path, monkeypatch):
    page, fake, app = _page(tmp_path)
    page._refresh_limits()
    seen = []
    monkeypatch.setattr(QMessageBox, "information",
                        lambda *a, **k: seen.append(a[2] if len(a) > 2 else ""))
    fake.raise_error = pa.CommandRejectedError(
        "motor_zero 被拒", cmd=0x0C, code=0x00)
    page._execute()
    assert seen and "不支持" in seen[0]


def test_offline_disables(tmp_path):
    page, fake, app = _page(tmp_path)
    page._refresh_limits()
    assert page.btn_zero.isEnabled()
    page.set_online(False)
    assert not page.btn_zero.isEnabled()


def test_no_state_blocks(tmp_path):
    page, fake, app = _page(tmp_path)
    page.update_from(None)
    assert not page.btn_zero.isEnabled()
    assert "等待状态帧" in page.banner.text()


def test_one_joint_arm_adapts(tmp_path):
    page, fake, app = _page(tmp_path, n=1)
    page._refresh_limits()
    assert page._boxes[0].isEnabled() and page._boxes[0].isChecked()
    assert not page._boxes[1].isEnabled() and not page._boxes[1].isChecked()
    assert page._selected_axes() == [0]
    page._execute()
    assert _calls(fake, "motor_zero")[-1][1] == ([0], 5.0)
    snap = json.loads(list(tmp_path.glob("motor_zero_*.json"))[-1]
                      .read_text(encoding="utf-8"))
    assert snap["axis_mask"] == 0x01
    assert snap["axes"] == [1]


def test_submit_exception_clears_busy(tmp_path):
    page, fake, app = _page(tmp_path)

    def boom(*_a, **_k):
        raise RuntimeError("submit failed")

    page.set_submit(boom)
    page._refresh_limits()
    assert not page._local_busy
    page._execute()
    assert not page._local_busy


def test_snapshot_names_are_unique(tmp_path):
    page, fake, app = _page(tmp_path)
    a = page._snapshot([0], [0.1])
    b = page._snapshot([0], [0.1])
    assert a is not None and b is not None and a != b


def test_q_warning_after_zero(tmp_path):
    page, fake, app = _page(tmp_path)
    logs = []
    page.set_log(logs.append)
    page._refresh_limits()
    page._execute()
    assert any("q 未归零" in m for m in logs), logs
