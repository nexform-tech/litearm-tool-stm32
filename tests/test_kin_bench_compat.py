"""KIN_BENCH 第 3 帧 (固件 1.14.4) 兼容读取测试。"""
from __future__ import annotations

import pytest

import litearm as pa
from litearm.errors import MotionTimeoutError

from litetool.kin_bench import read_kin_bench


class _Ack:
    def __init__(self, payload=None, exc=None):
        self.payload = payload
        self.exc = exc
        self.calls = []

    def expect(self, want, timeout, label, raise_on_err=False, echo_cmd=None):
        self.calls.append((want, timeout, label, raise_on_err, echo_cmd))
        if self.exc is not None:
            raise self.exc
        return None, self.payload


class _Diag:
    def __init__(self, msg):
        self._msg = msg

    def kin_bench(self, timeout: float = 8.0):
        return self._msg


class _Arm:
    def __init__(self, msg, ack=None, with_require=True):
        self.diag = _Diag(msg)
        if with_require:
            self._ack = ack or _Ack(b"LINKS rxs0=1 rxs1=2 rxs2=3 rxs3=4 rxs4=5 rxs5=6 rxs6=7 \n")
            self._require = lambda: self._ack


def _msg(raw: str) -> pa.Msg:
    return pa.Msg(value=pa.parse_kin_bench(raw), hz=0.0, timestamp=0.0)


OLD_TWO_FRAMES = (
    "LOOP14000 \n"
    "LINK rq=14 rpy=13 rdrop=0 raa4=7 cmu=0 crc=0 rfd=1 txf=0 ovr=2 loop_k=13\n"
)
LINKS_FRAME = "LINKS rxs0=10 rxs1=20 rxs2=30 rxs3=40 rxs4=50 rxs5=60 rxs6=70 \n"


def test_read_kin_bench_drains_third_frame_on_old_sdk():
    """旧 SDK 只收 2 帧 -> 补收第三帧并合并 raw/link；链接健康计数可读。"""
    arm = _Arm(_msg(OLD_TWO_FRAMES), ack=_Ack(LINKS_FRAME.encode()))
    got = read_kin_bench(arm, links_wait_s=0.1).value
    assert "LINKS" in got.raw
    assert got.link["rxs0"] == 10 and got.link["rxs6"] == 70
    assert got.link["rq"] == 14 and got.link["raa4"] == 7
    assert len(arm._ack.calls) == 1
    want, timeout, _label, raise_on_err, echo = arm._ack.calls[0]
    assert want == pa._protocol.RSP_KIN_BENCH
    assert echo == pa._protocol.CMD_KIN_BENCH
    assert timeout == 0.1
    assert raise_on_err is False


def test_read_kin_bench_skips_drain_when_links_already_present():
    """新 SDK 已把 LINKS 收进 raw -> 不再调用 expect（零额外等待）。"""
    raw = OLD_TWO_FRAMES + LINKS_FRAME
    arm = _Arm(_msg(raw), ack=_Ack(b"should-not-be-read"))
    got = read_kin_bench(arm).value
    assert got.link["rxs6"] == 70
    assert arm._ack.calls == []


def test_read_kin_bench_old_firmware_timeout_returns_two_frames():
    """老固件只有 2 帧 -> expect 超时，原样返回，不报错。"""
    arm = _Arm(_msg(OLD_TWO_FRAMES), ack=_Ack(exc=MotionTimeoutError("timeout")))
    got = read_kin_bench(arm, links_wait_s=0.01).value
    assert "LINKS" not in got.raw
    assert got.link["rfd"] == 1
    assert len(arm._ack.calls) == 1


def test_read_kin_bench_no_require_returns_original():
    """FakeArm 等没有 _require 的对象：保持原结果。"""
    msg = _msg(OLD_TWO_FRAMES)
    arm = _Arm(msg, with_require=False)
    got = read_kin_bench(arm)
    assert got is msg


def test_read_kin_bench_empty_extra_frame_returns_original():
    arm = _Arm(_msg(OLD_TWO_FRAMES), ack=_Ack(b""))
    got = read_kin_bench(arm, links_wait_s=0.01).value
    assert "LINKS" not in got.raw
    assert got.link["rfd"] == 1
