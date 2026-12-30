"""Motor params GUI page flow tests (offscreen, stub arm/submit)."""
import os
import struct
import types

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PyQt5")
from PyQt5.QtWidgets import QApplication, QMessageBox  # noqa: E402

from litetool import motor_io as MIO  # noqa: E402
from litetool.gui.pages.motor_params_page import MotorParamsPage  # noqa: E402


def _rec(rid, flags, value):
    if flags & MIO.PARAM_F_U32:
        raw = int(value) & 0xFFFFFFFF
    else:
        raw = struct.unpack("<I", struct.pack("<f", float(value)))[0]
    return bytes([rid, flags]) + struct.pack("<I", raw)


def _params_payload(joint: int, overrides=None):
    overrides = overrides or {}
    out = bytearray([joint, len(MIO.PARAM_DEFS)])
    for rid, _name, _grp, _unit, _dec in MIO.PARAM_DEFS:
        flags = MIO.PARAM_F_WRITE if rid in MIO.WRITABLE_RIDS else 0
        if rid in (7, 8, 9, 10, 35, 13, 14, 15, 16, 36):
            flags |= MIO.PARAM_F_U32
        val = overrides.get(rid, 123 if (flags & MIO.PARAM_F_U32) else 1.0)
        out += _rec(rid, flags, val)
    return bytes(out)


def _caps_payload():
    vals = []
    vals += [97.0] * 2 + [40.0] * 2 + [12.5] * 3
    vals += [6.283] * 2 + [5.864] * 2 + [20.944] * 3
    vals += [12.566] * 2 + [12.5] * 5
    vals += [20.0] * 2 + [10.0] * 2 + [30.0] * 3
    vals += [120.0] * 2 + [40.0] * 2 + [12.5] * 3
    return struct.pack("<" + "f" * len(vals), *vals)


class _Ack:
    def __init__(self, arm):
        self.arm = arm

    def expect(self, rsp_id, timeout, name, echo_cmd=None):
        cmd = echo_cmd
        if cmd == MIO.CMD_GET_MOTOR_CAPS:
            return None, _caps_payload()
        if cmd == MIO.CMD_MOTOR_PARAM_READ:
            return None, self.arm.read_payloads[self.arm.pending_joint]
        raise AssertionError(f"unexpected expect cmd={cmd}")


class _Arm:
    def __init__(self, overrides=None):
        self.pending_joint = 0
        self.overrides = overrides or {}
        self.read_payloads = {j: _params_payload(j, self.overrides) for j in range(7)}
        self._a = _Ack(self)
        self.queries = []
        self.cmds = []
        self.cmd_errors = {}

    def _write_query(self, cmd, payload, *args, **kwargs):
        self.queries.append((cmd, bytes(payload)))
        if cmd == MIO.CMD_MOTOR_PARAM_READ:
            self.pending_joint = int(payload[0])

    def _cmd(self, cmd, payload, name, timeout=1.0):
        if cmd in self.cmd_errors:
            import litearm as pa
            raise pa.CommandRejectedError("rejected", cmd=cmd,
                                          code=self.cmd_errors[cmd])
        self.cmds.append((cmd, bytes(payload), name, timeout))


class _Submit:
    def __init__(self, arm):
        self.arm = arm

    def __call__(self, name, fn, cb=None):
        try:
            val = fn(self.arm)
            res = types.SimpleNamespace(ok=True, value=val, text="ok", error=None)
        except Exception as e:  # noqa: BLE001
            res = types.SimpleNamespace(ok=False, value=None, text=str(e), error=e)
        if cb is not None:
            cb(res)


_APP = None


def _app():
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def test_page_read_write_save_flow(monkeypatch):
    _app()
    arm = _Arm(overrides={21: 12.566, 22: 20.0, 23: 120.0})
    pg = MotorParamsPage()
    pg.set_submit(_Submit(arm))
    pg.set_log(lambda *_a, **_k: None)
    pg.set_online(True)
    pg._on_read_current()
    assert 0 in pg._snap
    assert pg.table.item(pg._rows[21], 3).text() == "12.5660"
    assert pg.table.item(pg._rows[21], 5).text() == "12.5660"
    assert pg.btn_write.isEnabled()

    # edit PMAX and write (0x5F)
    pg.table.item(pg._rows[21], 4).setText("13.0")
    pg._on_write()
    assert arm.cmds and arm.cmds[-1][0] == MIO.CMD_MOTOR_PARAM_WRITE
    assert arm.cmds[-1][1] == bytes([0, 21]) + struct.pack("<f", 13.0)
    assert 21 in pg._unsaved[0]

    # save to motor flash (0x60)
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes))
    pg._on_save()
    assert arm.cmds[-1][0] == MIO.CMD_MOTOR_PARAM_SAVE
    assert arm.cmds[-1][1] == b"\x01"
    assert not pg._unsaved[0]
    assert pg._cooldown and not pg.btn_read.isEnabled()
    pg._end_cooldown()
    assert pg.btn_read.isEnabled()


def test_page_align_to_caps_writes_targets_and_saves(monkeypatch):
    _app()
    arm = _Arm(overrides={21: 12.0, 22: 20.0, 23: 120.0})
    pg = MotorParamsPage()
    pg.set_submit(_Submit(arm))
    pg.set_log(lambda *_a, **_k: None)
    pg.set_online(True)
    pg._on_read_current()
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes))
    pg._on_align()
    writes = [c for c in arm.cmds if c[0] == MIO.CMD_MOTOR_PARAM_WRITE]
    assert len(writes) == 1
    assert writes[0][1] == bytes([0, 21]) + struct.pack("<f", 12.566)
    assert arm.cmds[-1][0] == MIO.CMD_MOTOR_PARAM_SAVE
    assert pg._cooldown


def test_page_passthrough_toggle_and_error_mapping():
    _app()
    arm = _Arm()
    pg = MotorParamsPage()
    pg.set_submit(_Submit(arm))
    pg.set_log(lambda *_a, **_k: None)
    pg.set_online(True)
    assert pg.btn_pt_on.isEnabled() and pg.btn_pt_off.isEnabled()

    pg._on_passthrough(True)
    assert arm.cmds[-1][0] == MIO.CMD_CAN_PASSTHROUGH
    assert arm.cmds[-1][1:] == (b"\x01", "can_passthrough", 1.5)
    assert "已开启" in pg.pt_status.text()
    assert pg._pt_state is True

    pg._on_passthrough(False)
    assert arm.cmds[-1][1] == b"\x00"
    assert pg.pt_status.text() == "直通已关闭"
    assert pg._pt_state is False

    # 固件拒绝：0x62/0x04 -> 须先失能
    import litearm as pa
    arm.cmd_errors[MIO.CMD_CAN_PASSTHROUGH] = 0x04
    pg._on_passthrough(True)
    assert "须先失能" in pg.pt_status.text()

    # 断线后禁用并复位状态显示
    arm.cmd_errors.clear()
    pg.set_online(False)
    assert not pg.btn_pt_on.isEnabled() and not pg.btn_pt_off.isEnabled()
    assert "未连接" in pg.pt_status.text()
