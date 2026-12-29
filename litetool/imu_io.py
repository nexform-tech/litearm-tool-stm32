"""板载 BMI088 IMU 查询（固件 ``CMD_GET_IMU 0x0F`` → ``RSP_IMU 0x59``）。

用途：现场侧装/倒装时，把 STM32 板与机械臂底座按约定方向对齐，读取固件已经
换算到 base 系的 ``gravity_base``，据此填入安装方向的 gravity 向量。

协议层现状
----------
``litearm-python`` 2.5.0 还没有 ``get_imu()``。这里沿用 ``kin_bench.py`` 的策略：
优先在 SDK 出现 ``get_imu()`` 后走公开方法；否则通过 SDK 既有的原始查询通道
（``arm._write_query`` + ``arm._require().expect``）发空载荷 0x0F，收 47B 的
0x59 帧。只读查询，不需要失能，也不受零重力守卫限制。

应答布局（固件 ``usb_cmd.c`` / ``hal/usb_cmd.h``）::

    [0]      0x59
    [1]      valid (0/1)
    [2]      err (固件 imu_last_error)
    [3..6]   tick_ms u32 LE
    [7..18]  accel[3] f32 LE (m/s², IMU 系)
    [19..30] gyro[3]  f32 LE (rad/s)
    [31..34] temp_c   f32 LE
    [35..46] gravity_base[3] f32 LE (m/s², base 系)

产品语义
--------
- 单帧可能被 SPI 时序/振动污染：UI 用 ``sample_imu`` 采 20 帧取均值与标准差。
- 只有静止且有效帧占比 ≥ 80%、合加速度接近 9.81 时才判定可用（``usable``）。
- 填入 gravity 时把方向归一化到 9.81 m/s²，避免把 IMU 的零偏/标度误差写进
  固件；原始向量与模长仍显示出来供核对。
"""
from __future__ import annotations

import math
import struct
import time
from dataclasses import dataclass
from typing import Any, Sequence, Tuple

from litetool import i18n

#: 下行查询命令 / 上行应答 id（与固件 `hal/usb_cmd.h` 同值）
CMD_GET_IMU = 0x0F
RSP_IMU = 0x59

#: RSP_IMU 载荷长度（含首字节 0x59）
RSP_IMU_LEN = 47

#: 标准重力加速度（与 installation_page.G0 一致）
G0 = 9.81

#: UI 采样的默认帧数与间隔；固件 main 循环 10ms 刷新一次缓存快照
N_SAMPLES = 20
INTERVAL_S = 0.01

#: 静止/可用判据（实测板卡静止 gyro ≤ 0.01 rad/s、accel σ ≤ 0.07 m/s²）
STATIONARY_GYRO_MAX = 0.05          # rad/s（模长）
STATIONARY_ACCEL_SD_MAX = 0.20      # m/s²（逐轴标准差最大值）
MAG_TOL_REL = 0.15                  # |gravity_base| 偏离 9.81 的容忍比例
MIN_VALID_RATIO = 0.80              # 至少 80% 帧 valid


class ImuError(RuntimeError):
    """IMU 读取失败（链路/协议/固件拒绝）的基类。"""


class ImuUnsupportedError(ImuError):
    """当前固件或 SDK 不支持 IMU 查询。"""


class ImuRejectedError(ImuError):
    """固件以 ``RSP_ERR`` 拒绝了查询。"""

    def __init__(self, code: int):
        self.code = int(code)
        super().__init__(
            i18n.tr("IMU 读取被固件拒绝 (code 0x{code:02X})", code=self.code))


class ImuProtocolError(ImuError):
    """0x59 帧长度/头/数值不合法。"""


class ImuNoValidSampleError(ImuError):
    """采样窗口内没有任何有效帧（``valid == 0``）。"""

    def __init__(self, err: int):
        self.err = int(err)
        super().__init__(
            i18n.tr("IMU 无可用的有效帧 (err={err})", err=self.err))


@dataclass(frozen=True)
class ImuSample:
    """一帧解码后的 IMU 快照（单位与固件协议一致）。"""

    valid: bool
    err: int
    tick_ms: int
    accel: Tuple[float, float, float]
    gyro: Tuple[float, float, float]
    temp_c: float
    gravity_base: Tuple[float, float, float]


def _norm(v: Sequence[float]) -> float:
    return math.sqrt(sum(float(x) * float(x) for x in v))


def decode_imu_payload(payload: bytes) -> ImuSample:
    """把 47 字节 ``RSP_IMU`` 载荷解成 :class:`ImuSample`。"""
    b = bytes(payload or b"")
    if len(b) != RSP_IMU_LEN:
        raise ImuProtocolError(i18n.tr(
            "IMU 应答长度非法: {n} 字节（应为 {want}）",
            n=len(b), want=RSP_IMU_LEN))
    if b[0] != RSP_IMU:
        raise ImuProtocolError(i18n.tr(
            "IMU 应答 header 非法: 0x{h:02X}（应为 0x{want:02X}）",
            h=b[0], want=RSP_IMU))
    valid = bool(b[1])
    err = int(b[2])
    tick_ms = struct.unpack_from("<I", b, 3)[0]
    vals = struct.unpack_from("<10f", b, 7)
    if not all(math.isfinite(v) for v in vals):
        raise ImuProtocolError(i18n.tr("IMU 数值非法 (NaN/Inf)"))
    return ImuSample(
        valid=valid,
        err=err,
        tick_ms=tick_ms,
        accel=(float(vals[0]), float(vals[1]), float(vals[2])),
        gyro=(float(vals[3]), float(vals[4]), float(vals[5])),
        temp_c=float(vals[6]),
        gravity_base=(float(vals[7]), float(vals[8]), float(vals[9])),
    )


@dataclass(frozen=True)
class ImuAggregate:
    """多帧平均后的 IMU 读数与质量判据。"""

    total: int
    valid: int
    err: int
    tick_ms: int
    accel: Tuple[float, float, float]
    gyro: Tuple[float, float, float]
    temp_c: float
    gravity_base: Tuple[float, float, float]
    accel_sd: Tuple[float, float, float]

    @property
    def gravity_mag(self) -> float:
        return _norm(self.gravity_base)

    @property
    def gyro_mag(self) -> float:
        return _norm(self.gyro)

    @property
    def stationary(self) -> bool:
        """静态判据：平均角速度与加速度抖动都足够小。"""
        return (self.gyro_mag <= STATIONARY_GYRO_MAX
                and max(self.accel_sd) <= STATIONARY_ACCEL_SD_MAX)

    @property
    def normalized_gravity(self) -> Tuple[float, float, float] | None:
        """方向不变、模长强制为 9.81 的 gravity 向量；模长近零时返回 None。"""
        mag = self.gravity_mag
        if not math.isfinite(mag) or mag < 1e-6:
            return None
        s = G0 / mag
        return tuple(float(x) * s for x in self.gravity_base)  # type: ignore[return-value]

    @property
    def valid_ratio(self) -> float:
        return self.valid / self.total if self.total else 0.0

    @property
    def usable(self) -> bool:
        """可以填入 gravity 的样本：有效帧足够、静止、模长接近 9.81。"""
        return (
            self.total > 0
            and self.valid_ratio >= MIN_VALID_RATIO
            and self.stationary
            and self.normalized_gravity is not None
            and abs(self.gravity_mag - G0) <= G0 * MAG_TOL_REL
        )


def aggregate_samples(samples: Sequence[ImuSample]) -> ImuAggregate:
    """对多帧求均值/标准差并判定静止与可用性。

    只把 ``valid == True`` 的帧纳入均值；没有任何有效帧时抛
    :class:`ImuNoValidSampleError`。
    """
    samples = list(samples)
    if not samples:
        raise ImuNoValidSampleError(0)
    valid = [s for s in samples if s.valid]
    if not valid:
        raise ImuNoValidSampleError(samples[-1].err)
    n = len(valid)

    def mean3(attr: str) -> Tuple[float, float, float]:
        return tuple(sum(getattr(s, attr)[i] for s in valid) / n
                     for i in range(3))  # type: ignore[return-value]

    accel = mean3("accel")
    gyro = mean3("gyro")
    gravity = mean3("gravity_base")
    temp = sum(s.temp_c for s in valid) / n
    accel_sd = tuple(
        math.sqrt(sum((s.accel[i] - accel[i]) ** 2 for s in valid) / n)
        for i in range(3))
    last_invalid = next((s.err for s in reversed(samples) if not s.valid), 0)
    return ImuAggregate(
        total=len(samples),
        valid=n,
        err=int(last_invalid),
        tick_ms=int(samples[-1].tick_ms),
        accel=accel,
        gyro=gyro,
        temp_c=float(temp),
        gravity_base=gravity,
        accel_sd=accel_sd,  # type: ignore[arg-type]
    )


def _coerce_sample(value: Any) -> ImuSample:
    """接受未来 SDK 的 get_imu 对象/字典，统一成 :class:`ImuSample`。"""
    if isinstance(value, ImuSample):
        return value

    def get(name: str, default: Any = None) -> Any:
        if isinstance(value, dict):
            return value.get(name, default)
        return getattr(value, name, default)

    accel = get("accel")
    gyro = get("gyro")
    gravity = get("gravity_base")
    if accel is None or gyro is None or gravity is None:
        raise ImuProtocolError(i18n.tr("IMU 返回值格式非法"))
    return ImuSample(
        valid=bool(get("valid", False)),
        err=int(get("err", 0) or 0),
        tick_ms=int(get("tick_ms", 0) or 0),
        accel=tuple(float(x) for x in accel),  # type: ignore[arg-type]
        gyro=tuple(float(x) for x in gyro),  # type: ignore[arg-type]
        temp_c=float(get("temp_c", 0.0) or 0.0),
        gravity_base=tuple(float(x) for x in gravity),  # type: ignore[arg-type]
    )


def read_imu(arm: Any, timeout: float = 1.0) -> ImuSample:
    """读取一帧 IMU 快照（单次请求/应答，只读）。"""
    getter = getattr(arm, "get_imu", None)
    if callable(getter):
        try:
            msg = getter(timeout=timeout)
        except TypeError:
            msg = getter()
        return _coerce_sample(getattr(msg, "value", msg))

    write_query = getattr(arm, "_write_query", None)
    require = getattr(arm, "_require", None)
    if not callable(write_query) or not callable(require):
        raise ImuUnsupportedError(i18n.tr(
            "当前 SDK 不支持 IMU 查询 (缺少 0x0F 原始查询接口)"))
    ack = require()
    try:
        write_query(CMD_GET_IMU, b"")
        kind, payload = ack.expect(
            RSP_IMU, timeout, "get_imu",
            raise_on_err=False, echo_cmd=CMD_GET_IMU)
    except ImuError:
        raise
    except Exception as e:  # noqa: BLE001 - 超时/链路/终态统一换成可读 IMU 错误
        raise ImuError(i18n.tr("IMU 读取失败：{err}", err=e)) from e

    if kind == "ERR":
        p = bytes(payload or b"")
        code = int(p[1]) if len(p) >= 2 else 0xFF
        if code == 0x00:
            raise ImuUnsupportedError(i18n.tr(
                "固件不支持 IMU 读取 (0x0F) —— 需升级固件"))
        raise ImuRejectedError(code)
    return decode_imu_payload(payload)


def sample_imu(arm: Any, n: int = N_SAMPLES,
               interval: float = INTERVAL_S,
               timeout: float = 1.0) -> ImuAggregate:
    """连续读 ``n`` 帧并聚合；失败帧保留在 ``valid/total`` 统计里。"""
    if n < 1:
        raise ValueError("n must be >= 1")
    samples = []
    for i in range(n):
        samples.append(read_imu(arm, timeout=timeout))
        if i + 1 < n and interval > 0:
            time.sleep(interval)
    return aggregate_samples(samples)
