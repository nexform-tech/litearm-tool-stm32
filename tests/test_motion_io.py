"""0x0D/0x0E 运动限制写口的离线对拍（FakeArm 与固件同口径校验）。

固件真源: litearm-stm32 `params_set_joint_motion` (1.14.3) —— 全部有限且 >0,
`speed_limit <= vel_max <= speed_hw_max` (6.283/6.283/5.864/5.864/20.944×3,
不是 MIT 量化量程 `limits.dq_max`), `acc<=1000`, `jerk<=10000`;
任一非法 -> ERR{0x0D,0x02} 且一个字段都不改 (原子)。
"""
from tests.fake_arm import FakeArm

from litetool import params_io as PIO


def test_set_motion_valid_and_readback():
    arm = FakeArm()
    ok, code = PIO.set_joint_motion(arm, 3, 3.0, 3.2, 12.0, 240.0)
    assert ok and code is None
    m = arm.params.get_joint_motion(3).value
    assert (m.speed_limit, m.vel_max, m.acc_max, m.jerk) == (3.0, 3.2, 12.0, 240.0)


def test_set_motion_rejects_and_is_atomic():
    arm = FakeArm()
    before = (arm.params.speed_limit[3], arm.params.vel_max[3],
              arm.params.acc_max[3], arm.params.jerk[3])
    # speed > vel -> 固件 ERR{0x0D,0x02}
    ok, code = PIO.set_joint_motion(arm, 3, 4.0, 3.0, 12.0, 240.0)
    assert not ok and code == 0x02
    after = (arm.params.speed_limit[3], arm.params.vel_max[3],
             arm.params.acc_max[3], arm.params.jerk[3])
    assert after == before, "非法帧不得留下半生效字段 (原子)"


def test_set_motion_rejects_above_per_joint_hardware_max():
    """1.14.3: 0x0D cap = 该关节 24V 空载最大速度 (不是 limits.dq_max)。"""
    arm = FakeArm()
    # J1 硬件上限 6.283; 20 (旧 limits.dq_max) 必须被拒
    ok, code = PIO.set_joint_motion(arm, 0, 2.0, 20.0, 16.0, 320.0)
    assert not ok and code == 0x02
    ok, code = PIO.set_joint_motion(arm, 0, 2.0, 6.283, 16.0, 320.0)
    assert ok and code is None
    # J5 硬件上限 20.944; 20.944 合法, 30 (旧 limits.dq_max) 拒绝
    ok, code = PIO.set_joint_motion(arm, 4, 2.0, 30.0, 40.0, 800.0)
    assert not ok and code == 0x02
    ok, code = PIO.set_joint_motion(arm, 4, 2.0, 20.944, 40.0, 800.0)
    assert ok and code is None
