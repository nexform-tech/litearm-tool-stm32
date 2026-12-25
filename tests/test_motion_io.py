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
    """0x0D cap = 该关节 min(speed_hw_max, mit_dq_max) (跟随 active motor caps)。"""
    arm = FakeArm()
    # J1 24V 硬件上限 6.283; 20 (旧 limits.dq_max) 必须被拒
    ok, code = PIO.set_joint_motion(arm, 0, 2.0, 20.0, 16.0, 320.0)
    assert not ok and code == 0x02
    ok, code = PIO.set_joint_motion(arm, 0, 2.0, 6.283, 16.0, 320.0)
    assert ok and code is None
    # J5 24V 上限 20.944; 20.944 合法, 30 拒绝
    ok, code = PIO.set_joint_motion(arm, 4, 2.0, 30.0, 40.0, 800.0)
    assert not ok and code == 0x02
    ok, code = PIO.set_joint_motion(arm, 4, 2.0, 20.944, 40.0, 800.0)
    assert ok and code is None


def test_set_motion_48v_caps_open_speed_limit():
    """48V caps 下 J5 允许 47.124 rad/s，但超过 speed_hw_max 仍拒绝。"""
    arm = FakeArm()
    arm.motor_caps = {
        "tau_phys_max": [97.0, 97.0, 40.0, 40.0, 12.5, 12.5, 12.5],
        "speed_hw_max": [12.043, 12.043, 11.729, 11.729, 47.124, 47.124, 47.124],
        "mit_q_max": [12.566, 12.566, 12.5, 12.5, 12.5, 12.5, 12.5],
        "mit_dq_max": [20.0, 20.0, 20.0, 20.0, 50.0, 50.0, 50.0],
        "mit_tau_max": [120.0, 120.0, 40.0, 40.0, 12.5, 12.5, 12.5],
    }
    ok, code = PIO.set_joint_motion(arm, 4, 47.124, 47.124, 40.0, 800.0)
    assert ok and code is None
    ok, code = PIO.set_joint_motion(arm, 4, 47.2, 47.2, 40.0, 800.0)
    assert not ok and code == 0x02
