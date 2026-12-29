"""板载 IMU 0x0F/0x59 解析、聚合与 SDK 原始查询兼容测试（离线）。"""
from __future__ import annotations

import math
import struct

import pytest

from litetool import imu_io as IMU


def _payload(*, valid=1, err=0, tick=1000, accel=(0.0, 0.0, 9.81),
             gyro=(0.0, 0.0, 0.0), temp=35.0, gravity=None):
    if gravity is None:
        gravity = tuple(-x for x in accel)
    out = bytearray(47)
    out[0] = 0x59
    out[1] = valid
    out[2] = err
    struct.pack_into("<I", out, 3, tick)
    struct.pack_into("<3f", out, 7, *accel)
    struct.pack_into("<3f", out, 19, *gyro)
    struct.pack_into("<f", out, 31, temp)
    struct.pack_into("<3f", out, 35, *gravity)
    return bytes(out)


def _sample(**kw):
    return IMU.decode_imu_payload(_payload(**kw))


# ------------------------------------------------------------------ 解码
def test_decode_valid_layout_and_units():
    s = IMU.decode_imu_payload(_payload(
        valid=1, err=0, tick=123456,
        accel=(0.25, -0.5, 9.75), gyro=(0.01, 0.02, 0.03),
        temp=36.5, gravity=(-0.25, 0.5, -9.75)))
    assert s.valid is True
    assert s.err == 0
    assert s.tick_ms == 123456
    assert s.accel == pytest.approx((0.25, -0.5, 9.75))
    assert s.gyro == pytest.approx((0.01, 0.02, 0.03))
    assert s.temp_c == pytest.approx(36.5)
    assert s.gravity_base == pytest.approx((-0.25, 0.5, -9.75))


def test_decode_rejects_wrong_length_or_header():
    with pytest.raises(IMU.ImuProtocolError):
        IMU.decode_imu_payload(b"\x59" * 46)
    bad = bytearray(_payload())
    bad[0] = 0x58
    with pytest.raises(IMU.ImuProtocolError):
        IMU.decode_imu_payload(bytes(bad))


def test_decode_rejects_nan():
    bad = bytearray(_payload())
    struct.pack_into("<f", bad, 7, float("nan"))
    with pytest.raises(IMU.ImuProtocolError):
        IMU.decode_imu_payload(bytes(bad))


# ------------------------------------------------------------------ 聚合
def test_aggregate_mean_normalized_and_stationary():
    samples = [_sample(accel=(0.0, 0.0, 9.81), gyro=(0.001, -0.002, 0.003),
                       temp=35.0, tick=1000 + i * 10) for i in range(4)]
    a = IMU.aggregate_samples(samples)
    assert a.total == 4 and a.valid == 4 and a.err == 0
    assert a.gravity_base == pytest.approx((0.0, 0.0, -9.81))
    assert a.normalized_gravity == pytest.approx((0.0, 0.0, -9.81))
    assert a.stationary is True and a.usable is True
    assert a.accel_sd == pytest.approx((0.0, 0.0, 0.0))
    assert a.tick_ms == 1030


def test_aggregate_normalizes_magnitude_but_preserves_direction():
    # 实测合加速度 9.76（略低于 9.81）仍应可用，方向不变、模长归一到 9.81
    a = IMU.aggregate_samples([_sample(accel=(0.226, 0.127, 9.746))])
    n = a.normalized_gravity
    assert n is not None
    assert math.sqrt(sum(x * x for x in n)) == pytest.approx(9.81, rel=1e-6)
    assert n[2] < 0 and n[0] < 0 and n[1] < 0
    assert a.usable is True


def test_aggregate_rejects_motion_or_vibration():
    moving = IMU.aggregate_samples([_sample(gyro=(0.0, 0.0, 0.30))])
    assert moving.stationary is False and moving.usable is False

    noisy_samples = [
        _sample(accel=(0.0, 0.0, 9.81 if i % 2 == 0 else 11.0))
        for i in range(4)
    ]
    noisy = IMU.aggregate_samples(noisy_samples)
    assert max(noisy.accel_sd) > IMU.STATIONARY_ACCEL_SD_MAX
    assert noisy.stationary is False and noisy.usable is False


def test_aggregate_requires_valid_samples_and_ratio():
    with pytest.raises(IMU.ImuNoValidSampleError) as ei:
        IMU.aggregate_samples([_sample(valid=0, err=6), _sample(valid=0, err=6)])
    assert ei.value.err == 6

    # 4 帧里只有 2 帧有效（50% < 80%）→ 不可用，但均值只取有效帧
    mixed = [
        _sample(valid=1, accel=(0.0, 0.0, 9.81)),
        _sample(valid=1, accel=(0.0, 0.0, 9.81)),
        _sample(valid=0, err=6, accel=(100.0, 100.0, 100.0)),
        _sample(valid=0, err=6, accel=(100.0, 100.0, 100.0)),
    ]
    a = IMU.aggregate_samples(mixed)
    assert a.total == 4 and a.valid == 2 and a.err == 6
    assert a.gravity_base == pytest.approx((0.0, 0.0, -9.81))
    assert a.usable is False


def test_aggregate_rejects_bad_magnitude():
    a = IMU.aggregate_samples([_sample(accel=(0.0, 0.0, 2.0))])
    assert a.normalized_gravity is not None
    assert a.usable is False


# ------------------------------------------------------------------ 执行通道
class _StubAck:
    def __init__(self, kind="RSP", payload=b"", exc=None):
        self.kind = kind
        self.payload = payload
        self.exc = exc
        self.calls = []

    def expect(self, want, timeout, label, raise_on_err=True, echo_cmd=None):
        self.calls.append((want, timeout, label, raise_on_err, echo_cmd))
        if self.exc is not None:
            raise self.exc
        return self.kind, self.payload


class _StubArm:
    def __init__(self, ack):
        self._ack = ack
        self.writes = []

    def _write_query(self, cmd, payload=b""):
        self.writes.append((cmd, payload))

    def _require(self):
        return self._ack


def test_read_imu_uses_raw_query_and_decodes():
    ack = _StubAck(payload=_payload(accel=(0.0, 0.0, 9.81)))
    arm = _StubArm(ack)
    s = IMU.read_imu(arm, timeout=0.7)
    assert s.accel == pytest.approx((0.0, 0.0, 9.81))
    assert arm.writes == [(IMU.CMD_GET_IMU, b"")]
    want, timeout, label, raise_on_err, echo = ack.calls[0]
    assert (want, timeout, label, raise_on_err) == (
        IMU.RSP_IMU, 0.7, "get_imu", False)
    assert echo == IMU.CMD_GET_IMU


def test_read_imu_old_firmware_unsupported():
    ack = _StubAck(kind="ERR", payload=bytes([0x0F, 0x00]))
    with pytest.raises(IMU.ImuUnsupportedError):
        IMU.read_imu(_StubArm(ack))


def test_read_imu_rejected_other_code():
    ack = _StubAck(kind="ERR", payload=bytes([0x0F, 0x01]))
    with pytest.raises(IMU.ImuRejectedError) as ei:
        IMU.read_imu(_StubArm(ack))
    assert ei.value.code == 0x01


def test_read_imu_wraps_timeout():
    ack = _StubAck(exc=TimeoutError("no reply"))
    with pytest.raises(IMU.ImuError):
        IMU.read_imu(_StubArm(ack))


def test_read_imu_prefers_sdk_get_imu_when_available():
    class _GetArm:
        def __init__(self):
            self.called = None

        def get_imu(self, timeout=1.0):
            self.called = timeout
            return IMU.ImuSample(
                valid=True, err=0, tick_ms=1,
                accel=(0.0, 0.0, 9.8), gyro=(0.0, 0.0, 0.0),
                temp_c=30.0, gravity_base=(0.0, 0.0, -9.8))

    arm = _GetArm()
    s = IMU.read_imu(arm, timeout=0.5)
    assert arm.called == 0.5
    assert s.gravity_base == pytest.approx((0.0, 0.0, -9.8))


def test_read_imu_no_hooks_raises_unsupported():
    with pytest.raises(IMU.ImuUnsupportedError):
        IMU.read_imu(object())


def test_sample_imu_reads_n_frames(monkeypatch):
    ack = _StubAck(payload=_payload(gyro=(0.0, 0.0, 0.01)))
    arm = _StubArm(ack)
    samples = []
    orig_read = IMU.read_imu

    def fake_read(a, timeout=1.0):
        s = orig_read(a, timeout=timeout)
        samples.append(s)
        return s

    monkeypatch.setattr(IMU, "read_imu", fake_read)
    a = IMU.sample_imu(arm, n=5, interval=0.0)
    assert len(samples) == 5
    assert len(arm.writes) == 5
    assert a.total == 5 and a.valid == 5
    assert a.usable is True
