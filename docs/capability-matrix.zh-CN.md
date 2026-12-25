[English](capability-matrix.md) | 简体中文

本文把 `litearm-studio`（GitHub `main`，2026-11-20，`35e7092`）的能力逐项对照到
`litearm-tool-stm32`，写明哪些能力**刻意不迁**，并给出剩余工作的依赖顺序。它是 issue #15
的交付物，也是 planning#18 要求的能力对照与迁移边界。

状态截至 **2026-12-25**，已包含 PR #21–#36 的实现与打包改动、中英文界面（issue #12），以及
双入口 slcan / 夹爪串口改动（固件 ≥ 1.17.0；`litearm-python >= 1.8.0`、
`litegrip-python[serial] >= 1.4.0`）。剩余工作是关节标零（#20），以及真机、夹爪、DFU 板与
Windows CDC 的硬件验收。

# Studio → 工具 能力对照

## 能力对照

| 能力 | litearm-studio | litearm-tool-stm32 | 状态 |
| --- | --- | --- | --- |
| USB CDC 连接 / 选口 | 有 | 有，板载 CDC 排最前 | 已落地 |
| 断线自愈 | 有，守护进程状态机 | 自动重拨（上次的口 → 枚举候选 → 指数退避） | 已落地，PR #24 |
| 100Hz 状态流 | 50Hz 广播 | 100Hz 所有者线程 + 状态钩子 | 已落地 |
| 实时曲线 | 有 | 100Hz 环形缓冲、30Hz 重绘、逐关节选择 | 已落地 |
| 整机控制 | 使能/失能/复位/清故障/全局速度 | 同上 + 回零/park/读状态/启动原因 | 已落地 |
| 关节运动 | `movej` | `movej` / `move_js` / `move_mit` / `move_mit_all` | 已落地 |
| 关节滑条 + 软限位 + 就绪姿态 | 滑条、固件软限位、就绪姿态 | 数字输入下发 `movej`；一键就绪姿态 | 滑条 2026-11-27 决定不做；就绪姿态已落地，PR #27 |
| 笛卡尔绝对运动 | `movep` | `get_tcp` / `ik` / `move_p`；就绪姿态走同一条关节空间 `movej` 闸门 | 已落地 |
| 笛卡尔点动 / 直线 / 停止 | 基座/工具系点动、`movel`、受控停止、接管 | 点动 + `movel` + 受控停止 + 显式 `movej` 接管 | 已落地，PR #25 |
| 零重力拖动示教 | 有 | 有，SDK 维持保活、退出补持位 | 已落地 |
| LiteGrip 夹爪 | 页面、遥测、标定、设置（仅 Linux） | 页面 + 所有者线程、遥测、标定、零力矩停止；夹爪 CDC 串口（全平台，默认优先）或 Linux CAN 通道枚举；已纳入 Linux 与 Windows 包 | 已落地，PR #28/#34；夹爪串口 + Windows 打包属 2026-12 双入口改动（固件 ≥ 1.17.0；真机验收待做） |
| 激活/授权 | 页面 + 服务客户端 | 同一契约，stdlib 客户端 | 已落地，PR #18 |
| USB DFU 固件升级 | 页面 + DfuSe 引擎 | DfuSe 引擎原样复用，工具侧适配 | 已落地，PR #19（真板验收待做） |
| 参数 / 前馈 | 逐关节增益与限位 | 全量目录、0x26/0x27/0x28、ff_mask、导入导出、固化 | 已落地，比 studio 更深 |
| 调参指南 | 无 | 公式、症状速查、逐参数详解 | 工具新增 |
| 诊断 | 部分 | KIN_BENCH、启动原因、链路计数、诊断包 | 已落地，比 studio 更深 |
| 故障详情 | 基础 | 按轴原因 + 处置、按需 0x51、事件历史 | 已落地，比 studio 更深 |
| 300Hz 控制拍采集 | 无（浏览器侧 20Hz 遥测） | 固件采集、预览、原始 + 解析 CSV | 已落地，含 CSV，PR #22 |
| 3D 数字孪生 | 有 | URDF/STL、FK、60Hz 平滑、LOD；Windows Mesa 后备 | 已落地，PR #17（目标 GPU 60 FPS / 真机验收待做） |
| 结构化日志 | JSONL + Web 查看器 | JSONL、脱敏、PyQt 日志页、重启回读 | 已落地，PR #23 |
| CSV 导出 | 浏览器遥测导出 | 曲线窗口 + 采集样本 | 已落地，PR #22 |
| 单实例 / 假设备 | 守护进程锁 + `--fake` | 单实例锁 + `--fake` 演示模式 | 已落地，PR #21 + #33 |
| 中英文界面 | 有 | 中英文；即时切换、默认跟随系统、按机器记住 | 已交付，PR #40 |
| 明/暗主题 | 有 | 仅深色 | 未迁移；有需求再加 |
| Windows 构建 | 有（exe） | PyInstaller onedir；随 tag 自动打 Linux/Windows 包 | 已落地，PR #29/#35/#36（真机 CDC/DFU 待验；Windows/OpenGL 已验证，含软件 GL 后备） |
| 发布产物 | studio 桌面构建 | 每个 tag 自动打 tar.gz / `.deb` / zip + `.sha256` 旁文件 | 已落地，PR #35/#36 |
| 关节零位标定 | 非 studio 能力（`zeroJoints` = 固件回零） | 无 | 新范围，issue #20；固件命令 ID 未分配 |

## 迁移边界

### 复用，不重写

| 领域 | 规则 |
| --- | --- |
| 串口所有权 | 唯一所有者线程持有 SDK 与串口。点动/停止的接管是**只写旁路**，与急停同一类通道；GUI 线程绝不读串口。 |
| 激活 | 移植 studio 的客户端契约：许可证记录形状、注册校验、服务错误码、同意书。工具唯一出网点。 |
| DFU | DfuSe 引擎与镜像流水线从 studio/上游 `dfu-flash` 原样复制。任何时序改动先回改上游。 |
| 夹爪 | 移植 studio 的会话、标定与 CAN 适配器；不重写夹爪协议。默认走夹爪 CDC 串口（slcan，全平台），Linux 可选用 SocketCAN（`can0`）。 |
| 日志 schema | 保持 studio 的 OpenTelemetry 字段名与 JSONL 布局，`jq`/Loki/Fluent Bit 不改即可读。不要引入 FastAPI/WebSocket。 |
| 3D 资产 | 用 `litearm-description` 的 URDF/网格与 studio 的抽稀/LOD 流程；工具内不引入 Node/pnpm 构建链。 |

### 明确不迁

| 项 | 决定 |
| --- | --- |
| Tauri/React 前端 | 由 PyQt 页面替代；Web UI 不迁。 |
| FastAPI 守护进程与 WebSocket 协议 | 不迁；工具是单进程 + 一个 SDK 所有者线程。 |
| 浏览器遥测存储与保留策略 | 不迁；工具以 100Hz 环形缓冲与 300Hz 固件采集为数据源。 |
| QtWebEngine / 内嵌浏览器 | 排除。 |
| VR 运行时与渲染 | 留在 `litearm-vr-studio`；工具不承载 VR。 |
| Studio 的 Web i18n 栈 | 不迁。工具用轻量"中文源串"字符串表（缺项自动回落中文）+ `QSettings` 记住选择；不引入 Qt Linguist 或 Web i18n 依赖。 |
| 主题切换 | 暂不迁；有需求再加。 |

## 剩余工作

能力对照里除下面几项外均已交付：

| 项 | Issue | 依赖 | 验收 |
| --- | --- | --- | --- |
| 关节零位标定 | #20 | 固件命令 ID 与持久化 | 真机手动设零 + 自动贴挡 |
| 硬件验收 | #5、#7、#9、#14、#16 | 真机、夹爪（CDC 串口 / CAN 适配器）、DFU 板、Windows 主机 | 笛卡尔/点动、夹爪、DFU 成功/取消/拔线、Windows CDC/DFU；3D 目标 GPU 60 FPS |

实现（PR #21–#36）均已合并。假设备从 3D 工作中拆到 #33；发布流水线（#35）在每个 tag 自动打
Linux/Windows 包；#36 修了 Windows PowerShell 的 BOM。issue #3 与 #16 已由 #17 交付，不要再开
第二条 3D 线。

## 验收对应（planning#18）

| planning#18 验收标准 | 证据 |
| --- | --- |
| 核心流程：连接、控制、状态/曲线、日志、设置 | 上方能力对照表；本仓库页面与测试 |
| 复用传输/协议/状态链路，关键行为有测试 | 单一所有者 `SdkWorker`；状态钩子、安全闸、日志、点动数学均有离线测试 |
| 打包产物在目标平台启动并连接真机 | 每个 tag 自动打 Linux tar.gz/.deb 与 Windows zip，含校验和（PR #35）；真机 CDC/DFU 验收待做 |
| 能力对照与迁移边界文档化 | 本文档 |
