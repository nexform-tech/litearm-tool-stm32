[English](architecture.md) | 简体中文

本文面向修改 GUI、命令链路或参数目录的开发者，说明 LiteArm Tool STM32 的结构。

# 架构

## 背景

本工具是 PyQt5 桌面应用，通过 USB CDC 串口与 LiteArm STM32 固件通信。它以 100Hz 显示电机状态、绘制近期曲线、下发控制与运动命令，并编辑运行时参数。

工具不实现硬安全。斜率限制、软限位、非法值拒绝、看门狗和急停兜底属于固件。工具只实现操作意图层：确认对话框、运动页锁定、参数范围校验和急停旁路。

约束：

- 每个串口只有一个所有者。机械臂 CDC（USB interface 1）归 `SdkWorker`，夹爪 CDC（interface 3）/ Linux SocketCAN 归 `GripperWorker`。固件以 100Hz 主动推送机械臂状态。
- 固件 ≥ 1.17.0 在同一 VID:PID 下暴露两个 CDC 接口；端口角色按 USB 接口号判定，绝不猜测。
- 命令是带 ACK/ERR 的请求/响应。排队中的命令绝不能阻塞急停。
- 参数目录必须能在无 Qt 的环境使用，测试与 YAML 导入导出共用同一份定义。

## 组件

| 组件 | 职责 | 依赖 |
|---|---|---|
| `litetool/sdk_worker.py` | 唯一持有 `litearm.Arm` 的所有者线程：任务队列、状态轮询、状态钩子、带世代令牌的自动重连 | `litearm`、`plot_model`、`i18n` |
| `litetool/ports.py` | 串口枚举；按 USB interface 区分板载口角色（臂 1 / 夹爪 3）；多块板时绝不猜的重连/升级候选 | `litearm.transport`、`pyserial`、`i18n` |
| `litetool/gripper.py` | 可选 LiteGrip 所有者线程：任务队列、保活、旁路停止/释放、通道枚举、连接错误分类 | `litegrip`（可选）、`pyserial`、`ports`、`i18n` |
| `litetool/params_io.py`、`model_io.py`、`hyy_config.py` | 在 `litearm.Arm` 与 YAML 之上的参数/模型形状层 | `litearm`、`PyYAML` |
| `litetool/param_catalog.py`、`tuning_guide.py`、`*_en.py` | 参数镜像、role/hint/detail、调参指南（无 Qt） | 标准库、`i18n` |
| `litetool/checks.py`、`diagnostics.py`、`obs.py` | 意图确认/锁定校验、错误文案与诊断包、JSONL 结构化日志 | 标准库 |
| `litetool/plot_model.py` | 线程安全的近期状态环形缓冲 | 标准库 |
| `litetool/dfu/*` | USB DFU（DfuSe）镜像/任务/控制器引擎与测试假件 | `pyusb`、`libusb-package` |
| `litetool/scene/*` | 3D 数字孪生：URDF/STL 加载、FK、视图 | PyQt5、`pyqtgraph`、PyOpenGL、`numpy` |
| `litetool/i18n.py`、`i18n_en.py`、`gui/i18n_ui.py`、`gui/prefs.py` | 界面语言状态、中文源串 `tr()`（缺项回落）、英文表、静态文案登记、按机器偏好 | 标准库、PyQt5 |
| `litetool/gui/bridge.py` | worker 回调的跨线程 Qt 信号桥 | PyQt5 |
| `litetool/gui/main_window.py` | 窗口组装、导航、顶栏、急停/锁定/Δq 流程、升级后重连 | 所有 GUI 模块 |
| `litetool/gui/pages/*_page.py` | 监视、曲线、整机/关节/笛卡尔/零重力、故障、参数、运动、夹爪、固件、安装、捕获、日志、3D、授权、设置、诊断、指南页 | PyQt5、`pyqtgraph` |

## 数据流

```text
USB CDC (interface 1) ──▶ SdkWorker 线程 ──▶ 状态钩子 ──▶ PlotModel 环形缓冲 ──▶ 30 Hz 绘图
                              │
GUI 20 Hz tick ◀── 锁定快照
GUI 动作 ──▶ SdkWorker 任务队列 ──▶ litearm.Arm ──▶ USB CDC (interface 1)

夹爪页 GUI ──▶ GripperWorker 任务队列 ──▶ LiteGrip ──▶ CDC interface 3 (slcan) / Linux can0
夹爪页 GUI ◀── Qt 信号（任务/日志/在线状态）── GripperWorker 线程
```

读路径：`SdkWorker` 是机械臂串口的唯一读者，轮询 `litearm.Arm` 并经 SDK 状态钩子把状态推给 GUI；GUI 以 20 Hz 取锁定快照，以 30 Hz 重绘曲线。夹爪页以 10 Hz 读取夹爪 worker 的状态快照。

写路径：GUI 动作把任务提交给所有者线程队列；worker 串行执行命令，机械臂经回调、夹爪经排队 Qt 信号把结果送回 GUI。机械臂急停与夹爪停止/释放走独立旁路，不排在任务队列后面。固件升级由 DFU 引擎执行，完成后主窗口按 USB 接口角色过滤的臂口候选重连。

## 边界

- 本仓库包含上位机工具、参数镜像、预设和离线测试。
- 固件、电机控制和硬安全属于 `litearm-stm32`。
- 串口协议 SDK 属于 `litearm-python`。
- 真机验收步骤记录在 README 中，不在此自动化。

## 决策

- **机械臂走 USB CDC；夹爪优先串口，Linux 可选 can0。** 固件独占电机 CAN 域，机械臂走 USB CDC
  命令口。夹爪走自己的 CDC 串口（slcan，USB interface 3，全平台；固件 ≥ 1.17.0），Linux 也可
  改用 gs_usb 的 SocketCAN 接口（`can0`）；两个入口共用一路 CAN 总线，由固件保证互斥。
- **固件是安全权威。** 在 GUI 复刻限位会产生两个可能不一致的真源。
- **单一命令工作线程。** 一个串口无法安全服务并发读线程；串行化命令让 ACK 配对无歧义。
- **纯 Python 参数目录。** `param_catalog.py` 与 `tuning_guide.py` 不引入 Qt，测试、YAML 导入导出和 UI 共用同一份定义。
- **状态帧布局自动识别。** 固件 1.4.x 与 1.5.0 的帧长不同；解码器按长度选择布局，不要求版本标志。
