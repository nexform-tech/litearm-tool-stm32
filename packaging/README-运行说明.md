# LiteArm STM32 上位机工具 —— 运行说明

这是 **litearm-tool-stm32** 的免安装版本：解压即用，**目标机不需要装 Python，也不需要装任何依赖**。

> 本文档针对 **免安装包**（Linux tar.gz 与 Windows zip）。Ubuntu / Debian 用户优先用
> release 里的 `.deb`：它把程序装到 `/opt`、注册桌面项，并用 udev 的 `uaccess` 授权机械臂
> CDC 与 DFU 设备 —— 不用加 `dialout` 组，也不用重新登录。下面的 tar.gz 用法适用于其它发行版
> 或不想装包的情况。
>
> Windows 包用 `packaging\build-windows.ps1` 打出，解压后双击 `litearm-tool.exe`；
> Windows 10/11 自带 USB CDC 驱动，端口列表为空时装 STM32 VCP 驱动。夹爪与机械臂一样走
> CDC 串口（新固件 ≥ 1.17.0），Windows 上不需要另装驱动，也不需要 gs_usb。

---

## 一、启动

```bash
tar xzf litearm-tool-stm32-<版本>-linux-x86_64.tar.gz
cd litearm-tool-stm32-<版本>-linux-x86_64
./litearm-tool
```

图形界面里直接双击 `litearm-tool` 也可以（若桌面环境询问，选"运行"）。

**从终端启动更好**：一旦启动出错，错误信息会直接打在终端上；双击启动时出错是没有提示的。

---

## 二、系统要求

| 项 | 要求 |
|---|---|
| 操作系统 | 64 位 Linux |
| glibc | **≥ 2.35**（Ubuntu 22.04 / Debian 12 及以上；`ldd --version` 可查） |
| 串口权限 | 当前用户须在 `dialout` 组 —— 见下 |

> glibc 低于 2.35 会报 `GLIBC_2.xx not found` 且无法启动。本包是在 Ubuntu 22.04 上打的，
> **glibc 上限就是打包机那一版**，换更老的系统需要在更老的机器上重新打包。

Windows 包要求 64 位 Windows 10/11。

### 串口权限（首次必做）

```bash
sudo usermod -aG dialout $USER
```

**执行后必须注销重新登录**（或重启）才生效。不做这一步的表现是：能打开界面，但端口列表是空的 / 连不上。

---

## 三、连接机械臂

1. 用 USB 线把机械臂控制板接到电脑。
2. 界面左上角选择端口：新固件（≥ 1.17.0）的板子会同时枚举出两个 VID:PID 相同的 CDC 口，
   列表按 USB 接口号标注 —— 选「机械臂 CDC · MI_01」；另一个「夹爪 CDC · MI_03」留给
   「夹爪」页。旧固件只有一个机械臂口。
3. 点 **[连接]**。自动重连只会重试机械臂口，不会拨到夹爪口。

> 端口号（COM 号 / `ttyACM` 序号）会随插拔顺序变化，不要按编号猜；以列表里的接口标注为准。
> 分不清时：拔掉板子刷新一次端口列表，消失的那些就是这块板子。

---

---

## 四、夹爪（可选；新固件 ≥ 1.17.0 走夹爪串口，Linux 旧固件可回退 can0）

Windows 包已包含 `requirements-gripper.txt`（`litegrip-python[serial]` 与 `pyserial`），
解压即用；Linux 包若打包时装了 `requirements-gripper.txt` 就自带夹爪支持，否则「夹爪」页
会显示"未安装 litegrip-python"并禁用连接（源码运行时同样用
`pip install -r requirements.txt -r requirements-gripper.txt` 安装）。

**新固件（≥ 1.17.0）**：夹爪走独立的 CDC 串口（USB interface 3，Windows 为 `MI_03` 的 COM 口，
Linux 为第二个 `ttyACM`，免驱）。打开「夹爪」页，通道默认就是「夹爪串口（设备名）」→ 连接 → 使能。

**Linux 也可选用 SocketCAN 接口（如 `can0`）**：通道下拉在夹爪串口之后列出内核 CAN 接口。
使用前先以 1 Mbit/s 拉起（每次重启后都要做）：

```bash
sudo ip link set can0 type can bitrate 1000000
sudo ip link set can0 up
```

⚠ 夹爪串口与 `can0` 是同一路 CAN 总线的两个入口，**同一时刻只能用一个**：
- 用夹爪串口时不要把 `can0` up；若 `can0` 已被拉起（或被 NetworkManager / 开机脚本自动
  占用），连接夹爪串口会被固件拒绝（BEL），报错会提示先执行 `ip link set can0 down`。
- 反过来，夹爪串口连着时 `ip link set can0 up` 会失败；先点 [断开] 释放串口。
- 程序异常退出没正常释放时，重新打开夹爪串口（或拔插板子）即可恢复。
- 只支持经典 CAN 1 Mbit/s 标准帧（不支持 CAN FD、29-bit 扩展帧/远程帧）。

旧固件（< 1.17.0，没有夹爪串口）：Linux 上页面回退到第一个 CAN 接口（默认 `can0`，需按上面拉起）；
Windows 上旧固件没有可用通道。

身份参数（CAN ID / MST ID）改完需要断开重连；标定决定行程与方向，未标定时 SDK 拒绝运动。
COM / `ttyACM` 编号重插后可能变化，默认标定文件名随通道名走；需要固定标定时在页面的
「标定文件」里显式选择，或设置环境变量 `LITEGRIP_CALIB`。

---

## 五、配置文件

`config.yaml` 就在可执行文件旁边，**可以直接用文本编辑器改**（例如默认端口、界面参数）。

查找顺序（前面存在就用前面那个）：

1. 环境变量 `LITEARM_TOOL_CONFIG` 指定的路径
2. **当前工作目录**下的 `config.yaml`
3. **本目录**（可执行文件旁边）的 `config.yaml`
4. 包内自带的一份基线

改动后重启程序生效。

---

## 五、随包附带的内容

| 目录 / 文件 | 用途 |
|---|---|
| `litearm-tool` | 主程序 |
| `config.yaml` | 配置（可改） |
| `presets/` | 参数预设（界面的"导入预设"从这里选） |
| `templates/` | 参数模板（界面的"导入模板"从这里选） |
| `docs/` | 使用文档 |
| `_internal/` | Python 运行时与全部依赖 —— **不要动、不要删** |

---

## 六、常见问题

**界面起不来 / 一闪而过**
从终端启动一次，把打印出来的错误发给我们。常见原因是 glibc 版本不够（见第二节）。

**端口列表是空的**
十有八九是 `dialout` 组没生效（见第二节）。确认后仍为空，检查 USB 线是否是数据线（有些线只能充电）。

**Windows 设备管理器里两个 COM 口名字一样**
新固件（≥ 1.17.0）同一个 USB 复合设备有两个 CDC 串口：机械臂是 `MI_01`，夹爪是 `MI_03`。
以工具端口列表 /「夹爪」页里的标注为准，不要按 COM 号大小猜；机械臂自动连接只会用 `MI_01`。

**夹爪连接报 BEL / 提示 `ip link set can0 down`**
夹爪串口与 Linux `can0` 共用一路 CAN 总线，固件同一时刻只允许一个入口。先执行
`sudo ip link set can0 down`（并确认 NetworkManager 等没有自动把它再拉起来），再点连接。

**连上了但状态一直是"离线"**
说明没有收到状态帧：确认机械臂已上电、USB 线接的是**控制板**而不是别的设备、
以及没有另一个程序占着同一个串口（同一个口不能两个程序同时打开）。

**改安装方向 / 写参数被拒绝，提示"须先失能"**
这是**安全设计**，不是故障。改安装方向会让重力补偿瞬间跳变，必须先到 **[整机]** 页点
[失能 disable]，再回参数页操作。

**要恢复出厂设置**
到 **[参数表]** 页点 [恢复出厂]（同样须先失能）。注意这会清掉这台机器已标定的动力学参数。

---

## 七、固件升级（USB DFU）

界面「参数 → 固件升级」可以通过 STM32 ROM bootloader（`0483:DF11`）烧录 `.hex` / `.bin`
固件。包内已经带好 pyusb + libusb，**目标机不需要另装**。

Linux 首次使用需要一条 udev 规则（否则 DFU 设备会报"权限不足"）：

```bash
echo 'SUBSYSTEM=="usb", ATTR{idVendor}=="0483", ATTR{idProduct}=="df11", MODE="0666"' \
  | sudo tee /etc/udev/rules.d/49-litearm-dfu.rules
sudo udevadm control --reload-rules && sudo udevadm trigger
```

Windows 上还需要给 DFU 设备安装 ST 的 WinUSB 驱动。

> ⚠ 升级会先让机械臂**失能**（有重力负载会下垂，先放稳/支撑）；升级期间软件急停无效，
> 只能靠硬件急停/断电。许可证与出厂标定所在的扇区不会被触碰。

---

## 八、日志 / 反馈问题

界面右下角有日志面板，出错信息会带 `[ERR]` 前缀显示在那里。

反馈问题时请一并提供：

- 报错原文（或日志面板里的 `[ERR]` 行）
- 界面左上角显示的**固件版本**
- 机械臂型号与连接方式

---
