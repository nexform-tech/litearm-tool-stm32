# TCP 速度压力页面 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把 `litearm-ee-velocity` 的末端 TCP 速度测量、实时显示、过程数据与同步 PTP 极限往返压力测试集成到新版上位机。

**Architecture:** 将纯分析/采样/测量/搜索逻辑迁入 `litetool/ee_velocity/`，新增 `TcpVelocityPage`，由主窗口统一通过 `SdkWorker` 提交任务并走现有运动解锁/急停闸门。所有限制从设备实时读取，不写死 24V/48V。

**Tech Stack:** Python 3.10、PyQt5、pyqtgraph、numpy、litearm SDK、pytest。

**Spec:** `docs/superpowers/specs/2026-12-25-tcp-velocity-stress-page-design.md`

## Global Constraints

- 所有速度/加速度/jerk/软限位必须来自设备 `0x0A / 0x0E / 0x24` 实时值，不得使用 24V/48V 常量。
- 页面需显示实时 TCP 速度（雅可比法 + FK 差分法）、计算方式说明和过程数据。
- 运行前必须通过顶栏运动解锁；>50% 倍率需二次确认；结束后回到起始位姿并保持使能。
- 不修改固件与 SDK 协议；不改变既有页面行为。

## Review Focus

- 设备未使能/故障/未解锁时点击运行：必须被闸门拒绝且不发运动帧。
- 实时采样线程与 `movej` 并发：采样异常不能中断运动，结果在动作结束后统一分析。
- 压力测试中途故障/超温/掉线/急停：停止后续段、保留已得结果、尽力恢复起始位姿。
- 断开连接/切换页面：页面状态与忙态必须恢复，不能永久禁用按钮。
- 导出 CSV：逐帧数据与页面结果表一致，包含 jac/fd 两列与 q/dq。

### Task 1: 迁入 ee_velocity 核心与动态限制

**Files:**
- Create: `litetool/ee_velocity/{__init__,analysis,sampler,safety,measure,search,runner}.py`
- Test: `tests/test_ee_velocity.py`

- [x] 建立纯分析模块（雅可比/FK 差分/汇总/CSV）并写离线测试。
- [x] 实现 `read_device_limits`、`prepare`、`search`（只接受 live limits 参数）与各测量/压力场景。
- [x] 用 FakeArm/模拟数据验证不使用 24V 常量、48V 限制可驱动搜索与校验。

### Task 2: 页面与主窗口接线

**Files:**
- Create: `litetool/gui/pages/tcp_velocity_page.py`
- Modify: `litetool/gui/main_window.py`
- Modify: `litetool/i18n_en.py`
- Test: `tests/test_tcp_velocity_page.py`, `tests/test_gui_smoke.py`, `tests/test_i18n.py`

- [x] 页面：准备限制表/FK 对拍、实时数字+曲线、场景参数、结果表、逐帧过程表、CSV 导出。
- [x] 主窗口：操作分组 `tcpvel` 页面、运动闸门/确认/急停/忙态接线。
- [x] i18n 全覆盖与 GUI 冒烟/门控测试。

### Task 3: 完整回归与文档

- [x] 运行工具全量测试与 i18n 测试；修复回归。
- [x] 更新 README/设计文档中的新页面使用说明。
