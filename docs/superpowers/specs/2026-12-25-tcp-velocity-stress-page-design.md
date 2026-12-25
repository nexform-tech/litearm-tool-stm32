# 上位机「TCP 速度压力」页面设计

**日期**：2026-12-25
**状态**：已实施（方案 A；实时 TCP 显示与计算过程展示已实现）
**范围**：`litearm-tool-stm32`（`feat/motor-caps-48v` worktree）新增末端 TCP 速度测量/压力测试页面，吸收
`nexform-tech/litearm-ee-velocity` 的测量、分析与搜索能力。

## 1. 目标

在现有上位机内完成末端 TCP 极限速度测量与压力测试：

- 同时显示**实时 TCP 速度**（雅可比法 + FK 差分法）与当前关节速度/温度；
- 显示**计算方式与过程数据**：公式、坐标系/flange、采样率、FK 与固件 `get_tcp` 对拍误差、
  每段运行的帧数/时长/峰值关节速度/峰值 TCP/峰值位姿，以及可展开的逐帧数据表；
- 可执行场景：单轴扫描、组合扫描、随机大行程、指定目标多倍率验证、同步 PTP (`movej_sync`)
  极限路径重复压力测试、离线最优姿态搜索、同步 PTP 候选搜索（`move_js` 直通作为实验高级项）；
- 导出逐帧 CSV（300Hz 原始 q/dq/tcp_speed_jac/tcp_speed_fd）。

## 2. 关键约束：限制来自当前设备

**不写死 24V/48V 上限**。页面运行/搜索时读取当前设备：

- active motor caps (`0x0A`)：`speed_hw_max / mit_dq_max` 等；
- 当前 `0x0E` 运动限制：每轴 `speed_limit / vel_max / acc_max / jerk`；
- 当前 `0x24` 关节软限位 `q_min/q_max`；
- 当前固件支持的状态帧率（尝试 `0x28 item34=300`，失败回 100Hz）。

所有搜索约束、关节行程校验、压力路径速度上限、UI 范围都用这些实时值。48V 设备自动使用
48V 限制，24V 设备使用 24V 限制；修改运动限制后下一次搜索立即使用新值。

## 3. 方案选择

- **A（采用）**：将 ee-velocity 的纯分析/采样/安全/测量/搜索逻辑迁入 `litetool/ee_velocity/`，
  在上位机新增页面，复用 `SdkWorker`、顶栏运动解锁/急停与现有日志。
- B（不采用）：页面只调用外部 CLI 子进程；缺少实时显示、过程数据与统一安全门禁。
- C（不采用）：只在现有笛卡尔页加测量；缺少场景化压力测试、重复压力与搜索能力。

## 4. 模块划分

- `litetool/ee_velocity/analysis.py`：`PeakResult`、`tcp_speed_jacobian`、`analyze`、`summarize`、`write_csv`。
- `litetool/ee_velocity/sampler.py`：`StateSampler`（后台采样 300Hz，记录 `(t, q, dq)`；附带可节流的实时样本回调）。
- `litetool/ee_velocity/safety.py`：健康检查、使能、调速器 100%、状态帧 300Hz、回起始位姿（保持使能）。
- `litetool/ee_velocity/measure.py`：`read_device_limits(arm)`、`prepare(arm)`、FK 对拍、
  各测量场景（`axis_scan/combo/random/verify/repeat_sync/direct_drive`）。
- `litetool/ee_velocity/search.py`：离线最优姿态搜索与同步 PTP 候选搜索；所有 q 范围/速度/加速度/ jerk
  都由 `read_device_limits()` 传入，**不含 24V 常量**。
- `litearm-tool-stm32` 页面：`litetool/gui/pages/tcp_velocity_page.py`，信号与主窗口接线。
- `litetool/gui/main_window.py`：导航分组（操作）新增页面；运动闸门/解锁/急停/忙态统一收口；
  运行压力测试前经 `_motion_denied` 与二次确认；速度 > 50% 强制确认。

## 5. 页面内容

### 5.1 准备区（只读）

- 按钮 `[读取设备限制 / FK 对拍]`，显示：
  - 当前固件、关节数；
  - 每轴 `speed_limit / vel_max / acc_max / jerk / q_min / q_max`；
  - active motor caps 摘要（speed_hw_max / mit_dq_max）；
  - FK 对拍误差（本地 `arm.kinematics.fk(q, frame="flange")` vs `get_tcp`，mm）；
  - 提示：运行测试会先将全局调速器复位 100%，结束后恢复。

### 5.2 实时显示区（运行中刷新，节流 ~20Hz）

- 大数字：当前 `TCP 速度 (Jac)`、`TCP 速度 (FK 差分)`、`峰值 TCP`、当前最大关节速度、最高线圈温度；
- 实时曲线：横轴时间、纵轴 TCP 速度（Jac/FD 两条线，可叠加峰值标记）；
- 计算方式说明（固定文本）：
  - 雅可比法：`v_tcp = ||Jv(q) · dq||`，`Jv` 为世界对齐几何雅可比的线性 3 行，`frame="flange"`；
  - FK 差分：`v_fd[i] = ||(p(q[i+1]) − p(q[i−1])) / (t[i+1] − t[i−1])||`；
  - 两法互为数据质量对照；同时显示每段 `frames / duration / eff_hz / FK 对拍`。

### 5.3 场景与参数

- `场景`：`单轴扫描` / `组合扫描` / `随机大行程` / `指定目标验证` / `同步 PTP 极限往返压力` /
  `move_js 直通（实验）`；
- 公共：`速度倍率 0.3..1.0`（默认 0.3；>0.5 需勾选/确认“工作空间已清空、急停可及”）；
- 单轴扫描：轴列表（默认 all）、行程比例/距离、是否追加水平/J1 摆动（对应 extend）；
- 随机：次数 n、seed；
- 指定目标：7 轴目标角、倍率列表（如 0.5,1.0）；
- 同步 PTP 压力：起点 q(7)、行程 delta(7)、往返次数、段间暂停 s、温度上限 °C；
  - `[搜索同步 PTP 候选]`：按当前设备 live 限制搜索 top N，结果表显示 predicted m/s、start、delta；
    选择候选可填入起点/行程；
  - 预填历史最快路径仅作为参考，不是强制约束；
- 直通（实验）：姿态/符号/倍率/ramp/margin/max_s/stop_s。

### 5.4 结果与过程数据

- 结果表：每段一行：`label, frames, duration_s, eff_hz, dq_peak(7), tcp_jac_peak, tcp_fd_peak, tcp_jac−tcp_fd`；
- 选中结果行后显示该段逐帧过程数据表（`t_s, q1..q7, dq1..dq7, tcp_jac, tcp_fd`，分页/限量显示）；
- `[导出 CSV]` 用 `analysis.write_csv()` 导出完整逐帧数据；
- 汇总：最大 TCP 速度及对应段、与 FK 差分差、故障/温度中止信息。

## 6. 安全规则

1. 页面在未连接 / 未解锁 / FAULT 锁存 / 忙态下禁用运行按钮；主窗口 `_motion_denied` 二次兜底。
2. 开始前检查 `enabled`、`joint_fault`、`drop_hold`；未使能时调用 `enable()` 并要求确认；
3. 运行前复位全局调速器 `0x21=100%`（页面速度倍率走 `movej` 的 `speed` 参数），结束后恢复进入前值；
4. 每个动作前后检查健康；故障/掉线/失能/温度超过上限立即停止；
5. 结束回到运行前起始位姿并保持使能（不自动失能，防止重力下落）；
6. 顶栏急停始终旁路可用；页面提供“当前段结束后停止”标志，段间检查，不中断一段运动；
7. > 50% 速度必须显式二次确认；不覆盖 48V/24V 的 motor caps/运动限制；
8. `movejs` 直通为实验功能，需显式勾选并二次确认。

## 7. 测试策略

- 纯逻辑测试（无需硬件）：动态限制读取/校验、雅可比/FK 分析、CSV、同步 PTP 搜索使用 live 限制而非 24V、
  结果格式化；
- FakeArm 测试：页面构造/门控、运行调度、结果/过程数据展示、CSV 导出；
- GUI smoke/i18n 覆盖：新页面英文界面无中文残留、i18n 表补全；
- 真机验证项：FK 对拍 0mm、各场景与同步 PTP 往返压力、温度/故障中止、实时速度与 CSV 一致。

## 8. 非目标

- 不改固件命令/SDK 协议；不实现新运动控制算法；
- 不把 ee-velocity 的历史实测 CSV/数据文件迁入上位机；
- 不在页面里保存/修改 24V/48V motor caps（已有参数页/预设负责）。
