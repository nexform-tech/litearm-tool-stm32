"""擦除授权（DFU 擦扇区 6）的离线测试。

参考实现：`nexform-bench/src/nexform_bench/erase.py`。本仓把它拆成
`job.run_license_erase`（相位顺序/失败收尾）+ `UpgradeController`（真机动作），
所以测试也分两层：流水线只断言"调了谁、什么顺序、失败还 detach"；控制器断言
"只擦 0x080C0000、回读未激活才算成功"。
"""
from __future__ import annotations

import threading
from types import SimpleNamespace

import pytest

from litetool.dfu import controller, engine, fake, job
from litetool.sdk_worker import TaskResult


class Info:
    def __init__(self, activated=False):
        self.state = 1 if activated else 0
        self.state_name = "activated" if activated else "not_activated"
        self.uid_hex = "cc" * 12
        self.cust_id = 1042 if activated else 0
        self.issued = 20261111 if activated else 0
        self.flags = 0

    @property
    def activated(self):
        return self.state != 0


class Arm:
    def __init__(self, *, activated=True, enabled=False):
        self.info = Info(activated)
        self.enabled = enabled
        self.disabled = 0
        self.entered = 0

    def disable(self):
        self.disabled += 1
        self.enabled = False

    def get_state(self, refresh=False):
        return SimpleNamespace(value=SimpleNamespace(enabled=self.enabled))

    def enter_dfu(self):
        self.entered += 1

    def license(self):
        return self.info


class Sdk:
    def __init__(self, arm):
        self.arm = arm
        self.online = True
        self.firmware = "Litearm1.14.3-7J"
        self.closed = 0

    def submit(self, name, fn, done):
        try:
            res = TaskResult(name, True, value=fn(self.arm))
        except BaseException as e:  # noqa: BLE001
            res = TaskResult(name, False, error=e)
        done(res)

    def close(self):
        self.closed += 1
        self.online = False


def _reconnected_inactive(arm):
    """擦除后设备重启回应用态：授权记录已不在。"""
    def reconnect(_hint):
        arm.info = Info(activated=False)
        return (True, "fake", "Litearm1.14.3-7J", "")
    return reconnect


def _run(*, arm=None, engine_module=None, reconnect=None):
    arm = arm or Arm()
    sdk = Sdk(arm)
    engine_module = engine_module or fake.FakeEngine(steps=1)
    results: list = []
    done = threading.Event()

    def on_result(result):
        results.append(result)
        done.set()

    ctl = controller.UpgradeController(
        sdk=sdk, engine_module=engine_module,
        reconnect=reconnect or _reconnected_inactive(arm),
        on_progress=lambda _p: None, on_result=on_result,
        on_log=lambda _m: None, on_upgrading=lambda _b: None)
    started = ctl.start_license_erase()
    if started:
        assert done.wait(5.0), "擦除没有返回结果"
    return started, (results[0] if results else None), sdk, engine_module, ctl


@pytest.fixture(autouse=True)
def _allow_dfu(monkeypatch):
    """单测机器不一定有 0483:df11 的 udev 规则 —— 权限预检单独测。"""
    monkeypatch.setattr(controller.access, "preflight_dfu_access", lambda: "")


def test_erase_only_sector6_and_confirms_by_read_back():
    arm = Arm(activated=True)
    started, result, sdk, engine_module, _ctl = _run(arm=arm)

    assert started is True
    assert result.ok is True, result.message
    assert engine_module.last.erased == [engine.LICENSE_SECTOR_START]
    assert engine_module.last.erased != [engine.PARAM_SECTOR_START]
    assert arm.entered == 1
    assert engine_module.last.left is True
    assert result.port == "fake"


def test_erase_not_confirmed_when_read_back_still_activated():
    """擦除命令成功但回读仍激活 —— 不能报成功（与激活页同一纪律）。"""
    arm = Arm(activated=True)
    # 设备回读仍说激活（模拟记录只擦了一半）。
    started, result, _sdk, engine_module, _ctl = _run(
        arm=arm, reconnect=lambda _hint: (True, "fake", "Litearm1.14.3-7J", ""))

    assert started is True
    assert result.ok is False
    assert result.reason == job.REASON_ERASE_NOT_CONFIRMED
    assert engine_module.last.erased == [engine.LICENSE_SECTOR_START]


def test_erase_failure_still_detaches_from_bootloader():
    arm = Arm(activated=True)
    eng = fake.FakeEngine(fail="erase", steps=1)
    started, result, _sdk, eng, _ctl = _run(arm=arm, engine_module=eng)

    assert started is True
    assert result.ok is False
    assert result.reason == job.REASON_ERASE_FAILED
    assert eng.last.left is True


def test_precheck_refuses_without_udev_access(monkeypatch):
    monkeypatch.setattr(controller.access, "preflight_dfu_access",
                        lambda: "缺少 0483:df11 的 udev 权限")
    arm = Arm(activated=True)
    started, result, sdk, _eng, _ctl = _run(arm=arm)

    assert started is False
    assert result.reason == "dfu_permission_denied"
    assert arm.entered == 0 and sdk.closed == 0


def test_precheck_refuses_when_offline():
    arm = Arm(activated=True)
    sdk = Sdk(arm)
    sdk.online = False
    results: list = []
    ctl = controller.UpgradeController(
        sdk=sdk, engine_module=fake.FakeEngine(steps=1),
        reconnect=lambda _h: (True, "fake", "", ""),
        on_progress=lambda _p: None, on_result=results.append,
        on_log=lambda _m: None, on_upgrading=lambda _b: None)
    assert ctl.start_license_erase() is False
    assert results[0].reason == "not_connected"


# ---------------------------------------------------------------------------
# 流水线本身（不起线程、不碰硬件）
# ---------------------------------------------------------------------------
class Hooks:
    def __init__(self, *, fail_at=None):
        self.calls = []
        self.fail_at = fail_at

    def _step(self, name):
        self.calls.append(name)
        if self.fail_at == name:
            raise job.UpgradeError("boom", f"{name} failed")

    def disarm(self):
        self._step("disarm")

    def enter_dfu(self):
        self._step("enter_dfu")

    def wait_for_dfu(self, is_cancelled):
        self._step("wait_dfu")

    def erase_license(self):
        self._step("erase_license")

    def detach(self):
        self._step("detach")

    def reconnect(self, is_cancelled):
        self._step("reconnect")
        return "fake", "Litearm1.14.3-7J"

    def verify_erased(self):
        self._step("verify")


def _pipeline(**kwargs):
    hooks = Hooks(**kwargs)
    phases = []
    result = job.run_license_erase(
        hooks=hooks, emit=lambda p: phases.append(p.phase))
    return hooks, phases, result


def test_pipeline_order_and_success():
    hooks, phases, result = _pipeline()
    assert hooks.calls == ["disarm", "enter_dfu", "wait_dfu", "erase_license",
                           "detach", "reconnect", "verify"]
    assert phases == [job.PHASE_DISARM, job.PHASE_ENTER_DFU,
                      job.PHASE_WAIT_DFU, job.PHASE_ERASE_LICENSE,
                      job.PHASE_DETACH, job.PHASE_RECONNECT,
                      job.PHASE_ERASE_LICENSE, job.PHASE_DONE]
    assert result.ok is True


def test_pipeline_failure_in_dfu_still_detaches():
    hooks, _phases, result = _pipeline(fail_at="erase_license")
    assert result.ok is False and result.reason == "boom"
    assert hooks.calls[-1] == "detach"


def test_pipeline_failure_before_dfu_does_not_detach():
    hooks, _phases, result = _pipeline(fail_at="disarm")
    assert result.ok is False
    assert "detach" not in hooks.calls
