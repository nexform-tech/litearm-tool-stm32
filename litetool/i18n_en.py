"""English translations (source Chinese text -> English).

Generated from the UI/core string inventory; keys are the Chinese source
texts passed to ``i18n.tr()``. Missing entries fall back to the source.
"""

EN = {'{0=v1 误差方向, 1=v2 SE1 速度方向, 2=drag 版(拖动用)}': '{0=v1 error direction, 1=v2 SE1 velocity direction, 2=drag '
                                              'version (for hand-guiding)}',
 'global.ff_mask 须为 [0, {mask}] 的整数, 实际 {value}': 'global.ff_mask must be an integer in [0, {mask}], got '
                                                  '{value}',
 'global.ff_mask 须为整数': 'global.ff_mask must be an integer',
 'global.{key} 须为长度 {n} 的数组': 'global.{key} must be an array of length {n}',
 'global 须为对象': 'global must be an object',
 'joints[{i}].name 应为 J{axis}, 实际 {name}': 'joints[{i}].name should be J{axis}, got {name}',
 'joints[{i}] 须为对象': 'joints[{i}] must be an object',
 'joints 须为长度 {n} 的数组 (J1..J7, 顺序即关节号)': 'joints must be an array of length {n} (J1..J7, in joint order)',
 '参数文件顶层须为对象 (joints + global)': 'The parameter file must be an object with joints + global',
 '关节限位非法: q_min({qmin}) ≥ q_max({qmax})': 'Invalid joint limits: q_min({qmin}) ≥ q_max({qmax})',
 '{label}={value} 超出范围 [{lo}, {hi}]': '{label}={value} is outside the range [{lo}, {hi}]',
 '{label} 摩擦模型仅允许 0/1/2': '{label}: friction model must be 0/1/2',
 '{label} 为 NaN': '{label} is NaN',
 '{label} 须为数值': '{label} must be a number',
 '夹爪任务': 'gripper task',
 '未预期错误': 'unexpected error',
 'g = R(base_rpy)ᵀ·(0,0,-{g0})，与固件 kin.c 同式。改 rpy 会自动重算向量；直接改向量则 rpy 标为「(自定义)」（反向不唯一，不做反解）。': 'g = '
                                                                                              'R(base_rpy)ᵀ·(0,0,-{g0}), '
                                                                                              'the same '
                                                                                              'formula as '
                                                                                              'firmware '
                                                                                              'kin.c. '
                                                                                              'Changing rpy '
                                                                                              'recomputes '
                                                                                              'the vector; '
                                                                                              'editing the '
                                                                                              'vector '
                                                                                              'directly '
                                                                                              'marks rpy as '
                                                                                              '"(custom)" '
                                                                                              '(the inverse '
                                                                                              'is not '
                                                                                              'unique, so no '
                                                                                              'inverse solve '
                                                                                              'is '
                                                                                              'attempted).',
 '监视': 'Monitor',
 '操作': 'Operate',
 '参数': 'Parameters',
 '刷新': 'Refresh',
 '连接': 'Connect',
 '我已确认机械臂周围无障碍、急停可及': 'Arm area clear; E-stop reachable',
 '运动类页面（整机的回零 / 关节 / 笛卡尔 / 零重力）在此勾选前一律锁定。\n断线、急停、FAULT、复位会自动重新锁定。': 'Motion pages (whole-arm homing / joint '
                                                                    '/ Cartesian / zero-G) stay locked until '
                                                                    'this box is checked.\n'
                                                                    'Disconnect, emergency stop, FAULT, and '
                                                                    'reset re-lock them automatically.',
 '⛔ 急停': '⛔ E-STOP',
 '点击复制诊断包': 'Click to copy diagnostics bundle',
 '总览': 'Overview',
 '状态表 + 100Hz 曲线': 'Status table + 100Hz plot',
 '数字孪生（只读，不碰串口）': 'Digital twin (read-only, no serial port access)',
 '采集': 'Capture',
 '固件 300Hz 控制拍采集与导出': 'Capture and export firmware 300Hz control ticks',
 '日志': 'Log',
 '结构化 JSONL：实时/筛选/历史回读/导出': 'Structured JSONL: live / filter / history read-back / export',
 '整机': 'Whole arm',
 '使能/复位/清故障/回零/全局速度/park': 'Enable/reset/clear faults/home/global speed/park',
 '故障': 'Faults',
 '当前故障/原因/处置/事件历史/诊断包': 'Current faults/causes/remedies/event history/diagnostics bundle',
 '关节': 'Joint',
 '笛卡尔': 'Cartesian',
 '零重力': 'Zero-G',
 '拖动示教（保活由 SDK 维持）': 'Drag teaching (keep-alive maintained by SDK)',
 '夹爪': 'Gripper',
 '夹爪（仅 Linux）': 'Gripper (Linux only)',
 'LiteGrip（仅 Linux）：连接/使能/开合/抓取/标定': 'LiteGrip (Linux only): connect/enable/open-close/grasp/calibration',
 '参数表': 'Parameters',
 '关节/前馈参数读写与批量导入导出': 'Read/write joint and feedforward parameters, batch import/export',
 '调参指南': 'Tuning guide',
 '公式 / 症状速查 / 逐参数详解': 'Formulas / symptom quick reference / per-parameter details',
 '诊断': 'Diagnostics',
 'KIN_BENCH / 启动原因 / 链路计数': 'KIN_BENCH / boot reason / link counters',
 '安装方向': 'Mounting',
 'gravity 向量 (0x28 item6) —— 正装/侧装/倒装': 'gravity vector (0x28 item6) — upright/side/inverted mounting',
 '授权': 'Activation',
 '读取 UID / 在线激活（0x2F / 0x3F）': 'Read UID / online activation (0x2F / 0x3F)',
 '固件升级': 'Firmware',
 'USB DFU (0483:DF11) —— 选镜像 / 烧录 / 回读校验': 'USB DFU (0483:DF11) — select image / flash / read-back '
                                           'verification',
 '设置': 'Settings',
 '界面语言与运行偏好': 'UI language and runtime preferences',
 '没有发现 STM32 CDC 设备': 'No STM32 CDC device found',
 '未连接': 'Not connected',
 '[INFO] LiteArm Tool STM32 —— 交互层经 litearm；硬防护权威仍在固件': '[INFO] LiteArm Tool STM32 — interaction layer via '
                                                        'litearm; hard safeguards remain in firmware',
 '串口:': 'Serial port:',
 '● 离线': '● Offline',
 '固件: —': 'Firmware: —',
 '已断开': 'Disconnected',
 '[INFO] 已断开（用户操作）': '[INFO] Disconnected (user action)',
 '● 重连中({n})': '● Reconnecting ({n})',
 '[ERR] 升级后重连失败: {detail}': '[ERR] Reconnect after update failed: {detail}',
 '急停': 'Emergency stop',
 '\n\n当前各轴: {q}': '\n\nCurrent axes: {q}',
 '读故障详情': 'Read fault details',
 '\n\n将被恢复出力的轴: {axes}': '\n\nAxes to re-energize: {axes}',
 '全局速度 {percent}%（所有运动都按此速度下发）': 'Global speed {percent}% (every motion is sent at this speed)',
 '读状态': 'Read status',
 '读 TCP': 'Read TCP',
 '读 TCP（movel 后）': 'Read TCP (after movel)',
 '点动 {axis}': 'Jog {axis}',
 '[INFO] --fake 模式：SDK 假传输，不连接真实串口': '[INFO] --fake mode: SDK fake transport, no real serial connection',
 '已连接': 'Connected',
 '[OK] 诊断包已复制并保存: {path}': '[OK] Diagnostics bundle copied and saved: {path}',
 '[OK] 已到位': '[OK] In position',
 '假设备 (--fake)': 'Fake device (--fake)',
 '无可选串口': 'No serial ports available',
 '未发现串口设备，请检查 USB 连接。': 'No serial device found. Check the USB connection.',
 '用户断开': 'User disconnect',
 '断开': 'Disconnect',
 '● 升级中': '● Updating',
 '固件: 升级中': 'Firmware: updating',
 '链路断开': 'Link lost',
 '[INFO] 固件升级期间：连接/解锁已禁用，升级结束后自动恢复': '[INFO] During firmware update: connect/unlock are disabled and restore '
                                     'automatically when the update ends',
 '升级结束': 'Update finished',
 '[OK] 升级后已重新连接: {port} · {fw}': '[OK] Reconnected after update: {port} · {fw}',
 '[WARN] 未连接，解锁无效': '[WARN] Not connected; unlock has no effect',
 '[WARN] 运动控制已解锁': '[WARN] Motion control unlocked',
 '[INFO] 运动控制已锁定': '[INFO] Motion control locked',
 '[WARN] 运动控制已锁定 — {reason}': '[WARN] Motion control locked — {reason}',
 '[WARN] 拒绝 {op} — 未连接': '[WARN] {op} rejected — not connected',
 '[WARN] 拒绝 {op} — FAULT/急停锁存中，先 [清故障] 或 [复位]': '[WARN] {op} rejected — FAULT/emergency stop latched; [Clear '
                                                'faults] or [Reset] first',
 '[WARN] 拒绝 {op} — 全局速度为 0%（先把整机页速度调高）': '[WARN] {op} rejected — global speed is 0% (raise it '
                                                        'on the Machine page first)',
 '[WARN] 拒绝 {op} — 运动未解锁（先勾选顶栏的确认项）': '[WARN] {op} rejected — motion not unlocked (check the confirmation '
                                      'box in the top bar first)',
 '[WARN] 急停：已丢弃 {n} 条排队中的命令': '[WARN] Emergency stop: dropped {n} queued commands',
 '[WARN] 急停：零重力会话未能正常收尾（{err}）': '[WARN] Emergency stop: zero-G session did not close cleanly ({err})',
 '[WARN] 急停帧已发出 —— 请目视确认臂已停止（帧发出≠固件已执行）': '[WARN] Emergency stop frame sent — visually confirm the arm has '
                                          'stopped (frame sent ≠ firmware executed)',
 '[ERR] 急停未发出（{why}）—— 请立即用硬件急停/断电': '[ERR] Emergency stop not sent ({why}) — use the hardware emergency '
                                     'stop / cut power immediately',
 '急停帧已发出 — 请目视确认臂已停止': 'Emergency stop frame sent — visually confirm the arm has stopped',
 '⚠ 急停未发出 — 请立即用硬件急停/断电': '⚠ Emergency stop not sent — use the hardware emergency stop / cut power '
                          'immediately',
 '[INFO] 识别到 {n} 个关节': '[INFO] Detected {n} joints',
 '[WARN] 故障 J{axis} {title}': '[WARN] Fault J{axis} {title}',
 '回零 home': 'Home (home)',
 '已复位': 'Reset complete',
 '确认回零 home': 'Confirm home (home)',
 '各臂轴将回到 URDF 零位（固件把速度写死为 0.10 的低速）。{q}\n\n确认下发？': 'All arm axes will return to the URDF zero position '
                                                   '(firmware hard-codes the speed to a low 0.10).{q}\n'
                                                   '\n'
                                                   'Send now?',
 '[WARN] 故障详情不可用: {text}': '[WARN] Fault details unavailable: {text}',
 '[WARN] 故障锁存快照：mode={mode} enabled={enabled} '
 'flags=0x{flags:04X}[{names}] joint_fault=0x{joint_fault:04X} '
 '断轴={axes} 原因={reasons}': '[WARN] Fault latch snapshot: mode={mode} enabled={enabled} '
                          'flags=0x{flags:04X}[{names}] joint_fault=0x{joint_fault:04X} '
                          'fault_axes={axes} reasons={reasons}',
 '[WARN] 故障详情 0x51：fault_tick={tick} cause={cause} '
 '断轴={axes} 原因={reasons} drop_hold={drop}': '[WARN] Fault detail 0x51: fault_tick={tick} cause={cause} '
                                           'fault_axes={axes} reasons={reasons} '
                                           'drop_hold={drop}',
 '确认清故障 clear_faults': 'Confirm clear faults (clear_faults)',
 '清除故障锁存。若臂处于使能态，被锁轴会重新出力。{axes}\n\n确认下发？': 'Clear the fault latch. If the arm is enabled, latched axes will '
                                            're-energize.{axes}\n'
                                            '\n'
                                            'Send now?',
 '确认复位 reset': 'Confirm reset (reset)',
 '复位会清除故障并退出急停锁存 —— 之后固件不再阻止运动。\n\n确认下发？': 'Reset clears faults and exits the emergency stop latch — '
                                           'firmware will no longer block motion afterwards.\n'
                                           '\n'
                                           'Send now?',
 '[WARN] 拒绝 {op} — 拿不到当前关节角作基线（等一帧状态再试）': '[WARN] {op} rejected — no current joint angles for a baseline '
                                          '(wait for a status frame and retry)',
 '[INFO] 当前没有在途运动，按普通 movej 下发': '[INFO] No motion in flight; sending as a normal movej',
 '确认运动幅度': 'Confirm motion range',
 '以下关节与当前位置差异超过 {threshold} rad：\n\n{lines}\n\n确认下发？': 'The following joints differ from the current '
                                                       'position by more than {threshold} rad:\n'
                                                       '\n'
                                                       '{lines}\n'
                                                       '\n'
                                                       'Send now?',
 '[INFO] 尚无当前位姿基线，先读一次 TCP 再判幅度': '[INFO] No current pose baseline yet; read TCP once before judging the '
                                  'range',
 '读 TCP（movep 前置）': 'Read TCP (before movep)',
 '[WARN] 拒绝 movep — 读不到当前 TCP，无法判断幅度（{why}）': '[WARN] movep rejected — cannot read current TCP, so the range '
                                              'cannot be judged ({why})',
 '读 TCP（movel 前置）': 'Read TCP (before movel)',
 '[WARN] 拒绝 movel — 读不到当前 TCP，无法判断幅度（{why}）': '[WARN] movel rejected — cannot read current TCP, so the range '
                                              'cannot be judged ({why})',
 '[OK] movel 到位': '[OK] movel in position',
 '[WARN] movel 规划完成但未停在目标（settled=False，settle_err={err:.3f} rad）': '[WARN] movel planned but did not settle '
                                                                    'at target (settled=False, '
                                                                    'settle_err={err:.3f} rad)',
 '[WARN] 受控停止帧已发出 —— 在途点动/直线规划将被固件作废': '[WARN] Controlled stop frame sent — firmware will void in-flight '
                                       'jog/linear plans',
 '[ERR] 受控停止未发出: {why}': '[ERR] Controlled stop not sent: {why}',
 '零重力进入': 'Enter zero-G',
 '零重力进入 (保活 {period:.3f}s)': 'Enter zero-G (keep-alive {period:.3f}s)',
 '零重力退出 + 保持': 'Exit zero-G + hold',
 '固件升级进行中': 'Firmware update in progress',
 '固件正在烧录/升级。现在退出会中断升级，可能让板子停在 bootloader 或导致变砖。\n\n确定要退出吗？': 'Firmware is being flashed/updated. Exiting now '
                                                             'interrupts the update and may leave the board '
                                                             'stuck in the bootloader or brick it.\n'
                                                             '\n'
                                                             'Exit anyway?',
 '[WARN] {text}（已被新的运动接管）': '[WARN] {text} (superseded by new motion)',
 '[ERR] 诊断包导出失败: {err}': '[ERR] Failed to export diagnostics bundle: {err}',
 '[ERR] 连接失败: {err}': '[ERR] Connection failed: {err}',
 '连接失败': 'Connection failed',
 '● 在线': '● Online',
 '固件: {version}': 'Firmware: {version}',
 '[WARN] 升级重连前关闭串口失败: {err}': '[WARN] Failed to close serial port before reconnect after update: {err}',
 '原因 {reason}': 'Reason {reason}',
 '检测到 FAULT/急停锁存': 'FAULT/emergency stop latch detected',
 '清故障 clear_faults': 'Clear faults (clear_faults)',
 '[WARN] 接管 movej 已发出（sp={speed:.2f}）—— 固件会作废在途点动/直线规划': '[WARN] Takeover movej sent (sp={speed:.2f}) — '
                                                         'firmware will void in-flight jog/linear plans',
 '[ERR] 接管 movej 未发出: {why}': '[ERR] Takeover movej not sent: {why}',
 '[OK] IK 求解成功: {q}': '[OK] IK solved: {q}',
 '确认位姿幅度': 'Confirm pose range',
 'movep 目标与当前位姿：\n\n{summary}\n\n确认下发？': 'movep target vs. current pose:\n\n{summary}\n\nSend now?',
 'movel 目标与当前位姿：\n\n{summary}\n\n确认下发？': 'movel target vs. current pose:\n\n{summary}\n\nSend now?',
 '读不到当前 TCP，点动中止': 'Cannot read current TCP; jog aborted',
 '[OK] KIN_BENCH 完成': '[OK] KIN_BENCH complete',
 '离线': 'Offline',
 '链路': 'Link',
 '\n\n检测到一块停在 bootloader (DFU) 里的控制器：它没有应用态可连，「连接」不会成功。请到「参数 → 固件升级」直接烧录，或断电重新上电。': '\n'
                                                                                    '\n'
                                                                                    'A controller stuck in '
                                                                                    'the bootloader (DFU) '
                                                                                    'was detected: it has no '
                                                                                    'application to connect '
                                                                                    'to, so Connect will not '
                                                                                    'succeed. Go to '
                                                                                    'Parameters → Firmware '
                                                                                    'Update to flash it '
                                                                                    'directly, or '
                                                                                    'power-cycle the board.',
 '[WARN] 升级后重连失败 {detail}': '[WARN] Reconnect after update failed {detail}',
 '[WARN] 故障: {detail}': '[WARN] Fault: {detail}',
 '复位 reset': 'Reset (reset)',
 'J{axis}: 原因 {reason}': 'J{axis}: reason {reason}',
 '使能 enable': 'Enable (enable)',
 '固件无应答': 'No response from firmware',
 '失能 disable': 'Disable (disable)',
 "<b>激活注册信息同意书</b><br>激活会把下面这些内容发送给激活服务（act.nexform.tech）。每一项后面写了为什么要它——没有别的用途，也没有别的字段。<br><br><b>姓名、手机号、单位、邮箱、微信号</b> —— 用于签发授权凭据，并在需要时联系到你（现场排障电话更快）。<br><b>所在地区、所属行业、用途说明</b> —— 用于登记这台设备用在哪里、做什么，作为服务与统计的依据。<br><b>设备 UID（24 位十六进制）</b> —— 用来定位这台机器：凭据只对它有效，换一台要重新签发。<br><b>上位机 / SDK / 固件版本</b> —— 排查问题时判断你用的是哪一套，省一轮来回。<br><br>以上内容只用于签发授权、售后联系与服务登记；需要更正或删除请联系供应商。详见 <a href='{privacy_url}'>隐私政策</a>。<br><span style='color:#6b7683'>同意书版本 {version}</span>": '<b>Activation '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'Registration '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'Consent</b><br>Activation '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'sends '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'the '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'following '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'information '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'to '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'the '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'activation '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'service '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      '(act.nexform.tech). '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'Each '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'item '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'states '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'why '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'it '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'is '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'needed '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      '— '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'there '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'is '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'no '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'other '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'purpose, '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'and '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'no '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'other '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'fields '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'are '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'collected.<br><br><b>Name, '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'phone '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'number, '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'organization, '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'email, '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'WeChat '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'ID</b> '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      '— '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'used '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'to '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'issue '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'the '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'activation '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'credential '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'and '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'to '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'contact '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'you '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'when '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'needed '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      '(a '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'phone '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'call '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'is '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'faster '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'for '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'on-site '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'troubleshooting).<br><b>Region, '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'industry, '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'intended '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'use</b> '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      '— '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'used '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'to '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'record '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'where '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'and '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'for '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'what '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'this '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'device '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'is '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'used, '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'as '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'the '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'basis '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'for '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'service '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'and '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'statistics.<br><b>Device '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'UID '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      '(24-digit '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'hex)</b> '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      '— '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'used '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'to '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'identify '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'this '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'machine: '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'the '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'credential '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'is '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'valid '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'only '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'for '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'it, '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'and '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'a '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'different '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'unit '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'requires '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'a '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'new '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'credential.<br><b>Host '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'tool '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      '/ '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'SDK '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      '/ '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'firmware '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'versions</b> '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      '— '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'used '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'to '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'determine '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'which '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'build '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'you '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'are '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'running '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'when '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'troubleshooting, '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'saving '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'a '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'round '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'trip.<br><br>The '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'above '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'is '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'used '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'only '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'to '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'issue '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'activation, '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'for '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'after-sales '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'contact, '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'and '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'for '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'service '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'registration; '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'contact '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'your '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'supplier '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'to '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'correct '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'or '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'delete '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'it. '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'See '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'the '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      '<a '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      "href='{privacy_url}'>Privacy "
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'Policy</a> '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'for '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'details.<br><span '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      "style='color:#6b7683'>Consent "
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      'version '
                                                                                                                                                                                                                                                                                                                                                                                                                                                                      '{version}</span>',
 '未激活': 'Not activated',
 '已激活': 'Activated',
 '已激活（产线模式）': 'Activated (production-line mode)',
 '设备未应答（固件过旧或链路异常）': 'Device not responding (firmware too old or link error)',
 '请先勾选同意发送注册信息。': 'Check the box to agree to sending registration information first.',
 '设备 UID 形态不对 —— 请重新读取设备信息。': 'Device UID has an invalid format — please read the device info again.',
 '设备 UID 不是合法的 24 位十六进制 —— 请重新连接机械臂后重试。': 'Device UID is not a valid 24-digit hex string — please reconnect '
                                          'the robot arm and try again.',
 '服务端返回的凭据不是这台机器的 —— 请联系供应商核对。': 'The credential returned by the server is not for this machine — please '
                                 'contact the supplier to verify.',
 '服务端凭据格式比本上位机新 —— 请升级上位机。': 'The server credential format is newer than this host tool — please upgrade the '
                             'host tool.',
 '注册信息没填完 —— 带 * 的字段都要填。': 'Registration info is incomplete — all fields marked with * are required.',
 '注册信息有一项过长 —— 请核对姓名、手机号、单位、邮箱、微信号、地区、行业与用途说明的长度。': 'One registration field is too long — check the length '
                                                    'of name, phone number, organization, email, WeChat ID, '
                                                    'region, industry and intended use.',
 '手机号不符合要求 —— 需为 11 位手机号。': 'Phone number is invalid — must be an 11-digit mobile number.',
 '邮箱不符合要求 —— 格式不正确。': 'Email is invalid — incorrect format.',
 '姓名不符合要求 —— 只能是文字，2–32 个字，不能含数字。': 'Name is invalid — letters only, 2–32 characters, no digits.',
 '本地程序没有配置激活服务地址 —— 请用 --activation-url 启动。': 'No activation service URL configured for this host tool — '
                                              'start it with --activation-url.',
 '连不上激活服务 —— 请检查这台机器的网络。': "Cannot reach the activation service — check this machine's network.",
 '激活服务上没有这台机器的凭据 —— 请把设备 UID 发给供应商核对补录，然后重新提交。': 'No credential for this machine on the activation service — '
                                                 'send the device UID to the supplier to verify and add it, '
                                                 'then submit again.',
 '激活服务暂时拒绝了本次请求（请求过于频繁）—— 请过一会儿再试。': 'The activation service temporarily rejected this request (too many '
                                     'requests) — try again in a while.',
 '激活服务正在维护 —— 请稍后重试。': 'The activation service is under maintenance — please try again later.',
 '激活服务要求提供订单号 / 激活码 —— 请升级上位机，或联系供应商。': 'The activation service requires an order number / activation code — '
                                        'please upgrade the host tool or contact the supplier.',
 '激活服务拒绝了这份注册信息 —— 请核对带 * 的字段后重新提交（若反复出现，说明网站的字段规则已更新）。': 'The activation service rejected this registration '
                                                          'info — check the fields marked * and submit again '
                                                          "(if it keeps happening, the website's field rules "
                                                          'have changed).',
 '激活服务出错了 —— 请稍后重试；一直失败请联系供应商。': 'The activation service encountered an error — please try again later; '
                                 'contact the supplier if it keeps failing.',
 '激活服务的应答不可用 —— 请稍后重试。': 'The activation service response is unusable — please try again later.',
 '读不到设备的授权记录 —— 请检查 USB 链路后重试。': "Cannot read the device's activation record — check the USB link and try "
                                 'again.',
 '这台固件没有授权功能（需要 1.8.0 及以上）—— 请升级固件。': 'This firmware has no activation support (requires 1.8.0 or later) — '
                                      'please upgrade the firmware.',
 '固件只在失能状态下接受写入授权记录 —— 请先按「失能」，再重新提交。': 'Firmware only accepts activation record writes while disabled — '
                                        'click "Disable" first, then submit again.',
 '固件拒绝了这次写入（已激活过 / 凭据与本机不符 / 写入失败共用一个错误码）—— 请点「读取授权记录」看授权状态；仍未激活就核对 UID 后重新申请凭据。': 'Firmware rejected this '
                                                                                   'write (already activated '
                                                                                   '/ credential mismatch / '
                                                                                   'write failure share one '
                                                                                   'error code) — click '
                                                                                   '"Read activation record" '
                                                                                   'to check activation '
                                                                                   'status; if still not '
                                                                                   'activated, verify the '
                                                                                   'UID and request a new '
                                                                                   'credential.',
 '读取授权记录': 'Read activation record',
 '复制 UID': 'Copy UID',
 '设备授权记录': 'Device activation record',
 '在线激活（未激活设备）': 'Online activation (unactivated device)',
 '查看《激活注册信息同意书》': 'View the Activation Registration Info Consent',
 '我已阅读并同意《激活注册信息同意书》': 'I have read and agree to the Activation Registration Info Consent',
 '提交并激活': 'Submit and activate',
 '这台固件没有授权功能（需要 {major}.{minor}.{patch} 及以上）—— 请升级固件': 'This firmware has no activation support (requires '
                                                       '{major}.{minor}.{patch} or later) — please upgrade '
                                                       'the firmware',
 '激活服务: {url}': 'Activation service: {url}',
 '状态': 'Status',
 '记录版本': 'Record version',
 '客户号': 'Customer ID',
 '签发日': 'Issue date',
 '连接设备后点「读取授权记录」。': 'Connect the device, then click "Read activation record".',
 '联系人*': 'Contact*',
 '手机号*': 'Phone number*',
 '单位*': 'Organization*',
 '微信（可选）': 'WeChat (optional)',
 '邮箱*': 'Email*',
 '地区*': 'Region*',
 '行业（可选）': 'Industry (optional)',
 '用途（可选）': 'Intended use (optional)',
 '正在读取授权记录…': 'Reading activation record…',
 '这台固件没有授权命令（版本过旧）—— 请升级固件': 'This firmware has no activation commands (version too old) — please upgrade '
                             'the firmware',
 '正在处理…': 'Processing…',
 '未连接设备': 'No device connected',
 '请先读取授权记录': 'Please read the activation record first',
 '这台设备已激活': 'This device is already activated',
 '设备已使能 —— 请先在「整机」页失能': 'Device is enabled — please disable it on the "Whole machine" page first',
 '请先阅读并勾选同意书': 'Please read and check the consent first',
 '激活前读取 UID': 'Read UID before activation',
 '凭据已领到，正在写入设备…': 'Credential obtained, writing to device…',
 '写入授权凭据': 'Write activation credential',
 '[OK] 设备 UID 已复制到剪贴板': '[OK] Device UID copied to clipboard',
 '读取失败：{text} —— 下面是上一次读数（提交前会重新核对 UID）。': 'Read failed: {text} — below is the previous reading (UID will be '
                                           're-verified before submitting).',
 '读取失败：{text}': 'Read failed: {text}',
 '{why}。下面是上一次读数（提交前会重新核对 UID）。': '{why}. Below is the previous reading (UID will be re-verified before '
                                  'submitting).',
 '{why}。无法确认授权状态，也不会提交注册信息。': '{why}. Activation status cannot be confirmed, and registration info will not '
                              'be submitted.',
 '还没有可信的设备 UID': 'No trusted device UID yet',
 '未连接设备。': 'No device connected.',
 '请先阅读并勾选同意书。': 'Please read and check the consent first.',
 '还没有可信的设备 UID —— 请先点「读取授权记录」。': 'No trusted device UID yet — click "Read activation record" first.',
 '设备已使能 —— 请先在「整机」页失能，再提交激活。': 'Device is enabled — please disable it on the "Whole machine" page before '
                               'submitting activation.',
 '连接已变化 —— 请重新读取设备信息后再提交。': 'Connection changed — please read the device info again before submitting.',
 '读取设备 UID 失败：{text}': 'Failed to read device UID: {text}',
 '读不到可信 UID —— 不会提交注册信息。': 'Cannot read a trusted UID — registration info will not be submitted.',
 '设备 UID 与刚才读取的不一致 —— 请核对后重试。': 'Device UID differs from the earlier reading — please verify and try again.',
 '[WARN] 连接已变化 —— 丢弃这次激活结果': '[WARN] Connection changed — discarding this activation result',
 '[ERR] 激活请求失败({reason}): {err}': '[ERR] Activation request failed ({reason}): {err}',
 '[WARN] 连接已变化 —— 丢弃这次写入结果': '[WARN] Connection changed — discarding this write result',
 '[OK] 激活成功 —— 授权记录已回读确认': '[OK] Activation successful — activation record confirmed by read-back',
 '未知': 'Unknown',
 '写入已受理，但回读未确认激活 —— 请点「读取授权记录」再确认。': 'Write accepted, but read-back did not confirm activation — click "Read '
                                     'activation record" to confirm.',
 '[WARN] 授权写入已受理，但回读未确认激活（设备状态 {state}）': '[WARN] Activation write accepted, but read-back did not confirm '
                                          'activation (device state {state})',
 '收起《激活注册信息同意书》': 'Collapse the Activation Registration Info Consent',
 '处理中…': 'Processing…',
 '产线码': 'Production line code',
 '已激活 —— 使能可用；授权记录不可修改。': 'Activated — enable is available; the activation record cannot be modified.',
 '未激活：`enable` 会被固件拒绝（0x10/0x08）。填写下方注册信息并提交即可激活。': 'Not activated: `enable` will be rejected by firmware '
                                                    '(0x10/0x08). Fill in the registration info below and '
                                                    'submit to activate.',
 '激活失败：{err}': 'Activation failed: {err}',
 '[ERR] 写入授权失败: {err}': '[ERR] Activation write failed: {err}',
 '写入授权失败：{text}': 'Activation write failed: {text}',
 '[ERR] 写入授权失败: {text}': '[ERR] Activation write failed: {text}',
 '[WARN] 复制 UID 失败: {err}': '[WARN] Copy UID failed: {err}',
 '参考位置': 'Reference position',
 '执行速度': 'Execution velocity',
 '实测力矩': 'Measured torque',
 '开始记录': 'Start recording',
 '停止/清空': 'Stop/Clear',
 '读回并预览': 'Read back and preview',
 '采集全程（等录满后读回）': 'Capture entire session (read back after buffer fills)',
 '`log.capture(n)`：开始记录 → 等录满 n 拍 → 读回 → 解析。\nn 拍要 n/300 秒才录满，故会阻塞 SDK 所有者线程（界面不卡）。': '`log.capture(n)`: '
                                                                                      'start recording → '
                                                                                      'wait for n ticks to '
                                                                                      'fill → read back → '
                                                                                      'parse.\n'
                                                                                      'Capturing n ticks '
                                                                                      'takes n/300 seconds '
                                                                                      'to fill, so it blocks '
                                                                                      'the SDK owner thread '
                                                                                      '(the UI stays '
                                                                                      'responsive).',
 '查进度': 'Check progress',
 '导出原始字节…': 'Export raw bytes…',
 '导出解析 CSV…': 'Export parsed CSV…',
 '把最近一次读回的样本写成 CSV：tick、时间、q_ref/dq/tau。\n采集缓冲里没有温度与错误码 —— 那些请到总览页导出曲线 CSV。': 'Write the most recently '
                                                                              'read-back samples to CSV: '
                                                                              'tick, time, q_ref/dq/tau.\n'
                                                                              'The capture buffer has no '
                                                                              'temperature or error codes — '
                                                                              'export the plot CSV from the '
                                                                              'Overview page for those.',
 '录制': 'Recording',
 '时间 (s)': 'Time (s)',
 '预览（读回后绘制）': 'Preview (plotted after read-back)',
 '单位：rad / rad/s / N·m': 'Units: rad / rad/s / N·m',
 '固件缓冲上限 {n} 拍（≈{secs:.1f}s @ {hz}Hz），记满自停。可导出原始字节，也可把最近一次读回的样本写成解析 CSV。': 'Firmware buffer holds up to {n} '
                                                                           'ticks (≈{secs:.1f}s @ {hz}Hz) '
                                                                           'and stops when full. You can '
                                                                           'export raw bytes, or write the '
                                                                           'most recently read-back samples '
                                                                           'to a parsed CSV.',
 '⚠ 固件是逐拍记录的：点开始后缓冲里还没有数据，要等 n/300 秒才录满。读回在未录满时也能拿到已录部分。': '⚠ Firmware records tick by tick: after you click '
                                                           'Start the buffer has no data yet and takes n/300 '
                                                           'seconds to fill. Reading back before it fills '
                                                           'still returns the captured portion.',
 '采集缓冲只有 tick/q_ref/dq/tau —— 温度与错误码在 100Hz 状态流里，请到「总览」页用曲线右上角的 [导出 CSV…]。': 'The capture buffer only holds '
                                                                             'tick/q_ref/dq/tau — '
                                                                             'temperature and error codes '
                                                                             'are in the 100Hz status '
                                                                             'stream; use [Export CSV…] at '
                                                                             'the top-right of the plot on '
                                                                             'the "Overview" page.',
 '读回 {n} 拍': 'Read back {n} ticks',
 '导出采集原始字节': 'Export capture raw bytes',
 '二进制 (*.bin);;全部 (*)': 'Binary (*.bin);;All (*)',
 '导出采集解析 CSV': 'Export capture parsed CSV',
 'CSV (*.csv);;全部 (*)': 'CSV (*.csv);;All (*)',
 '已导出 {n} 行 → {path}': 'Exported {n} rows → {path}',
 '拍数': 'Ticks',
 '预计': 'Estimated',
 '进度': 'Progress',
 '已开始记录 {n} 拍 …': 'Started recording {n} ticks …',
 '已停止/清空': 'Stopped/Cleared',
 '读回失败：{err}': 'Read-back failed: {err}',
 '还没有可导出的样本 —— 先读回并预览': 'No samples to export yet — read back and preview first',
 '导出失败：{err}': 'Export failed: {err}',
 '已记录 {n} 拍': 'Recorded {n} ticks',
 '查进度失败：{err}': 'Check progress failed: {err}',
 '已导出 {n} 字节 → {path}': 'Exported {n} bytes → {path}',
 '读取当前末端位姿 (GET_TCP)': 'Read current end-effector pose (GET_TCP)',
 '填入下方目标位姿': 'Fill in the target pose below',
 '填入当前角': 'Fill from current angles',
 '当前末端位姿 pos[3] + rpy[3]': 'Current end-effector pose pos[3] + rpy[3]',
 '停止点动（受控停止）': 'Stop jog (controlled stop)',
 '写一条 movej 到**当前实测关节角**，作废在途点动/直线规划。\n走旁路，不排在在途命令后面。': 'Write a movej to the **current measured joint '
                                                        'angles**, cancelling any in-flight jog/linear '
                                                        'plan.\n'
                                                        'Takes a bypass path and is not queued behind '
                                                        'in-flight commands.',
 '点动（按住连续趋近，松手受控停止）': 'Jog (hold to move continuously, release for controlled stop)',
 '下发 movep': 'Send movep',
 '关节空间插值到目标位姿；不是直线，不需要笛卡尔规划。': 'Joint-space interpolation to the target pose; not a straight line and needs '
                               'no Cartesian planning.',
 '下发 movel（直线）': 'Send movel (straight line)',
 '固件笛卡尔直线：末端沿起点→目标直线运动，姿态 slerp。\n到位判据 6mm / 0.03rad；需要固件支持 LITEARM_CART_PLAN。': 'Firmware Cartesian '
                                                                                 'straight line: the end '
                                                                                 'effector moves in a '
                                                                                 'straight line from start '
                                                                                 'to target, orientation '
                                                                                 'slerped.\n'
                                                                                 'Arrival tolerance 6mm / '
                                                                                 '0.03rad; requires firmware '
                                                                                 'support for '
                                                                                 'LITEARM_CART_PLAN.',
 '求解 IK（只算不动）': 'Solve IK (compute only, no motion)',
 '用当前实测关节角作 IK 种子': 'Use current measured joint angles as IK seed',
 '目标位姿（movel / movep 与 ik 共用这组数值）': 'Target pose (movel / movep and ik share these values)',
 '⚠ 运动按输入框里的位姿下发 —— 下发前请核对数值。': '⚠ Motion is sent using the pose in the input fields — verify the values '
                                'before sending.',
 '⚠ 点动与 movel 需要固件编入笛卡尔规划；固件不支持时按钮保持灰色。每一段都从实测 TCP 重新起步，段间会停一下。': '⚠ Jog and movel require Cartesian '
                                                                  'planning compiled into the firmware; the '
                                                                  'buttons stay grayed out if unsupported. '
                                                                  'Each segment restarts from the measured '
                                                                  'TCP, so there is a brief pause between '
                                                                  'segments.',
 '运动速度统一由整机页的全局速度控制。move_p：固件后台 IK → S 曲线 → 按 TCP 到位判定。move_l：固件笛卡尔直线规划（需 LITEARM_CART_PLAN）。ik：只求解不动臂；种子恒为**模型 7 轴**（与关节数解耦）。': 'Every motion uses the Machine page global speed. move_p: firmware background IK → S-curve → TCP-based arrival check. move_l: firmware Cartesian straight-line planning (requires LITEARM_CART_PLAN). ik: solve only without moving the arm; the seed is always the **model\'s 7 axes** (decoupled from joint count).',
 '点动 {button} …': 'Jog {button} …',
 '受控停止…': 'Controlled stop…',
 '失败：{msg}': 'Failed: {msg}',
 '基座系': 'Base',
 '工具系': 'Tool',
 '坐标系': 'Coordinate frame',
 '平移步长': 'Translation step',
 '旋转步长': 'Rotation step',
 '当前角（实测）': 'Current angles (measured)',
 '把最近一帧实测关节角复制到本页的目标输入框（move_j / move_js / 整臂 MIT 的 q）。\n'
 '只在点击时写入 —— 状态刷新不会覆盖你正在输入的数字。': 'Copy the latest measured joint angles into this page\'s target '
                                              'boxes (move_j / move_js / whole-arm MIT q).\n'
                                              'Written only on click — state refresh never '
                                              'overwrites numbers you are typing.',
 '运动速度由整机页的全局速度控制。'
 '上面的输入框是目标角（指令），不会自动跟随实测；'
 '需要时点 [填入当前角]。': 'Motion speed is controlled by the global speed on the Machine page. '
                     'The boxes above are target angles (commands), not a live readout; '
                     'click [Fill from current angles] when you need to refresh them.',
 '同步全局速度 {percent}%': 'Sync global speed {percent}%',
 '已离线': 'Offline',
 '运动已锁定': 'Motion locked',
 'FAULT/急停锁存': 'FAULT/emergency stop latched',
 '笛卡尔能力探测未获确认（上行无应答）—— 点动/movel 已禁用；请重连或检查链路': 'Cartesian capability probe unconfirmed (no response on '
                                               'uplink) — jog/movel are disabled; please reconnect or check '
                                               'the link',
 '点动不可用：未连接/未解锁/固件不支持': 'Jog unavailable: not connected / motion not unlocked / firmware unsupported',
 '忙：等当前命令结束再点动': 'Busy: wait for the current command to finish before jogging',
 '点动未下发（运动未解锁/未连接）': 'Jog not sent (motion not unlocked / not connected)',
 '已停止': 'Stopped',
 '固件未编入笛卡尔规划（LITEARM_CART_PLAN）—— 点动/movel 不可用': 'Firmware does not include Cartesian planning '
                                                 '(LITEARM_CART_PLAN) — jog/movel unavailable',
 '未连接 —— 点动/movel 需要先连接设备': 'Not connected — jog/movel require a device connection first',
 '点动失败：{err}': 'Jog failed: {err}',
 '完成': 'Done',
 '运动已锁定 — 请勾选顶栏的「我已确认机械臂周围无障碍、急停可及」': 'Motion locked — tick “I have confirmed there are no obstacles around '
                                      'the robot arm and the emergency stop is within reach” in the top bar',
 '未连接 — 连接后才可操作': 'Not connected — connect before operating',
 'FAULT / 急停锁存中 — 先 [清故障] 或 [复位]': 'FAULT / emergency stop latched — use [Clear Fault] or [Reset] first',
 '运行 KIN_BENCH 自检': 'Run KIN_BENCH self-test',
 '触发固件运动学/动力学单拍开销自测（固件侧最长窗口 5s，期间控制循环\n心跳监督豁免）。注意：该命令不检查载荷长度，发出即产生一次真实测量。': 'Trigger a firmware self-test of '
                                                                            'the per-cycle '
                                                                            'kinematics/dynamics cost '
                                                                            '(firmware-side window up to 5s; '
                                                                            'control-loop\n'
                                                                            'heartbeat supervision is waived '
                                                                            'during it). Note: this command '
                                                                            'does not check payload length, '
                                                                            'sending it takes a real '
                                                                            'measurement.',
 '链路与运行计数': 'Link and runtime counters',
 'KIN_BENCH 原文（含逐项计时与 LINK 诊断行）会显示在这里': 'The raw KIN_BENCH output (including per-item timings and the LINK '
                                        'diagnostics line) will appear here',
 'KIN_BENCH 回执原文': 'Raw KIN_BENCH response',
 'CRC/队满/CAN 失败来自固件侧计数器（KIN_BENCH 回执里的 LINK 行）；丢帧是上位机按 seq 差分算的接收侧数字。1.14.4 新增 rq/rpy/rdrop/raa4/cmu 与逐轴 rxs0..6（未收到时显示 —）。': 'CRC/FIFO-full/CAN failures come '
                                                                        'from firmware-side counters (the '
                                                                        'LINK line in the KIN_BENCH '
                                                                        'response); dropped frames are '
                                                                        'host-side receive figures computed '
                                                                        'from seq differences. '
                                                                        '1.14.4 adds rq/rpy/rdrop/raa4/cmu '
                                                                        'and per-axis rxs0..6 (shown as — '
                                                                        'when absent).',
 '固件累计 CRC 坏帧': 'Firmware cumulative CRC bad frames',
 '应答 FIFO 队满丢弃': 'Response FIFO full drops',
 'CAN 发送失败': 'CAN transmit failures',
 '控制拍峰值 (kcycle)': 'Control cycle peak (kcycle)',
 '控制拍超预算次数': 'Control cycles over budget',
 '寄存器请求 rq': 'Register requests rq',
 '合法回执 rpy': 'Valid replies rpy',
 '结构拒收 rdrop': 'Structure rejects rdrop',
 '4B 0xAA 应答 raa4': '4B 0xAA save ACKs raa4',
 'CMODE 未回读 cmu': 'CMODE unseen cmu',
 'CMODE MIT 位图': 'CMODE MIT bitmask',
 'CMODE 补写 cmb': 'CMODE rewrites cmb',
 '非 8B 坏帧 rxlen': 'Non-8B frames rxlen',
 '逐轴状态帧 rxs0..6': 'Per-axis status frames rxs0..6',
 '上位机接收侧丢帧': 'Host-side dropped frames',
 '状态帧率 (Hz)': 'Status frame rate (Hz)',
 '固件版本': 'Firmware version',
 '关节数': 'Joint count',
 '上次启动原因': 'Last boot reason',
 '当前故障原因': 'Current fault reason',
 '无': 'None',
 '当前状态': 'Current status',
 '逐轴故障': 'Per-axis faults',
 '本次会话内新出现的故障会按时间记录在这里': 'Faults that newly appear in this session are logged here in time order',
 '事件历史': 'Event history',
 '复制诊断包': 'Copy diagnostics bundle',
 '无故障': 'No faults',
 '故障锁存后运动页面会被禁用；必须清故障或复位才能恢复出力。': 'After a fault latches, motion pages are disabled; you must clear the '
                                  'fault or reset to restore output.',
 '轴': 'Axis',
 '原因': 'Cause',
 '处置': 'Action',
 '模式 {mode} · {enabled} · 整臂持位：{hold}': 'Mode {mode} · {enabled} · Whole-arm hold: {hold}',
 '故障锁存：{axes}': 'Fault latched: {axes}',
 '断轴': 'Joint lost',
 '正常': 'Normal',
 '已使能': 'Enabled',
 '未使能': 'Not enabled',
 '原因不可知（旧固件）': 'Cause unknown (older firmware)',
 '校验镜像': 'Verify image',
 '失能机械臂': 'Disable robot arm',
 '进入 bootloader': 'Enter bootloader',
 '等待 DFU 设备': 'Wait for DFU device',
 '擦写并读回校验': 'Erase, write, and read-back verify',
 '复位回应用': 'Resetting back to application',
 '重新连接控制器': 'Reconnect controller',
 '读不出这份镜像：它既不是合法的 Intel HEX，也不是 .bin。请向供应商索取官方的 .hex': 'Cannot read this image: it is neither valid Intel '
                                                       'HEX nor .bin. Ask the vendor for the official .hex',
 '镜像的起始地址不是 0x08000000：应用只能烧到那里。请确认选的是固件而不是别的固件段': 'The image does not start at 0x08000000: the application '
                                                   'can only be flashed there. Make sure you selected the '
                                                   'firmware, not another firmware section',
 '镜像超出控制器 1 MB 的 Flash：请确认选对了文件': "The image exceeds the controller's 1 MB flash: check that you selected "
                                  'the right file',
 '镜像覆盖了许可证与出厂标定所在的扇区（擦掉不可恢复）：这份镜像不能用，请向供应商索取正确的固件': 'The image covers the sectors holding the license and '
                                                    'factory calibration (erasing them is irreversible): '
                                                    'this image cannot be used, ask the vendor for the '
                                                    'correct firmware',
 '机械臂没有失能，已中止：带着使能进 bootloader 会让电机松开、臂下垂': 'The robot arm is not disabled; aborted: entering the bootloader '
                                            'while enabled lets the motors go slack and the arm droop',
 '控制器没有接受进入 bootloader 的请求（登记被撤销或未执行）：机械臂原样可用，确认已失能后重试': 'The controller did not accept the request to enter '
                                                         'the bootloader (it was withdrawn or not executed): '
                                                         'the robot arm is usable as-is; confirm it is '
                                                         'disabled and retry',
 '进入 bootloader 后没有找到 DFU 设备（0483:DF11）：请检查 USB 线；Windows 上需要 ST 的 WinUSB 驱动': 'No DFU device (0483:DF11) '
                                                                               'found after entering the '
                                                                               'bootloader: check the USB '
                                                                               'cable; on Windows you need '
                                                                               "ST's WinUSB driver",
 '打不开 DFU 设备（权限不足）：板子已经在 bootloader 里，但当前用户没有权限访问它。Linux 上需要一条 udev 规则：SUBSYSTEM=="usb", ATTR{idVendor}=="0483", ATTR{idProduct}=="df11", MODE="0666"': 'Cannot '
                                                                                                                                                        'open '
                                                                                                                                                        'the '
                                                                                                                                                        'DFU '
                                                                                                                                                        'device '
                                                                                                                                                        '(permission '
                                                                                                                                                        'denied): '
                                                                                                                                                        'the '
                                                                                                                                                        'board '
                                                                                                                                                        'is '
                                                                                                                                                        'already '
                                                                                                                                                        'in '
                                                                                                                                                        'the '
                                                                                                                                                        'bootloader, '
                                                                                                                                                        'but '
                                                                                                                                                        'the '
                                                                                                                                                        'current '
                                                                                                                                                        'user '
                                                                                                                                                        'cannot '
                                                                                                                                                        'access '
                                                                                                                                                        'it. '
                                                                                                                                                        'On '
                                                                                                                                                        'Linux '
                                                                                                                                                        'you '
                                                                                                                                                        'need '
                                                                                                                                                        'a '
                                                                                                                                                        'udev '
                                                                                                                                                        'rule: '
                                                                                                                                                        'SUBSYSTEM=="usb", '
                                                                                                                                                        'ATTR{idVendor}=="0483", '
                                                                                                                                                        'ATTR{idProduct}=="df11", '
                                                                                                                                                        'MODE="0666"',
 '这台机器上没有可用的 USB 烧录引擎': 'No usable USB flashing engine on this machine',
 '烧录失败': 'Flash failed',
 '固件已经写入并通过读回校验，但没能重新连上控制器': 'The firmware was written and passed read-back verification, but the controller '
                             'could not be reconnected',
 '升级已取消（若已进入烧录相位，取消不再生效）': 'Upgrade cancelled (cancellation no longer takes effect once the flashing phase '
                           'has started)',
 '机械臂未连接：请先在顶栏连接设备': 'Robot arm not connected: connect the device in the top bar first',
 '这台机器上没有可用的 USB 烧录引擎：{detail}（需要 pyusb 与 libusb；Windows 上还要装 ST 的 WinUSB 驱动）': 'No usable USB flashing '
                                                                                'engine on this machine: '
                                                                                '{detail} (requires pyusb '
                                                                                'and libusb; on Windows you '
                                                                                "also need ST's WinUSB "
                                                                                'driver)',
 '升级失败': 'Upgrade failed',
 '固件升级（USB DFU）': 'Firmware upgrade (USB DFU)',
 '选择固件文件': 'Select firmware file',
 '镜像文件': 'Image file',
 '镜像摘要': 'Image summary',
 '我确定机械臂在安全状态下，且升级期间不再控制它': 'I confirm the robot arm is in a safe state and I will not control it during the '
                            'upgrade',
 '开始之前必须确认': 'Required before starting',
 '开始升级': 'Start upgrade',
 '取消升级': 'Cancel upgrade',
 '重置': 'Reset',
 '升级进度': 'Upgrade progress',
 '结果': 'Result',
 '选择固件镜像': 'Select firmware image',
 '固件镜像 (*.hex *.bin);;所有文件 (*)': 'Firmware image (*.hex *.bin);;All files (*)',
 '未找到 libusb 后端': 'libusb backend not found',
 '设备已被尽量擦回空白，可以直接重试；若反复失败需要 SWD 探针救机': 'The device has been erased back to blank as far as possible; you can '
                                       'retry directly. If it keeps failing, an SWD probe is needed to '
                                       'recover it',
 '请重试': 'Retry',
 '烧录失败：{message}。{tail}': 'Flash failed: {message}. {tail}',
 '界面没有响应重连请求': 'The interface did not respond to the reconnect request',
 '没有重连结果': 'No reconnect result',
 '版本': 'Version',
 '大小': 'Size',
 '地址范围': 'Address range',
 '格式': 'Format',
 '空洞': 'Gaps',
 '[INFO] 镜像已校验: {name} · {size} B · 版本 {version} · sha256 {sha}': '[INFO] Image verified: {name} · {size} B '
                                                                  '· version {version} · sha256 {sha}',
 '{n} 段（按 0xFF 填充）': '{n} segments (padded with 0xFF)',
 '这次不会再失能一次 —— 应用早已停下，电机保持松开；烧录完成后板子会复位回应用态': 'The arm will not be disabled again — the application has '
                                              'already stopped and the motors stay released; after flashing '
                                              'the board resets back to the application',
 '升级会先让机械臂失能 —— 中途电机会松开，有重力负载就会下垂': 'The upgrade first disables the robot arm — the motors release partway '
                                    'through, so the arm droops under gravity load',
 '• {disarm}\n• 升级期间无法急停 —— 设备在 bootloader 里，应用已停摆\n• 许可证与出厂标定所在的扇区不会被触碰；镜像若覆盖该区会被直接拒绝': '• {disarm}\n'
                                                                                         '• No emergency '
                                                                                         'stop during the '
                                                                                         'upgrade — the '
                                                                                         'device is in the '
                                                                                         'bootloader and the '
                                                                                         'application is '
                                                                                         'stopped\n'
                                                                                         '• The sectors '
                                                                                         'holding the '
                                                                                         'license and '
                                                                                         'factory '
                                                                                         'calibration are '
                                                                                         'never touched; an '
                                                                                         'image that covers '
                                                                                         'them is rejected '
                                                                                         'outright',
 '升级进行中': 'Upgrade in progress',
 '内部错误：SDK 未接入': 'Internal error: SDK not attached',
 '烧录引擎不可用 —— 需要 pyusb 与 libusb；Windows 上还要装 ST 的 WinUSB 驱动': 'Flashing engine unavailable — requires pyusb '
                                                             "and libusb; on Windows you also need ST's "
                                                             'WinUSB driver',
 '请先选择并校验一份固件镜像': 'Select and verify a firmware image first',
 '请先连接控制器；若板子停在 bootloader 里，等它被检测到后可直接烧录': 'Connect the controller first; if the board is in the '
                                            'bootloader, you can flash directly once it is detected',
 '请先确认机械臂处于安全状态': 'Confirm the robot arm is in a safe state first',
 '准备…': 'Preparing…',
 '[INFO] 固件升级开始: {name} ({size} B) · {route}': '[INFO] Firmware upgrade started: {name} ({size} B) · {route}',
 '升级进行中 · {phase}': 'Upgrade in progress · {phase}',
 '升级完成，设备已回到应用态并通过读回校验。': 'Upgrade complete; the device is back in the application and passed read-back '
                          'verification.',
 '板子停在 bootloader 里：应用没有在跑，机械臂此刻没有力矩。\n\n升级期间无法控制机械臂，也无法软件急停。烧录完成后会自动复位回应用态。\n\n继续吗？': 'The board is in the '
                                                                                       'bootloader: the '
                                                                                       'application is not '
                                                                                       'running and the '
                                                                                       'robot arm has no '
                                                                                       'torque right now.\n'
                                                                                       '\n'
                                                                                       'During the upgrade '
                                                                                       'you cannot control '
                                                                                       'the robot arm or '
                                                                                       'trigger a software '
                                                                                       'emergency stop. '
                                                                                       'After flashing it '
                                                                                       'resets back to the '
                                                                                       'application '
                                                                                       'automatically.\n'
                                                                                       '\n'
                                                                                       'Continue?',
 '升级会先让机械臂失能 —— 电机会松开，有重力负载的机械臂会下垂。\n\n升级期间无法控制机械臂，也无法软件急停。请确认手臂已放稳或有支撑。\n\n继续吗？': 'The upgrade first '
                                                                                   'disables the robot arm — '
                                                                                   'the motors release and '
                                                                                   'an arm under gravity '
                                                                                   'load will droop.\n'
                                                                                   '\n'
                                                                                   'During the upgrade you '
                                                                                   'cannot control the robot '
                                                                                   'arm or trigger a '
                                                                                   'software emergency stop. '
                                                                                   'Make sure the arm is '
                                                                                   'resting securely or is '
                                                                                   'supported.\n'
                                                                                   '\n'
                                                                                   'Continue?',
 '未识别（{note}）': 'Unrecognized ({note})',
 '引擎状态读取失败': 'Failed to read engine status',
 '升级中': 'Upgrading',
 '烧录引擎：检查中…': 'Flashing engine: checking…',
 '升级进行中 —— 控制器在 bootloader 里，升级结束前界面连不上它，这是正常的。': 'Upgrade in progress — the controller is in the '
                                                  'bootloader; the interface cannot connect to it until the '
                                                  'upgrade finishes, which is normal.',
 '检测到控制器停在 bootloader（DFU）里：它不在应用态，所以顶栏连不上它 —— 这不是没插线。点下面的「烧录并复位回应用」把它写回来。': 'The controller is detected in '
                                                                             'the bootloader (DFU): it is '
                                                                             'not in the application, so the '
                                                                             'top bar cannot connect to it — '
                                                                             'this does not mean the cable '
                                                                             'is unplugged. Click “Flash and '
                                                                             'reset to application” below to '
                                                                             'write it back.',
 '烧录并复位回应用': 'Flash and reset to application',
 '请先连接控制器，或把板子置于 DFU 状态。': 'Connect the controller first, or put the board into DFU mode.',
 '请先勾选安全确认。': 'Tick the safety confirmation first.',
 '正在取消…': 'Cancelling…',
 '[WARN] 已请求取消升级（烧录相位内不生效）': '[WARN] Upgrade cancellation requested (no effect during the flashing phase)',
 '[OK] 固件升级完成 · 设备版本 {version}': '[OK] Firmware upgrade complete · device version {version}',
 '[ERR] 固件升级失败({reason}): {message}': '[ERR] Firmware upgrade failed ({reason}): {message}',
 ' 设备现在报告的版本：{version}': ' Version reported by the device now: {version}',
 '升级失败：{detail}': 'Upgrade failed: {detail}',
 '开始固件升级': 'Start firmware upgrade',
 '读不出文件: {err}': 'Cannot read file: {err}',
 '文件 {size} B 超过 {limit} B 上限': 'File {size} B exceeds the {limit} B limit',
 '烧录引擎可用：{label}': 'Flashing engine available: {label}',
 '烧录引擎不可用：{label}（需要 pyusb 与 libusb；Windows 上还要装 ST 的 WinUSB 驱动）': 'Flashing engine unavailable: {label} '
                                                                   '(requires pyusb and libusb; on Windows '
                                                                   "you also need ST's WinUSB driver)",
 '\n找到的控制器位于 USB {loc}，请确认这就是你要烧录的控制器。': '\n'
                                         'The controller found is on USB {loc}; confirm this is the '
                                         'controller you want to flash.',
 '未识别': 'Unidentified',
 '[WARN] 枚举 USB 设备失败: {detail}': '[WARN] USB device enumeration failed: {detail}',
 '当前固件：{fw} · 端口：{port}': 'Current firmware: {fw} · Port: {port}',
 '未连接控制器 —— 连上之后才能升级。若板子停在 DFU 里，这里会单独提示。': 'Controller not connected — connect it before upgrading. If the '
                                            'board is in DFU, a separate notice appears here.',
 '从 bootloader 起跑': 'Starting from bootloader',
 '从应用态起跑': 'Starting from application',
 '校验': 'Verify',
 '擦除': 'Erase',
 '内核枚举到的 CAN 接口；也可以手动输入未列出的名字': 'CAN interfaces enumerated by the kernel; you can also type a name that is '
                                'not listed',
 '重新枚举 /sys/class/net 里的 CAN 接口': 'Re-enumerate CAN interfaces in /sys/class/net',
 '0 = 自动探测；非 0 时作为状态帧的 master ID': '0 = auto-detect; non-zero sets the master ID for status frames',
 '可选：标定 JSON（留空则用上面的模板/出厂标定）': 'Optional: calibration JSON (leave blank to use the template above / factory '
                               'calibration)',
 '浏览…': 'Browse…',
 '连接与身份（更改通道 / CAN ID / MST ID 后需断开重连）': 'Connection and identity (disconnect and reconnect after changing '
                                         'channel / CAN ID / MST ID)',
 '使能': 'Enable',
 '张开': 'Open',
 '闭合': 'Close',
 '抓取': 'Grasp',
 '停止 / 释放': 'Stop / Release',
 '旁路发零力矩帧；若有动作在途，再失能电机以中止它（否则保力循环下一帧\n就会把力矩写回来），并丢弃排队中的动作。不代替机械臂急停。': 'Send a zero-torque frame on the '
                                                                      'bypass; if a motion is underway, also '
                                                                      'disable the motor to abort it '
                                                                      '(otherwise the force-hold loop will\n'
                                                                      'write the torque back on the next '
                                                                      'frame), and discard queued motions. '
                                                                      "Does not replace the robot arm's "
                                                                      'emergency stop.',
 '刷新状态': 'Refresh Status',
 '动作': 'Action',
 '遥测（10Hz 轮询）': 'Telemetry (10 Hz polling)',
 '读取标定': 'Read calibration',
 '加载标定…': 'Load Calibration…',
 '保存标定…': 'Save Calibration…',
 '写零（不可逆）': 'Write Zero (irreversible)',
 '把当前编码器角写为电机零位，写入电机 Flash。不可逆。': 'Write the current encoder angle as the motor zero position to motor '
                                  'flash. Irreversible.',
 '标定': 'Calibration',
 '⚠ 夹爪与机械臂共用现场空间：抓取前确认手指路径上没有人。「停止 / 释放」会发零力矩帧并中止在途动作，但不是机械臂急停。': '⚠ The gripper shares workspace with the '
                                                                  'robot arm: make sure no one is in the '
                                                                  'finger path before grasping. "Stop / '
                                                                  'Release" sends a zero-torque frame and '
                                                                  'aborts in-flight motion, but it is not '
                                                                  "the robot arm's emergency stop.",
 '标定决定行程与开合方向；未标定时 SDK 拒绝一切运动。写零会改写电机 Flash，臂/手指需支撑好。': 'Calibration determines travel and open/close '
                                                        'direction; the SDK rejects all motion when '
                                                        'uncalibrated. Writing zero rewrites motor flash, so '
                                                        'the arm/fingers must be supported.',
 '选择标定文件': 'Select Calibration File',
 'JSON (*.json);;全部 (*)': 'JSON (*.json);;All (*)',
 '加载标定文件': 'Load Calibration File',
 '保存标定文件': 'Save Calibration File',
 '通道 {channel} · CAN 0x{can_id:02X} · MST {mst} · 方向 {mount} · 行程 {travel:.1f} mm · {state}': 'Channel '
                                                                                              '{channel} · '
                                                                                              'CAN '
                                                                                              '0x{can_id:02X} '
                                                                                              '· MST {mst} · '
                                                                                              'Direction '
                                                                                              '{mount} · '
                                                                                              'Travel '
                                                                                              '{travel:.1f} '
                                                                                              'mm · {state}',
 '出厂（正装）': 'Factory',
 '正装模板': 'Standard',
 '反装模板': 'Reverse',
 '通道': 'Channel',
 '安装': 'Mount',
 '标定文件': 'Calibration File',
 '抓取力 (N)': 'Grip Force (N)',
 '保持 (s)': 'Hold (s)',
 '位置 (mm)': 'Position (mm)',
 '夹持力 (N)': 'Clamping Force (N)',
 '力矩 (Nm)': 'Torque (Nm)',
 '温度 mos/coil (°C)': 'Temperature mos/coil (°C)',
 '错误码': 'Error Code',
 '新鲜度': 'Freshness',
 '[WARN] 夹爪未连接': '[WARN] Gripper not connected',
 '确认写零': 'Confirm Write Zero',
 '写零会把当前编码器角写为电机零位并写入电机 Flash，不可逆。\n标定行程保持不变。确认继续？': 'Writing zero sets the current encoder angle as the '
                                                     'motor zero position and writes it to motor flash. '
                                                     'Irreversible.\n'
                                                     'Calibration travel stays unchanged. Continue?',
 '● 已连接': '● Connected',
 '● 未连接': '● Not connected',
 '● 不可用 — {why}': '● Unavailable — {why}',
 '失能': 'Disable',
 '[ERR] 夹爪连接失败: {err}': '[ERR] Gripper connection failed: {err}',
 '夹爪连接失败': 'Gripper Connection Failed',
 '[WARN] 夹爪停止: ': '[WARN] Gripper stop: ',
 '[ERR] 夹爪停止未完整生效: ': '[ERR] Gripper stop did not fully take effect: ',
 '未标定': 'Uncalibrated',
 '已标定': 'Calibrated',
 '新帧': 'New frame',
 '缓存': 'Cached',
 '关节控制 / 软限位 (kp,kd,tau_max,q_min,q_max)': 'Joint control / soft limits (kp,kd,tau_max,q_min,q_max)',
 '摩擦 v1 / 积分 / 限位墙': 'Friction v1 / integral / limit walls',
 '动力学缩放 (gs / is)': 'Dynamics scaling (gs / is)',
 '摩擦 v2 (friction_model=1 时生效)': 'Friction v2 (active when friction_model=1)',
 '0x26 item {item} (7 关节整组)': '0x26 item {item} (all 7 joints as a group)',
 "<h3>参数逐项详解</h3><span style='color:#666;'>内容与参数页悬停提示同源 (param_catalog role/hint/detail); 点分组标题收起/展开。</span>": '<h3>Parameter-by-Parameter '
                                                                                                               'Details</h3><span '
                                                                                                               "style='color:#666;'>Content "
                                                                                                               'is '
                                                                                                               'the '
                                                                                                               'same '
                                                                                                               'as '
                                                                                                               'the '
                                                                                                               'parameter '
                                                                                                               'page '
                                                                                                               'hover '
                                                                                                               'hints '
                                                                                                               '(param_catalog '
                                                                                                               'role/hint/detail); '
                                                                                                               'click '
                                                                                                               'a '
                                                                                                               'group '
                                                                                                               'heading '
                                                                                                               'to '
                                                                                                               'collapse/expand.</span>',
 '全局标量 (fric_db/wall_margin/friction_slew/payload_mass/payload_com/gravity/friction_model/fric_v2_eps)': 'Global '
                                                                                                         'scalars',
 'ff_mask 使能位': 'ff_mask enable bits',
 '范围 {range} · 写口 {write}': 'Range {range} · write port {write}',
 '0x22 (kp/kd/tau_max 成组)': '0x22 (kp/kd/tau_max as a group)',
 '0x23 (q_min/q_max 成组)': '0x23 (q_min/q_max as a group)',
 '范围 {range}': 'Range {range}',
 'ff_mask 位 bit{bit} = 0x{mask:02X}': 'ff_mask flag bit{bit} = 0x{mask:02X}',
 '{name} 位': '{name} bit',
 '(自定义)': '(Custom)',
 '正装': 'Upright',
 '倒装': 'Inverted',
 '侧装 +x': 'Side-mount +x',
 '侧装 -x': 'Side-mount -x',
 '侧装 +y': 'Side-mount +y',
 '侧装 -y': 'Side-mount -y',
 '未连接 — 连接后可用': 'Not connected — available after connecting',
 '自定义': 'Custom',
 '不选预设，直接用下面的 base_rpy 或 gravity 向量': "Don't pick a preset; use the base_rpy or gravity vector below "
                                      'directly',
 '① 选择安装方向': '① Select Mounting Orientation',
 '读当前': 'Read Current',
 '读 0x2C item6 三轴 —— 这是本页所有下发的前置（未读不许写）': 'Read the three axes of 0x2C item6 — this is a prerequisite for '
                                          'every write on this page (no write without a read)',
 '下发（须失能）': 'Apply (requires disable)',
 '写 0x28 item6 sub0/1/2。须先失能：改 gravity 会让重力前馈当拍阶跃，\n且三条非原子（中途经过模长 13.87 的中间态）。本页不会替你失能。': 'Writes 0x28 item6 '
                                                                                          'sub0/1/2. Disable '
                                                                                          'first: changing '
                                                                                          'gravity makes the '
                                                                                          'gravity '
                                                                                          'feedforward step '
                                                                                          'in one sample,\n'
                                                                                          'and the three '
                                                                                          'writes are not '
                                                                                          'atomic (passing '
                                                                                          'through an '
                                                                                          'intermediate '
                                                                                          'state with '
                                                                                          'magnitude 13.87). '
                                                                                          'This page will '
                                                                                          'not disable the '
                                                                                          'arm for you.',
 '固化到 Flash': 'Persist to Flash',
 '写 0x25 保存当前 RAM 参数到 flash（同样须失能）': 'Write 0x25 to save the current RAM parameters to flash (also requires '
                                     'disable)',
 '③ 读 / 下发 / 固化': '③ Read / Apply / Persist',
 '已拒绝 — 请先 [读当前]': 'Rejected — please [Read Current] first',
 '已拒绝 — 须先失能': 'Rejected — disable required first',
 '执行中：{what} …': 'Running: {what} …',
 '已读取设备当前装向（{name}）': "Read the device's current mounting orientation ({name})",
 '读回差异 {dmax:.2e} {ok_rb}；|g|={mag:.4f} {ok_mag}；{gq}': 'Read-back diff {dmax:.2e} {ok_rb}; |g|={mag:.4f} '
                                                        '{ok_mag}; {gq}',
 '写入 gravity = ({x:+.2f}, {y:+.2f}, {z:+.2f}) m/s²': 'Writing gravity = ({x:+.2f}, {y:+.2f}, {z:+.2f}) m/s²',
 '按钮上写的就是将下发的 base 系重力向量 —— 别去猜「侧装 +y」是哪一边。不确定就用 base_rpy 推导，或在 pylitearm 侧 set_installation/get_installation 取同一组值。': 'The '
                                                                                                                       'button '
                                                                                                                       'label '
                                                                                                                       'is '
                                                                                                                       'exactly '
                                                                                                                       'the '
                                                                                                                       'base-frame '
                                                                                                                       'gravity '
                                                                                                                       'vector '
                                                                                                                       'that '
                                                                                                                       'will '
                                                                                                                       'be '
                                                                                                                       'sent '
                                                                                                                       '— '
                                                                                                                       "don't "
                                                                                                                       'guess '
                                                                                                                       'which '
                                                                                                                       'side '
                                                                                                                       '"Side-mount '
                                                                                                                       '+y" '
                                                                                                                       'is. '
                                                                                                                       'If '
                                                                                                                       'unsure, '
                                                                                                                       'derive '
                                                                                                                       'it '
                                                                                                                       'from '
                                                                                                                       'base_rpy, '
                                                                                                                       'or '
                                                                                                                       'read '
                                                                                                                       'the '
                                                                                                                       'same '
                                                                                                                       'values '
                                                                                                                       'via '
                                                                                                                       'set_installation/get_installation '
                                                                                                                       'on '
                                                                                                                       'the '
                                                                                                                       'pylitearm '
                                                                                                                       'side.',
 '② 安装姿态与向量（': '② Mounting orientation and vector (',
 '设备当前：—': 'Device current: —',
 '设备当前：({x:+.4f}, {y:+.4f}, {z:+.4f}) = {name}   |g|={mag:.4f}': 'Device current: ({x:+.4f}, {y:+.4f}, '
                                                                 '{z:+.4f}) = {name}   |g|={mag:.4f}',
 '已连接 — 尚未读取设备当前装向，请先 [读当前]；在此之前禁下发': 'Connected — device mounting orientation not read yet; please [Read '
                                      'Current] first; writes are blocked until then',
 '离线，忽略操作': 'Offline, action ignored',
 '忙：前一条操作仍在执行，已忽略 {what}': 'Busy: previous operation still running; ignored {what}',
 '忙：运动/控制命令在途（MainWindow），已忽略本页操作': "Busy: motion/control command in flight (MainWindow); this page's action "
                                    'was ignored',
 '请先读取设备参数': 'Please read the device parameters first',
 '{what}\n\n尚未成功 [读当前]，此时下发等于把控件里的默认值盲写进设备。\n请先点 [读当前]。': '{what}\n'
                                                          '\n'
                                                          '[Read Current] has not succeeded yet; applying '
                                                          'now would blindly write the widget defaults into '
                                                          'the device.\n'
                                                          'Please click [Read Current] first.',
 '臂处于使能态': 'The arm is enabled',
 '状态未知（尚未收到状态帧）—— 状态没到手不等于安全': 'Status unknown (no status frame received yet) — not having status does not '
                               'mean safe',
 '须先失能': 'Disable required first',
 '{what}\n\n{reason}。\n\n改 gravity 会让重力前馈当拍阶跃（正装↔侧装 |Δg|=13.87 m/s²，J2/J3 上几十 Nm），且三条分量下发非原子（中途模长 13.87、方向偏 45°）。\n请先到 [整机] 页失能 —— 本页不会替你失能（那会让你失去保持力矩）。': '{what}\n'
                                                                                                                                                           '\n'
                                                                                                                                                           '{reason}.\n'
                                                                                                                                                           '\n'
                                                                                                                                                           'Changing '
                                                                                                                                                           'gravity '
                                                                                                                                                           'makes '
                                                                                                                                                           'the '
                                                                                                                                                           'gravity '
                                                                                                                                                           'feedforward '
                                                                                                                                                           'step '
                                                                                                                                                           'in '
                                                                                                                                                           'one '
                                                                                                                                                           'sample '
                                                                                                                                                           '(upright↔side-mount '
                                                                                                                                                           '|Δg|=13.87 '
                                                                                                                                                           'm/s², '
                                                                                                                                                           'tens '
                                                                                                                                                           'of '
                                                                                                                                                           'Nm '
                                                                                                                                                           'on '
                                                                                                                                                           'J2/J3), '
                                                                                                                                                           'and '
                                                                                                                                                           'the '
                                                                                                                                                           'three '
                                                                                                                                                           'component '
                                                                                                                                                           'writes '
                                                                                                                                                           'are '
                                                                                                                                                           'not '
                                                                                                                                                           'atomic '
                                                                                                                                                           '(intermediate '
                                                                                                                                                           'magnitude '
                                                                                                                                                           '13.87, '
                                                                                                                                                           'direction '
                                                                                                                                                           'off '
                                                                                                                                                           'by '
                                                                                                                                                           '45°).\n'
                                                                                                                                                           'Please '
                                                                                                                                                           'disable '
                                                                                                                                                           'on '
                                                                                                                                                           'the '
                                                                                                                                                           '[Whole '
                                                                                                                                                           'Arm] '
                                                                                                                                                           'page '
                                                                                                                                                           'first '
                                                                                                                                                           '— '
                                                                                                                                                           'this '
                                                                                                                                                           'page '
                                                                                                                                                           'will '
                                                                                                                                                           'not '
                                                                                                                                                           'disable '
                                                                                                                                                           'the '
                                                                                                                                                           'arm '
                                                                                                                                                           'for '
                                                                                                                                                           'you '
                                                                                                                                                           '(that '
                                                                                                                                                           'would '
                                                                                                                                                           'make '
                                                                                                                                                           'you '
                                                                                                                                                           'lose '
                                                                                                                                                           'holding '
                                                                                                                                                           'torque).',
 '安装方向[{what}]': 'Mounting orientation [{what}]',
 '未执行': 'Not executed',
 '失败：{err}': 'Failed: {err}',
 '读回失败 — 固件不支持 0x2C item6？（需 ≥1.5.x）': "Read-back failed — firmware doesn't support 0x2C item6? (requires "
                                       '≥1.5.x)',
 '已取消 — |g| 偏离未确认': 'Cancelled — |g| deviation not confirmed',
 '下发安装方向': 'Apply Mounting Orientation',
 '下发失败：{detail}': 'Apply failed: {detail}',
 '下发后回读失败 —— 不能确认已生效': 'Read-back after apply failed — cannot confirm it took effect',
 'G(q)：未取到当前姿态，跳过': 'G(q): current pose unavailable, skipped',
 '已固化到 Flash（掉电保持）': 'Persisted to flash (survives power-off)',
 '固化失败：固件拒绝（须失能；0x04=需先 disable）': 'Persist failed: firmware rejected (disable required; 0x04=must disable '
                                   'first)',
 ')，与固件 kin.c 同式。改 rpy 会自动重算向量；直接改向量则 rpy 标为「(自定义)」（反向不唯一，不做反解）。': '), same formula as firmware kin.c. '
                                                                   'Changing rpy automatically recomputes '
                                                                   'the vector; if you edit the vector '
                                                                   'directly, rpy is marked "(Custom)" (the '
                                                                   'inverse is not unique, so no reverse '
                                                                   'solve is done).',
 '离线 — 断开或 500ms 无状态帧；重连后自动恢复': 'Offline — disconnected or no status frame for 500 ms; recovers '
                                'automatically on reconnect',
 '⚠ 臂处于使能态 —— 下发需先到 [整机] 页失能（本页不会替你失能）': '⚠ The arm is enabled — to apply, first disable on the [Whole Arm] '
                                         'page (this page will not disable the arm for you)',
 '|g| 偏离 9.81': '|g| deviates from 9.81',
 '当前 |g| = {mag:.4f} m/s²，偏离 9.81 超过 {pct:.0%}。\n\n常见成因：只改了一个分量（例如正装→侧装时 z 没清零 → ({x:+.2f},{y:+.2f},{z:+.2f}) 模长 13.87 = 1.41×g）。\n确认这是有意为之？': 'Current '
                                                                                                                                               '|g| '
                                                                                                                                               '= '
                                                                                                                                               '{mag:.4f} '
                                                                                                                                               'm/s², '
                                                                                                                                               'deviating '
                                                                                                                                               'from '
                                                                                                                                               '9.81 '
                                                                                                                                               'by '
                                                                                                                                               'more '
                                                                                                                                               'than '
                                                                                                                                               '{pct:.0%}.\n'
                                                                                                                                               '\n'
                                                                                                                                               'Common '
                                                                                                                                               'cause: '
                                                                                                                                               'only '
                                                                                                                                               'one '
                                                                                                                                               'component '
                                                                                                                                               'was '
                                                                                                                                               'changed '
                                                                                                                                               '(e.g. '
                                                                                                                                               'upright→side-mount '
                                                                                                                                               'without '
                                                                                                                                               'zeroing '
                                                                                                                                               'z '
                                                                                                                                               '→ '
                                                                                                                                               '({x:+.2f},{y:+.2f},{z:+.2f}) '
                                                                                                                                               'has '
                                                                                                                                               'magnitude '
                                                                                                                                               '13.87 '
                                                                                                                                               '= '
                                                                                                                                               '1.41×g).\n'
                                                                                                                                               'Confirm '
                                                                                                                                               'this '
                                                                                                                                               'is '
                                                                                                                                               'intentional?',
 '[ERR] 安装方向[{what}] 失败：{err}': '[ERR] Mounting orientation [{what}] failed: {err}',
 '固化到 Flash（0x25）': 'Persist to Flash (0x25)',
 '[ERR] 0x25 PARAM_SAVE 被拒': '[ERR] 0x25 PARAM_SAVE rejected',
 '⚠ 偏离 9.81 超 {pct:.0%}': '⚠ Deviation from 9.81 over {pct:.0%}',
 '[ERR] gravity[{sub}] 被拒：{err}': '[ERR] gravity[{sub}] rejected: {err}',
 '❌ 与写入不一致': '❌ Does not match written value',
 '[ERR] 下发后自检未过：{status}': '[ERR] Post-apply self-check failed: {status}',
 '变了': 'Changed',
 '未变': 'Unchanged',
 '符合预期': 'As expected',
 '⚠ 与预期不符': '⚠ Does not match expectation',
 '分量{sub}({err})': 'Component {sub} ({err})',
 '下发 movej': 'Movej',
 '就绪姿态': 'Ready Pose',
 '就绪姿态（movej）': 'Ready pose (movej)',
 '把机械臂 movej 到就绪姿态 [0, 0.5, 0, -1, 0, 0.6, 0]（按轴数裁剪/补 0）。\n仍走运动解锁与 Δq 确认；与关节页的「就绪姿态」是同一个动作。': 'Move the arm with movej to the ready pose [0, 0.5, 0, -1, 0, 0.6, 0] '
                                                                                '(trimmed/padded with 0 per joint count).\n'
                                                                                'Still goes through motion unlock and Δq '
                                                                                'confirmation; same action as "Ready Pose" on '
                                                                                'the joint page.',
 '[WARN] 拒绝就绪姿态 — 还没识别到关节数': '[WARN] Ready pose refused — joint count is not known yet',
 '[INFO] 就绪姿态：movej 目标 {q}': '[INFO] Ready pose: movej target {q}',
 '把目标填成就绪姿态 [0, 0.5, 0, -1, 0, 0.6, 0]（按轴数裁剪/补 0）\n并立即下发 movej。仍走运动解锁与 Δq 确认。': 'Fill the target with the '
                                                                                'ready pose [0, 0.5, 0, -1, '
                                                                                '0, 0.6, 0] (trimmed/padded '
                                                                                'with 0 per joint count)\n'
                                                                                'and send movej immediately. '
                                                                                'Still goes through motion '
                                                                                'unlock and Δq confirmation.',
 '接管在途运动': 'Take over motion',
 '勾选后直接写一条 movej 旁路帧：固件会作废在途的笛卡尔规划（点动/直线），\n不必等它走完。\n⚠ 若在途的是另一条 movej，SDK 要等原目标超时/到位才返回；\n接管帧本身已经发出，固件会改走新目标。': 'When '
                                                                                                                'checked, '
                                                                                                                'sends '
                                                                                                                'a '
                                                                                                                'movej '
                                                                                                                'bypass '
                                                                                                                'frame '
                                                                                                                'directly: '
                                                                                                                'firmware '
                                                                                                                'discards '
                                                                                                                'the '
                                                                                                                'in-flight '
                                                                                                                'Cartesian '
                                                                                                                'plan '
                                                                                                                '(jog/linear),\n'
                                                                                                                'no '
                                                                                                                'need '
                                                                                                                'to '
                                                                                                                'wait '
                                                                                                                'for '
                                                                                                                'it '
                                                                                                                'to '
                                                                                                                'finish.\n'
                                                                                                                '⚠ '
                                                                                                                'If '
                                                                                                                'the '
                                                                                                                'in-flight '
                                                                                                                'motion '
                                                                                                                'is '
                                                                                                                'another '
                                                                                                                'movej, '
                                                                                                                'the '
                                                                                                                'SDK '
                                                                                                                'still '
                                                                                                                'waits '
                                                                                                                'for '
                                                                                                                'the '
                                                                                                                'original '
                                                                                                                'target '
                                                                                                                'to '
                                                                                                                'time '
                                                                                                                'out '
                                                                                                                'or '
                                                                                                                'be '
                                                                                                                'reached '
                                                                                                                'before '
                                                                                                                'returning;\n'
                                                                                                                'the '
                                                                                                                'takeover '
                                                                                                                'frame '
                                                                                                                'itself '
                                                                                                                'has '
                                                                                                                'already '
                                                                                                                'been '
                                                                                                                'sent, '
                                                                                                                'and '
                                                                                                                'firmware '
                                                                                                                'switches '
                                                                                                                'to '
                                                                                                                'the '
                                                                                                                'new '
                                                                                                                'target.',
 'move_j —— 关节轨迹（绝对角 rad，固件 S 曲线自完成 + 到位静止保持）': 'move_j — joint trajectory (absolute angle rad, firmware '
                                                'S-curve completes on its own + holds at target)',
 '带 tau_ff 前馈': 'With tau_ff feedforward',
 '单发 move_js': 'Send move_js Once',
 'move_js —— 连续伺服透传（单发）': 'move_js — continuous servo passthrough (single shot)',
 '下发 move_mit 单帧': 'Send MIT',
 'move_mit —— 单关节 MIT 透传（单帧，无保活）': 'move_mit — single-joint MIT passthrough (single frame, no keepalive)',
 '下发整臂 MIT 单帧': 'Send all',
 'move_mit_all —— 整臂 MIT 透传（单帧）': 'move_mit_all — whole-arm MIT passthrough (single frame)',
 '⚠ 固件 0.1s 看门狗：连续伺服须以 ≥10Hz 重发，否则 0.1s 后掉 fail-soft 持位。本页只做单发。': '⚠ Firmware 0.1 s watchdog: continuous '
                                                                  'servo must be resent at ≥10 Hz, otherwise '
                                                                  'it drops to fail-soft hold after 0.1 s. '
                                                                  'This page only sends single shots.',
 'kp/kd 对全部关节统一；要逐关节不同请用单关节 move_mit。': 'kp/kd are uniform across all joints; for per-joint values use '
                                        'single-joint move_mit.',
 'kp(统一)': 'kp (all)',
 'kd(统一)': 'kd (all)',
 '时间': 'Time',
 '级别': 'Level',
 '类别': 'Category',
 '内容': 'Content',
 '文本 / 事件名 / 字段…': 'Text / event name / field…',
 '刷新历史': 'Refresh History',
 '导出 JSONL…': 'Export JSONL…',
 '全部': 'All',
 '最低级别': 'Minimum level',
 '显示 {shown} / 共 {total} 条 · 文件 {path}': 'Showing {shown} / {total} entries · file {path}',
 '导出筛选后的日志': 'Export filtered log',
 'JSON Lines (*.jsonl);;全部 (*)': 'JSON Lines (*.jsonl);;All files (*)',
 '导出完成': 'Export complete',
 '已写出 {n} 条 → {path}': 'Wrote {n} entries → {path}',
 '导出日志': 'Export log',
 '当前筛选结果为空。': 'No entries match the current filter.',
 '导出失败': 'Export failed',
 '固件 CMD_HOME 0x2A：各轴低速(固件写死 0.10)回 URDF 零位。\n与 movej(0) 同一条路径，只是速度更低。需先使能。': 'Firmware CMD_HOME 0x2A: every '
                                                                              'axis returns to the URDF zero '
                                                                              'at low speed (firmware '
                                                                              'hard-codes 0.10).\n'
                                                                              'Same path as movej(0), just '
                                                                              'slower. Requires enable '
                                                                              'first.',
 '臂级控制': 'Arm-level control',
 '应用': 'Apply',
 'park（静止保持用全刚度）': 'park (full stiffness for stationary hold)',
 '全局速度（0..100%）': 'Global speed (0..100%)',
 '读取状态 GET_STATUS': 'Read status GET_STATUS',
 '链路与启动信息': 'Link and boot info',
 '点 [应用] 后生效：这是所有运动的唯一速度，'
 '实际下发 speed = 本值/100（0..1.0），适用于 movej、两个就绪姿态、'
 'move_p、movel 与点动。0% 不下发运动；固件 1.5.1+ 同时按本值封顶。': 'Takes effect after [Apply]: this is the only speed '
                                                         'control; the speed sent is this value / 100 '
                                                         '(0..1.0), applied to movej, both ready '
                                                         'poses, move_p, movel and jog. 0% sends no '
                                                         'motion; firmware 1.5.1+ also caps at this '
                                                         'value.',
 '固件开机签名里的 IWDG 标注 —— 若为 iwdg-rst 说明上电是看门狗复位，排查完再动臂。': 'IWDG marker in the firmware boot signature — if it '
                                                       'shows iwdg-rst, the last power-up was a watchdog '
                                                       'reset; finish troubleshooting before moving the arm.',
 '速度': 'Speed',
 '⚠ 急停锁存中 —— 仅 [复位 reset] 可退出 EMERGENCY（固件 1.5.0/M3：失能不再解除锁存）': '⚠ Emergency stop latched — only [reset] can '
                                                                'exit EMERGENCY (firmware 1.5.0/M3: disable '
                                                                'no longer clears the latch)',
 '⚠ 检测到故障位（{detail}）—— 建议先 [清故障 clear_faults]，仍不行则 [复位 reset]。{axes}': '⚠ Fault bit detected ({detail}) — '
                                                                       'try [clear_faults] first; if that '
                                                                       'does not help, [reset].{axes}',
 ' 断轴:{axes}': ' Joint lost:{axes}',
 '曲线放大': 'Enlarge plot',
 '逐关节状态（超温黄底 / 异常码或断轴红底）': 'Per-joint status (overtemp = yellow, fault code or joint lost = red)',
 '显示状态表': 'Show status table',
 '刷新当前': 'Refresh current',
 '下发选中行': 'Send row',
 '下发全部': 'Send all',
 '导入…': 'Import…',
 '从 YAML/JSON 导入整套参数（须先 [刷新当前]）': 'Import a full parameter set from YAML/JSON (run [Refresh current] first)',
 '从 HYY 配置导入…': 'Import HYY…',
 '解析 HYY/SE1 控制器辨识出的 DeviceConfig.yaml, 把参数 + 动力学模型\n写进固件 (无需重新编译固件)。\n映射: 摩擦三元组 / 软限位(与 URDF 硬限位取交集) / tau_max / 重力向量\n      + 模型段 (m/com/I/jm)。\n需先 [刷新当前] 建立基线 (未映射字段从基线取)。': 'Parse '
                                                                                                                                                                                 'the '
                                                                                                                                                                                 'DeviceConfig.yaml '
                                                                                                                                                                                 'identified '
                                                                                                                                                                                 'by '
                                                                                                                                                                                 'the '
                                                                                                                                                                                 'HYY/SE1 '
                                                                                                                                                                                 'controller '
                                                                                                                                                                                 'and '
                                                                                                                                                                                 'write '
                                                                                                                                                                                 'the '
                                                                                                                                                                                 'parameters '
                                                                                                                                                                                 '+ '
                                                                                                                                                                                 'dynamics '
                                                                                                                                                                                 'model\n'
                                                                                                                                                                                 'into '
                                                                                                                                                                                 'the '
                                                                                                                                                                                 'firmware '
                                                                                                                                                                                 '(no '
                                                                                                                                                                                 'firmware '
                                                                                                                                                                                 'rebuild '
                                                                                                                                                                                 'needed).\n'
                                                                                                                                                                                 'Mapped: '
                                                                                                                                                                                 'friction '
                                                                                                                                                                                 'triplets '
                                                                                                                                                                                 '/ '
                                                                                                                                                                                 'soft '
                                                                                                                                                                                 'limits '
                                                                                                                                                                                 '(intersected '
                                                                                                                                                                                 'with '
                                                                                                                                                                                 'URDF '
                                                                                                                                                                                 'hard '
                                                                                                                                                                                 'limits) '
                                                                                                                                                                                 '/ '
                                                                                                                                                                                 'tau_max '
                                                                                                                                                                                 '/ '
                                                                                                                                                                                 'gravity '
                                                                                                                                                                                 'vector\n'
                                                                                                                                                                                 '      '
                                                                                                                                                                                 '+ '
                                                                                                                                                                                 'model '
                                                                                                                                                                                 'section '
                                                                                                                                                                                 '(m/com/I/jm).\n'
                                                                                                                                                                                 'Run '
                                                                                                                                                                                 '[Refresh '
                                                                                                                                                                                 'current] '
                                                                                                                                                                                 'first '
                                                                                                                                                                                 'to '
                                                                                                                                                                                 'establish '
                                                                                                                                                                                 'a '
                                                                                                                                                                                 'baseline '
                                                                                                                                                                                 '(unmapped '
                                                                                                                                                                                 'fields '
                                                                                                                                                                                 'come '
                                                                                                                                                                                 'from '
                                                                                                                                                                                 'the '
                                                                                                                                                                                 'baseline).',
 '回退模型': 'Revert model',
 'CMD_REVERT_MODEL (0x37): 只把动力学模型回退到出厂编译期常量,\n不动其它参数、也不动 flash。\n⚠ 需失能; 且 flash 里的导入模型仍在 (重新上电会复活),\n   此后**不要再点固化** —— 那会永久删除它。': 'CMD_REVERT_MODEL '
                                                                                                                                    '(0x37): '
                                                                                                                                    'reverts '
                                                                                                                                    'only '
                                                                                                                                    'the '
                                                                                                                                    'dynamics '
                                                                                                                                    'model '
                                                                                                                                    'to '
                                                                                                                                    'the '
                                                                                                                                    'factory '
                                                                                                                                    'compile-time '
                                                                                                                                    'constants,\n'
                                                                                                                                    'leaves '
                                                                                                                                    'other '
                                                                                                                                    'parameters '
                                                                                                                                    'and '
                                                                                                                                    'flash '
                                                                                                                                    'untouched.\n'
                                                                                                                                    '⚠ '
                                                                                                                                    'Requires '
                                                                                                                                    'disabled '
                                                                                                                                    'state; '
                                                                                                                                    'the '
                                                                                                                                    'imported '
                                                                                                                                    'model '
                                                                                                                                    'in '
                                                                                                                                    'flash '
                                                                                                                                    'remains '
                                                                                                                                    '(it '
                                                                                                                                    'comes '
                                                                                                                                    'back '
                                                                                                                                    'on '
                                                                                                                                    'power '
                                                                                                                                    'cycle),\n'
                                                                                                                                    '   '
                                                                                                                                    'so '
                                                                                                                                    '**do '
                                                                                                                                    'not '
                                                                                                                                    'press '
                                                                                                                                    'persist '
                                                                                                                                    'again** '
                                                                                                                                    'afterwards '
                                                                                                                                    '— '
                                                                                                                                    'that '
                                                                                                                                    'permanently '
                                                                                                                                    'deletes '
                                                                                                                                    'it.',
 '导出当前': 'Export',
 '固化 Flash…': 'Persist…',
 '恢复出厂…': 'Factory reset…',
 '固件 PARAM_RESET (0x36)：恢复出厂默认 + 失效 flash。\n固件要求失能态（擦写窗口 CPU 停顿），enable 态会回 ERR 0x04。': 'Firmware '
                                                                                        'PARAM_RESET (0x36): '
                                                                                        'restores factory '
                                                                                        'defaults + '
                                                                                        'invalidates flash.\n'
                                                                                        'Firmware requires '
                                                                                        'the disabled state '
                                                                                        '(CPU stalls during '
                                                                                        'the erase window); '
                                                                                        'in enabled state it '
                                                                                        'returns ERR 0x04.',
 '❓ 调参指南': '❓ Guide',
 '打开[调参指南]页并跳到选中行的参数详解 (纯说明, 无需连接)': "Open the [Tuning guide] page at the selected row's parameter details "
                                     '(docs only, no connection needed)',
 '逐关节参数 (双击编辑; 黄=已改未下发; 红=越界/下发失败)': 'Joint parameters (yellow: unsent; red: invalid/failed)',
 '提示: [kp/kd/tau_max] 与 [q_min/q_max] 成组下发 (选中任一组员即整组下发); 标 (v2) 的摩擦参数在 friction_model=1 时生效; 行首悬停见写口/范围。': 'Tip: '
                                                                                                            '[kp/kd/tau_max] '
                                                                                                            'and '
                                                                                                            '[q_min/q_max] '
                                                                                                            'are '
                                                                                                            'sent '
                                                                                                            'as '
                                                                                                            'a '
                                                                                                            'group '
                                                                                                            '(selecting '
                                                                                                            'any '
                                                                                                            'member '
                                                                                                            'sends '
                                                                                                            'the '
                                                                                                            'whole '
                                                                                                            'group); '
                                                                                                            'friction '
                                                                                                            'parameters '
                                                                                                            'marked '
                                                                                                            '(v2) '
                                                                                                            'take '
                                                                                                            'effect '
                                                                                                            'when '
                                                                                                            'friction_model=1; '
                                                                                                            'hover '
                                                                                                            'the '
                                                                                                            'row '
                                                                                                            'header '
                                                                                                            'for '
                                                                                                            'write '
                                                                                                            'command/range.',
 '全局参数 (写 0x28 / 读 0x2C) — 悬停各项看详解': 'Global parameters (write 0x28 / read 0x2C) — hover each item for '
                                     'details',
 '下发全局\n(含 ff_mask)': 'Send global\n(incl. ff_mask)',
 '把上表全局标量 + 右侧 ff_mask 一次性下发 RAM (0x28/0x27, 每写等 ACK)': 'Send the global scalars above plus ff_mask on the '
                                                        'right to RAM in one go (0x28/0x27, waits for ACK on '
                                                        'each write)',
 'ff_mask 前馈使能位 (写 0x27) — 缩写 M/G/I/C/F/Intg/Wall/Q/V, 悬停看含义': 'ff_mask feedforward enable bits (write 0x27) '
                                                               '— abbreviations M/G/I/C/F/Intg/Wall/Q/V, '
                                                               'hover for meaning',
 '模型: — (未读)': 'Model: — (not read)',
 '动力学模型来源。\n  出厂 = 编译期常量 (dyn_model_data.h / dyn_jm_default.h)\n  导入 = 经 0x30/0x32/0x33 写入的辨识参数\n  staged = 已写入暂存区但尚未 commit 的项数\n  未固化 = RAM 与 flash 不一致 (掉电会回退)': 'Dynamics '
                                                                                                                                                                    'model '
                                                                                                                                                                    'source.\n'
                                                                                                                                                                    '  '
                                                                                                                                                                    'factory '
                                                                                                                                                                    '= '
                                                                                                                                                                    'compile-time '
                                                                                                                                                                    'constants '
                                                                                                                                                                    '(dyn_model_data.h '
                                                                                                                                                                    '/ '
                                                                                                                                                                    'dyn_jm_default.h)\n'
                                                                                                                                                                    '  '
                                                                                                                                                                    'imported '
                                                                                                                                                                    '= '
                                                                                                                                                                    'identification '
                                                                                                                                                                    'parameters '
                                                                                                                                                                    'written '
                                                                                                                                                                    'via '
                                                                                                                                                                    '0x30/0x32/0x33\n'
                                                                                                                                                                    '  '
                                                                                                                                                                    'staged '
                                                                                                                                                                    '= '
                                                                                                                                                                    'items '
                                                                                                                                                                    'written '
                                                                                                                                                                    'to '
                                                                                                                                                                    'the '
                                                                                                                                                                    'staging '
                                                                                                                                                                    'area '
                                                                                                                                                                    'but '
                                                                                                                                                                    'not '
                                                                                                                                                                    'yet '
                                                                                                                                                                    'committed\n'
                                                                                                                                                                    '  '
                                                                                                                                                                    'not '
                                                                                                                                                                    'persisted '
                                                                                                                                                                    '= '
                                                                                                                                                                    'RAM '
                                                                                                                                                                    'differs '
                                                                                                                                                                    'from '
                                                                                                                                                                    'flash '
                                                                                                                                                                    '(reverts '
                                                                                                                                                                    'on '
                                                                                                                                                                    'power '
                                                                                                                                                                    'loss)',
 '{label} ({key}) · 写口 {write} · 范围 {range}\n\n{detail}': '{label} ({key}) · write command {write} · range '
                                                          '{range}\n'
                                                          '\n'
                                                          '{detail}',
 '{name}  (bit{bit} · 0x{mask:02X})\n{label}\n\n{detail}\n\n改后需 [下发全局] 才生效 (发送前有确认)': '{name}  (bit{bit} · '
                                                                                      '0x{mask:02X})\n'
                                                                                      '{label}\n'
                                                                                      '\n'
                                                                                      '{detail}\n'
                                                                                      '\n'
                                                                                      'Changes take effect '
                                                                                      'only after [Send '
                                                                                      'global] (confirmation '
                                                                                      'before sending)',
 '0x22 (kp/kd/tau_max 按关节成组)': '0x22 (kp/kd/tau_max grouped by joint)',
 '0x23 (q_min/q_max 成组, 须 q_min<q_max)': '0x23 (q_min/q_max grouped, requires q_min<q_max)',
 '{detail}\n\n范围 {range}': '{detail}\n\nRange {range}',
 '{detail}\n\n可选 {choices}': '{detail}\n\nchoices: {choices}',
 '逐关节': 'per-joint',
 '执行中: {what} …': 'Running: {what} …',
 '调参[{what}]': 'Tuning[{what}]',
 '选择 HYY/SE1 辨识配置': 'Select HYY/SE1 identification config',
 'DeviceConfig (*.yaml *.yml);;所有文件 (*)': 'DeviceConfig (*.yaml *.yml);;All files (*)',
 '[INFO] 调参[导入HYY] {name} sha={sha} v{version} — 未映射 {n} 项': '[INFO] Tuning[Import HYY] {name} sha={sha} '
                                                             'v{version} — {n} unmapped items',
 '⚠ 机械臂硬件可能异常': '⚠ Robot arm hardware may be faulty',
 '我已知晓，仍要导入': 'I understand, import anyway',
 '取消 (先去排查)': 'Cancel (troubleshoot first)',
 '[WARN] 调参[导入HYY] 摩擦不对称 {choice}: {items}': '[WARN] Tuning[Import HYY] friction asymmetry {choice}: {items}',
 '[INFO] 调参[导入HYY] 差异 {diffs} 项 + 模型 {models} 项, 固化={save}': '[INFO] Tuning[Import HYY] {diffs} differing '
                                                             'items + {models} model items, persist={save}',
 '读模型状态': 'Read model status',
 '刷新完成 — {n} 关节 × {params} 项 + 全局 (ff_mask={mask} = 0x{mask_hex}); 已允许编辑/下发': 'Refresh complete — {n} joints '
                                                                              '× {params} items + globals '
                                                                              '(ff_mask={mask} = '
                                                                              '0x{mask_hex}); '
                                                                              'editing/sending now enabled',
 '[OK] 调参[刷新] 读回全量完成': '[OK] Tuning[Refresh] full read-back complete',
 '导入/覆盖': 'Import/Overwrite',
 '出厂(编译期常量)': 'Factory (compile-time constants)',
 '拿不到当前关节角，无法校验新限位是否包含当前 q — 等一帧状态再试': 'Current joint angles unavailable; cannot verify the new limits '
                                       'contain the current q — wait for a status frame and retry',
 '下发': 'Send',
 '下发 {n} 行': 'Send {n} rows',
 '下发全局': 'Send global',
 '选择参数文件': 'Select parameter file',
 '参数文件 (*.yaml *.yml *.json);;所有文件 (*)': 'Parameter files (*.yaml *.yml *.json);;All files (*)',
 '[INFO] 调参[导入] {path}: 差异 {n} 项, 固化={save}': '[INFO] Tuning[Import] {path}: {n} differing items, '
                                              'persist={save}',
 'HYY 导入下发': 'HYY import and send',
 '批量下发': 'Batch send',
 '批量下发完成: 关节成功 {ok}/失败 {fail}, 全局失败 {gfail}': 'Batch send complete: joints {ok} succeeded / {fail} failed, '
                                              'globals {gfail} failed',
 '导入下发完成: 摩擦项成功 {ok}/失败 {fail}, 模型 {model}': 'Import send complete: friction items {ok} succeeded / {fail} '
                                             'failed, model {model}',
 '; 已固化到 Flash': '; persisted to flash',
 '导出当前参数': 'Export current parameters',
 '参数文件 (*.yaml)': 'Parameter files (*.yaml)',
 '恢复出厂': 'Restore factory defaults',
 '参数导入 — 差异预览': 'Parameter import — diff preview',
 '下发后固化到 Flash (param_save; 须先失能)': 'Persist to flash after sending (param_save; requires disable first)',
 '取消': 'Cancel',
 '未连接 — 连接后可用（参数读写经 litearm）': 'Not connected — available once connected (parameter reads/writes go through '
                               'litearm)',
 '已连接 — 尚未读取设备参数, 请先 [刷新当前]; 在此之前禁下发/编辑': 'Connected — device parameters not read yet; run [Refresh current] '
                                          'first; sending/editing disabled until then',
 '离线, 忽略操作': 'Offline, operation ignored',
 '忙: 前一条调参操作仍在执行, 已忽略 {what}': 'Busy: previous tuning operation still running, ignored {what}',
 '忙: 运动/控制命令在途 (MainWindow), 已忽略调参操作': 'Busy: motion/control command in flight (MainWindow), tuning '
                                       'operation ignored',
 '[ERR] 调参[{what}] 失败: {err}': '[ERR] Tuning[{what}] failed: {err}',
 '导入 HYY 配置': 'Import HYY config',
 '固件不支持': 'Not supported by firmware',
 '本固件的动力学模型是编译期常量, 没有在线导入能力 (0x34 不可用)。\n\n请先升级固件到含 0x30/0x32/0x33/0x34/0x35 命令的版本。': 'This firmware keeps '
                                                                                      'the dynamics model as '
                                                                                      'compile-time '
                                                                                      'constants and has no '
                                                                                      'online import '
                                                                                      'capability (0x34 '
                                                                                      'unavailable).\n'
                                                                                      '\n'
                                                                                      'Upgrade the firmware '
                                                                                      'to a version that '
                                                                                      'includes the '
                                                                                      '0x30/0x32/0x33/0x34/0x35 '
                                                                                      'commands.',
 '模型参数非法': 'Invalid model parameters',
 '以下项不合法, 已拒绝导入:\n  {items}': 'The following items are invalid; import rejected:\n  {items}',
 '同一关节正、反两向的摩擦力本应大致对称。相差超过一倍, 通常意味着机械上已经出了问题:<br>&nbsp;&nbsp;&nbsp;&nbsp;· 轴承发卡 / 减速器磨损 / 异物<br>&nbsp;&nbsp;&nbsp;&nbsp;· 预紧异常<br>&nbsp;&nbsp;&nbsp;&nbsp;· 或辨识时该关节被外力干扰 —— 那种情况下本次参数本身也不可信<br><br><b>⚠ 导入参数不会修好机械问题。</b><br>建议先人工检查这些关节 (手动转动感受阻力、听异响、测温升), 再决定是否继续。<br><br>继续导入不会造成额外损害; 取消则可先去排查。': 'Friction '
                                                                                                                                                                                                                                                                                                       'in '
                                                                                                                                                                                                                                                                                                       'the '
                                                                                                                                                                                                                                                                                                       'forward '
                                                                                                                                                                                                                                                                                                       'and '
                                                                                                                                                                                                                                                                                                       'reverse '
                                                                                                                                                                                                                                                                                                       'directions '
                                                                                                                                                                                                                                                                                                       'of '
                                                                                                                                                                                                                                                                                                       'the '
                                                                                                                                                                                                                                                                                                       'same '
                                                                                                                                                                                                                                                                                                       'joint '
                                                                                                                                                                                                                                                                                                       'should '
                                                                                                                                                                                                                                                                                                       'be '
                                                                                                                                                                                                                                                                                                       'roughly '
                                                                                                                                                                                                                                                                                                       'symmetric. '
                                                                                                                                                                                                                                                                                                       'Differing '
                                                                                                                                                                                                                                                                                                       'by '
                                                                                                                                                                                                                                                                                                       'more '
                                                                                                                                                                                                                                                                                                       'than '
                                                                                                                                                                                                                                                                                                       'a '
                                                                                                                                                                                                                                                                                                       'factor '
                                                                                                                                                                                                                                                                                                       'of '
                                                                                                                                                                                                                                                                                                       'two '
                                                                                                                                                                                                                                                                                                       'usually '
                                                                                                                                                                                                                                                                                                       'means '
                                                                                                                                                                                                                                                                                                       'something '
                                                                                                                                                                                                                                                                                                       'is '
                                                                                                                                                                                                                                                                                                       'already '
                                                                                                                                                                                                                                                                                                       'wrong '
                                                                                                                                                                                                                                                                                                       'mechanically:<br>&nbsp;&nbsp;&nbsp;&nbsp;· '
                                                                                                                                                                                                                                                                                                       'Sticking '
                                                                                                                                                                                                                                                                                                       'bearing '
                                                                                                                                                                                                                                                                                                       '/ '
                                                                                                                                                                                                                                                                                                       'reducer '
                                                                                                                                                                                                                                                                                                       'wear '
                                                                                                                                                                                                                                                                                                       '/ '
                                                                                                                                                                                                                                                                                                       'foreign '
                                                                                                                                                                                                                                                                                                       'object<br>&nbsp;&nbsp;&nbsp;&nbsp;· '
                                                                                                                                                                                                                                                                                                       'Abnormal '
                                                                                                                                                                                                                                                                                                       'preload<br>&nbsp;&nbsp;&nbsp;&nbsp;· '
                                                                                                                                                                                                                                                                                                       'Or '
                                                                                                                                                                                                                                                                                                       'the '
                                                                                                                                                                                                                                                                                                       'joint '
                                                                                                                                                                                                                                                                                                       'was '
                                                                                                                                                                                                                                                                                                       'disturbed '
                                                                                                                                                                                                                                                                                                       'by '
                                                                                                                                                                                                                                                                                                       'external '
                                                                                                                                                                                                                                                                                                       'force '
                                                                                                                                                                                                                                                                                                       'during '
                                                                                                                                                                                                                                                                                                       'identification '
                                                                                                                                                                                                                                                                                                       '— '
                                                                                                                                                                                                                                                                                                       'in '
                                                                                                                                                                                                                                                                                                       'that '
                                                                                                                                                                                                                                                                                                       'case '
                                                                                                                                                                                                                                                                                                       'these '
                                                                                                                                                                                                                                                                                                       'parameters '
                                                                                                                                                                                                                                                                                                       'are '
                                                                                                                                                                                                                                                                                                       'not '
                                                                                                                                                                                                                                                                                                       'trustworthy '
                                                                                                                                                                                                                                                                                                       'either<br><br><b>⚠ '
                                                                                                                                                                                                                                                                                                       'Importing '
                                                                                                                                                                                                                                                                                                       'parameters '
                                                                                                                                                                                                                                                                                                       'will '
                                                                                                                                                                                                                                                                                                       'not '
                                                                                                                                                                                                                                                                                                       'fix '
                                                                                                                                                                                                                                                                                                       'a '
                                                                                                                                                                                                                                                                                                       'mechanical '
                                                                                                                                                                                                                                                                                                       'problem.</b><br>Inspect '
                                                                                                                                                                                                                                                                                                       'these '
                                                                                                                                                                                                                                                                                                       'joints '
                                                                                                                                                                                                                                                                                                       'by '
                                                                                                                                                                                                                                                                                                       'hand '
                                                                                                                                                                                                                                                                                                       'first '
                                                                                                                                                                                                                                                                                                       '(feel '
                                                                                                                                                                                                                                                                                                       'the '
                                                                                                                                                                                                                                                                                                       'resistance '
                                                                                                                                                                                                                                                                                                       'when '
                                                                                                                                                                                                                                                                                                       'turning, '
                                                                                                                                                                                                                                                                                                       'listen '
                                                                                                                                                                                                                                                                                                       'for '
                                                                                                                                                                                                                                                                                                       'abnormal '
                                                                                                                                                                                                                                                                                                       'noise, '
                                                                                                                                                                                                                                                                                                       'check '
                                                                                                                                                                                                                                                                                                       'the '
                                                                                                                                                                                                                                                                                                       'temperature '
                                                                                                                                                                                                                                                                                                       'rise), '
                                                                                                                                                                                                                                                                                                       'then '
                                                                                                                                                                                                                                                                                                       'decide '
                                                                                                                                                                                                                                                                                                       'whether '
                                                                                                                                                                                                                                                                                                       'to '
                                                                                                                                                                                                                                                                                                       'continue.<br><br>Continuing '
                                                                                                                                                                                                                                                                                                       'the '
                                                                                                                                                                                                                                                                                                       'import '
                                                                                                                                                                                                                                                                                                       'causes '
                                                                                                                                                                                                                                                                                                       'no '
                                                                                                                                                                                                                                                                                                       'extra '
                                                                                                                                                                                                                                                                                                       'damage; '
                                                                                                                                                                                                                                                                                                       'cancel '
                                                                                                                                                                                                                                                                                                       'to '
                                                                                                                                                                                                                                                                                                       'go '
                                                                                                                                                                                                                                                                                                       'troubleshoot '
                                                                                                                                                                                                                                                                                                       'first.',
 '需先失能': 'Disable required',
 '动力学模型 commit 要求失能态 (固件 0x32 门控)。\n\n请先在 [控制] 页失能, 再重跑导入。\n（本次未发出任何 0x30 帧, 暂存区未被污染。）': 'Dynamics model '
                                                                                         'commit requires '
                                                                                         'the disabled state '
                                                                                         '(gated by firmware '
                                                                                         '0x32).\n'
                                                                                         '\n'
                                                                                         'Disable on the '
                                                                                         '[Control] page '
                                                                                         'first, then rerun '
                                                                                         'the import.\n'
                                                                                         '(No 0x30 frames '
                                                                                         'were sent this '
                                                                                         'time; the staging '
                                                                                         'area is '
                                                                                         'untouched.)',
 '导入已取消': 'Import cancelled',
 '确认回退模型': 'Confirm model revert',
 '把动力学模型回退到**出厂编译期常量** (含 jm)。\n\n· 不动其它参数、不动 flash\n· ⚠ flash 里的导入模型仍在 —— **重新上电会复活**\n· ⚠ 此后不要再点 [固化 Flash] —— 那会永久删除 flash 里的导入模型\n· 需失能态': 'Revert '
                                                                                                                                               'the '
                                                                                                                                               'dynamics '
                                                                                                                                               'model '
                                                                                                                                               'to '
                                                                                                                                               'the '
                                                                                                                                               '**factory '
                                                                                                                                               'compile-time '
                                                                                                                                               'constants** '
                                                                                                                                               '(including '
                                                                                                                                               'jm).\n'
                                                                                                                                               '\n'
                                                                                                                                               '· '
                                                                                                                                               'Other '
                                                                                                                                               'parameters '
                                                                                                                                               'and '
                                                                                                                                               'flash '
                                                                                                                                               'are '
                                                                                                                                               'untouched\n'
                                                                                                                                               '· '
                                                                                                                                               '⚠ '
                                                                                                                                               'The '
                                                                                                                                               'imported '
                                                                                                                                               'model '
                                                                                                                                               'in '
                                                                                                                                               'flash '
                                                                                                                                               'remains '
                                                                                                                                               '— '
                                                                                                                                               '**it '
                                                                                                                                               'comes '
                                                                                                                                               'back '
                                                                                                                                               'on '
                                                                                                                                               'power '
                                                                                                                                               'cycle**\n'
                                                                                                                                               '· '
                                                                                                                                               '⚠ '
                                                                                                                                               'Do '
                                                                                                                                               'not '
                                                                                                                                               'press '
                                                                                                                                               '[Persist '
                                                                                                                                               'to '
                                                                                                                                               'Flash] '
                                                                                                                                               'afterwards '
                                                                                                                                               '— '
                                                                                                                                               'that '
                                                                                                                                               'permanently '
                                                                                                                                               'deletes '
                                                                                                                                               'the '
                                                                                                                                               'imported '
                                                                                                                                               'model '
                                                                                                                                               'in '
                                                                                                                                               'flash\n'
                                                                                                                                               '· '
                                                                                                                                               'Requires '
                                                                                                                                               'disabled '
                                                                                                                                               'state',
 '模型已回退到出厂编译期常量 (RAM)。⚠ 不要再点固化 —— 那会永久删除 flash 里的导入模型。': 'Model reverted to the factory compile-time '
                                                         'constants (RAM). ⚠ Do not press persist again — '
                                                         'that permanently deletes the imported model in '
                                                         'flash.',
 '[OK] 调参[回退模型] 完成': '[OK] Tuning[Revert model] complete',
 '回退失败: {err}': 'Revert failed: {err}',
 '[ERR] 调参[回退模型] {err}': '[ERR] Tuning[Revert model] {err}',
 '模型: 固件不支持在线导入 (0x34 不可用) —— 请升级固件': 'Model: firmware does not support online import (0x34 unavailable) — '
                                      'please upgrade firmware',
 '暂存 0x{mask:03X}': 'Staged 0x{mask:03X}',
 '未固化': 'Not persisted',
 '模型: {src}': 'Model: {src}',
 '本机没有这个关节（台架 1J 只有 J1）': 'This joint is not present on this machine (1J bench has only J1)',
 'ff_mask 已改动 — 下发全局时将弹确认框': 'ff_mask changed — a confirmation dialog will appear when sending globals',
 '未读取设备数据 — 请先 [刷新当前], 已拒绝 {what}': 'Device data not read yet — run [Refresh current] first; rejected {what}',
 'J{axis} 当前 q={q:.4f} rad 不在新限位 [{qmin:.4f}, {qmax:.4f}] 内 — 拒绝下发 (防即时 POS_VIOL/FAULT)': 'J{axis} current '
                                                                                          'q={q:.4f} rad is '
                                                                                          'outside the new '
                                                                                          'limits '
                                                                                          '[{qmin:.4f}, '
                                                                                          '{qmax:.4f}] — '
                                                                                          'send rejected '
                                                                                          '(prevents '
                                                                                          'immediate '
                                                                                          'POS_VIOL/FAULT)',
 '未选中行 — 请先点选一行 (或用 [下发全部])': 'No row selected — click a row first (or use [Send all])',
 '逐关节/成组参数下发 (0x22/0x23/0x26)': 'Per-joint/grouped parameter send (0x22/0x23/0x26)',
 '[ERR] 调参[下发] {key} J{axis}: {text}': '[ERR] Tuning[Send] {key} J{axis}: {text}',
 '下发完成: 成功 {ok} 项, 失败 {fail} 项 (格已标红)': 'Send complete: {ok} succeeded, {fail} failed (cells marked red)',
 '下发完成 — {n} 项全部 ACK': 'Send complete — all {n} items ACKed',
 '[OK] 调参[下发] {n} 项全部 ACK': '[OK] Tuning[Send] all {n} items ACKed',
 '全局参数/前馈下发 (0x28 + ff_mask 0x27)': 'Global parameter/feedforward send (0x28 + ff_mask 0x27)',
 '全局下发完成 — 全部 ACK': 'Global send complete — all ACKed',
 '[OK] 调参[全局] 全部 ACK': '[OK] Tuning[Global] all ACKed',
 '全局下发部分失败: {items}': 'Global send partially failed: {items}',
 '[ERR] 调参[全局] 失败项: {items}': '[ERR] Tuning[Global] failed items: {items}',
 '导入': 'Import',
 '确认导入下发': 'Confirm import and send',
 '**只导动力学辨识的产物**, 其余一项不碰:\n  · 摩擦三元组 fv/fc0/fc1 (0x26 item 9/10/11, {joints} 轴各一组)\n  · **动力学模型** body1..7 + jm (0x30/0x33) → commit (0x32, 须失能)\n  · 读回逐项比对 (不一致则**中止, 不固化**)\n{save_line}\n不动: kp/kd/tau_max/软限位/全局标量/ff_mask —— 它们是设备自身口径,\n      yaml 里对应的 smin-smax / torque_max / gravity 是 HYY 控制器配置,\n      不是辨识结果 (见未映射清单)。\n\n模型是力矩前馈的输入 —— 请确认臂已失能且有人看护。': '**Imports '
                                                                                                                                                                                                                                                                                                                                                                      'only '
                                                                                                                                                                                                                                                                                                                                                                      'the '
                                                                                                                                                                                                                                                                                                                                                                      'dynamics '
                                                                                                                                                                                                                                                                                                                                                                      'identification '
                                                                                                                                                                                                                                                                                                                                                                      'output**, '
                                                                                                                                                                                                                                                                                                                                                                      'nothing '
                                                                                                                                                                                                                                                                                                                                                                      'else '
                                                                                                                                                                                                                                                                                                                                                                      'is '
                                                                                                                                                                                                                                                                                                                                                                      'touched:\n'
                                                                                                                                                                                                                                                                                                                                                                      '  '
                                                                                                                                                                                                                                                                                                                                                                      '· '
                                                                                                                                                                                                                                                                                                                                                                      'friction '
                                                                                                                                                                                                                                                                                                                                                                      'triplets '
                                                                                                                                                                                                                                                                                                                                                                      'fv/fc0/fc1 '
                                                                                                                                                                                                                                                                                                                                                                      '(0x26 '
                                                                                                                                                                                                                                                                                                                                                                      'item '
                                                                                                                                                                                                                                                                                                                                                                      '9/10/11, '
                                                                                                                                                                                                                                                                                                                                                                      'one '
                                                                                                                                                                                                                                                                                                                                                                      'set '
                                                                                                                                                                                                                                                                                                                                                                      'per '
                                                                                                                                                                                                                                                                                                                                                                      'axis '
                                                                                                                                                                                                                                                                                                                                                                      'for '
                                                                                                                                                                                                                                                                                                                                                                      '{joints} '
                                                                                                                                                                                                                                                                                                                                                                      'axes)\n'
                                                                                                                                                                                                                                                                                                                                                                      '  '
                                                                                                                                                                                                                                                                                                                                                                      '· '
                                                                                                                                                                                                                                                                                                                                                                      '**dynamics '
                                                                                                                                                                                                                                                                                                                                                                      'model** '
                                                                                                                                                                                                                                                                                                                                                                      'body1..7 '
                                                                                                                                                                                                                                                                                                                                                                      '+ '
                                                                                                                                                                                                                                                                                                                                                                      'jm '
                                                                                                                                                                                                                                                                                                                                                                      '(0x30/0x33) '
                                                                                                                                                                                                                                                                                                                                                                      '→ '
                                                                                                                                                                                                                                                                                                                                                                      'commit '
                                                                                                                                                                                                                                                                                                                                                                      '(0x32, '
                                                                                                                                                                                                                                                                                                                                                                      'requires '
                                                                                                                                                                                                                                                                                                                                                                      'disable)\n'
                                                                                                                                                                                                                                                                                                                                                                      '  '
                                                                                                                                                                                                                                                                                                                                                                      '· '
                                                                                                                                                                                                                                                                                                                                                                      'read '
                                                                                                                                                                                                                                                                                                                                                                      'back '
                                                                                                                                                                                                                                                                                                                                                                      'and '
                                                                                                                                                                                                                                                                                                                                                                      'compare '
                                                                                                                                                                                                                                                                                                                                                                      'item '
                                                                                                                                                                                                                                                                                                                                                                      'by '
                                                                                                                                                                                                                                                                                                                                                                      'item '
                                                                                                                                                                                                                                                                                                                                                                      '(on '
                                                                                                                                                                                                                                                                                                                                                                      'mismatch '
                                                                                                                                                                                                                                                                                                                                                                      '**abort, '
                                                                                                                                                                                                                                                                                                                                                                      'do '
                                                                                                                                                                                                                                                                                                                                                                      'not '
                                                                                                                                                                                                                                                                                                                                                                      'persist**)\n'
                                                                                                                                                                                                                                                                                                                                                                      '{save_line}\n'
                                                                                                                                                                                                                                                                                                                                                                      'Not '
                                                                                                                                                                                                                                                                                                                                                                      'touched: '
                                                                                                                                                                                                                                                                                                                                                                      'kp/kd/tau_max/soft '
                                                                                                                                                                                                                                                                                                                                                                      'limits/global '
                                                                                                                                                                                                                                                                                                                                                                      'scalars/ff_mask '
                                                                                                                                                                                                                                                                                                                                                                      '— '
                                                                                                                                                                                                                                                                                                                                                                      'they '
                                                                                                                                                                                                                                                                                                                                                                      'follow '
                                                                                                                                                                                                                                                                                                                                                                      'the '
                                                                                                                                                                                                                                                                                                                                                                      "device's "
                                                                                                                                                                                                                                                                                                                                                                      'own '
                                                                                                                                                                                                                                                                                                                                                                      'conventions;\n'
                                                                                                                                                                                                                                                                                                                                                                      '      '
                                                                                                                                                                                                                                                                                                                                                                      'the '
                                                                                                                                                                                                                                                                                                                                                                      'corresponding '
                                                                                                                                                                                                                                                                                                                                                                      'smin-smax '
                                                                                                                                                                                                                                                                                                                                                                      '/ '
                                                                                                                                                                                                                                                                                                                                                                      'torque_max '
                                                                                                                                                                                                                                                                                                                                                                      '/ '
                                                                                                                                                                                                                                                                                                                                                                      'gravity '
                                                                                                                                                                                                                                                                                                                                                                      'in '
                                                                                                                                                                                                                                                                                                                                                                      'the '
                                                                                                                                                                                                                                                                                                                                                                      'yaml '
                                                                                                                                                                                                                                                                                                                                                                      'are '
                                                                                                                                                                                                                                                                                                                                                                      'HYY '
                                                                                                                                                                                                                                                                                                                                                                      'controller '
                                                                                                                                                                                                                                                                                                                                                                      'settings,\n'
                                                                                                                                                                                                                                                                                                                                                                      '      '
                                                                                                                                                                                                                                                                                                                                                                      'not '
                                                                                                                                                                                                                                                                                                                                                                      'identification '
                                                                                                                                                                                                                                                                                                                                                                      'results '
                                                                                                                                                                                                                                                                                                                                                                      '(see '
                                                                                                                                                                                                                                                                                                                                                                      'the '
                                                                                                                                                                                                                                                                                                                                                                      'unmapped '
                                                                                                                                                                                                                                                                                                                                                                      'list).\n'
                                                                                                                                                                                                                                                                                                                                                                      '\n'
                                                                                                                                                                                                                                                                                                                                                                      'The '
                                                                                                                                                                                                                                                                                                                                                                      'model '
                                                                                                                                                                                                                                                                                                                                                                      'feeds '
                                                                                                                                                                                                                                                                                                                                                                      'torque '
                                                                                                                                                                                                                                                                                                                                                                      'feedforward '
                                                                                                                                                                                                                                                                                                                                                                      '— '
                                                                                                                                                                                                                                                                                                                                                                      'make '
                                                                                                                                                                                                                                                                                                                                                                      'sure '
                                                                                                                                                                                                                                                                                                                                                                      'the '
                                                                                                                                                                                                                                                                                                                                                                      'arm '
                                                                                                                                                                                                                                                                                                                                                                      'is '
                                                                                                                                                                                                                                                                                                                                                                      'disabled '
                                                                                                                                                                                                                                                                                                                                                                      'and '
                                                                                                                                                                                                                                                                                                                                                                      'someone '
                                                                                                                                                                                                                                                                                                                                                                      'is '
                                                                                                                                                                                                                                                                                                                                                                      'watching '
                                                                                                                                                                                                                                                                                                                                                                      'it.',
 '导入下发已取消': 'Import and send cancelled',
 'HYY 导入 (0x26 item9-11 + 0x30/0x33/0x32)': 'HYY import (0x26 item9-11 + 0x30/0x33/0x32)',
 '整套下发': 'Send full set',
 '确认批量下发': 'Confirm batch send',
 '将按固件写口顺序逐条下发整套参数\n  · 关节 {joints} × {params} 项 (0x22/0x23/0x26)\n  · 全局标量 + friction_model + ff_mask (0x28/0x27)\n\n下发生效为即时 RAM 修改 (刚度/限位/前馈), 请确认当前安全。': 'The '
                                                                                                                                                            'full '
                                                                                                                                                            'parameter '
                                                                                                                                                            'set '
                                                                                                                                                            'will '
                                                                                                                                                            'be '
                                                                                                                                                            'sent '
                                                                                                                                                            'one '
                                                                                                                                                            'by '
                                                                                                                                                            'one '
                                                                                                                                                            'in '
                                                                                                                                                            'firmware '
                                                                                                                                                            'write '
                                                                                                                                                            'order\n'
                                                                                                                                                            '  '
                                                                                                                                                            '· '
                                                                                                                                                            'joints '
                                                                                                                                                            '{joints} '
                                                                                                                                                            '× '
                                                                                                                                                            '{params} '
                                                                                                                                                            'items '
                                                                                                                                                            '(0x22/0x23/0x26)\n'
                                                                                                                                                            '  '
                                                                                                                                                            '· '
                                                                                                                                                            'global '
                                                                                                                                                            'scalars '
                                                                                                                                                            '+ '
                                                                                                                                                            'friction_model '
                                                                                                                                                            '+ '
                                                                                                                                                            'ff_mask '
                                                                                                                                                            '(0x28/0x27)\n'
                                                                                                                                                            '\n'
                                                                                                                                                            'Sending '
                                                                                                                                                            'applies '
                                                                                                                                                            'immediately '
                                                                                                                                                            'to '
                                                                                                                                                            'RAM '
                                                                                                                                                            '(stiffness/limits/feedforward) '
                                                                                                                                                            '— '
                                                                                                                                                            'confirm '
                                                                                                                                                            'the '
                                                                                                                                                            'current '
                                                                                                                                                            'state '
                                                                                                                                                            'is '
                                                                                                                                                            'safe.',
 '批量下发已取消': 'Batch send cancelled',
 '限位写被拒绝': 'Limit write rejected',
 '批量整套参数下发 (0x22/0x23/0x26/0x28/0x27)': 'Batch send of the full parameter set (0x22/0x23/0x26/0x28/0x27)',
 '[ERR] 调参[批量] {key} J{axis}: {text}': '[ERR] Tuning[Batch] {key} J{axis}: {text}',
 '[ERR] 调参[模型] commit 被拒: {err}{aborted}': '[ERR] Tuning[Model] commit rejected: {err}{aborted}',
 '[ERR] 调参[模型] 读回不一致 {label}: 期望 {want} 实际 {got}': '[ERR] Tuning[Model] read-back mismatch {label}: expected '
                                                   '{want}, got {got}',
 '; 固化失败 (enable 态会返回 0x04 须先失能)': '; persist failed (enabled state returns 0x04; disable first)',
 '; ⚠ **未固化** —— 本次改动只在 RAM, 掉电即回退。请勾选『下发后固化到 Flash』重跑, 或点 [固化 Flash…]': '; ⚠ **Not persisted** — changes '
                                                                         'are in RAM only and revert on '
                                                                         'power loss. Tick “Persist to flash '
                                                                         'after sending” and rerun, or click '
                                                                         '[Persist to Flash…]',
 '调参[批量] {msg}': 'Tuning[Batch] {msg}',
 '导出': 'Export',
 '固化': 'Persist',
 '固化到 Flash (1/2)': 'Persist to flash (1/2)',
 '将把当前 RAM 参数写入 Flash 持久化 (涉及扇区擦除)。\n\n固件要求关节处于 disable 态 (enable 态返回 ERR 0x04)。': 'The current RAM '
                                                                                   'parameters will be '
                                                                                   'written to flash for '
                                                                                   'persistence (involves '
                                                                                   'sector erase).\n'
                                                                                   '\n'
                                                                                   'Firmware requires the '
                                                                                   'arm to be disabled '
                                                                                   '(enabled state returns '
                                                                                   'ERR 0x04).',
 '再次确认固化 (2/2)': 'Confirm persist again (2/2)',
 'Flash 参数在下电后仍生效, 固件会整体重钳一遍所有参数。\n\n确认现在固化?': 'Flash parameters survive power-down; the firmware re-clamps '
                                               'all parameters on boot.\n'
                                               '\n'
                                               'Persist now?',
 '固化已取消': 'Persist cancelled',
 '固件拒绝: {err}': 'Firmware rejected: {err}',
 '恢复出厂 (1/2)': 'Factory reset (1/2)',
 '将把全部运行时参数改回固件出厂默认，并失效 Flash 里已保存的参数。\n\n当前 RAM 与 Flash 的改动都会丢失。固件要求关节处于 disable 态。': 'This restores all '
                                                                                       'runtime parameters '
                                                                                       'to firmware factory '
                                                                                       'defaults and '
                                                                                       'invalidates the '
                                                                                       'parameters saved in '
                                                                                       'flash.\n'
                                                                                       '\n'
                                                                                       'All current RAM and '
                                                                                       'flash changes will '
                                                                                       'be lost. Firmware '
                                                                                       'requires joints to '
                                                                                       'be in disable state.',
 '再次确认恢复出厂 (2/2)': 'Confirm factory reset again (2/2)',
 '确认现在恢复出厂？': 'Confirm factory reset now?',
 '恢复出厂已取消': 'Factory reset canceled',
 '调参[恢复出厂] {text}': 'Tuning [Factory reset] {text}',
 '调参[固化] {text}': 'Tuning [Persist] {text}',
 '本文件**含动力学模型段** —— 将写入连杆动力学 (m/com/I) 与电机转子惯量 jm。': 'This file **contains a dynamics model section** — link '
                                                     'dynamics (m/com/I) and motor rotor inertia jm will be '
                                                     'written.',
 '本文件**不含动力学模型段** —— 关节与全局参数会下发，**动力学模型不会被改动**。': 'This file **does not contain a dynamics model section** — '
                                                  'joint and global parameters will be sent; **the dynamics '
                                                  'model will not be changed**.',
 '尚无设备基线 (未刷新过) — 下表为待导入全量参数, 请逐项核对。': 'No device baseline yet (never refreshed) — the table below lists the '
                                       'full parameter set to import; verify each item.',
 '关节参数': 'Joint parameters',
 '全局参数': 'Global parameters',
 '旧值 (设备当前)': 'Old value (current on device)',
 '新值 (导入)': 'New value (imported)',
 '说明': 'Note',
 '新增': 'Added',
 '修改': 'Modified',
 '⚠ {kind} — 安全类字段 (控制包络)': '⚠ {kind} — safety-critical field (control envelope)',
 '未映射字段 {n} 项 (yaml 里有、stm32 无处落, 未导入):': 'Unmapped fields: {n} (present in yaml, no destination on stm32, '
                                          'not imported):',
 '离线 — 断开或 500ms 无状态帧; 重连后自动恢复': 'Offline — disconnected or no status frame for 500ms; recovers '
                                 'automatically on reconnect',
 '配置解析失败': 'Config parse failed',
 '[ERR] 调参[导入HYY] {err}': '[ERR] Tuning [Import HYY] {err}',
 '映射失败': 'Mapping failed',
 '导入已取消 —— 摩擦不对称告警': 'Import canceled — friction asymmetry warning',
 '[WARN] 调参[导入HYY] 操作员因摩擦不对称**取消**导入: {joints}': '[WARN] Tuning [Import HYY] Operator **canceled** the '
                                                 'import due to friction asymmetry: {joints}',
 '⚠ 摩擦严重不对称 (操作员已确认继续): {items}': '⚠ Severe friction asymmetry (operator confirmed to continue): {items}',
 '导出失败 — 读回为空 (固件需 27961a1+)': 'Export failed — read-back empty (firmware 27961a1+ required)',
 '刷新失败 — 请检查串口/固件 (读回需固件 27961a1+); 设备参数未确认前禁下发': 'Refresh failed — check serial port/firmware (read-back '
                                                  'requires firmware 27961a1+); writing is blocked until '
                                                  'device parameters are confirmed',
 '已导出到 {path} — 同文件再导入时 diff 应为空': 'Exported to {path} — re-importing the same file should show an empty '
                                   'diff',
 '[OK] 调参[导出] 写 {path}': '[OK] Tuning [Export] wrote {path}',
 '臂已使能 — 写确认': 'Arm enabled — write confirmation',
 '{desc}\n\n机械臂处于 enable 态, 该写入会立即作用于控制律/前馈 (限位墙/积分/摩擦等随写即变)。\n确认继续?': '{desc}\n'
                                                                       '\n'
                                                                       'The robot arm is in enable state; '
                                                                       'this write takes effect immediately '
                                                                       'on the control law/feedforward '
                                                                       '(soft-limit wall, integral, '
                                                                       'friction, etc. change as written).\n'
                                                                       'Continue?',
 '已取消 — enable 态写确认未通过': 'Canceled — enable-state write not confirmed',
 '下发校验未通过': 'Write verification failed',
 '校验未通过: {err}': 'Verification failed: {err}',
 '确认 ff_mask 改动': 'Confirm ff_mask change',
 'ff_mask 将改为 {mask} (0x{mask_hex})\n\n前馈位改动会立即影响控制律输出, 确认下发?': 'ff_mask will change to {mask} '
                                                                '(0x{mask_hex})\n'
                                                                '\n'
                                                                'Feedforward bit changes immediately affect '
                                                                'control law output. Confirm send?',
 '已取消 ff_mask 下发': 'ff_mask write canceled',
 '导入失败': 'Import failed',
 '确认下发后固化 Flash': 'Persist to flash after write',
 '将先下发整套参数到 RAM, 随后调用 param_save 固化到 Flash。\n\n固件要求关节处于 disable 态才会执行擦写 (enable 态返回 ERR 0x04)。\n请确认已先在 [控制] 页 [失能]?': 'The '
                                                                                                                      'full '
                                                                                                                      'parameter '
                                                                                                                      'set '
                                                                                                                      'will '
                                                                                                                      'first '
                                                                                                                      'be '
                                                                                                                      'sent '
                                                                                                                      'to '
                                                                                                                      'RAM, '
                                                                                                                      'then '
                                                                                                                      'param_save '
                                                                                                                      'will '
                                                                                                                      'persist '
                                                                                                                      'it '
                                                                                                                      'to '
                                                                                                                      'flash.\n'
                                                                                                                      '\n'
                                                                                                                      'Firmware '
                                                                                                                      'performs '
                                                                                                                      'the '
                                                                                                                      'erase/write '
                                                                                                                      'only '
                                                                                                                      'with '
                                                                                                                      'joints '
                                                                                                                      'in '
                                                                                                                      'disable '
                                                                                                                      'state '
                                                                                                                      '(enable '
                                                                                                                      'state '
                                                                                                                      'returns '
                                                                                                                      'ERR '
                                                                                                                      '0x04).\n'
                                                                                                                      'Confirm '
                                                                                                                      'you '
                                                                                                                      'have '
                                                                                                                      'already '
                                                                                                                      'pressed '
                                                                                                                      '[Disable] '
                                                                                                                      'on '
                                                                                                                      'the '
                                                                                                                      '[Control] '
                                                                                                                      'page?',
 '已取消固化选项, 仅下发 RAM': 'Persist option canceled — writing to RAM only',
 '固化成功 (已写 Flash)': 'Persist succeeded (written to flash)',
 '已恢复出厂默认 (Flash 参数已失效)': 'Factory defaults restored (flash parameters invalidated)',
 ' —— 设备参数已变更, 请重新 [刷新当前]': ' — device parameters changed; please [Refresh current] again',
 '动力学模型 ({n} 项)': 'Dynamics model ({n} items)',
 'v1 — 误差方向 tanh': 'v1 — error-direction tanh',
 'v2 — SE1 速度方向': 'v2 — SE1 velocity direction',
 'v2-drag — 拖动专用(零速无增益)': 'v2-drag — drag only (no gain at zero speed)',
 '—— 操作员选择**继续**': '— operator chose **continue**',
 '—— 操作员选择取消': '— operator chose cancel',
 '导出写入失败: {err}': 'Export write failed: {err}',
 '[ERR] 调参[导出] {err}': '[ERR] Tuning [Export] {err}',
 '{axis} 分量\n\n{detail}\n\n范围 {range}': '{axis} component\n\n{detail}\n\nRange {range}',
 'J{axis}.{key} 为空 — 请先 [刷新当前]': 'J{axis}.{key} is empty — click [Refresh current] first',
 '成功': 'Succeeded',
 '失败': 'Failed',
 '  · **随后固化到 Flash** (param_save, 须失能, 擦写期间 CPU 停 ~1s)\n': '  · **Then persist to flash** (param_save, '
                                                            'requires disable state, CPU stalls ~1s during '
                                                            'erase/write)\n',
 '  · ⚠ **不会固化到 Flash** —— 本次改动只在 RAM, 掉电即回退\n': '  · ⚠ **Will not persist to flash** — this change stays in '
                                                 'RAM only and reverts on power loss\n',
 '读回失败': 'Read-back failed',
 '❚❚ 冻结': '❚❚ Freeze',
 '清屏': 'Clear',
 '清空曲线窗口和导出缓冲；新数据从空窗口重新累积': 'Clear the chart window and export buffer; new data starts accumulating from an empty window',
 '导出 CSV…': 'Export CSV…',
 '导出当前窗口里勾选的关节：时间、q/dq/tau、MOS/线圈温度、驱动错误码。\n冻结状态下导出的是冻结那一刻的窗口。': 'Export the joints checked in the current '
                                                                 'window: time, q/dq/tau, MOS/coil '
                                                                 'temperature, drive error codes.\n'
                                                                 'When frozen, exports the window as of the '
                                                                 'moment of freezing.',
 '关节:': 'Joints:',
 '导出曲线窗口 CSV': 'Export plot window CSV',
 '已写出 {n} 行 → {path}': 'Wrote {n} rows → {path}',
 '▶ 继续': '▶ Resume',
 '导出 CSV': 'Export CSV',
 '当前窗口里没有数据 —— 先连接设备等几帧。': 'No data in the current window — connect the device and wait a few frames first.',
 '请至少勾选一个关节。': 'Select at least one joint.',
 '连接机械臂后显示 3D 模型': '3D model appears after connecting the robot arm',
 '3D 数字孪生': '3D digital twin',
 '等轴': 'Isometric',
 '正视': 'Front',
 '侧视': 'Side',
 '工具': 'Tool',
 '网格': 'Grid',
 '坐标轴': 'Axes',
 '正在加载 3D 模型…': 'Loading 3D model…',
 '只读 · 等待连接': 'Read-only · waiting for connection',
 '已连接 — 等待状态帧': 'Connected — waiting for status frames',
 'FAULT / 急停锁存 — 画面冻结在最后一帧': 'FAULT / emergency stop latched — view frozen on last frame',
 '未连接 — 连接机械臂后显示实时姿态': 'Not connected — connect the robot arm to show live pose',
 '台架 1J — 没有 7 轴 URDF 模型，3D 视图不适用。\n请使用总览/关节页查看 1 轴状态。': 'Bench 1J — no 7-axis URDF model; the 3D view does '
                                                         'not apply.\n'
                                                         'Use the Overview/Joints page to view 1-axis '
                                                         'status.',
 '未找到 3D 模型资产（assets/description）。\n源码运行请确认仓库包含该目录；冻结包请重新打包。': '3D model assets not found '
                                                               '(assets/description).\n'
                                                               'When running from source, make sure the '
                                                               'repository contains that directory; for a '
                                                               'frozen build, repackage.',
 '只读 · {n}J · {k}k 三角形': 'Read-only · {n}J · {k}k triangles',
 '只读 · 在线，准备加载模型': 'Read-only · online, ready to load model',
 '只读 · 离线': 'Read-only · offline',
 '未连接 — 3D 画面冻结在最后一帧': 'Not connected — 3D view frozen on last frame',
 '3D 模型加载失败：{err}': '3D model load failed: {err}',
 '3D 视图初始化失败（OpenGL）：{err}': '3D view initialization failed (OpenGL): {err}',
 '只读 · 台架 1J': 'Read-only · bench 1J',
 '界面语言': 'Interface language',
 '切换后立即生效，并记住这台机器上的选择。\n「跟随系统」= 按桌面语言自动选择；config.yaml 的 language 可改默认。': 'Takes effect immediately after '
                                                                         'switching and is remembered on '
                                                                         'this machine.\n'
                                                                         '"Follow system" = select '
                                                                         'automatically from the desktop '
                                                                         'language; config.yaml language '
                                                                         'sets the default.',
 '语言': 'Language',
 '默认跟随系统：中文桌面显示中文，其余显示英文。除非这里选过，否则以 config.yaml 的 language 为准（auto = 跟随系统）。': 'Follows the system by '
                                                                              'default: a Chinese desktop '
                                                                              'shows Chinese, everything '
                                                                              'else shows English. Unless a '
                                                                              'choice is made here, '
                                                                              'config.yaml language applies '
                                                                              '(auto = follow system).',
 '简体中文': '简体中文',
 '跟随系统': 'Follow system',
 '当前界面语言：{name}（{code}）': 'Current interface language: {name} ({code})',
 '进入零重力拖动': 'Enter zero-G drag',
 '保活周期。固件看门狗超时 0.10s，必须 <0.10 才有余量；\nSDK 默认 0.04s（2.5 倍余量）。': 'Keep-alive period. Firmware watchdog timeout '
                                                              'is 0.10s; it must be <0.10 to leave margin;\n'
                                                              'the SDK default is 0.04s (2.5x margin).',
 '未进入': 'Not engaged',
 '零重力拖动（拖动示教）': 'Zero-G drag (drag teaching)',
 '进入后臂进入重力补偿，可用手自由拖动；松手由虚拟弹簧保持位置。': 'Once engaged, the arm switches to gravity compensation and can be moved '
                                    'freely by hand; on release, a virtual spring holds its position.',
 '⚠ 固件侧靠看门狗保活：SDK 后台线程按上面的周期重发命令，界面卡死/拔线时臂会自动落到 fail-soft 持位，不会失控。': '⚠ Keep-alive relies on the firmware '
                                                                     'watchdog: an SDK background thread '
                                                                     'resends commands at the period above. '
                                                                     'If the UI hangs or the cable is '
                                                                     'pulled, the arm falls back to '
                                                                     'fail-soft hold instead of running '
                                                                     'away.',
 '⚠ 退出前先把关节推回软限位内 —— 零重力会跳过位置越限锁存，但一旦退出该锁存立刻生效，关节停在限外时重启会重新锁死。': '⚠ Push the joints back within soft limits '
                                                                 'before exiting — zero-G skips position '
                                                                 'limit latching, but the latch applies '
                                                                 'immediately on exit; joints left outside '
                                                                 'limits will latch again on restart.',
 '保活期间 SDK 会拒绝其它动作类命令（查询类不受限）；急停/失能永远可达。': 'During keep-alive the SDK rejects other motion commands (queries '
                                           'are unaffected); emergency stop/disable is always available.',
 '保活周期 (s)': 'Keep-alive period (s)',
 '退出零重力拖动': 'Exit zero-G drag',
 '拖动中（保活运行）': 'Dragging (keep-alive running)',
 '⚠ 保活中断: {err}': '⚠ Keep-alive interrupted: {err}',
 '超时保护': 'Timeout protection',
 '断线': 'Disconnected',
 '越限': 'Limit exceeded',
 '超速': 'Overspeed',
 '电机': 'Motor',
 '过温': 'Over-temperature',
 '跟随': 'Following error',
 '非有限': 'Non-finite',
 '模式': 'Mode',
 '臂': 'Arm',
 '丢帧': 'Drops',
 '接收侧丢帧：按状态帧 seq 差分累计；seq 只是帧序号，绝对值没有物理意义，原始值在整机页 [读取状态] 里可查': 'Receive-side drops, accumulated from status-frame seq gaps; seq is only a frame counter and its absolute value has no physical meaning. The raw value is on the Machine page under [Read status GET_STATUS].',
 '帧率': 'Frame rate',
 '断轴·{reason}': 'Joint lost · {reason}',
 '已解锁 — 请谨慎操作，急停随时可用': 'Unlocked — operate carefully; emergency stop is always available',
 '已锁定': 'Locked',
 '位置移动 {dpos:.3f} m（阈值 {pos_threshold}）\n姿态变化 {drot:.3f} rad（阈值 {rot_threshold}）': 'Position change '
                                                                                   '{dpos:.3f} m (threshold '
                                                                                   '{pos_threshold})\n'
                                                                                   'Orientation change '
                                                                                   '{drot:.3f} rad '
                                                                                   '(threshold '
                                                                                   '{rot_threshold})',
 'current({a}) 与 targets({b}) 关节数不一致': 'current({a}) and targets({b}) have different joint counts',
 '{joint}: 当前 {cur:.3f} → 目标 {target:.3f}（Δ {delta:.3f} rad）': '{joint}: current {cur:.3f} → target '
                                                               '{target:.3f} (Δ {delta:.3f} rad)',
 '⚠ 拿不到当前末端位姿，无法比较幅度。\n目标：{target}\n（建议先 [读取当前末端位姿] 再下发）': '⚠ Cannot get current end-effector pose; cannot '
                                                           'compare magnitude.\n'
                                                           'Target: {target}\n'
                                                           '(Suggest [Read current end-effector pose] before '
                                                           'sending)',
 '{name} 失败 [{code}]: {title}': '{name} failed [{code}]: {title}',
 '{name} 完成': '{name} complete',
 'litearm.Arm 上找不到 _a._on_status 状态钩子缝隙 —— SDK 内部结构变了。本工具依赖它把运动期间的 100Hz 状态也画到曲线上；请更新 litetool/sdk_worker.py::_attach_state_hook 以适配新版 SDK。': 'Cannot '
                                                                                                                                              'find '
                                                                                                                                              'the '
                                                                                                                                              '_a._on_status '
                                                                                                                                              'state '
                                                                                                                                              'hook '
                                                                                                                                              'seam '
                                                                                                                                              'on '
                                                                                                                                              'litearm.Arm '
                                                                                                                                              '—— '
                                                                                                                                              'the '
                                                                                                                                              'SDK '
                                                                                                                                              'internals '
                                                                                                                                              'have '
                                                                                                                                              'changed. '
                                                                                                                                              'This '
                                                                                                                                              'tool '
                                                                                                                                              'depends '
                                                                                                                                              'on '
                                                                                                                                              'it '
                                                                                                                                              'to '
                                                                                                                                              'plot '
                                                                                                                                              'the '
                                                                                                                                              '100Hz '
                                                                                                                                              'state '
                                                                                                                                              'during '
                                                                                                                                              'motion '
                                                                                                                                              'on '
                                                                                                                                              'the '
                                                                                                                                              'curve; '
                                                                                                                                              'update '
                                                                                                                                              'litetool/sdk_worker.py::_attach_state_hook '
                                                                                                                                              'to '
                                                                                                                                              'adapt '
                                                                                                                                              'to '
                                                                                                                                              'the '
                                                                                                                                              'new '
                                                                                                                                              'SDK.',
 '自动': 'Auto',
 '已连接 {port} · {fw}': 'Connected {port} · {fw}',
 '[OK] 已连接 {port} · 固件 {fw} · N={n}': '[OK] Connected {port} · firmware {fw} · N={n}',
 '急停帧已发出': 'Emergency stop frame sent',
 '接管 movej 帧已发出': 'Takeover movej frame sent',
 '[ERR] 离线: {why}': '[ERR] Offline: {why}',
 '还没有状态帧，无法取当前关节角': 'No state frame yet; cannot read current joint angles',
 '[WARN] 断线：已丢弃 {n} 条排队中的命令': '[WARN] Disconnected: dropped {n} queued commands',
 '[WARN] 关闭时所有者线程仍在执行任务（阻塞调用不可抢占），已直接释放串口': '[WARN] Owner thread was still executing a task on close '
                                            '(blocking calls cannot be preempted); serial port released '
                                            'directly',
 '需要 {n} 个关节角，收到 {got} 个': 'Expected {n} joint angles, got {got}',
 'speed 需 0..1': 'speed must be 0..1',
 '[WARN] 重连时串口枚举失败: {err}': '[WARN] Serial port enumeration failed during reconnect: {err}',
 '正在自动重连（第 {n} 次）…': 'Auto-reconnecting (attempt {n})…',
 '[OK] 已重连 {port} · 固件 {fw} · N={n}': '[OK] Reconnected {port} · firmware {fw} · N={n}',
 '已重连 {port} · {fw}': 'Reconnected {port} · {fw}',
 '[WARN] 关闭链路出错: {err}': '[WARN] Error closing link: {err}',
 '任务已被丢弃（{reason}）': 'Task dropped ({reason})',
 '[WARN] 状态读取被固件拒绝: {err}': '[WARN] Status read rejected by firmware: {err}',
 '链路异常: {err}': 'Link error: {err}',
 '未预期异常: {err}': 'Unexpected exception: {err}',
 '状态流静默 >{timeout:.1f}s': 'State stream silent >{timeout:.1f}s',
 '[WARN] 重连 {port} 失败: {err}': '[WARN] Reconnect to {port} failed: {err}',
 '[WARN] 第 {n} 次重连失败：{count} 个端口均无响应（{port}: {err}）': '[WARN] Reconnect attempt {n} failed: no response on {count} port(s) ({port}: {err})',
 '激活服务返回 HTTP {status}': 'Activation service returned HTTP {status}',
 '{field} 必须是十六进制字符串': '{field} must be a hex string',
 '{field} 需 {want} 位十六进制，给的是 {got} 位': '{field} must be {want} hex digits, got {got}',
 '{field} 必须是整数': '{field} must be an integer',
 '{field} 超出 u32 范围: {value}': '{field} is out of u32 range: {value}',
 '凭据文件的内容不是一个 JSON 对象': 'Credential file does not contain a JSON object',
 '凭据文件缺少 format 字段': 'Credential file is missing the format field',
 '凭据格式为 {fmt}，当前上位机只认 {want}（请升级上位机）': 'Credential format is {fmt}, but this host tool only supports {want} '
                                       '(please upgrade the host tool)',
 '这份凭据是给 {uid} 的，当前这台机器是 {actual}': 'This credential is for {uid}, but this machine is {actual}',
 'flags 只允许 bit0，给的是 0x{flags:X}': 'flags allows only bit0, got 0x{flags:X}',
 '字段 phone 格式不正确：需为 11 位手机号': 'Field phone is invalid: must be an 11-digit mobile number',
 '字段 email 格式不正确：例如 name@example.com': 'Field email is invalid: e.g. name@example.com',
 '字段 name 格式不正确：只允许文字（2-32 字），不能含数字': 'Field name is invalid: letters only (2-32 characters), no digits',
 '设备 UID 需为 24 位十六进制': 'Device UID must be 24 hex digits',
 '未同意《激活注册信息同意书》—— 请先阅读并同意': 'Activation Registration Consent not accepted —— please read and accept it '
                             'first',
 '缺少注册信息': 'Missing registration information',
 '[activation] 内部通道令牌只在 HTTPS 上发送；本次按正式请求发送': '[activation] Internal-channel token is only sent over HTTPS; '
                                              'sending as a regular request this time',
 '未配置激活服务地址 —— 请用 --activation-url 指定': 'Activation service URL not configured —— specify it with '
                                        '--activation-url',
 '{field} 含非十六进制字符': '{field} contains non-hex characters',
 '凭据文件缺少 {field} 字段': 'Credential file is missing the {field} field',
 '字段 {field} 必须是文本': 'Field {field} must be text',
 '缺少字段 {field}': 'Missing field {field}',
 '字段 {field} 过长（上限 {max} 字）': 'Field {field} is too long (max {max} characters)',
 '字段 {field} 至少 {min} 字': 'Field {field} must be at least {min} characters',
 '连不上激活服务: {detail}': 'Cannot reach activation service: {detail}',
 '激活服务返回的不是合法 JSON': 'Activation service returned invalid JSON',
 '激活服务返回的凭据不可用: {detail}': 'Credential returned by activation service is unusable: {detail}',
 '这不是一份凭据文件（不是 JSON）': 'This is not a credential file (not JSON)',
 '{name} 失败: {err}': '{name} failed: {err}',
 'LiteGrip 仅支持 Linux（SocketCAN）': 'LiteGrip supports Linux only (SocketCAN)',
 '[OK] 夹爪已连接 {channel} CAN ID=0x{can_id:02X}': '[OK] Gripper connected {channel} CAN ID=0x{can_id:02X}',
 '停止/释放': 'Stop/Release',
 ' · 已失能并中止在途动作': ' · disabled and aborted in-flight motion',
 ' · 已丢弃 {n} 条排队任务': ' · dropped {n} queued tasks',
 '停止': 'Stop',
 '夹爪使能': 'Gripper enable',
 '夹爪失能': 'Gripper disable',
 '夹爪张开': 'Gripper open',
 '夹爪闭合': 'Gripper close',
 '夹爪抓取 {force}N/{hold}s': 'Gripper grasp {force}N/{hold}s',
 '夹爪写零（不可逆）': 'Gripper zero write (irreversible)',
 '夹爪两端标定': 'Gripper two-end calibration',
 '保存标定': 'Save calibration',
 '加载标定': 'Load calibration',
 '刷新夹爪状态': 'Refresh gripper status',
 '[ERR] 夹爪离线: {why}': '[ERR] Gripper offline: {why}',
 '未安装 litegrip-python: {err}': 'litegrip-python not installed: {err}',
 '夹爪已连接 {channel}（{fw}）': 'Gripper connected {channel} ({fw})',
 '夹爪已连接 {channel}': 'Gripper connected {channel}',
 '夹爪已断开': 'Gripper disconnected',
 '夹爪未连接': 'Gripper not connected',
 '夹爪不可用 — {why}。连接按钮已禁用。': 'Gripper unavailable — {why}. The connect button is disabled.',
 '不可用：{why}': 'Unavailable: {why}',
 '零力矩帧已发出': 'Zero-torque frame sent',
 '[WARN] 夹爪断开出错: {err}': '[WARN] Error disconnecting gripper: {err}',
 '零力矩帧已发出，但失能失败（在途动作可能继续）: {err}': 'Zero-torque frame sent, but disable failed (in-flight motion may '
                                   'continue): {err}',
 '[WARN] 夹爪状态读取失败: {err}': '[WARN] Gripper status read failed: {err}',
 '[WARN] 夹爪保活帧发送失败: {err}': '[WARN] Failed to send gripper keep-alive frame: {err}',
 'SDK 返回 ok=False（err={code}）': 'SDK returned ok=False (err={code})',
 'SDK 返回 ok=False': 'SDK returned ok=False',
 'SDK 返回 False': 'SDK returned False',
 '任务后电机故障 err=0x{code:02X}（{code}）': 'Motor fault after the task: err=0x{code:02X} ({code})',
 '不兼容的 litegrip-python': 'Incompatible litegrip-python',
 '不支持（litegrip-python 缺少数据新鲜度）': 'unsupported (litegrip-python has no data freshness)',
 '不能发送保活帧': 'cannot send keep-alive frames',
 '缺少 refresh_status()': 'refresh_status() is missing',
 '状态快照缺少新鲜度字段': 'the state snapshot has no freshness fields',
 '[WARN] 已安装的 litegrip-python 不兼容：{gaps}；请安装 PyPI 的 litegrip-python>=1.3.1': '[WARN] Installed litegrip-python is incompatible: {gaps}; install litegrip-python>=1.3.1 from PyPI',
 '已安装的 litegrip-python 不能发送保活帧，使能后约 100 ms 即报通信丢失': 'Installed litegrip-python cannot send keep-alive frames; the motor reports a communication loss ~100 ms after enable',
 '已安装的 litegrip-python 缺少 refresh_status()（需要 >=1.3.1）': 'Installed litegrip-python has no refresh_status() (>=1.3.1 required)',
 '已按停止/释放中止{detail}': 'Aborted via Stop/Release{detail}',
 '固件无此命令（未实现）': 'Firmware does not support this command (not implemented)',
 '载荷过短（参数校验不通过，未执行）': 'Payload too short (parameter validation failed, not executed)',
 '数值非法（NaN/超限），固件已拒绝': 'Invalid value (NaN/out of range); firmware rejected it',
 '未就绪/未使能（反馈未齐可重试；运动命令需先 enable）': 'Not ready/not enabled (retry once feedback is complete; motion commands '
                                   'need enable first)',
 '需先 disable（先失磁再做此操作）': 'Must disable first (de-energize before this operation)',
 '忙（上一条命令/IK 求解仍在执行）': 'Busy (previous command or IK solve still running)',
 '锁存中，须先 reset 复位（EMERGENCY/单轴故障，重试无效）': 'Latched; reset first (EMERGENCY/single-axis fault, retrying is '
                                         'ineffective)',
 '掩码不符（本会话漏写或写错了 body）': 'Mask mismatch (body missing or wrong in this session)',
 '超时/无应答': 'Timeout/no response',
 'get_ff_vec item 1 读回被拒: {err}': 'get_ff_vec item 1 read-back rejected: {err}',
 '参数读回无应答 (get_ff_vec item 1): {err}': 'No response to parameter read-back (get_ff_vec item 1): {err}',
 'get_ff_scalar item 1 读回被拒: {err}': 'get_ff_scalar item 1 read-back rejected: {err}',
 '参数读回无应答 (get_ff_scalar item 1): {err}': 'No response to parameter read-back (get_ff_scalar item 1): {err}',
 'ff_mask 读回失败 (get_ff_mask): {err}': 'ff_mask read-back failed (get_ff_mask): {err}',
 '固件不支持参数读回 (0x2B) —— 需更新固件': 'Firmware does not support parameter read-back (0x2B) —— update the firmware',
 'get_ff_vec item {item} 读回被拒: {err}': 'get_ff_vec item {item} read-back rejected: {err}',
 'get_ff_vec item {item} 读回失败: {err}': 'get_ff_vec item {item} read-back failed: {err}',
 '固件不支持参数读回 (0x2C) —— 需更新固件': 'Firmware does not support parameter read-back (0x2C) —— update the firmware',
 'get_ff_scalar item {item} 读回被拒: {err}': 'get_ff_scalar item {item} read-back rejected: {err}',
 'get_ff_scalar item {item} 读回失败: {err}': 'get_ff_scalar item {item} read-back failed: {err}',
 'J{axis} 读回失败 (get_joint_param): {err}': 'J{axis} read-back failed (get_joint_param): {err}',
 '{key} 读回失败 (get_ff_scalar): {err}': '{key} read-back failed (get_ff_scalar): {err}',
 '模型 jm 长度 {got} != {want}': 'Model jm length {got} != {want}',
 '模型 body 须为 {n} 个, 实际 {got}': 'Model body must have {n} entries, got {got}',
 'jm 须为 {n} 个, 实际 {got}': 'jm must have {n} entries, got {got}',
 '载荷过短': 'Payload too short',
 '数值非法（NaN/超限/零模型），固件已拒绝': 'Invalid value (NaN/out of range/zero model); firmware rejected it',
 '需先失能（模型 commit/回退要求失能态）': 'Must disable first (model commit/rollback requires disabled state)',
 '忙（flash 正在擦写）': 'Busy (flash is being erased/written)',
 '模型 body{i} 长度 {got} != {want}': 'Model body{i} length {got} != {want}',
 '模型 jm 读回失败: {err}': 'Model jm read-back failed: {err}',
 '模型状态读回失败: {err}': 'Model status read-back failed: {err}',
 ' 参数个数 ': ' parameter count ',
 'body{i} 写入被拒': 'body{i} write rejected',
 'jm 个数 ': 'jm count ',
 'jm 写入被拒': 'jm write rejected',
 'body{i} 须为 {n} 个, 实际 {got}': 'body{i} must have {n} values, got {got}',
 'body{i} 是 ee 固定体 (payload 复合位), 质量必须为 0, 实际 {value}': 'body{i} is the fixed ee body (payload composite), '
                                                        'mass must be 0, got {value}',
 '模型 body{i} 读回失败: {err}': 'Model body{i} read-back failed: {err}',
 'body{i}.{key} = {value} 非有限或超出 ±{limit:g}': 'body{i}.{key} = {value} is not finite or exceeds ±{limit:g}',
 'jm.J{axis} = {value} 非有限或超出 ±{limit:g}': 'jm.J{axis} = {value} is not finite or exceeds ±{limit:g}',
 '无 CDC 写口 (编译期常量)': 'No CDC write port (compile-time constant)',
 '连杆几何, 同型号恒定, 本设计不改': 'Link geometry, constant for a given model, not changed by this design',
 '非运行时参数': 'Not a runtime parameter',
 '轴配置 (方向/编码器/减速比), 编译期常量': 'Axis configuration (direction/encoder/gear ratio), compile-time constant',
 'HYY 控制器配置, 非辨识产物 (本机用自身口径) ': 'HYY controller configuration, not an identification result (this unit uses '
                                'its own values) ',
 '检测到 <b>{n}</b> 个关节的<b>正、反方向库仑摩擦严重不对称</b><br>判据: 比值 &gt; {ratio:g} 且差值 ≥ {delta:g} Nm': 'Detected <b>severe '
                                                                                         'Coulomb friction '
                                                                                         'asymmetry between '
                                                                                         'forward and '
                                                                                         'reverse '
                                                                                         'directions</b> on '
                                                                                         '<b>{n}</b> '
                                                                                         'joints<br>Criterion: '
                                                                                         'ratio &gt; '
                                                                                         '{ratio:g} and '
                                                                                         'difference ≥ '
                                                                                         '{delta:g} Nm',
 '顶层': 'Top level',
 '{where} 缺字段 `{key}`': '{where} is missing field `{key}`',
 '{where}.{key} 须为数值, 实际 {value}': '{where}.{key} must be numeric, got {value}',
 '{where}.{key} 非有限 ({value})': '{where}.{key} is not finite ({value})',
 'yaml 顶层须为对象': 'yaml top level must be an object',
 'robot_group.robot 须为非空数组': 'robot_group.robot must be a non-empty array',
 'robot[0].joint 须为长度 {n} 的数组 (J1..J7, 顺序即关节号), 实际 {got}': 'robot[0].joint must be an array of length {n} '
                                                           '(J1..J7, order is joint number), got {got}',
 'robot[0].gravity 模长 {mag:.3f} < 1.0 m/s² —— 非法': 'robot[0].gravity magnitude {mag:.3f} < 1.0 m/s² — '
                                                   'invalid',
 '{where}.{key} 不在参数目录中 (既非关节项也非全局项)': '{where}.{key} is not in the parameter catalog (neither a joint entry '
                                       'nor a global entry)',
 '尚无设备基线 —— 请先点 [刷新当前] 再导入 (导入需要基线补齐未映射字段)': 'No device baseline yet — click [Refresh Current] before '
                                             'importing (import uses the baseline to fill unmapped fields)',
 '&nbsp;&nbsp;J{joint}:&nbsp; |fc0| = <b>{a:.3f}</b> Nm , |fc1| = <b>{b:.3f}</b> Nm<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;比值 <b>{ratio}</b> , 差值 {delta:.3f} Nm': '&nbsp;&nbsp;J{joint}:&nbsp; '
                                                                                                                                                                               '|fc0| '
                                                                                                                                                                               '= '
                                                                                                                                                                               '<b>{a:.3f}</b> '
                                                                                                                                                                               'Nm, '
                                                                                                                                                                               '|fc1| '
                                                                                                                                                                               '= '
                                                                                                                                                                               '<b>{b:.3f}</b> '
                                                                                                                                                                               'Nm<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;ratio '
                                                                                                                                                                               '<b>{ratio}</b>, '
                                                                                                                                                                               'difference '
                                                                                                                                                                               '{delta:.3f} '
                                                                                                                                                                               'Nm',
 '读取/解析 yaml 失败: {err}': 'Failed to read/parse yaml: {err}',
 '{where} 须为对象': '{where} must be an object',
 '{where}: axis.id={jid} 与数组下标 {i} 不一致 —— 顺序即关节号, 拒绝导入': '{where}: axis.id={jid} does not match array index '
                                                         '{i} — order is the joint number; import refused',
 '{where}.axis: smin({lo}) 须 < smax({hi})': '{where}.axis: smin({lo}) must be < smax({hi})',
 '{where}.{key} 在设备基线上为空 —— 台架上 J2..J7 无读回值。导入需要整臂基线': '{where}.{key} is empty in the device baseline — '
                                                       'J2..J7 have no read-back values on this bench. '
                                                       'Import requires a full-arm baseline',
 '未登记 —— 需裁决': 'Not registered — decision needed',
 '{name} · {size} B · 版本 {version} · sha256 {sha}': '{name} · {size} B · version {version} · sha256 {sha}',
 '镜像版本 {expected}, 但设备复位后报 {version} —— 烧录本身已通过读回校验, 请核对这份镜像是否选错': 'Image version {expected}, but the device '
                                                                   'reports {version} after reset — the '
                                                                   'flash itself passed read-back '
                                                                   'verification; check whether the wrong '
                                                                   'image was selected',
 '完成 · 设备报版本 {version}': 'Done · device reports version {version}',
 '升级完成并通过读回校验': 'Upgrade complete; read-back verification passed',
 '已取消（尚未开始）': 'Cancelled (not started)',
 '开始烧录': 'Starting flash',
 '等待串口重新枚举并重建会话': 'Waiting for the serial port to re-enumerate and the session to rebuild',
 '失败后复位回应用 ...': 'Resetting back to application after failure ...',
 '失能全部关节': 'Disabling all joints',
 '发送 CMD_ENTER_DFU (0x15)': 'Sending CMD_ENTER_DFU (0x15)',
 '打开 DFU 设备 (0483:DF11)': 'Opening DFU device (0483:DF11)',
 '等待 DFU 设备 (0483:DF11) 枚举': 'Waiting for DFU device (0483:DF11) to enumerate',
 '复位回应用（烧录已完成, 取消不再生效）': 'Resetting back to application (flash complete; cancel no longer applies)',
 '复位回应用也失败 ({detail}) —— 板子可能停在 bootloader, 断电重上电即可': 'Reset back to application also failed ({detail}) — '
                                                      'the board may be stuck in the bootloader; power-cycle '
                                                      'it',
 '机械臂在 {timeout:.0f}s 内没有失能 —— 不冒险进入 DFU (跳转会停 TIM3, 电机 100ms 松开, 有重力负载会下垂)': 'Robot arm did not disable '
                                                                              'within {timeout:.0f}s — not '
                                                                              'risking DFU entry (the jump '
                                                                              'stops TIM3, motors release in '
                                                                              '100ms, and joints will sag '
                                                                              'under gravity)',
 '等 {timeout:.0f}s 没等到 DFU 设备 (0483:DF11) —— 检查 USB 线; Windows 上还需要 ST 的 WinUSB 驱动': 'No DFU device '
                                                                                     '(0483:DF11) appeared '
                                                                                     'within {timeout:.0f}s '
                                                                                     '— check the USB cable; '
                                                                                     'on Windows you also '
                                                                                     "need ST's WinUSB "
                                                                                     'driver',
 '固件已写入并通过读回校验, 但 {window:.0f}s 内没能重新连上 ({attempts} 次): {last} —— 断电重上电即可': 'Firmware written and passed '
                                                                            'read-back verification, but '
                                                                            'could not reconnect within '
                                                                            '{window:.0f}s ({attempts} '
                                                                            'attempts): {last} — power-cycle '
                                                                            'the board',
 '机械臂未连接 —— 请先连接设备': 'Robot arm not connected — connect the device first',
 '进入 DFU': 'Enter DFU',
 'DFU 设备在, 但当前用户打不开它 (打开时报 Access denied)。Linux 上需要一条 udev 规则：SUBSYSTEM=="usb", ATTR{idVendor}=="0483", ATTR{idProduct}=="df11", MODE="0666"': 'DFU '
                                                                                                                                               'device '
                                                                                                                                               'is '
                                                                                                                                               'present, '
                                                                                                                                               'but '
                                                                                                                                               'the '
                                                                                                                                               'current '
                                                                                                                                               'user '
                                                                                                                                               'cannot '
                                                                                                                                               'open '
                                                                                                                                               'it '
                                                                                                                                               '(Access '
                                                                                                                                               'denied '
                                                                                                                                               'on '
                                                                                                                                               'open). '
                                                                                                                                               'On '
                                                                                                                                               'Linux '
                                                                                                                                               'a '
                                                                                                                                               'udev '
                                                                                                                                               'rule '
                                                                                                                                               'is '
                                                                                                                                               'required: '
                                                                                                                                               'SUBSYSTEM=="usb", '
                                                                                                                                               'ATTR{idVendor}=="0483", '
                                                                                                                                               'ATTR{idProduct}=="df11", '
                                                                                                                                               'MODE="0666"',
 '没有可用的 DFU 设备': 'No usable DFU device',
 '{name} 超时': '{name} timed out',
 '{name} 没有结果': '{name} returned no result',
 '没有检测到处于 DFU (0483:DF11) 的板子 —— 它可能刚被拔掉, 或已经复位回应用态': 'No board detected in DFU mode (0483:DF11) — it may '
                                                      'have just been unplugged, or already reset back to '
                                                      'the application',
 '失能失败: {err}': 'Disable failed: {err}',
 '已取消': 'Cancelled',
 '已取消 (镜像已写入)': 'Cancelled (image already written)',
 '[WARN] 关闭串口失败: {err}': '[WARN] Failed to close serial port: {err}',
 '无法枚举 USB 设备: {detail}': 'Cannot enumerate USB devices: {detail}',
 '没有解析到任何数据记录': 'No data records found',
 'BIN 文件为空': 'BIN file is empty',
 '镜像里有 {n} 个不同版本串: {hits}': 'Image contains {n} different version strings: {hits}',
 '烧录基址 0x': 'Flash base address 0x',
 ' 未对齐到 ': ' is not aligned to ',
 'BIN 长度 ': 'BIN length ',
 ' B 超出 Flash 上界 0x': ' B exceeds flash upper bound 0x',
 ' (从 0x': ' (space available from 0x',
 ' 起可用 ': ', ',
 '镜像里未找到 Litearm* 版本串 (固件过旧? 版本宏被改过?)': 'No Litearm* version string found in the image (firmware too old? '
                                        'version macro changed?)',
 '镜像起始地址 0x': 'Image start address 0x',
 ' 不是应用基址 0x': ' is not the application base address 0x',
 ' —— 应用只能烧到 0x': ' — the application can only be flashed to 0x',
 '镜像结束地址 0x': 'Image end address 0x',
 ' 超出 Flash 上界 0x': ' exceeds flash upper bound 0x',
 ' (共 ': ' (total ',
 '镜像覆盖受保护扇区 0x': 'Image covers protected sector 0x',
 ' —— 扇区 6 是许可证 (magic LTC1), 扇区 7 是出厂标定 (magic LTP1), 两者只存在于设备上, 擦掉不可恢复。这份镜像不能用。': ' — sector 6 is the '
                                                                                    'license (magic LTC1), '
                                                                                    'sector 7 is the factory '
                                                                                    'calibration (magic '
                                                                                    'LTP1); both exist only '
                                                                                    'on the device and '
                                                                                    'cannot be recovered '
                                                                                    'once erased. This image '
                                                                                    'cannot be used.',
 '第 ': 'Line ',
 " 行不以 ':' 开头": " does not start with ':'",
 ' 行过短': ' is too short',
 ' 行校验和错误': ' has a checksum error',
 ' 行长度字段与实际不符': ' has a length field that does not match the data',
 ' 行含非十六进制字符: ': ' contains non-hex characters: ',
 '不是 Intel HEX 文本（也不是 .bin）: ': 'Not Intel HEX text (and not .bin): ',
 '（这份文件既不是合法 HEX，也不是 .bin）': ' (this file is neither valid HEX nor .bin)',
 ' 行: 地址 0x': ': address 0x',
 ' 重复定义': ' is defined more than once',
 ' 行: 未知记录类型 0x': ': unknown record type 0x',
 '假件 (--fake / 测试)': 'Fake (--fake / test)',
 '假件: 读回校验失败 (首个不一致处 0x08000100)': 'Fake: read-back verification failed (first mismatch at 0x08000100)',
 '✓ 读回校验通过 (': '✓ Read-back verification passed (',
 ' B 逐字节一致, 假件)': ' B matched byte-for-byte, fake)',
 '写入 ': 'Writing ',
 ' B (假件)': ' B (fake)',
 '✔ LiteArm STM32（板载 CDC）— {desc}': '✔ LiteArm STM32 (onboard CDC) — {desc}',
 '{dev}（系统串口，非 USB）': '{dev} (system serial port, not USB)',
 'USB 串口': 'USB serial port',
 '{name} 有 {rows} 行，时间轴有 {n} 行 —— 拒绝导出错位数据': '{name} has {rows} rows but the timeline has {n} rows — '
                                             'refusing to export misaligned data',
 '曲线窗口里没有数据 —— 连接后等几帧再导出': 'No data in the plot window — connect, wait a few frames, then export',
 'joint_fault 有 {rows} 行，时间轴有 {n} 行': 'joint_fault has {rows} rows, timeline has {n} rows',
 '还没有读回采集数据 —— 先 [读回并预览] 再导出': 'No captured data read back yet — use [Read Back & Preview] before exporting',
 '控制频率必须为正: {hz}': 'Control frequency must be positive: {hz}',
 '{name} 第 {row} 行有 {got} 列，期望 {want} —— 拒绝导出错位数据': '{name} row {row} has {got} columns, expected {want} — '
                                                    'refusing to export misaligned data',
 '关节索引 {j} 超出 0..{last}': 'Joint index {j} out of range 0..{last}',
 '第 {i} 拍各字段轴数不一致 —— 拒绝导出错位数据': 'Frame {i} has inconsistent axis counts across fields — refusing to export '
                                'misaligned data',
 '[activation] --activation-url 缺少值；使用默认地址': '[activation] --activation-url is missing a value; using the '
                                             'default address',
 '[lang] 不认识的 --lang=': '[lang] unrecognized --lang=',
 '；支持 zh / en': '; supported: zh / en',
 'LiteArm Tool 已在运行，已切换到已有窗口。': 'LiteArm Tool is already running; switched to the existing window.',
 '已有实例在运行，已为你切换到该窗口。\n同一时间只允许一个上位机占用串口。': 'An instance is already running; switched you to that window.\n'
                                          'Only one host tool may hold the serial port at a time.',
 '[WARN] 单实例锁不可用: {why}': '[WARN] Single-instance lock unavailable: {why}',
 '锁文件不可用': 'Lock file unavailable',
 '未知错误': 'Unknown error',
 '设备已使能 —— 请先失能，再提交激活': 'Device is enabled — disable it before submitting activation',
 '[lang] --lang 缺少值；使用配置/系统语言': '[lang] --lang has no value; using the configured/system language',
 '未解析': 'unresolved',
 'pyusb 自带 libusb': 'pyusb bundled libusb',
 '设置地址指针 (擦除前) ...': 'setting address pointer (before erase) ...',
 '设置地址指针 (写数据前) ...': 'setting address pointer (before writing) ...',
 '擦除扇区 {k} (@0x{addr:08X}) ...': 'erasing sector {k} (@0x{addr:08X}) ...',
 '写入 {off}/{total} B (块 {block}) ...': 'writing {off}/{total} B (block {block}) ...',
 '结束 (manifest) ...': 'finishing (manifest) ...',
 '读回校验 ...': 'read-back verification ...',
 '擦除扇区 0x{addr:08X} 耗时 {busy:.2f} s ✓ (忙时长下界通过; 本机无 UPLOAD, 无法再读回复核)': 'erased sector 0x{addr:08X} in '
                                                                       '{busy:.2f} s ✓ (busy-time lower '
                                                                       'bound passed; no UPLOAD on this '
                                                                       'device, cannot read back to '
                                                                       're-check)',
 '擦除扇区 0x{addr:08X} 耗时 {busy:.2f} s, 读回复核全 0xFF ✓': 'erased sector 0x{addr:08X} in {busy:.2f} s; read-back '
                                                    'is all 0xFF ✓',
 '未安装 pyusb (pip install pyusb)': 'pyusb is not installed (pip install pyusb)',
 '找不到 libusb 后端 (pip install libusb-package)': 'no libusb backend found (pip install libusb-package)',
 '✓ 读回校验通过 ({n} B 逐字节一致, 假件)': '✓ read-back verified ({n} B byte-for-byte, fake device)',
 '写入 {n} B (假件)': 'wrote {n} B (fake device)',
 '{label}  (x, y, z)': '{label}  (x, y, z)',
 '值': 'value',
 '② 安装姿态与向量（{unit}）': '② Mounting orientation and vector ({unit})',
 '[lang] 不认识的 --lang={value}；支持 zh / en': '[lang] unknown --lang={value}; supported values are zh / en',
 '写入 {done}/{total} B (假件)': 'wrote {done}/{total} B (fake device)',
 'body{i} 参数个数 {got} != {want}': 'body{i} parameter count {got} != {want}',
 'jm 个数 {got} != {want}': 'jm count {got} != {want}',
 '已失能': 'Disabled',
 '已连接 — 参数已读取，可编辑/下发': 'Connected — parameters loaded; editing/sending enabled',
 '已读回 {n} 拍': 'Read back {n} ticks',
 '录制中…': 'Recording…',
 '运动限制': 'Motion limits',
 '逐关节 speed/vel/acc/jerk（RAM-only，0x0D/0x0E）': 'Per-joint speed/vel/acc/jerk (RAM-only, 0x0D/0x0E)',
 'speed_limit 命令速度上限': 'speed_limit command speed cap',
 'vel_max 安全速度包络': 'vel_max safety speed envelope',
 'acc_max 加速度上限': 'acc_max acceleration cap',
 'jerk 加加速度上限': 'jerk jerk cap',
 '读取当前': 'Read current',
 '写入全部': 'Write all',
 '逐关节运动限制（RAM-only）': 'Per-joint motion limits (RAM-only)',
 '读取中…': 'Reading…',
 '运动限制读取': 'Motion limits read',
 '运动限制写入': 'Motion limits write',
 '这四项只写固件 RAM：重启回编译期默认表；不会随 save_params() 持久化。长期值请改固件 defaults.c 的逐关节表。': 'These four fields are RAM-only: a reboot restores the compiled-in table and save_params() does not persist them. Edit defaults.c for long-term values.',
 'tau_max 不在这里 —— 它仍走 0x22，在 [参数表] 页修改并可保存。': 'tau_max is not here — it still uses 0x22 and can be edited and persisted on the Parameters page.',
 '0x08 joint-follow 使用 0x0A 的另一组 vel_max，不受本页影响。': '0x08 joint-follow uses a separate vel_max from 0x0A and is not affected by this page.',
 '1.14.3 硬件上限：J1/J2 6.283、J3/J4 5.864、J5~J7 20.944 rad/s。vel_max 同时是超速判据（1.5×）的包络；运动中降低它可能立即触发超速锁存。': '1.14.3 hardware limits: J1/J2 6.283, J3/J4 5.864, J5~J7 20.944 rad/s. vel_max is also the overspeed envelope (1.5×); lowering it while moving may latch overspeed immediately.',
 '已读取 ': 'Read ',
 ' 个关节（RAM 当前生效值）': ' joints (current RAM values)',
 '[OK] 运动限制读取: ': '[OK] Motion limits read: ',
 ' 关节': ' joints',
 '有非法单元格（标红），未发送任何帧': 'Invalid cells (marked red); no frame was sent',
 ' 个关节…': ' joints…',
 '当前 litearm SDK 没有 get_joint_motion（0x0E）；请升级到包含 0x0D/0x0E 的 litearm-python': 'The current litearm SDK lacks get_joint_motion (0x0E); upgrade litearm-python to a version with 0x0D/0x0E',
 '读取失败: ': 'Read failed: ',
 '[ERR] 运动限制读取: ': '[ERR] Motion limits read: ',
 '当前 litearm SDK 没有 set_joint_motion（0x0D）；请升级到包含 0x0D/0x0E 的 litearm-python': 'The current litearm SDK lacks set_joint_motion (0x0D); upgrade litearm-python to a version with 0x0D/0x0E',
 '写入失败: ': 'Write failed: ',
 '[ERR] 运动限制写入: ': '[ERR] Motion limits write: ',
 '部分失败: ': 'Partial failure: ',
 '[ERR] 运动限制写入失败: ': '[ERR] Motion limits write failed: ',
 '已写入 ': 'Wrote ',
 ' 个关节（RAM，重启回默认）': ' joints (RAM; reboot restores defaults)',
 '[OK] 运动限制写入: ': '[OK] Motion limits write: ',
 'speed_limit 必须 <= vel_max': 'speed_limit must be <= vel_max',
 ': 范围 [': ': range [',
 ': 不是有效数字': ': not a valid number',
 '参数': 'Parameter',
 'speed_limit 命令速度上限 (rad/s)': 'speed_limit command speed cap (rad/s)',
 'vel_max 安全速度包络 (rad/s)': 'vel_max safety speed envelope (rad/s)',
 'acc_max 加速度上限 (rad/s²)': 'acc_max acceleration cap (rad/s²)',
 'jerk 加加速度上限 (rad/s³)': 'jerk jerk cap (rad/s³)',
 '读取失败: {err}': 'Read failed: {err}',
 '已读取 {n} 个关节（RAM 当前生效值）': 'Read {n} joints (current RAM values)',
 '有非法单元格（标红），未发送任何帧': 'Invalid cells (marked red); no frame was sent',
 '写入 {n} 个关节…': 'Writing {n} joints…',
 '写入失败: {err}': 'Write failed: {err}',
 '部分失败: {txt}': 'Partial failure: {txt}',
 '已写入 {n} 个关节（RAM，重启回默认）': 'Wrote {n} joints (RAM; reboot restores defaults)',
 '[ERR] 运动限制读取: {err}': '[ERR] Motion limits read: {err}',
 '[OK] 运动限制读取: {n} 关节': '[OK] Motion limits read: {n} joints',
 '[ERR] 运动限制写入: {err}': '[ERR] Motion limits write: {err}',
 '[ERR] 运动限制写入失败: {txt}': '[ERR] Motion limits write failed: {txt}',
 '[OK] 运动限制写入: {n} 关节': '[OK] Motion limits write: {n} joints',
 '{label}: 不是有效数字': '{label}: not a valid number',
 '{label}: 范围 [{lo}, {hi}] {unit}': '{label}: range [{lo}, {hi}] {unit}',
 '读取 IMU（20 帧平均）': 'Read IMU (20-frame average)',
 '查询固件 0x0F GET_IMU（只读，不改变设备状态）。\n将 STM32 板与机械臂底座按约定方向对齐（IMU 坐标 = base 坐标），保持静止后读取；固件返回的 gravity_base 已换算到 base 系。': 'Query firmware 0x0F GET_IMU (read-only; does not change device state).\nAlign the STM32 board with the robot base using the agreed orientation (IMU frame = base frame), hold still, then read; the firmware returns gravity_base already converted to the base frame.',
 '填入 gravity（归一化到 9.81）': 'Fill gravity (normalized to 9.81)',
 '把 IMU 测得的重力方向填入 ③ 的 gravity 向量；模长固定为 9.81 m/s²。\n只改控件，不下发 —— 之后仍需按 ④ 的流程失能后下发并固化。': 'Fill the gravity vector in ③ with the IMU-measured gravity direction; magnitude is fixed to 9.81 m/s².\nThis only edits the fields and sends nothing — disarm and apply/persist through ④ afterwards.',
 '② 板载 IMU 识别重力方向（可选）': '② Detect gravity direction with onboard IMU (optional)',
 '③ 安装姿态与向量（{unit}）': '③ Mounting orientation and vector ({unit})',
 '④ 读 / 下发 / 固化': '④ Read / Apply / Persist',
 'IMU 读取完成：有效 {valid}/{total}，{motion}': 'IMU read complete: {valid}/{total} valid, {motion}',
 '已填入 gravity 向量（来自 IMU，归一化到 9.81）': 'Filled gravity vector from IMU (normalized to 9.81)',
 'IMU：—（尚未读取）': 'IMU: — (not read yet)',
 '将 STM32 板与机械臂底座按约定方向对齐（IMU 坐标 = base 坐标），保持静止后读取；只读查询，不改变设备状态。gravity_base 由固件换算到 base 系。': 'Align the STM32 board with the robot base using the agreed orientation (IMU frame = base frame) and read while holding still; this is a read-only query and does not change device state. gravity_base is converted to the base frame by the firmware.',
 '静止': 'Stationary',
 '⚠ 检测到运动，请静止后重读': '⚠ Motion detected; hold still and read again',
 '有效 {valid}/{total}  err={err}  {motion}\ngravity_base（原始）：({gx:+.4f}, {gy:+.4f}, {gz:+.4f}) m/s²  |g|={gmag:.4f}\n归一化到 9.81：({nx:+.4f}, {ny:+.4f}, {nz:+.4f}) m/s²\naccel：({ax:+.3f}, {ay:+.3f}, {az:+.3f})  σ=({sx:.3f}, {sy:.3f}, {sz:.3f}) m/s²\ngyro：({wx:+.4f}, {wy:+.4f}, {wz:+.4f}) rad/s   温度：{temp:.2f} °C   tick={tick} ms': 'valid {valid}/{total}  err={err}  {motion}\ngravity_base (raw): ({gx:+.4f}, {gy:+.4f}, {gz:+.4f}) m/s²  |g|={gmag:.4f}\nNormalized to 9.81: ({nx:+.4f}, {ny:+.4f}, {nz:+.4f}) m/s²\naccel: ({ax:+.3f}, {ay:+.3f}, {az:+.3f})  σ=({sx:.3f}, {sy:.3f}, {sz:.3f}) m/s²\ngyro: ({wx:+.4f}, {wy:+.4f}, {wz:+.4f}) rad/s   temp: {temp:.2f} °C   tick={tick} ms',
 '读取 IMU': 'Read IMU',
 '⚠ 检测到运动': '⚠ Motion detected',
 '已拒绝 — IMU 样本不可用（未静止或有效帧不足），请静止后重读': 'Rejected — IMU sample unusable (moving or too few valid frames); hold still and read again',
 '[WARN] IMU 样本不可用：有效 {valid}/{total}，|g|={mag:.4f} m/s²，accel σmax={sd:.3f} m/s²，gyro |ω|={gyr:.4f} rad/s；请静止后重读': '[WARN] IMU sample unusable: {valid}/{total} valid, |g|={mag:.4f} m/s², accel σmax={sd:.3f} m/s², gyro |ω|={gyr:.4f} rad/s; hold still and read again',
 'IMU 读取被固件拒绝 (code 0x{code:02X})': 'IMU read rejected by firmware (code 0x{code:02X})',
 'IMU 无可用的有效帧 (err={err})': 'IMU has no valid frames (err={err})',
 'IMU 应答长度非法: {n} 字节（应为 {want}）': 'Invalid IMU response length: {n} bytes (expected {want})',
 'IMU 应答 header 非法: 0x{h:02X}（应为 0x{want:02X}）': 'Invalid IMU response header: 0x{h:02X} (expected 0x{want:02X})',
 'IMU 数值非法 (NaN/Inf)': 'Invalid IMU value (NaN/Inf)',
 'IMU 返回值格式非法': 'Invalid IMU return value format',
 '当前 SDK 不支持 IMU 查询 (缺少 0x0F 原始查询接口)': 'The current SDK does not support IMU queries (missing 0x0F raw query hooks)',
 'IMU 读取失败：{err}': 'IMU read failed: {err}',
 '固件不支持 IMU 读取 (0x0F) —— 需升级固件': 'Firmware does not support IMU read (0x0F) — upgrade firmware',
 '实时显示': 'Live view',
 '每 100 ms 查询一次固件 0x0F GET_IMU（单帧缓存快照，只读）。\n用于和水平仪、其他 IMU 对照原始 accel / gravity_base / gyro；\n关闭或切换到其他页面后自动停止。': 'Query firmware 0x0F GET_IMU every 100 ms (single cached snapshot, read-only).\nCompare raw accel / gravity_base / gyro against a spirit level or another IMU;\nstops automatically when turned off or when leaving this page.',
 '实时（单帧）：—（未开启）': 'Live (single frame): — (off)',
 'IMU 平均：—（尚未读取）': 'IMU average: — (not read yet)',
 '将 STM32 板与机械臂底座按约定方向对齐（IMU 坐标 = base 坐标），保持静止后读取；只读查询，不改变设备状态。gravity_base 由固件换算到 base 系。「实时显示」用于对照水平仪/其他 IMU（单帧）；「读取 IMU」取 20 帧平均，供填入 gravity 使用。': 'Align the STM32 board with the robot base using the agreed orientation (IMU frame = base frame) and read while holding still; this is a read-only query and does not change device state. gravity_base is converted to the base frame by the firmware. Use [Live view] to compare single frames against a spirit level or another IMU; [Read IMU] takes a 20-frame average for filling gravity.',
 '实时（单帧）': 'Live (single frame)',
 '实时已停止（最后值）': 'Live stopped (last value)',
 '  ⚠ 无效 err={err}': '  ⚠ invalid err={err}',
 '{prefix}  tick={tick} ms{valid_txt}\naccel：({ax:+.4f}, {ay:+.4f}, {az:+.4f}) m/s²  |a|={amag:.4f}\ngravity_base：({gx:+.4f}, {gy:+.4f}, {gz:+.4f}) m/s²  |g|={gmag:.4f}\ngyro：({wx:+.4f}, {wy:+.4f}, {wz:+.4f}) rad/s   温度：{temp:.2f} °C': '{prefix}  tick={tick} ms{valid_txt}\naccel: ({ax:+.4f}, {ay:+.4f}, {az:+.4f}) m/s²  |a|={amag:.4f}\ngravity_base: ({gx:+.4f}, {gy:+.4f}, {gz:+.4f}) m/s²  |g|={gmag:.4f}\ngyro: ({wx:+.4f}, {wy:+.4f}, {wz:+.4f}) rad/s   temp: {temp:.2f} °C',
 'IMU 实时显示已开启（10Hz，单帧）': 'IMU live view enabled (10 Hz, single frame)',
 'IMU 实时显示已停止': 'IMU live view stopped',
 '实时：读取失败 — {err}': 'Live: read failed — {err}',
 '实时（单帧）：读取中…': 'Live (single frame): reading…',
 'IMU 实时读取失败：{err}': 'IMU live read failed: {err}',
 '[ERR] IMU 实时读取失败：{err}': '[ERR] IMU live read failed: {err}',
 '[WARN] IMU 实时回调失败: {err}': '[WARN] IMU live callback failed: {err}',
 '固件不支持碰撞检测命令（需固件 ≥1.18.0）': 'Firmware does not support collision-detection commands (requires firmware ≥1.18.0)',
 '载荷长度或字段非法': 'Invalid payload length or field',
 '配置数值非法（NaN/越界/硬阈值不大于软阈值）': 'Invalid configuration value (NaN/out of range/hard threshold not above soft threshold)',
 '机械臂未使能（标定/恢复需先使能）': 'Arm is not enabled (enable before calibration/resume)',
 '锁存/急停/轴故障中，须先清除': 'Latched / E-stop / joint fault active; clear first',
 '尚未下发阈值配置（先执行 0x16）': 'Threshold configuration has not been sent (run 0x16 first)',
 '固件拒绝 code 0x{code:02X}': 'Firmware rejected with code 0x{code:02X}',
 '阈值配置长度非法：{n}（应为 {want}）': 'Invalid threshold config length: {n} bytes (expected {want})',
 'response 非法（0..2）': 'Invalid response (must be 0..2)',
 '灵敏度 level 须在 0..8': 'Sensitivity level must be 0..8',
 '自动解除时间须在 100..60000 ms': 'Auto-clear time must be 100..60000 ms',
 '接触模式应答长度非法：{n}（应为 {want}）': 'Invalid contact mode response length: {n} bytes (expected {want})',
 '接触模式阈值含 NaN/Inf': 'Contact mode thresholds contain NaN/Inf',
 '接触状态应答长度非法：{n}（应为 {want}）': 'Invalid contact state response length: {n} bytes (expected {want})',
 '接触状态残差含 NaN/Inf': 'Contact state residual contains NaN/Inf',
 '接触阶段值非法：{phase}': 'Invalid contact phase: {phase}',
 '当前 SDK 不支持碰撞检测查询（缺少原始查询接口）': 'The current SDK does not support collision-detection queries (missing raw query hooks)',
 'min_joints 须在 1..{n}': 'min_joints must be 1..{n}',
 '去抖拍数须 ≥ 1': 'Debounce cycles must be ≥ 1',
 '配置含 NaN/Inf': 'Configuration contains NaN/Inf',
 'leak 须在 0..100': 'leak must be 0..100',
 '阈值配置序列化失败：{err}': 'Failed to serialize threshold configuration: {err}',
 '碰撞检测通信失败：{err}': 'Collision-detection communication failed: {err}',
 'J{axis} ko 须 > 0': 'J{axis} ko must be > 0',
 'J{axis} 死区须 ≥ 0': 'J{axis} deadband must be ≥ 0',
 'J{axis} 软阈值须 > 0': 'J{axis} soft threshold must be > 0',
 'J{axis} 硬阈值须大于软阈值': 'J{axis} hard threshold must be greater than soft threshold',
 '未启用': 'Disabled',
 '需要标定': 'Needs calibration',
 '标定中': 'Calibrating',
 '已武装（监测中）': 'Armed (monitoring)',
 '碰撞锁存（柔顺持位）': 'Collision latched (compliant hold)',
 '硬阈值锁存（柔顺持位）': 'Hard-threshold latched (compliant hold)',
 '锁存柔顺持位 (hold)': 'Latch compliant hold (hold)',
 '仅告警 (warn)': 'Warn only (warn)',
 '仅硬阈值 (hard-only)': 'Hard threshold only (hard-only)',
 '读取状态与模式（0x19/0x1B）': 'Read state and mode (0x19/0x1B)',
 '读取接触状态 0x19 与模式/生效阈值 0x1B（只读查询）': 'Read contact state 0x19 and mode/effective thresholds 0x1B (read-only)',
 '实时刷新（4Hz）': 'Live refresh (4 Hz)',
 '开启后每 250 ms 查询一次 0x19 接触状态（约每 1 s 顺带读一次 0x1B 模式）；\n只读查询。离开本页或断开连接后自动停止。': 'When enabled, polls contact state 0x19 every 250 ms (and mode 0x1B about once per second);\nread-only. Stops when leaving this page or disconnecting.',
 '状态与接触残差': 'Status and contact residual',
 '灵敏度：0=关闭，1~5 更迟钝，6=标定基线，7~8 略灵敏（会限制 MoveJ 速度）': 'Sensitivity: 0=off, 1–5 less sensitive, 6=calibration baseline, 7–8 slightly more sensitive (clamps MoveJ speed)',
 '静止状态也检测': 'Detect while stationary',
 '安静后自动解除': 'Auto-clear after quiet',
 '下发模式（0x1A）': 'Apply mode (0x1A)',
 '写 0x1A：响应模式/灵敏度/静止检测/自动解除（RAM-only）。\n锁存期间固件会拒绝（须先 0x18 清除）。': 'Write 0x1A: response mode/sensitivity/static detection/auto-clear (RAM-only).\nRejected while latched (clear with 0x18 first).',
 '接触保护模式（0x1A 写 / 0x1B 读）': 'Contact protection mode (0x1A write / 0x1B read)',
 '启用碰撞保护': 'Enable collision protection',
 '恢复默认阈值（仅控件）': 'Restore default thresholds (UI only)',
 '下发阈值配置（0x16）': 'Apply threshold configuration (0x16)',
 '写 0x16 阈值/标定参数（120B, RAM-only）。\n不修改模式层 response/level/static/auto_clear；\n使能态下发 enabled=1 会冻结当前运动并做约 2s 静止标定。': 'Write 0x16 threshold/calibration parameters (120 B, RAM-only).\nDoes not modify mode response/level/static/auto_clear;\nenabled=1 on an enabled arm freezes motion and runs ~2 s stationary calibration.',
 '阈值与标定参数（0x16，RAM-only）': 'Threshold and calibration parameters (0x16, RAM-only)',
 '启动标定（0x17）': 'Start calibration (0x17)',
 '写 0x17：启动约 2 s 静止偏置标定；期间占用运动持位。\n须已使能且先成功下发过 0x16；锁存期间会被固件拒绝（先 0x18）。': 'Write 0x17: start ~2 s stationary bias calibration; occupies the motion hold.\nRequires an enabled arm and a prior successful 0x16; rejected while latched (use 0x18 first).',
 '清除锁存并重标定（0x18）': 'Clear latch and recalibrate (0x18)',
 '写 0x18：清除碰撞锁存；使能态下会重新做静止标定。': 'Write 0x18: clear the contact latch; recalibrates stationary bias when enabled.',
 '恢复暂停轨迹（0x1C）': 'Resume paused trajectory (0x1C)',
 '写 0x1C：恢复碰撞前保存的有限轨迹（速度 ≤25%，从当前实测位重新规划）。\n须先 0x18 清除并标定到 ARMED；需要顶栏运动解锁。': 'Write 0x1C: resume the finite trajectory saved before contact (≤25% speed, replanned from current measured pose).\nRequires 0x18 clear and ARMED; needs top-bar motion unlock.',
 '下发模式': 'Apply mode',
 '已恢复默认阈值（仅控件，尚未下发）': 'Default thresholds restored (UI only; not sent yet)',
 '已下发阈值配置（0x16，RAM-only，重启回默认）': 'Threshold configuration sent (0x16, RAM-only; defaults restored on reboot)',
 '已恢复暂停轨迹（0x1C）': 'Paused trajectory resumed (0x1C)',
 '阶段：{phase}': 'Phase: {phase}',
 '模式：—': 'Mode: —',
 '状态帧接触标志：—': 'Status-frame contact flags: —',
 '生效阈值(Nm)': 'Effective threshold (Nm)',
 '硬阈值(Nm)': 'Hard threshold (Nm)',
 '残差(Nm)': 'Residual (Nm)',
 '峰值(Nm)': 'Peak (Nm)',
 '触发': 'Triggered',
 '使能碰撞保护后：普通阈值触发柔顺锁存（保持使能，不切断动力）；硬阈值或保持位移窗升级为硬锁存。响应模式与灵敏度由下方 0x1A 单独设置。': 'With protection enabled, the soft threshold triggers a compliant latch (motors stay enabled); the hard threshold or hold-excursion window escalates to hard latch. Response mode and sensitivity are set separately via 0x1A below.',
 '灵敏度 level：0=关闭，6=标定基线，7~8 略灵敏（会限制 MoveJ 速度）；更改模式不重新标定。': 'Sensitivity level: 0=off, 6=calibration baseline, 7–8 slightly more sensitive (clamps MoveJ speed); changing mode does not recalibrate.',
 '死区(Nm)': 'Deadband (Nm)',
 '软阈值(Nm)': 'Soft threshold (Nm)',
 '固件不提供 0x16 配置回读：读取 0x1B 只能回填模式层与生效阈值（按 level 反算）；死区/ko/leak 按本页数值随 0x16 整体下发。配置仅保存在 RAM，重启恢复默认关闭。': 'Firmware provides no 0x16 readback: 0x1B only returns the mode layer and effective thresholds (back-calculated by level); deadband/ko/leak are sent as shown with 0x16. Configuration is RAM-only and returns to defaults (disabled) on reboot.',
 '标定/清除锁存会冻结或占用机械臂；执行前确认工作区无人、外力已移除。恢复轨迹会移动机械臂，需先在顶栏勾选运动解锁。': 'Calibration/clearing the latch freezes or holds the arm; confirm the workspace is clear and external forces are removed first. Resume moves the arm and requires top-bar motion unlock.',
 '状态帧接触标志：{bits}': 'Status-frame contact flags: {bits}',
 '使能={enabled} 锁存={latched} 硬锁存={hard} 触发轴=0x{mask:04X} 标定样本={samples}/200': 'enabled={enabled} latched={latched} hard={hard} triggered joints=0x{mask:04X} calibration samples={samples}/200',
 '模式：{response} · level={level} · 静止检测={static} · 自动解除={auto}（{ms} ms） · 可恢复={resume}': 'Mode: {response} · level={level} · static detection={static} · auto-clear={auto} ({ms} ms) · resume available={resume}',
 '碰撞检测[{what}]': 'Collision detection [{what}]',
 '[OK] 碰撞检测[{what}] 完成': '[OK] Collision detection [{what}] done',
 '已下发碰撞模式（0x1A）': 'Contact mode sent (0x1A)',
 '读取状态与模式': 'Read state and mode',
 '已读取碰撞状态与模式': 'Contact state and mode read',
 '碰撞状态刷新': 'Contact state refresh',
 '碰撞状态刷新失败：{err}': 'Contact state refresh failed: {err}',
 '已拒绝 — 故障/急停锁存中，先清故障或复位': 'Rejected — fault/E-stop latched; clear faults or reset first',
 '已下发阈值配置；机械臂已使能，固件开始约 2s 静止标定': 'Threshold configuration sent; arm enabled — firmware starts ~2 s stationary calibration',
 '须先使能机械臂后再标定': 'Enable the arm before calibration',
 '已拒绝 — 锁存中请先 [清除锁存并重标定]': 'Rejected — latched; use [Clear latch and recalibrate] first',
 '已取消（未启动标定）': 'Cancelled (calibration not started)',
 '启动标定': 'Start calibration',
 '已取消（未清除锁存）': 'Cancelled (latch not cleared)',
 '清除锁存并重标定': 'Clear latch and recalibrate',
 '响应模式': 'Response mode',
 '灵敏度 level': 'Sensitivity level',
 '自动解除时间': 'Auto-clear time',
 '最小触发关节数': 'Minimum triggered joints',
 '去抖拍数（10ms/拍）': 'Debounce cycles (10 ms/tick)',
 '硬阈值去抖拍数': 'Hard-threshold debounce cycles',
 '泄漏系数 leak': 'Leak factor leak',
 '观测器增益 ko（全部关节）': 'Observer gain ko (all joints)',
 '离线 — 断开或状态流静默': 'Offline — disconnected or status stream silent',
 '已连接 — 尚未读取碰撞状态，请点击 [读取状态与模式]': 'Connected — contact state not read yet; click [Read state and mode]',
 '⚠ 急停锁存中 —— 仅可读取；碰撞配置写入已禁用，先到整机页复位': '⚠ E-stop latched — read-only; contact writes disabled; reset on the Machine page first',
 '尚未读取碰撞状态': 'Contact state not read yet',
 '[WARN] 碰撞锁存：phase={phase} 触发轴=0x{mask:04X}': '[WARN] Contact latched: phase={phase} joints=0x{mask:04X}',
 '[ERR] 碰撞检测[{what}] 失败：{err}': '[ERR] Collision detection [{what}] failed: {err}',
 '标定已启动（约 2 s，保持静止）': 'Calibration started (~2 s; hold still)',
 '[ERR] 碰撞检测刷新失败：{err}': '[ERR] Collision-detection refresh failed: {err}',
 '[WARN] 碰撞状态刷新失败：{err}': '[WARN] Contact state refresh failed: {err}',
 '配置无效：{err}': 'Invalid configuration: {err}',
 '下发阈值配置': 'Apply threshold configuration',
 '确认启动标定': 'Confirm start calibration',
 '启动接触保护静止标定约 2 秒，期间会占用运动持位并拒绝运动命令。\n\n确认机械臂静止、无外力且周围安全？': 'Starting contact-protection stationary calibration takes about 2 seconds; it occupies the motion hold and rejects motion commands.\n\nConfirm the arm is stationary, no external force is applied, and the area is safe?',
 '确认清除碰撞锁存': 'Confirm clear collision latch',
 '清除碰撞锁存会恢复运动能力；若机械臂处于使能态，会重新做静止标定。\n\n确认外力已移除、机械臂周围安全？': 'Clearing the collision latch restores motion capability; if the arm is enabled it will recalibrate stationary bias.\n\nConfirm external forces are removed and the area around the arm is safe?',
 '⚠ 状态帧报告接触锁存（flags=0x{flags:04X}）—— 确认外力移除后执行 [清除锁存并重标定]': '⚠ Status frame reports contact latch (flags=0x{flags:04X}) — confirm external forces are removed, then use [Clear latch and recalibrate]',
 '已清除碰撞锁存并请求重新标定': 'Collision latch cleared; recalibration requested',
 '完成：{what}': 'Done: {what}',
 '配置无效': 'Invalid configuration',
 '已取消（未下发阈值配置）': 'Cancelled (threshold configuration not sent)',
 '是': 'Yes',
 '否': 'No',
 '确认启用碰撞保护': 'Confirm enable collision protection',
 '当前机械臂已使能。启用碰撞保护会冻结当前运动并做约 2 秒静止标定；期间机械臂被持位并拒绝运动命令。\n\n确认工作区无人、机械臂静止且无外力？': 'The arm is currently enabled. Enabling collision protection freezes motion and runs ~2 s of stationary calibration; the arm is held and rejects motion commands during this time.\n\nConfirm the workspace is clear, the arm is stationary, and no external force is applied?',
 '碰撞检测': 'Collision detection',
 '接触保护（0x16~0x1C）：阈值/模式/标定/清除/恢复': 'Contact protection (0x16–0x1C): thresholds/mode/calibration/clear/resume',
 '碰撞恢复 0x1C': 'Contact resume 0x1C',
 '恢复暂停轨迹': 'Resume paused trajectory',
 '配置向量长度须为 {n}': 'Configuration vectors must have length {n}',
 '碰撞状态刷新已恢复': 'Contact state refresh recovered',
 '已取消（未下发模式）': 'Cancelled (mode not sent)',
 '确认下发碰撞模式': 'Confirm apply contact mode',
 '当前机械臂已使能或状态未知。下发模式会立即改变碰撞检测响应（level=0 关闭检测；level 7~8 会限制 MoveJ 速度）。\n\n确认下发？': 'The arm is currently enabled or its state is unknown. Applying the mode immediately changes collision-detection behavior (level=0 disables detection; level 7–8 clamps MoveJ speed).\n\nApply?',
 '当前机械臂已使能或状态未知。启用碰撞保护会冻结当前运动并做约 2 秒静止标定；期间机械臂被持位并拒绝运动命令。\n\n确认工作区无人、机械臂静止且无外力？': 'The arm is currently enabled or its state is unknown. Enabling collision protection freezes motion and runs ~2 s of stationary calibration; the arm is held and rejects motion commands during this time.\n\nConfirm the workspace is clear, the arm is stationary, and no external force is applied?',
 '确认修改碰撞保护': 'Confirm modify collision protection',
 '当前机械臂已使能或状态未知。下发会立即修改碰撞保护参数（若关闭启用开关，将解除保护）。\n\n确认下发？': 'The arm is currently enabled or its state is unknown. Applying immediately modifies collision-protection parameters (turning the enable switch off removes protection).\n\nApply?',
 '反馈不可信或机械臂未静止': 'Feedback untrusted or arm is still moving',
 '尚未清除锁存或未标定到 ARMED（先执行 0x18）': 'Latch not cleared or not calibrated to ARMED (run 0x18 first)',
 '无恢复目标或目标已失效': 'No resumable target or target is no longer valid',
 '锁存/急停/轴故障/持位占用中，须先清除': 'Latched / E-stop / joint fault / hold active; clear first',
 '解除锁存并自动恢复（0x18→标定→0x1C）': 'Clear latch and auto-resume (0x18→calibrate→0x1C)',
 '一键恢复：清除碰撞锁存 0x18 → 等待约 2 s 静止标定 → 自动以 ≤25% 速度\n从当前实测位置恢复碰撞前目标 0x1C。需要顶栏运动解锁；\n硬接触后固件已销毁恢复目标，此时请用 [清除锁存并重标定]。': 'One-click recovery: clear contact latch 0x18 → wait ~2 s stationary calibration → automatically resume the pre-contact target 0x1C at ≤25% speed from the current measured pose. Requires top-bar motion unlock;\nafter a hard contact the firmware has discarded the resume target — use [Clear latch and recalibrate] instead.',
 '解除锁存并恢复': 'Clear latch and resume',
 '已清除锁存，等待静止标定完成（约 2 s）后自动恢复…': 'Latch cleared; waiting for stationary calibration (~2 s) before auto-resume…',
 '标定完成，正在自动恢复暂停轨迹（0x1C）…': 'Calibration complete; auto-resuming paused trajectory (0x1C)…',
 '普通碰撞锁存后优先用 [解除锁存并自动恢复]：清除锁存 → 等待约 2 s 静止标定 → 自动恢复原轨迹（需顶栏运动解锁且目标仍有效）。标定/清除锁存会冻结或占用机械臂，执行前确认工作区无人、外力已移除；恢复轨迹会移动机械臂。': 'After a normal contact latch prefer [Clear latch and auto-resume]: clear latch → wait ~2 s stationary calibration → auto-resume the original trajectory (requires top-bar motion unlock and a still-valid target). Calibration/clearing freezes or holds the arm; confirm the workspace is clear and external forces are removed first; resuming moves the arm.',
 '自动恢复超时：标定未完成，请手动处理': 'Auto-resume timed out: calibration incomplete; handle manually',
 '请先读取碰撞状态与模式': 'Read contact state and mode first',
 '当前未处于碰撞锁存': 'Not currently in contact latch',
 '没有可恢复的轨迹目标（硬接触后请清除锁存并重新下发运动）': 'No resumable trajectory target (after hard contact, clear the latch and send a new motion)',
 '已拒绝 — 恢复会移动机械臂，请先勾选顶栏运动解锁': 'Rejected — resuming moves the arm; check the top-bar motion unlock first',
 '已取消（未解除锁存并恢复）': 'Cancelled (latch not cleared / not resumed)',
 '[OK] 碰撞检测[{what}] 清除锁存完成，等待标定后自动恢复': '[OK] Collision detection [{what}]: latch cleared; waiting for calibration before auto-resume',
 '标定未完成，已停止自动恢复，请手动处理': 'Calibration incomplete; auto-resume stopped; handle manually',
 '锁存已清除，但无可恢复目标（目标已失效）；请重新下发运动': 'Latch cleared, but no resumable target remains (target invalid); send a new motion',
 '标定完成，等待机械臂静止后自动恢复…': 'Calibration complete; waiting for the arm to stop before auto-resume…',
 '已清除锁存；运动未解锁，已停止自动恢复，请勾选解锁后点击 [恢复暂停轨迹（0x1C）]': 'Latch cleared; motion is locked, auto-resume stopped — check unlock then click [Resume paused trajectory (0x1C)]',
 '[OK] 标定完成，自动恢复暂停轨迹（0x1C）': '[OK] Calibration complete; auto-resuming paused trajectory (0x1C)',
 '确认解除锁存并恢复': 'Confirm clear latch and resume',
 '将执行：清除碰撞锁存 0x18 → 等待约 2 秒静止标定 → 自动以 ≤25% 速度从当前实测位置恢复碰撞前目标 0x1C。\n\n确认外力已移除、工作区无人且机械臂静止？': 'Will run: clear contact latch 0x18 → wait ~2 s stationary calibration → automatically resume the pre-contact target 0x1C at ≤25% speed from the current measured pose.\n\nConfirm external forces are removed, the workspace is clear, and the arm is stationary?',
 '故障/急停锁存中，已停止自动恢复，请先清故障或复位': 'Fault/E-stop latched; auto-resume stopped — clear faults or reset first',
 '静止标定未在 {s:.1f} 秒内进入 ARMED；确认机械臂完全静止': 'Stationary calibration did not reach ARMED within {s:.1f} s; confirm the arm is completely still',
 '标定计划需要 {n} 个关节数据': 'Calibration plan requires {n} joints of data',
 '状态帧不可用': 'Status frame unavailable',
 '机械臂未使能，无法执行标定': 'Arm is not enabled; cannot calibrate',
 '关节故障锁存 joint_fault=0x{f:04X}，请先处理': 'Joint fault latched joint_fault=0x{f:04X}; resolve it first',
 '机械臂处于 EMERGENCY 锁存': 'Arm is in EMERGENCY latch',
 '零重力模式下不可标定': 'Calibration is not allowed in ZERO_G mode',
 '状态帧关节数不足 {n}': 'Status frame has fewer than {n} joints',
 '无法读取 {n} 个关节参数': 'Cannot read {n} joint parameters',
 '{label}: {t:g} 秒内未到位': '{label}: did not settle within {t:g} s',
 '速度档位不能为空': 'Speed gears cannot be empty',
 '速度档位须在 (0, 1] 区间': 'Speed gears must be in (0, 1]',
 '逐关节幅度须为 {n} 个数': 'Per-joint amplitudes must be {n} numbers',
 '逐关节幅度须为有限正数': 'Per-joint amplitudes must be finite positive numbers',
 '逐关节倍率须为 {n} 个数': 'Per-joint scale must be {n} numbers',
 '逐关节倍率须为有限正数': 'Per-joint scale must be finite positive numbers',
 '重复次数须 ≥ 1': 'Repeats must be ≥ 1',
 '静止采样时间须在 0..60 s': 'Static sampling time must be 0..60 s',
 '限位留边须在 0..0.5 rad': 'Limit margin must be 0..0.5 rad',
 '死区裕量须 ≥ 1.0': 'Deadband margin must be ≥ 1.0',
 '动态裕量须 > 1.0': 'Dynamic margin must be > 1.0',
 '硬阈值比例须 > 1.0': 'Hard threshold ratio must be > 1.0',
 '到位稳定/采样间隔参数非法': 'Invalid settle/sample interval parameters',
 '单段运动超时须 > 0': 'Move timeout must be > 0',
 'J{axis} 当前角 {q:.3f} 不在留边后的软限位 [{lo:.3f}, {hi:.3f}]': 'J{axis} current angle {q:.3f} is outside the margin-adjusted soft limits [{lo:.3f}, {hi:.3f}]',
 'J{axis} 可用标定行程不足 {need:.2f} rad': 'J{axis} available calibration travel is less than {need:.2f} rad',
 '用户取消标定': 'Calibration cancelled by user',
 '标定阶段碰撞保护已经锁存': 'Contact protection latched during calibration',
 '建议配置缺少 {key}': 'Suggested configuration is missing {key}',
 '当前 SDK 不支持原始命令通道': 'The current SDK does not support the raw command channel',
 '采样阶段碰撞保护锁存': 'Contact protection latched during sampling',
 '正向': 'forward',
 '负向': 'negative',
 '回起点': 'return home',
 '例如 0.15, 0.35, 0.60': 'e.g. 0.15, 0.35, 0.60',
 '速度档位列表（MoveJ speed 倍率，0< s <=1，逗号分隔）。\n标定将依次在每个档位下执行逐轴运动并记录残差峰值；\n建议覆盖实际任务最高速度档位。': 'Speed gear list (MoveJ speed multipliers, 0 < s <= 1, comma-separated).\nCalibration moves each joint at every gear and records residual peaks;\ncover the highest speed used by real tasks.',
 '7 个数，例如 0.25, 0.20, ...': '7 numbers, e.g. 0.25, 0.20, ...',
 '逐关节标定行程幅度（rad，7 个数）。\n每轴执行 正向 -> 负向 -> 回起点；实际范围还会受软限位留边限制。': 'Per-joint calibration travel amplitude (rad, 7 numbers).\nEach joint moves forward -> negative -> home; actual range is bounded by soft limits with margin.',
 '7 个数，默认全 1': '7 numbers, default all 1',
 '逐关节人工倍率（7 个数，>1 更保守降低误触，<1 提高灵敏度）。': 'Per-joint manual scale (7 numbers; >1 is more conservative, <1 more sensitive).',
 '标定参数（多速度档位）': 'Calibration parameters (multi-speed gears)',
 '预览计划（不运动）': 'Preview plan (no motion)',
 '只读读取当前位置与逐关节软限位，生成每轴运动目标，不移动机械臂。': 'Read current pose and per-joint soft limits; generate targets without moving the arm.',
 '开始多档位标定': 'Start multi-gear calibration',
 '按所列速度档位执行整轮标定运动（需要顶栏运动解锁 + 机械臂已使能 + 物理急停可触及）。\n标定期间临时关闭碰撞保护，必须确认工作区无人。': 'Run the full calibration motion at the listed speed gears (requires top-bar motion unlock, enabled arm, reachable physical E-stop).\nCollision protection is temporarily disabled during calibration; confirm the workspace is clear.',
 '取消标定': 'Cancel calibration',
 '请求停止标定：停止在途轨迹（到当前实测位）并关闭测量用高阈值配置，不会自动失能。': 'Request cancellation: stops the in-flight trajectory at the current measured pose and disables the measurement config; does not disable motors.',
 '应用建议阈值并重新标定（0x16+0x17）': 'Apply suggested thresholds and recalibrate (0x16+0x17)',
 '把建议 deadband/threshold/hard_threshold 以 enabled=1 写入 RAM，\n并重新做约 2 s 静止标定；其余字段使用默认值（min_joints=1 / debounce=3 / hard_debounce=2 / leak=1 / ko=30）。\n需要机械臂已使能；配置重启后回默认关闭。': 'Write suggested deadband/threshold/hard_threshold to RAM with enabled=1,\nthen run ~2 s stationary calibration; other fields use defaults (min_joints=1 / debounce=3 / hard_debounce=2 / leak=1 / ko=30).\nRequires an enabled arm; configuration resets to disabled on reboot.',
 '导出结果 JSON': 'Export result JSON',
 '执行': 'Run',
 '标定结果（逐关节 / 各速度档位峰值）': 'Calibration result (per joint / per-speed peak)',
 '标定参数无效：{err}': 'Invalid calibration parameters: {err}',
 '标定计划已生成（未运动）': 'Calibration plan generated (no motion)',
 '多档位标定': 'Multi-gear calibration',
 '准备开始多档位标定…': 'Preparing multi-gear calibration…',
 '标定进行中…': 'Calibration in progress…',
 '已拒绝 — {reason}': 'Rejected — {reason}',
 '标定完成：建议阈值已生成（未自动应用）': 'Calibration complete: suggested thresholds generated (not applied automatically)',
 '正在取消标定…': 'Cancelling calibration…',
 '应用建议阈值': 'Apply suggested thresholds',
 '建议阈值已写入 RAM 并完成静止标定（ARMED）': 'Suggested thresholds written to RAM and stationary calibration completed (ARMED)',
 '已导出：{path}': 'Exported: {path}',
 '{name} 需要 {n} 个数，实际 {got}': '{name} requires {n} numbers, got {got}',
 '{name} 含 NaN': '{name} contains NaN',
 '标定期间临时下发高阈值（1000/2000 Nm）相当于关闭碰撞保护，完成后恢复为关闭测量配置（不自动失能）；将按速度档位逐关节执行 正向→负向→起点 MoveJ 并采样 0x19 残差。': 'Calibration temporarily sets high thresholds (1000/2000 Nm), effectively disabling collision protection, and ends with the measurement config disabled (motors stay enabled); it runs forward→negative→home MoveJ for each joint at every speed gear while sampling 0x19 residual.',
 '进度：—': 'Progress: —',
 '计划：尚未预览': 'Plan: not previewed yet',
 '标定会移动机械臂并临时关闭碰撞保护；先预览计划并确认目标均在安全行程内。标定结束或取消后会停止在途轨迹并关闭测量配置，不会自动失能（仍由操作员在整机页决定）。': 'Calibration moves the arm and temporarily disables collision protection; preview the plan and confirm all targets are within safe travel first. Completion or cancellation stops the in-flight trajectory and disables the measurement config without disabling motors (the operator decides on the Machine page).',
 '结果：—': 'Result: —',
 '应用建议值会写入建议 deadband/threshold/hard_threshold，enabled=1；min_joints/debounce/leak/ko 按默认值一并下发。阈值和模式均只保存在 RAM，重启后恢复默认关闭。': 'Applying suggestions writes deadband/threshold/hard_threshold with enabled=1; min_joints/debounce/leak/ko are sent with defaults. Thresholds and mode are RAM-only and reset to disabled after reboot.',
 '逐关节幅度': 'Per-joint amplitude',
 '逐关节人工倍率': 'Per-joint manual scale',
 '标定参数无效': 'Invalid calibration parameters',
 '标定进行中，无法预览': 'Calibration is running; cannot preview',
 '碰撞标定[{what}]': 'Contact calibration [{what}]',
 '当前位置：{q}': 'Current pose: {q}',
 '标定已在进行中': 'Calibration already in progress',
 '已拒绝 — 标定会移动机械臂，请先勾选顶栏运动解锁': 'Rejected — calibration moves the arm; check the top-bar motion unlock first',
 '已取消（未开始标定）': 'Cancelled (calibration not started)',
 '[OK] 碰撞标定完成（未自动应用）': '[OK] Contact calibration complete (not applied automatically)',
 '当前没有正在进行的标定': 'No calibration is currently running',
 '进度：{text}': 'Progress: {text}',
 '尚无标定结果，请先完成标定': 'No calibration result yet; complete calibration first',
 '须先使能机械臂后再应用建议阈值': 'Enable the arm before applying suggested thresholds',
 '已取消（未应用建议阈值）': 'Cancelled (suggested thresholds not applied)',
 '[OK] 建议阈值已写入 RAM 并完成静止标定': '[OK] Suggested thresholds written to RAM and stationary calibration completed',
 '尚无标定结果可导出': 'No calibration result to export',
 '[OK] 标定结果已导出: {path}': '[OK] Calibration result exported: {path}',
 '速度档位：{speeds} · 静止样本 {static_n} 帧 · 测量配置已关闭；建议阈值尚未写入设备': 'Speed gears: {speeds} · static samples: {static_n} · measurement config disabled; suggested thresholds not written yet',
 '{name} 含非数字': '{name} contains non-numeric text',
 '速度档位（MoveJ 倍率，逗号分隔）': 'Speed gears (MoveJ multipliers, comma-separated)',
 '逐关节幅度（rad，7 个数）': 'Per-joint amplitude (rad, 7 numbers)',
 '静止采样': 'Static sampling',
 '重复次数': 'Repeats',
 '死区裕量': 'Deadband margin',
 '动态裕量': 'Dynamic margin',
 '硬阈值比例': 'Hard threshold ratio',
 '限位留边(rad)': 'Limit margin (rad)',
 '逐关节人工倍率（7 个数，>1 更保守）': 'Per-joint manual scale (7 numbers; >1 more conservative)',
 '已连接 — 配置标定参数后先预览计划': 'Connected — configure calibration parameters and preview the plan first',
 '速度档位含 NaN': 'Speed gears contain NaN',
 '预览标定计划': 'Preview calibration plan',
 '[ERR] 碰撞标定预览失败：{err}': '[ERR] Calibration preview failed: {err}',
 '确认开始多档位标定': 'Confirm start multi-gear calibration',
 '将按速度档位 {speeds}（MoveJ 倍率）重复 {repeats} 次，逐关节执行 正向→负向→起点 标定运动；逐关节幅度 {amps} rad。\n\n标定期间会临时提高碰撞阈值（相当于关闭碰撞保护）并移动机械臂，必须确认工作区无人、周围无碰撞风险且物理急停可触及。\n\n确认开始标定？': 'Will run calibration motion for each joint (forward→negative→home) at speed gears {speeds} (MoveJ multipliers), repeated {repeats} times; per-joint amplitude {amps} rad.\n\nDuring calibration, collision thresholds are temporarily raised (effectively disabling collision protection) and the arm moves. Confirm the workspace is clear, no collision risk exists, and the physical E-stop is reachable.\n\nStart calibration?',
 '已取消标定：已停止运动并关闭测量用高阈值配置': 'Calibration cancelled: motion stopped and measurement high-threshold config disabled',
 '[ERR] 碰撞标定失败：{err}': '[ERR] Contact calibration failed: {err}',
 '下发测量用高阈值配置…': 'Applying measurement high-threshold configuration…',
 '重复 {repeat} · 速度 {speed:g} · J{joint} · {direction}': 'Repeat {repeat} · speed {speed:g} · J{joint} · {direction}',
 '确认应用建议阈值': 'Confirm apply suggested thresholds',
 '将建议 deadband / threshold / hard_threshold 以 enabled=1 写入 RAM，并重新做约 2 秒静止标定；期间会占用运动持位。\n\n确认工作区无人、外力已移除？': 'Write suggested deadband / threshold / hard_threshold to RAM with enabled=1 and run ~2 s stationary calibration; the motion hold is occupied during calibration.\n\nConfirm the workspace is clear and external forces are removed?',
 '[ERR] 应用建议阈值失败：{err}': '[ERR] Apply suggested thresholds failed: {err}',
 '当前模式 {mode} 不可标定': 'Mode {mode} cannot calibrate',
 '机械臂未使能': 'Arm is not enabled',
 '存在关节故障锁存': 'Joint fault latched',
 '速度档位含非数字': 'Speed gears contain non-numeric text',
 '[INFO] 碰撞标定已取消': '[INFO] Contact calibration cancelled',
 '等待静止标定进入 ARMED…': 'Waiting for stationary calibration to reach ARMED…',
 '速度 {speed:g} · {label} 到位': 'Speed {speed:g} · {label} settled',
 '峰值@{speed:g}': 'Peak@{speed:g}',
 '静止采样 {seconds:g}s…': 'Static sampling {seconds:g}s…',
 '阶段：{name}': 'Phase: {name}',
 '标定完成': 'Calibration complete',
 '碰撞标定': 'Collision calibration',
 '多速度档位阈值标定：预览计划 / 采样 / 建议值': 'Multi-speed threshold calibration: preview / sample / suggestions',
 '碰撞阈值标定': 'Contact threshold calibration',
 '未通过运动解锁/速度/故障门禁': 'Blocked by motion unlock/speed/fault gate',
 '需已使能、无关节故障且不在急停/零重力模式': 'Requires enabled arm, no joint fault, and not in E-stop/zero-gravity mode',
 '存在关节故障锁存，请先处理': 'Joint fault latched; resolve it first',
 '碰撞保护处于锁存状态，请先到碰撞检测页清除锁存': 'Contact protection is latched; clear the latch on the Contact Detection page first',
 '碰撞检测灵敏度为 0（检测已关闭），请先到碰撞检测页把灵敏度调至 1..6': 'Contact sensitivity is 0 (detection disabled); set sensitivity to 1..6 on the Contact Detection page first',
 '当前灵敏度等级 {level} 会把运动速度限制在 {cap:.2f}×；请先把灵敏度调至 ≤6，或把最高速度档位调到 ≤{cap:.2f}': 'Sensitivity level {level} caps motion speed at {cap:.2f}×; lower sensitivity to ≤6 or set the highest speed gear to ≤{cap:.2f} first',
 '当前 SDK 不支持读取重力向量': 'Current SDK does not support reading the gravity vector',
 '读取重力向量失败：{err}': 'Failed to read gravity vector: {err}',
 '重力向量含 NaN/Inf': 'Gravity vector contains NaN/Inf',
 '重力向量模长 {norm:.3f} m/s² 异常（应在 {lo:g}..{hi:g}），请先到安装方向页检查 gravity 配置': 'Gravity vector magnitude {norm:.3f} m/s² is abnormal (expected {lo:g}..{hi:g}); check the gravity setting on the Installation page first',
 '运动命令载荷非法': 'Invalid motion command payload',
 '运动目标或速度非法（NaN/越界）': 'Invalid motion target or speed (NaN/out of range)',
 '机械臂未使能或处于急停锁存': 'Arm is not enabled or is in E-stop latch',
 '零重力拖动进行中，拒绝运动命令': 'Zero-gravity drag is active; motion command rejected',
 '掉线持位/故障锁存中，拒绝运动命令': 'Drop-hold/fault latch active; motion command rejected',
 '正在停止运动并关闭测量配置…': 'Stopping motion and disabling measurement config…',
 '已拒绝 — 需已使能、无关节故障且不在急停/零重力模式': 'Rejected — requires enabled arm, no joint fault, and not in E-stop/zero-gravity mode',
 '建议阈值尚未写入设备': 'suggested thresholds not written to device yet',
 '建议阈值已写入 RAM 并完成静止标定': 'suggested thresholds written to RAM and stationary calibration completed',
 '速度档位：{speeds} · 静止样本 {static_n} 帧 · 测量配置已关闭；{applied}': 'Speed gears: {speeds} · static samples: {static_n} · measurement config disabled; {applied}',
 '[WARN] 拒绝 {op} — {reason}': '[WARN] {op} rejected — {reason}',
 '全局速度 {percent}% 低于标定最高档位 {need:g}%，请先在整机页把速度调到至少 {need_pct:g}%': 'Global speed {percent}% is below the highest calibration speed gear {need:g}×; raise speed on the Machine page to at least {need_pct:g}% first',
 '标定期间临时下发高阈值（1000/2000 Nm）相当于关闭碰撞保护，完成后恢复为关闭测量配置（不自动失能）；将按速度档位逐关节执行 正向→负向→起点 MoveJ 并采样 0x19 残差。开始前会检查 gravity 模长、灵敏度（等级 7/8 会把速度限制在 0.50×）以及全局速度不低于最高档位。': 'During calibration, high thresholds (1000/2000 Nm) are applied temporarily, effectively disabling contact protection; on completion the measurement config is disabled again (the arm is not disabled automatically). At each speed gear, forward→negative→home MoveJ is run per joint while sampling 0x19 residuals. Before starting, the tool checks gravity magnitude, sensitivity (level 7/8 caps speed at 0.50×), and that global speed is at least the highest gear.',
 '老化测试': 'Aging test',
 '空载老化：回放老化轨迹，监控线圈温度/故障，结束回零': 'No-load aging: replay aging trajectory, monitor coil temperature/faults, home at end',
 '空载老化': 'No-load aging',
 '摆到起始位姿…': 'Moving to start pose…',
 '轨迹回放中…': 'Replaying trajectory…',
 '老化结束，回零中…': 'Aging finished; homing…',
 '停止运动并保持当前位置…': 'Stopping motion and holding current pose…',
 '选择轨迹 CSV…': 'Select trajectory CSV…',
 '选择外部老化轨迹 CSV（列：t, q1..q7, dq1..dq7 或 dqd1..dqd7）。': 'Select an external aging trajectory CSV (columns: t, q1..q7, dq1..dq7 or dqd1..dqd7).',
 '恢复内置轨迹': 'Restore built-in trajectory',
 '恢复使用随包内置轨迹 traj_aging_all.csv。': 'Restore the bundled built-in trajectory traj_aging_all.csv.',
 '老化轨迹': 'Aging trajectory',
 '按时长运行的整轮目标（秒）；按轮数运行时忽略。\n时长在整轮边界检查，实际可能多出至多一轮。': 'Whole-round target duration when running by time (seconds); ignored when running by cycles.\nDuration is checked at round boundaries, so actual time may exceed by up to one round.',
 '>0 时按精确轮数运行并忽略目标时长；0 = 按时长运行。': '>0 runs exactly that many rounds and ignores target duration; 0 = run by duration.',
 '轨迹回放时间倍率：1.0 = 原始时间轴；0 = 按固件逐关节 vel_max 自动计算硬件上限；\n正数请求仍按 vel_max 封顶（可关闭封顶，仅调试）。': 'Trajectory replay time scale: 1.0 = original timeline; 0 = automatic hardware maximum from firmware per-joint vel_max;\npositive requests are still capped by vel_max (capping can be disabled for debugging only).',
 '按固件 vel_max 封顶': 'Cap by firmware vel_max',
 '按固件逐关节 vel_max 与轨迹峰值 dq 封顶回放倍率，避免超速/跟随误差。\n读不到 vel_max 时按保守上限 2× 并告警。': 'Cap the replay scale using firmware per-joint vel_max and trajectory peak dq to avoid overspeed/following error.\nIf vel_max cannot be read, use a conservative 2× cap and warn.',
 'move_js 重发频率（Hz）。固件 0.1 s 命令看门狗要求 ≥10 Hz；默认 20 Hz。': 'move_js resend rate (Hz). Firmware 0.1 s command watchdog requires ≥10 Hz; default 20 Hz.',
 '老化日志输出间隔（秒）。': 'Aging log output interval (seconds).',
 '老化参数': 'Aging parameters',
 '目标时长': 'Target duration',
 '重复轮数（0=按时长）': 'Cycles (0=by duration)',
 '回放速度（0=自动硬件上限）': 'Replay speed (0=auto HW max)',
 '采样率': 'Sample rate',
 '日志间隔': 'Log interval',
 '开始老化': 'Start aging',
 '回放老化轨迹并监控线圈温度与故障（需顶栏运动解锁 + 已使能 + 无轴故障 + 非急停/零重力）。\n正常结束回零；取消/故障时停止并保持当前位置。': 'Replay the aging trajectory while monitoring coil temperature and faults (requires top-bar motion unlock + enabled + no joint fault + not E-stop/zero-g).\nNormal completion homes; cancel/fault stops and holds the current pose.',
 '停止老化': 'Stop aging',
 '请求停止老化：停止在途轨迹并保持当前位置，不自动失能、不回零。': 'Request stop: stop the in-flight trajectory and hold the current pose without disabling motors or homing.',
 '导出报告 JSON': 'Export report JSON',
 '监控结果（逐关节线圈温度）': 'Monitoring results (per-joint coil temperature)',
 '准备开始老化…': 'Preparing to start aging…',
 '老化进行中…': 'Aging in progress…',
 '正在停止老化…': 'Stopping aging…',
 '轨迹 CSV 需包含 t、q1..q7 与 dq1..dq7（或 dqd1..dqd7）；内置 traj_aging_all.csv 约 12.5 s/轮。': 'Trajectory CSV must contain t, q1..q7 and dq1..dq7 (or dqd1..dqd7); built-in traj_aging_all.csv is about 12.5 s/round.',
 '线圈温度上限 (°C)': 'Coil temperature limit (°C)',
 '逐关节线圈温度 t_coil 上限（°C）；到达或超过即停止老化并报错。': 'Per-joint coil temperature t_coil limit (°C); reaching or exceeding it stops aging with an error.',
 '轨迹回放速度独立于整机页全局速度；全局速度只用于起始位姿 movej 与停止保持，回零使用固件固定低速。': 'Trajectory replay speed is independent of the Machine page global speed; global speed is used only for start-pose movej and stop hold, and homing uses the firmware fixed low speed.',
 '老化会连续移动机械臂；正常结束回零，取消/故障时停止并保持当前位置（不自动失能）。若碰撞检测已启用，轨迹运动可能触发接触锁存（本页不改碰撞配置）。': 'Aging moves the arm continuously; normal completion homes, while cancel/fault stops and holds the current pose (motors are not disabled). If contact detection is enabled, trajectory motion may trigger a contact latch (this page does not change contact config).',
 '当前线圈(°C)': 'Current coil (°C)',
 '峰值线圈(°C)': 'Peak coil (°C)',
 '上限(°C)': 'Limit (°C)',
 '报告包含轨迹、实际倍率、轮数、时长、逐关节峰值线圈温度与上限。': 'The report includes trajectory, actual scale, rounds, duration, per-joint peak coil temperature and limits.',
 '选择老化轨迹 CSV': 'Select aging trajectory CSV',
 'CSV (*.csv);;所有文件 (*)': 'CSV (*.csv);;All files (*)',
 '老化参数无效': 'Invalid aging parameters',
 '老化已在进行中': 'Aging already in progress',
 '已拒绝 — 老化会移动机械臂，请先勾选顶栏运动解锁': 'Rejected — aging moves the arm; check the top-bar motion unlock first',
 '须先使能机械臂后再开始老化': 'Enable the arm before starting aging',
 '当前模式 {mode} 不可老化': 'Mode {mode} cannot run aging',
 '{n} 轮': '{n} rounds',
 '{duration:g} s 目标时长（整轮边界检查）': '{duration:g} s target duration (checked at round boundaries)',
 '已取消（未开始老化）': 'Cancelled (aging not started)',
 '老化完成：{rounds} 轮 / {duration:.0f}s，峰值 {peak:.1f}°C': 'Aging complete: {rounds} rounds / {duration:.0f}s, peak {peak:.1f}°C',
 '老化未达标：{rounds}/{planned} 轮': 'Aging below target: {rounds}/{planned} rounds',
 '当前没有正在运行的老化': 'No aging is currently running',
 '计划：{name} · {rounds} 轮 · 实际倍率 {speed:.2f}× · {round_s:.2f} s/轮': 'Plan: {name} · {rounds} rounds · actual scale {speed:.2f}× · {round_s:.2f} s/round',
 '尚无老化结果可导出': 'No aging result to export yet',
 '[OK] 老化报告已导出: {path}': '[OK] Aging report exported: {path}',
 '通过': 'Passed',
 '未达标': 'Below target',
 '轨迹 {name} · {speed:.2f}× · {rounds}/{planned} 轮 · {duration:.1f}s · 峰值 {peak:.1f}°C · {verdict}': 'Trajectory {name} · {speed:.2f}× · {rounds}/{planned} rounds · {duration:.1f}s · peak {peak:.1f}°C · {verdict}',
 '已连接 — 配置老化参数后开始': 'Connected — configure aging parameters and start',
 '外部轨迹：{name}': 'External trajectory: {name}',
 '内置轨迹：{name}': 'Built-in trajectory: {name}',
 '自动（按 vel_max 封顶）': 'Auto (capped by vel_max)',
 '自动（不封顶 → 1×）': 'Auto (uncapped → 1×)',
 '确认开始老化': 'Confirm start aging',
 '将回放轨迹 {traj}：{count}，回放速度 {speed}，采样 {hz:g} Hz；逐关节线圈上限 {limits} °C。\n\n老化会连续移动机械臂并监控故障与温度；正常结束会回零。若已启用碰撞检测，轨迹运动可能触发接触锁存。\n\n确认工作区无人、急停可触及？': 'Will replay trajectory {traj}: {count}, replay speed {speed}, sample rate {hz:g} Hz; per-joint coil limits {limits} °C.\n\nAging moves the arm continuously while monitoring faults and temperature; normal completion homes. If contact detection is enabled, trajectory motion may trigger a contact latch.\n\nConfirm the workspace is clear and the E-stop is reachable?',
 '已取消老化（已停止并保持当前位置）': 'Aging cancelled (stopped and holding current pose)',
 '[ERR] 老化失败：{err}': '[ERR] Aging failed: {err}',
 '[OK] 老化完成：{rounds} 轮 / {duration:.0f}s，峰值 {peak:.1f}°C': '[OK] Aging complete: {rounds} rounds / {duration:.0f}s, peak {peak:.1f}°C',
 '[WARN] 老化未达标：{rounds}/{planned} 轮': '[WARN] Aging below target: {rounds}/{planned} rounds',
 '已完成 {rounds}/{planned} 轮 · {elapsed:.0f}s · 峰值 {peak:.1f}°C': 'Completed {rounds}/{planned} rounds · {elapsed:.0f}s · peak {peak:.1f}°C',
 '[INFO] 老化已取消，已停止并保持当前位置': '[INFO] Aging cancelled; stopped and holding current pose',
 '老化完成': 'Aging complete',
 '未找到内置轨迹目录（assets/trajectories），请重新打包或选择外部 CSV': 'Built-in trajectory directory (assets/trajectories) not found; repackage or select an external CSV',
 '缺少内置轨迹：{path}': 'Missing built-in trajectory: {path}',
 '当前 SDK 不支持读取逐关节 vel_max（get_joint_motion）': 'Current SDK does not support reading per-joint vel_max (get_joint_motion)',
 '固件 vel_max 非法（须为有限正数）': 'Firmware vel_max is invalid (must be finite and positive)',
 '机械臂处于 EMERGENCY 锁存，老化中止': 'Arm is in EMERGENCY latch; aging aborted',
 '零重力模式下不可老化': 'Aging cannot run in zero-gravity mode',
 '老化中止：机械臂故障（joint_fault=0x{f:04X}）': 'Aging aborted: arm fault (joint_fault=0x{f:04X})',
 '机械臂未使能，老化中止': 'Arm is not enabled; aging aborted',
 '，不按固件 vel_max 封顶': ', not capped by firmware vel_max',
 '自动（硬件上限）': 'Auto (hardware maximum)',
 '轨迹文件不存在：{path}': 'Trajectory file not found: {path}',
 '轨迹 {name} 至少需要 2 个点': 'Trajectory {name} needs at least 2 points',
 '轨迹 {name} 时长必须 > 0': 'Trajectory {name} duration must be > 0',
 '老化时长须为有限非负数': 'Aging duration must be a finite non-negative number',
 '重复轮数须 ≥ 0': 'Repeat cycles must be ≥ 0',
 '老化时长须 > 0（轮数为 0 时按时长运行）': 'Aging duration must be > 0 (when cycles is 0, runs by duration)',
 '回放速度须为有限非负数（0=自动）': 'Replay speed must be a finite non-negative number (0=auto)',
 '采样率须在 {lo:g}..{hi:g} Hz（固件 move_js 要求 ≥10 Hz）': 'Sample rate must be in {lo:g}..{hi:g} Hz (firmware move_js requires ≥10 Hz)',
 '日志间隔须 > 0 s': 'Log interval must be > 0 s',
 '线圈温度上限须为 {n} 个数': 'Coil temperature limits must have {n} values',
 '线圈温度上限须为有限正数': 'Coil temperature limits must be finite positive numbers',
 '用户取消老化': 'Aging cancelled by user',
 '线圈温度超限：{detail}': 'Coil temperature limit exceeded: {detail}',
 '第 {rounds}/{planned} 轮，{elapsed:.0f}s，最高线圈 {peak:.1f}°C': 'Round {rounds}/{planned}, {elapsed:.0f}s, highest coil {peak:.1f}°C',
 '轨迹回放速度：请求 {requested}（{origin}）{cap_note}，实际 {speed:.2f}×': 'Trajectory replay speed: requested {requested} ({origin}){cap_note}, actual {speed:.2f}×',
 '起始位姿 movej 速度须在 (0, 1]': 'Start-pose movej speed must be in (0, 1]',
 '老化：{name}，{duration:.2f}s/轮，计划 {rounds} 轮（时长目标 {target:g}s，倍率 {speed:.2f}×）': 'Aging: {name}, {duration:.2f}s/round, planned {rounds} rounds (duration target {target:g}s, scale {speed:.2f}×)',
 '摆到老化起始位姿：{q}': 'Moving to aging start pose: {q}',
 '轨迹 {name} 不是 UTF-8 文本：{err}': 'Trajectory {name} is not UTF-8 text: {err}',
 '轨迹 {name} 解析失败：{err}': 'Failed to parse trajectory {name}: {err}',
 'J{axis} 线圈温度含 NaN/Inf': 'J{axis} coil temperature contains NaN/Inf',
 '，轨迹无运动，未封顶': ', trajectory has no motion; not capped',
 '，硬件上限 {cap:.2f}×（J{joint} vel_max {vel:.3f} / 峰值 {peak:.3f} rad/s）': ', hardware cap {cap:.2f}× (J{joint} vel_max {vel:.3f} / peak {peak:.3f} rad/s)',
 '，未读到固件 vel_max，保守上限 {cap:g}×': ', firmware vel_max unreadable; conservative cap {cap:g}×',
 '已在目标位姿 {err:.3f} rad 内（容差 {tol:g}），跳过 movej': 'Already within {err:.3f} rad of target pose (tolerance {tol:g}); skipping movej',
 '老化结束：{rounds} 轮，{elapsed:.0f}s；峰值线圈 {peaks}': 'Aging finished: {rounds} rounds, {elapsed:.0f}s; peak coil {peaks}',
 '回零': 'Homing',
 '老化结束回零后未保持使能': 'Arm did not stay enabled after final homing',
 '轨迹 {name} 缺少列：{cols}': 'Trajectory {name} is missing columns: {cols}',
 'speed_cap=false 时 0（自动）没有硬件上限可依，按 1× 跑': 'With speed_cap=false, 0 (auto) has no hardware cap to follow; running at 1×',
 '界面设置': 'UI setting',
 '轨迹 {name} 第 {line} 行有空值': 'Trajectory {name} line {line} has empty values',
 '轨迹 {name} 第 {line} 行含 NaN/Inf': 'Trajectory {name} line {line} contains NaN/Inf',
 '轨迹 {name} 时间列必须严格递增（第 {line} 行）': 'Trajectory {name} time column must be strictly increasing (line {line})',
 '读不到固件 vel_max（{err}）；按保守上限 {cap:g}×，实际 {speed:g}×': 'Cannot read firmware vel_max ({err}); using conservative cap {cap:g}×, actual {speed:g}×',
 'movej 未到位（{err:.3f} rad ≤ {tol:g}），继续': 'movej not settled ({err:.3f} rad ≤ {tol:g}); continuing',
 '[INFO] {name} 已取消': '[INFO] {name} cancelled',
 '停止保持 movej 失败（{err}）；请确认机械臂状态': 'Stop-hold movej failed ({err}); check the arm state',
 '老化轨迹需要 {n} 关节（当前 {got}）': 'Aging trajectory requires {n} joints (currently {got})',
 '轨迹超出 J{axis} 软限位 [{lo:.3f}, {hi:.3f}]（轨迹范围 {mn:.3f}..{mx:.3f}）': 'Trajectory exceeds J{axis} soft limits [{lo:.3f}, {hi:.3f}] (trajectory range {mn:.3f}..{mx:.3f})',
 '当前 SDK 不支持读取逐关节速度限制（get_joint_motion）': 'Current SDK does not support reading per-joint speed limits (get_joint_motion)',
 '固件 speed_limit/vel_max 非法（须为有限正数）': 'Firmware speed_limit/vel_max is invalid (must be finite and positive)',
 '，硬件上限 {cap:.2f}×（J{joint} 有效限速 {vel:.3f} / 峰值 {peak:.3f} rad/s）': ', hardware cap {cap:.2f}× (J{joint} effective limit {vel:.3f} / peak {peak:.3f} rad/s)',
 '，未读到固件速度限制，保守上限 {cap:g}×': ', firmware speed limits unreadable; conservative cap {cap:g}×',
 '读不到固件速度限制（{err}）；按保守上限 {cap:g}×，实际 {speed:g}×': 'Cannot read firmware speed limits ({err}); using conservative cap {cap:g}×, actual {speed:g}×',
 '，不按固件速度限制封顶': ', not capped by firmware speed limits',
 '全局速度须在 (0, 1]': 'Global speed must be in (0, 1]',
 '轨迹回放倍率由本页控制，但固件 move_js 的参考速度仍受 speed_limit × 全局速度与 vel_max 封顶；需要满速回放请先把整机页全局速度调到 100%。全局速度也用于起始位姿 movej 与停止保持，回零使用固件固定低速。': 'Replay scale is controlled on this page, but firmware move_js reference speed is still capped by speed_limit × global speed and vel_max; set the Machine page global speed to 100% for full-speed replay. Global speed is also used for start-pose movej and stop hold, and homing uses the firmware fixed low speed.',
 '轨迹回放时间倍率：1.0 = 原始时间轴；0 = 按固件逐关节 speed_limit×全局速度 与 vel_max 自动计算上限；\n正数请求仍按有效限速封顶（可关闭封顶，仅调试）。': 'Trajectory replay time scale: 1.0 = original timeline; 0 = automatic cap from firmware per-joint speed_limit×global speed and vel_max;\npositive requests are still capped by the effective limit (capping can be disabled for debugging only).',
 '按固件速度限制封顶': 'Cap by firmware speed limits',
 '按固件逐关节 speed_limit×全局速度 与 vel_max 封顶回放倍率，避免超速/跟随误差。\n读不到速度限制时按保守上限 2× 并告警。': 'Cap the replay scale with firmware per-joint speed_limit×global speed and vel_max to avoid overspeed/following error.\nIf speed limits cannot be read, use a conservative 2× cap and warn.',
 '自动（按有效限速封顶）': 'Auto (capped by effective limits)',
 '，不按固件速度限制封顶（固件仍按 speed_limit×全局速度 钳制）': ', not capped by firmware speed limits (firmware still enforces speed_limit×global speed)',
 '老化中止：机械臂故障（joint_fault=0x{f:04X}，flags=0x{flags:04X}）': 'Aging aborted: arm fault (joint_fault=0x{f:04X}, flags=0x{flags:04X})',
 '关节阻抗': 'Joint impedance',
 'opt-in 关节阻抗（0x1E/0x1F）：配置 / 相位 / 0x08 测试': 'opt-in joint impedance (0x1E/0x1F): config / phases / 0x08 test',
 '关节阻抗测试': 'Joint impedance test',
 '阻抗测试需要 {n} 关节（当前 {got}）': 'Impedance test requires {n} joints (currently {got})',
 '自由': 'FREE',
 '受阻': 'CONTACT',
 '恢复': 'RECOVER',
 'kp 刚度': 'kp stiffness',
 'kd 阻尼': 'kd damping',
 'tau_contact 接触力矩上限': 'tau_contact contact torque limit',
 'max_delta 几何窗口': 'max_delta geometry window',
 'vel_max 跟随速度上限': 'vel_max follow speed limit',
 '读取配置与状态（0x1F/0x29）': 'Read config & state (0x1F/0x29)',
 '填入固件默认': 'Fill firmware defaults',
 '写入并启用阻抗（0x1E）': 'Write & enable impedance (0x1E)',
 '下发 0x1E 的 kp/kd/tau_contact/max_delta/vel_max（各 7 轴）。\n写入成功即 opt-in 启用固件内建关节阻抗状态机；RAM-only，跨 RESET/ENABLE 保留，上电恢复默认未启用。': 'Send 0x1E kp/kd/tau_contact/max_delta/vel_max (7 axes each).\nA successful write opts in to the firmware built-in joint impedance state machine; RAM-only, kept across RESET/ENABLE, defaults to disabled on power-up.',
 '阻抗配置（0x1E/0x1F，RAM-only）': 'Impedance configuration (0x1E/0x1F, RAM-only)',
 '阻抗状态（0x29 / 状态帧 flags）': 'Impedance state (0x29 / status flags)',
 'hold/sweep 的运行时间；0 = 持续到手动停止。\nstep 模式由阶跃保持时间 × 轮数决定，忽略本值。': 'Run time for hold/sweep; 0 = run until stopped manually.\nIn step mode the duration is set by hold time × cycles; this value is ignored.',
 '0x08 关节跟随帧下发频率。固件 0x08 看门狗 0.1 s，须 ≥10 Hz；本页限制 20..50 Hz 留余量。': '0x08 joint_follow send rate. Firmware 0x08 watchdog is 0.1 s and requires ≥10 Hz; this page limits to 20..50 Hz for margin.',
 '7 个数，kp∈[0,500]': '7 numbers, kp∈[0,500]',
 '7 个数，kd∈[0,5]': '7 numbers, kd∈[0,5]',
 '记录时序样本（≤20Hz，用于导出 CSV）': 'Record time-series samples (≤20 Hz, for CSV export)',
 '阻抗测试（0x08 连续流）': 'Impedance test (0x08 continuous stream)',
 '开始阻抗测试': 'Start impedance test',
 '启动 0x08 阻抗测试流（需顶栏运动解锁 + 已使能 + 无轴故障 + 非急停/零重力 + 已 opt-in 0x1E）。': 'Start the 0x08 impedance test stream (requires top-bar motion unlock + enabled + no joint fault + not E-stop/zero-g + 0x1E opt-in).',
 '停止测试': 'Stop test',
 '请求停止测试：停止 0x08 流并用 movej 保持当前位置，不自动失能。': 'Request stop: stop the 0x08 stream and hold the current pose with movej; does not disable motors.',
 '导出时序 CSV': 'Export time-series CSV',
 '执行与结果': 'Run and results',
 '实时遥测（关节跟随流）': 'Live telemetry (joint_follow stream)',
 '模式 {mode} · {frames} 帧 / {dur:.1f}s（实测 {hz:.1f} Hz）· 最大偏差 {err:.4f} rad · 峰值力矩 {tau:.2f} Nm · 最大环路间隔 {gap:.3f}s · 保护采样 {prot}': 'Mode {mode} · {frames} frames / {dur:.1f}s (actual {hz:.1f} Hz) · max error {err:.4f} rad · peak torque {tau:.2f} Nm · max loop gap {gap:.3f}s · protect samples {prot}',
 '已填入固件默认配置（尚未写入 0x1E）': 'Filled firmware defaults (not yet written to 0x1E)',
 '执行中：读取阻抗配置与状态…': 'Running: reading impedance config and state…',
 '已读取阻抗配置与状态': 'Impedance config and state read',
 '执行中：写入阻抗配置…': 'Running: writing impedance config…',
 '阻抗配置已写入 RAM 并启用（opt-in={v}）': 'Impedance config written to RAM and enabled (opt-in={v})',
 '准备开始阻抗测试…': 'Preparing to start impedance test…',
 '阻抗测试进行中…': 'Impedance test in progress…',
 '阻抗测试完成：{frames} 帧 / {dur:.1f}s，最大偏差 {err:.4f} rad': 'Impedance test complete: {frames} frames / {dur:.1f}s, max error {err:.4f} rad',
 '正在停止阻抗测试…': 'Stopping impedance test…',
 '0x1E 写入成功即 opt-in 启用固件内建关节阻抗（K/B=-1 哨兵生效）；写入前校验 tau_contact ≤ 该轴 tau_max。重启/上电后恢复默认未启用。': 'A successful 0x1E write opts in to firmware built-in joint impedance (K/B=-1 sentinels take effect); tau_contact ≤ that axis tau_max is checked before writing. Reboot/power-up restores defaults with opt-in disabled.',
 '0x29 返回 active / opt-in / contact_mask / recover_mask / 逐轴相位（自由/受阻/恢复）；状态帧 flags bit14=JF_ACTIVE、bit15=JF_PROTECTING。': '0x29 returns active / opt-in / contact_mask / recover_mask / per-axis phase (FREE/CONTACT/RECOVER); status flags bit14=JF_ACTIVE, bit15=JF_PROTECTING.',
 '需先写入 0x1E 启用 opt-in；0x08 流以 20..50 Hz 连续发送，停止/取消/结束会用 movej 保持当前位姿（不自动失能）。轨迹跟随速度由 0x1E vel_max / 关节 jf_vel_max 限制，不受整机页全局速度影响。': 'Write 0x1E first to opt in; the 0x08 stream is sent continuously at 20..50 Hz, and stop/cancel/finish holds the current pose with movej (does not disable motors). Follow speed is limited by 0x1E vel_max / per-joint jf_vel_max and is not affected by the Machine page global speed.',
 '测试模式：hold=原位弹性阻抗（手推体验）；sweep=单关节往复受阻；step=单关节阶跃响应。若碰撞检测已启用，运动可能触发接触锁存；本页不改碰撞配置。': 'Test modes: hold=in-place elastic impedance (hand-push); sweep=single-joint cyclic blocked test; step=single-joint step response. If contact detection is enabled, motion may trigger a contact latch; this page does not change contact config.',
 '目标 q(rad)': 'Target q(rad)',
 '实测 q(rad)': 'Measured q(rad)',
 '偏差 Δq(rad)': 'Error Δq(rad)',
 '实测 dq(rad/s)': 'Measured dq(rad/s)',
 '实测 τ(Nm)': 'Measured τ(Nm)',
 '相位': 'Phase',
 '峰值偏差': 'Peak error',
 '峰值力矩': 'Peak torque',
 '实时表由 0x08 测试流按 ~10Hz 回传；峰值偏差/力矩含整个测试过程。': 'Live table is fed by the 0x08 test stream at ~10 Hz; peak error/torque cover the whole test.',
 '计划：{mode} · 增益 {gain} · 下发 {hz:g} Hz': 'Plan: {mode} · gain {gain} · send {hz:g} Hz',
 '测试进行中，无法{what}': 'Test in progress; cannot {what}',
 '忙：前一条操作或运动命令在途，已忽略 {what}': 'Busy: previous operation or motion command in flight; ignored {what}',
 '读取阻抗配置与状态（0x1F/0x29）': 'Read impedance config and state (0x1F/0x29)',
 '[OK] 已读取阻抗配置与状态（opt-in={v}）': '[OK] Impedance config and state read (opt-in={v})',
 '已取消（未写入阻抗配置）': 'Cancelled (impedance config not written)',
 '写入阻抗配置（0x1E）': 'Write impedance config (0x1E)',
 '[OK] 阻抗配置已写入 0x1E 并启用 opt-in（RAM-only）': '[OK] Impedance config written to 0x1E and opt-in enabled (RAM-only)',
 '阻抗测试已在进行中': 'Impedance test already in progress',
 '忙：前一条操作或运动命令在途，已忽略本页操作': 'Busy: previous operation or motion command in flight; page action ignored',
 '已拒绝 — 阻抗测试会移动机械臂，请先勾选顶栏运动解锁': 'Rejected — impedance test moves the arm; check the top-bar motion unlock first',
 '须先使能机械臂后再开始阻抗测试': 'Enable the arm before starting the impedance test',
 '当前模式 {mode} 不可进行阻抗测试': 'Mode {mode} cannot run the impedance test',
 '已拒绝 — 阻抗未启用（opt-in=false），请先写入 0x1E': 'Rejected — impedance not enabled (opt-in=false); write 0x1E first',
 '原位弹性阻抗体验': 'In-place elastic impedance',
 '单关节往复受阻': 'Single-joint cyclic blocked test',
 '单关节阶跃响应': 'Single-joint step response',
 '{cycles} 轮 × 保持 {hold:g}s': '{cycles} cycles × hold {hold:g}s',
 '已取消（未开始阻抗测试）': 'Cancelled (impedance test not started)',
 '[OK] 阻抗测试完成：{frames} 帧 / {dur:.1f}s，最大偏差 {err:.4f} rad，峰值力矩 {tau:.2f} Nm': '[OK] Impedance test complete: {frames} frames / {dur:.1f}s, max error {err:.4f} rad, peak torque {tau:.2f} Nm',
 '当前没有正在运行的阻抗测试': 'No impedance test is currently running',
 '尚无阻抗测试结果可导出': 'No impedance test result to export yet',
 '[OK] 阻抗报告已导出: {path}': '[OK] Impedance report exported: {path}',
 '尚无时序样本可导出': 'No time-series samples to export yet',
 '[OK] 阻抗时序样本已导出: {path}': '[OK] Impedance time-series samples exported: {path}',
 '原位弹性阻抗体验（hold）': 'In-place elastic impedance (hold)',
 '单关节往复受阻（sweep）': 'Single-joint cyclic blocked test (sweep)',
 '单关节阶跃响应（step）': 'Single-joint step response (step)',
 '固件 0x1E 配置（K/B=-1）': 'Firmware 0x1E config (K/B=-1)',
 '低增益（25/1.8，腕部 10/0.5）': 'Low gains (25/1.8, wrist 10/0.5)',
 '双臂遥操增益（200/3，腕部 80/1.5）': 'Teleop gains (200/3, wrist 80/1.5)',
 '自定义（下方 Kp/Kd）': 'Custom (Kp/Kd below)',
 '持续时间': 'Duration',
 '下发频率': 'Send rate',
 '增益来源': 'Gain source',
 '自定义 Kp（rad/s 增益）': 'Custom Kp (rad/s gain)',
 '自定义 Kd': 'Custom Kd',
 '测试关节': 'Test joint',
 '摆动幅度': 'Sweep amplitude',
 '摆动频率': 'Sweep frequency',
 '阶跃幅度': 'Step amplitude',
 '保持时间': 'Hold time',
 '轮数': 'Cycles',
 '已连接 — 读取配置/写入 0x1E 启用后可开始阻抗测试': 'Connected — read config / write 0x1E to enable, then start impedance test',
 '逐轴相位：—': 'Per-axis phase: —',
 '逐轴相位：{p}': 'Per-axis phase: {p}',
 '状态帧 flags：—': 'Status flags: —',
 '状态帧 flags=0x{flags:04X} · JF_ACTIVE={a} · JF_PROTECTING={p}': 'Status flags=0x{flags:04X} · JF_ACTIVE={a} · JF_PROTECTING={p}',
 '运行中：{elapsed:.1f}s · 最大偏差 {err:.4f} rad · 峰值力矩 {tau:.2f} Nm': 'Running: {elapsed:.1f}s · max error {err:.4f} rad · peak torque {tau:.2f} Nm',
 'CONTACT 掩码 0x{m:04X}': 'CONTACT mask 0x{m:04X}',
 'RECOVER 掩码 0x{m:04X}': 'RECOVER mask 0x{m:04X}',
 '摆动样式 {style} / 幅值 {amp:.3f} rad': 'Sweep style {style} / amplitude {amp:.3f} rad',
 '读取配置/状态': 'read config/state',
 '[ERR] 读取阻抗配置失败：{err}': '[ERR] Failed to read impedance config: {err}',
 '写入阻抗配置': 'write impedance config',
 '确认写入阻抗配置': 'Confirm writing impedance config',
 '将下发 0x1E：kp/kd/tau_contact/max_delta/vel_max（各 7 轴）。\n\n写入成功即 opt-in 启用固件内建关节阻抗状态机（RAM-only，跨 RESET/ENABLE 保留，上电恢复默认未启用）。\n确认写入？': 'Will send 0x1E: kp/kd/tau_contact/max_delta/vel_max (7 axes each).\n\nA successful write opts in to the firmware built-in joint impedance state machine (RAM-only, kept across RESET/ENABLE, defaults to disabled on power-up).\nConfirm write?',
 '[ERR] 写入阻抗配置失败：{err}': '[ERR] Failed to write impedance config: {err}',
 '自定义 Kp': 'Custom Kp',
 '持续 {dur:g}s': 'Duration {dur:g}s',
 '持续到手动停止': 'Until stopped manually',
 '确认开始阻抗测试': 'Confirm starting impedance test',
 '模式：{mode}（J{joint}）\n增益：{gain} · 下发 {hz:g} Hz · {dur}\n\n测试会以 0x08 连续流移动/保位机械臂；停止或结束时用 movej 保持当前位姿（不自动失能）。若碰撞检测已启用，运动可能触发接触锁存。\n\n确认工作区无人、急停可触及？': 'Mode: {mode} (J{joint})\nGain: {gain} · send {hz:g} Hz · {dur}\n\nThe test moves/holds the arm via the 0x08 stream; stop/finish holds the current pose with movej (does not disable motors). If contact detection is enabled, motion may trigger a contact latch.\n\nConfirm the workspace is clear and the E-stop is reachable?',
 '已取消阻抗测试（已停止并保持当前位置）': 'Impedance test cancelled (stopped and holding current pose)',
 '[ERR] 阻抗测试失败：{err}': '[ERR] Impedance test failed: {err}',
 '阶跃 {amp:.3f} rad × {cycles} 轮': 'Step {amp:.3f} rad × {cycles} cycles',
 '阻抗配置无效': 'Invalid impedance config',
 '阻抗参数无效': 'Invalid impedance parameters',
 '[INFO] 阻抗测试已取消，已停止并保持当前位置': '[INFO] Impedance test cancelled; stopped and holding current pose',
 '阻抗测试完成': 'Impedance test complete',
 '关节跟随流运行中…': 'Joint follow stream running…',
 '测试结束，保持当前位姿…': 'Test finished; holding current pose…',
 '阻抗配置非法（任意轴 NaN/越界或 tau_contact > tau_max）': 'Invalid impedance config (any axis NaN/out of range or tau_contact > tau_max)',
 '0x1F 载荷须为空': '0x1F payload must be empty',
 '0x29 载荷须为空': '0x29 payload must be empty',
 'joint_follow 载荷长度不足（需 16×N 字节）': 'joint_follow payload too short (requires 16×N bytes)',
 'joint_follow q/dq/kp/kd 含非有限值': 'joint_follow q/dq/kp/kd contains non-finite values',
 '机械臂未使能或处于急停锁存，无法进入关节跟随': 'Arm is not enabled or is in E-stop latch; cannot enter joint follow',
 '零重力拖动进行中，拒绝关节跟随': 'Zero-gravity drag is active; joint follow rejected',
 '掉线刚性持位/故障锁存中，拒绝关节跟随': 'Drop-hold/fault latch active; joint follow rejected',
 '固件不支持阻抗/关节跟随命令（需固件 ≥1.18.0）': 'Firmware does not support impedance/joint_follow commands (requires firmware ≥1.18.0)',
 '配置数值非法（NaN/越界）': 'Invalid configuration values (NaN/out of range)',
 '机械臂未使能（先使能）': 'Arm is not enabled (enable first)',
 '锁存/急停/故障/持位占用中，须先清除': 'Latch/E-stop/fault/hold occupancy; clear first',
 '阻抗配置应答长度非法：{n}（应为 {want}）': 'Invalid impedance config reply length: {n} (expected {want})',
 '关节跟随状态应答长度非法：{n}（应为 {want}）': 'Invalid joint follow state reply length: {n} (expected {want})',
 '关节跟随相位值非法': 'Invalid joint follow phase value',
 '当前 SDK 不支持阻抗原始查询通道（缺少原始查询接口）': 'Current SDK lacks the impedance raw query channel (no raw query interface)',
 '阻抗通信失败：{err}': 'Impedance communication failed: {err}',
 '{name} 须为 {n} 个数': '{name} must be {n} numbers',
 '{name} 含 NaN/Inf': '{name} contains NaN/Inf',
 'J{axis} kp 须在 0..{hi:g}': 'J{axis} kp must be in 0..{hi:g}',
 'J{axis} kd 须在 0..{hi:g}': 'J{axis} kd must be in 0..{hi:g}',
 'J{axis} tau_contact 须 > 0': 'J{axis} tau_contact must be > 0',
 'J{axis} max_delta 须在 (0, {hi:g}]': 'J{axis} max_delta must be in (0, {hi:g}]',
 'J{axis} vel_max 须在 (0, {hi:g}]': 'J{axis} vel_max must be in (0, {hi:g}]',
 'J{axis} tau_contact {val:g} 超过该轴 tau_max {lim:g}': 'J{axis} tau_contact {val:g} exceeds that axis tau_max {lim:g}',
 '机械臂处于 EMERGENCY 锁存，阻抗测试中止': 'Arm is in EMERGENCY latch; impedance test aborted',
 '零重力模式下不可进行阻抗测试': 'Impedance test cannot run in zero-gravity mode',
 '阻抗测试中止：机械臂故障（joint_fault=0x{f:04X}，flags=0x{flags:04X}）': 'Impedance test aborted: arm fault (joint_fault=0x{f:04X}, flags=0x{flags:04X})',
 '机械臂未使能，阻抗测试中止': 'Arm is not enabled; impedance test aborted',
 '当前 SDK 不支持读取关节参数': 'Current SDK does not support reading joint parameters',
 'J{axis} 当前角 {q:.3f} 超出可用范围 [{lo:.3f}, {hi:.3f}]': 'J{axis} current angle {q:.3f} is outside the usable range [{lo:.3f}, {hi:.3f}]',
 'J{axis} 软限位范围太小，无法摆动': 'J{axis} soft limit range is too small to sweep',
 'J{axis} 可用摆动幅值不足（{amp:.4f} rad）': 'J{axis} usable sweep amplitude too small ({amp:.4f} rad)',
 'J{axis} 往复受阻': 'J{axis} cyclic blocked test',
 '测试模式非法：{mode}': 'Invalid test mode: {mode}',
 '下发频率须在 {lo:g}..{hi:g} Hz（固件 0x08 看门狗 0.1 s）': 'Send rate must be in {lo:g}..{hi:g} Hz (firmware 0x08 watchdog 0.1 s)',
 '持续时间须为有限非负数（0=持续到停止）': 'Duration must be a finite non-negative number (0=until stopped)',
 '增益来源非法：{mode}': 'Invalid gain source: {mode}',
 '测试关节须在 1..{n}': 'Test joint must be in 1..{n}',
 '记录采样率须 > 0': 'Recording sample rate must be > 0',
 '读取关节参数失败：{err}': 'Failed to read joint parameters: {err}',
 'J{axis} 软限位非法': 'J{axis} soft limits are invalid',
 '用户取消阻抗测试': 'Impedance test cancelled by user',
 '阻抗未启用（opt-in=false）：请先在配置区写入 0x1E 启用固件内建关节阻抗': 'Impedance not enabled (opt-in=false): write 0x1E in the config section first to enable firmware built-in joint impedance',
 '固件 0x1E 配置（K/B=-1 哨兵）': 'Firmware 0x1E config (K/B=-1 sentinels)',
 'J{axis} 阶跃响应': 'J{axis} step response',
 '阻抗测试开始：{mode} · 增益 {gain} · 下发 {hz:g} Hz · {limit}': 'Impedance test start: {mode} · gain {gain} · send {hz:g} Hz · {limit}',
 '阻抗测试结束：{frames} 帧 / {dur:.1f}s，最大偏差 {err:.4f} rad，峰值力矩 {tau:.2f} Nm，保护采样 {prot}': 'Impedance test end: {frames} frames / {dur:.1f}s, max error {err:.4f} rad, peak torque {tau:.2f} Nm, protect samples {prot}',
 '摆动幅度须在 0.01..1.0 rad': 'Sweep amplitude must be in 0.01..1.0 rad',
 '摆动频率须在 0.01..5.0 Hz': 'Sweep frequency must be in 0.01..5.0 Hz',
 '阶跃幅度须在 0.005..1.0 rad': 'Step amplitude must be in 0.005..1.0 rad',
 '阶跃保持时间须在 0.1..60.0 s': 'Step hold time must be in 0.1..60.0 s',
 '阶跃轮数须在 1..100': 'Step cycles must be in 1..100',
 'J{axis} 可用行程不足（+{pos:.3f}/-{neg:.3f} rad），无法阶跃': 'J{axis} usable travel insufficient (+{pos:.3f}/-{neg:.3f} rad); cannot step',
 'J{axis} 受软限位限制，摆动幅值 {amp:.3f} rad（请求 {req:.3f} rad）': 'J{axis} limited by soft limits; sweep amplitude {amp:.3f} rad (requested {req:.3f} rad)',
 'J{axis} 受软限位限制，阶跃幅值 {amp:.3f} rad（请求 {req:.3f} rad）': 'J{axis} limited by soft limits; step amplitude {amp:.3f} rad (requested {req:.3f} rad)',
 '{name} 须在 0..{hi:g} 内': '{name} must be in 0..{hi:g}',
 '阻抗测试进行中：{mode} {elapsed:.0f}s，最大偏差 {err:.4f} rad，峰值力矩 {tau:.2f} Nm': 'Impedance test running: {mode} {elapsed:.0f}s, max error {err:.4f} rad, peak torque {tau:.2f} Nm',
 '持续到停止': 'Run until stopped',
 '读取关节跟随状态 0x29 失败：{err}': 'Failed to read joint follow state 0x29: {err}',
 '时序样本达到上限 {n}，后续不再记录': 'Time-series samples reached limit {n}; further samples not recorded',
 'J{axis} 摆动峰值速度 {v:.3f} rad/s 超过该轴 vel_max {lim:.3f} rad/s': 'J{axis} sweep peak speed {v:.3f} rad/s exceeds that axis vel_max {lim:.3f} rad/s',
 '需先写入 0x1E 启用 opt-in；0x08 流以 20..50 Hz 连续发送，停止/取消/结束会用 movej 保持当前位姿（不自动失能）。轨迹跟随速度由 0x1E vel_max / 关节 jf_vel_max 限制，不受整机页全局速度缩放（全局速度 0% 仍会拒绝启动）。': 'Write 0x1E first to opt in; the 0x08 stream is sent continuously at 20..50 Hz, and stop/cancel/finish holds the current pose with movej (does not disable motors). Follow speed is limited by 0x1E vel_max / per-joint jf_vel_max and is not scaled by the Machine page global speed (global speed 0% still rejects start).',
 '0x08 下发间隔 {gap:.3f}s 超过看门狗余量（0.1 s），固件可能已进入 fail-soft 持位': '0x08 send interval {gap:.3f}s exceeds the watchdog margin (0.1 s); firmware may have entered fail-soft hold',
 '自定义 Kp（7 个数）': 'Custom Kp (7 numbers)',
 '自定义 Kd（7 个数）': 'Custom Kd (7 numbers)',
 'J{axis} tau_contact 须在 (0, {hi:g}]': 'J{axis} tau_contact must be in (0, {hi:g}]',
 '模式：{mode}\n增益：{gain} · 下发 {hz:g} Hz · {dur}\n\n测试会以 0x08 连续流移动/保位机械臂；停止或结束时用 movej 保持当前位姿（不自动失能）。若碰撞检测已启用，运动可能触发接触锁存。\n\n确认工作区无人、急停可触及？': 'Mode: {mode}\nGain: {gain} · send {hz:g} Hz · {dur}\n\nThe test moves/holds the arm via the 0x08 stream; stop/finish holds the current pose with movej (does not disable motors). If contact detection is enabled, motion may trigger a contact latch.\n\nConfirm the workspace is clear and the E-stop is reachable?',
 '测试结束保持当前位姿失败：{err}；请立即确认机械臂状态': 'Failed to hold the current pose at test end: {err}; check the arm state immediately',
 '0x29 连续报告 active=false：0x08 阻抗会话可能已中断（看门狗或状态切换）': '0x29 repeatedly reports active=false: the 0x08 impedance session may have dropped (watchdog or state switch)',
 '逐轴相位：—（会话未激活）': 'Per-axis phase: — (session inactive)',
 '已拒绝 — 阻抗会话 active 中，先停止 0x08 流再写入配置': 'Rejected — impedance session is active; stop the 0x08 stream before writing config',
}

# [motor params page] additions
EN.update({'映射/限幅': 'Map / Limits', '轨迹': 'Trajectory', '阻尼/惯量': 'Damping / Inertia', '控制环路': 'Control loop', '保护/电气参量': 'Protection / Electrical', '通信/模式': 'Comm / Mode', '身份/诊断': 'Identity / Diag', 'caps 目标': 'caps target', '分组': 'Group', '单位': 'Unit', '名称': 'Name', '当前值': 'Current', '权限': 'Access', '输入值': 'Input', 'RID': 'RID', '未连接 — 连接后可读写电机参数': 'Offline — connect to read/write motor parameters', '读取当前轴': 'Read current axis', '读取全部轴': 'Read all axes', '写入改动（0x5F）': 'Write changes (0x5F)', '保存到电机 Flash（0x60）': 'Save to motor Flash (0x60)', '按固件 caps 对齐': 'Align to firmware caps', '未保存: 无': 'Unsaved: none', '电机主参数（0x5E/0x5F/0x60）': 'Motor main parameters (0x5E/0x5F/0x60)', '保存轴': 'Save axes', '读取是电机 RAM 当前值；写入 0x5F 只改 RAM（固件 0x55 写 + 0x33 回读），保存 0x60 才会写入电机 Flash。修改 PMAX/VMAX/TMAX 后需与固件 caps 一致，否则使能前校验会报 0x09。': 'Read returns current motor RAM values; 0x5F writes RAM only (0x55 write + 0x33 readback), and only 0x60 saves to motor Flash. After changing PMAX/VMAX/TMAX they must match firmware caps, otherwise the pre-enable check returns 0x09.', '0xAA 会保存电机全部 RAM 参数并触发电机自复位约 1.5s；期间请勿使能。未保存前断电，修改会丢失。': '0xAA saves all motor RAM parameters and triggers a motor self-reset of about 1.5 s; do not enable during this time. Unsaved changes are lost on power-off.', '只写有变化的项；高级保护参数写入前会二次确认。': 'Only changed items are written; advanced protection parameters require confirmation before writing.', '已连接 — 先读取当前轴参数再修改/写入': 'Online — read the current axis before editing/writing', '可写': 'RW', '固件管理': 'Firmware-managed', '高级可写': 'Advanced RW', '只读': 'RO', '未保存: {rids}': 'Unsaved: {rids}', '尚未读取当前轴参数': 'Read the current axis first', '有非法输入（标红），未发送任何帧': 'Invalid input (highlighted in red); no frames sent', '固件不支持电机参数读写命令（0x5E~0x60）；请升级固件': 'Firmware does not support motor parameter commands (0x5E~0x60); please upgrade firmware', '读取电机参数': 'Read motor parameters', '[ERR] 读取电机参数: {err}': '[ERR] Read motor parameters: {err}', '已读取 J{axis}（37 项 RAM 值）': 'Read J{axis} (37 RAM values)', '已读取 {n} 个轴（37 项 RAM 值）': 'Read {n} axes (37 RAM values each)', '[OK] 读取电机参数: {n} 个轴': '[OK] Read motor parameters: {n} axes', '没有可写的改动（先读取当前轴，再修改输入值）': 'No writable changes (read the current axis, then edit inputs)', '确认写入': 'Confirm write', '将写入高级保护/电气参数：{names}\n确认继续？': 'Advanced protection/electrical parameters will be written: {names}\nContinue?', '正在写入 {n} 项…': 'Writing {n} items…', '写入电机参数': 'Write motor parameters', '[ERR] 写入电机参数: {err}': '[ERR] Write motor parameters: {err}', '[ERR] 写入电机参数失败: {txt}': '[ERR] Write motor parameters failed: {txt}', '写入完成：成功 {ok} 项（RAM 未保存）': 'Write done: {ok} succeeded (RAM, unsaved)', '[OK] 写入电机参数: {n} 项（RAM）': '[OK] Write motor parameters: {n} items (RAM)', '请至少勾选一个保存轴': 'Select at least one axis to save', '确认保存': 'Confirm save', '0xAA 将保存所选轴的全部电机 RAM 参数，并触发电机自复位约 1.5s。\n期间请勿使能。确认保存？': '0xAA saves all motor RAM parameters on the selected axes and triggers a motor self-reset of about 1.5 s.\nDo not enable during this time. Save now?', '正在保存电机参数…': 'Saving motor parameters…', '保存电机参数到 Flash': 'Save motor parameters to Flash', '保存失败: {err}': 'Save failed: {err}', '[ERR] 保存电机参数: {err}': '[ERR] Save motor parameters: {err}', '已保存电机 Flash（mask=0x{mask:02X}）；电机自复位约 1.5s，之后可重新读取': 'Saved motor Flash (mask=0x{mask:02X}); motor self-reset takes about 1.5 s, then read again', '[OK] 保存电机参数: mask=0x{mask:02X}': '[OK] Save motor parameters: mask=0x{mask:02X}', '请先读取当前轴参数与固件 caps': 'Read the current axis and firmware caps first', '没有需要按 caps 对齐的 PMAX/VMAX/TMAX': 'No PMAX/VMAX/TMAX needs alignment to caps', '确认对齐': 'Confirm align', '将按当前固件 caps 写入以下参数并保存到电机 Flash（0x60）：\n{lines}\n\n0xAA 会保存全部 RAM 参数并自复位约 1.5s，确认继续？': 'The following parameters will be written to match current firmware caps and saved to motor Flash (0x60):\n{lines}\n\n0xAA saves all RAM parameters and triggers a self-reset of about 1.5 s. Continue?', '正在按 caps 对齐…': 'Aligning to caps…', '按 caps 对齐电机参数': 'Align motor parameters to caps', '[ERR] 按 caps 对齐电机参数: {err}': '[ERR] Align motor parameters to caps: {err}', '已对齐并保存 {n} 项（caps 目标）；电机自复位约 1.5s': 'Aligned and saved {n} items (caps targets); motor self-reset takes about 1.5 s', '已写入 {n} 项（未保存）': 'Wrote {n} items (unsaved)', '电机参数': 'Motor params', '电机主参数读写/保存（0x5E/0x5F/0x60）与 caps 对齐': 'Motor main parameter read/write/save (0x5E/0x5F/0x60) and caps alignment', '读取中…': 'Reading…', '写入电机参数失败: {txt}': 'Write motor parameters failed: {txt}', '保存电机参数失败: {err}': 'Save motor parameters failed: {err}'})

EN.update({'对齐失败: {err}': 'Align failed: {err}'})

EN.update({'超时/无应答': 'Timeout / no reply', '固件不支持该命令': 'Firmware does not support this command', '载荷长度错误': 'Invalid payload length', '参数非法': 'Invalid parameter', '忙': 'Busy', '须先失能': 'Disable motors first', '写入/回读失败或中止': 'Write / readback failed or aborted', '数值越界': 'Value out of range', '失败': 'Failed'})

EN.update({'读写/保存须在失能态；使能中固件会拒绝（0x04/0x03）。': 'Read/write/save requires the arm to be disabled; firmware rejects while enabled (0x04/0x03).'})

EN.update({'读取电机参数失败：无应答或被安全事件中止（0x05）': 'Failed to read motor parameters: no reply or aborted by a safety event (0x05)'})

EN.update({
    '达妙上位机直通模式（0x62）': 'Damiao host passthrough mode (0x62)',
    '开启直通（0x62 0x01）': 'Enable passthrough (0x62 0x01)',
    '关闭直通（0x62 0x00）': 'Disable passthrough (0x62 0x00)',
    '开启后固件把第二个串口（/dev/ttyACM1）交给达妙上位机 DM Tool（CAN 模式）；主串口保持在线，可随时 [关闭直通]。': 'When enabled, firmware hands the second serial port (/dev/ttyACM1) to the Damiao DM Tool (CAN mode); the main serial port stays online and can [Disable passthrough] at any time.',
    '开启要求：未使能、非急停锁存，且没有保存/标零/参数/检查/擦写或 gs_usb 占用；关闭无条件成功。': 'Enable requires: motors disabled, no E-stop latch, and no save/zero/motor-param/check/flash activity or gs_usb owner; disabling always succeeds.',
    '直通标志仅在 RAM，复位/重上电、失能/急停/复位命令都会退出透传；退出后下次使能会重新校验电机参数。': 'The passthrough flag is RAM-only: reset/power-cycle, disable/E-stop/reset commands all exit passthrough; the next enable re-checks motor parameters.',
    '直通状态：未知（未连接）': 'Passthrough: unknown (not connected)',
    '直通状态：未知（连接后未操作；复位/重上电会自动关闭）': 'Passthrough: unknown (not operated since connect; reset/power-cycle turns it off)',
    '正在开启直通…': 'Enabling passthrough…',
    '正在关闭直通…': 'Disabling passthrough…',
    '开启直通模式': 'Enable passthrough',
    '关闭直通模式': 'Disable passthrough',
    '开启直通失败: {err}': 'Enable passthrough failed: {err}',
    '关闭直通失败: {err}': 'Disable passthrough failed: {err}',
    '直通已开启：在达妙上位机打开第二个串口（CAN 模式）；主串口可随时关闭（失能/急停/复位也会退出）': 'Passthrough enabled: open the second serial port in the Damiao host tool (CAN mode); the main serial port can disable it at any time (disable/E-stop/reset also exit)',
    '[OK] 直通模式已开启（0x62 0x01）': '[OK] Passthrough enabled (0x62 0x01)',
    '直通已关闭': 'Passthrough disabled',
    '[OK] 直通模式已关闭（0x62 0x00）': '[OK] Passthrough disabled (0x62 0x00)',
    '固件不支持直通模式（0x62），请升级到 1.20.0+': 'Firmware does not support passthrough (0x62); upgrade to 1.20.0+',
    '忙：保存/标零/参数/检查/擦写进行中，或 gs_usb 正占用': 'Busy: save/zero/motor-param/check/flash in progress, or gs_usb owns the bus',
    '须先失能（使能中不能开启直通）': 'Disable motors first (cannot enable passthrough while enabled)',
    '急停锁存中，须先复位': 'E-stop latched; reset first',
})

EN.update({
    '健康状态': 'Health',
    '快照年龄': 'Snapshot age',
    '控制拍负载（最近/峰值）': 'Control-loop load (last/peak)',
    '超预算（累计/新增）': 'Overruns (total / delta)',
    'CAN RX 丢帧 F0/F1': 'CAN RX lost F0/F1',
    'CAN TX 失败（累计/新增）': 'CAN TX fail (total / delta)',
    'USB 应答/TX 丢弃': 'USB reply/TX dropped',
    'USB CRC / CAN 非法帧': 'USB CRC / CAN bad frames',
    'CAN 总线状态': 'CAN bus state',
    'CAN 错误事件 BO/EP/EW/PEA/PED': 'CAN error events BO/EP/EW/PEA/PED',
    '运行时间': 'Uptime',
    '采集缓冲占用': 'Capture buffer usage',
    'Flash / RAM 静态占用': 'Flash / RAM static usage',
    '最高电机温度': 'Max motor temperature',
    'STM32 健康（0x64 只读快照）': 'STM32 health (0x64 read-only snapshot)',
    '仅观测，不替代固件安全保护。进入本页且在线时每秒静默查询一次；累计计数器同时显示本次新增量（+N）。CPU 控制拍负载 = 耗时 ÷ 周期预算；温度取当前关节 t_mos/t_coil 最大值，电机温度告警沿用 85°C。': 'Observation only; it does not replace firmware safety protection. While this page is visible and online, the tool polls once per second silently; cumulative counters also show the per-poll delta (+N). CPU load = elapsed / loop budget; temperature is the max t_mos/t_coil of the current joints, using the 85°C motor-temperature alert.',
    '固件不支持（需 1.21.0+）': 'Unsupported by firmware (requires 1.21.0+)',
    '等待快照…': 'Waiting for snapshot…',
    '已过期（无应答）': 'Stale (no reply)',
    '注意': 'Attention',
    '正常': 'Normal',
    '正常 (Active)': 'Active',
    '警告 (Error Warning)': 'Error Warning',
    '被动错误 (Error Passive)': 'Error Passive',
    '离线 (Bus-Off)': 'Bus-Off',
    'STM32 健康快照': 'STM32 health snapshot',
    '[WARN] 固件不支持 STM32 健康快照（0x64），请升级固件到 1.21.0+': '[WARN] Firmware does not support STM32 health snapshot (0x64); upgrade firmware to 1.21.0+',
    '[WARN] 读取 STM32 健康快照失败: {err}': '[WARN] Failed to read STM32 health snapshot: {err}',
})

EN.update({
    'STM32 健康：未连接': 'STM32 health: not connected',
    '固件不支持 STM32 健康快照（0x64），请升级到 1.21.0+': 'Firmware does not support STM32 health snapshot (0x64); upgrade to 1.21.0+',
    '等待': 'Waiting',
    '等待健康快照…': 'Waiting for health snapshot…',
    '过期': 'Stale',
    '健康快照已过期（无应答）': 'Health snapshot is stale (no reply)',
    '注意 {pct}': 'Attention {pct}',
    '正常 {pct}': 'Normal {pct}',
    'STM32 健康：{status} · CPU {last} / 峰值 {peak} · 详情见 参数→诊断': 'STM32 health: {status} · CPU {last} / peak {peak} · details: Parameters → Diagnostics',
    'STM32 健康快照摘要：正常/注意/过期；完整指标见 参数→诊断': 'STM32 health summary: normal / attention / stale; full metrics under Parameters → Diagnostics',
})

EN.update({'不支持': 'Unsupported'})

EN.update({
    '仅观测，不替代固件安全保护。在线期间每 1 秒后台静默查询一次（不受页面切换/运动阻挡）；累计计数器同时显示本次新增量（+N）。CPU 控制拍负载 = 耗时 ÷ 周期预算；温度取当前关节 t_mos/t_coil 最大值，电机温度告警沿用 85°C。': 'Observation only; it does not replace firmware safety protection. While online, a background silent query runs once per second (not blocked by page switching or motion); cumulative counters also show the per-poll delta (+N). CPU load = elapsed / loop budget; temperature is the max t_mos/t_coil of the current joints, using the 85°C motor-temperature alert.',
    '开始 IK 100Hz 测试': 'Start IK 100Hz test',
    '停止 IK 测试': 'Stop IK test',
    '持续按 100Hz 调用固件后台 IK（0x42），只统计速率/延迟/失败，不发送任何运动帧、不执行 IK 结果。\n目标位姿与种子在启动时取一次当前位姿/关节状态。': 'Calls firmware background IK (0x42) continuously at 100 Hz, recording rate/latency/failures only; sends no motion frames and does not execute IK results.\nTarget pose and seed are captured once at start from the current pose/joint state.',
    '停止当前 IK 负载测试（最多等待一次在途请求返回）': 'Stop the current IK load test (waits up to one in-flight request)',
    '速率 Hz（实际 / 目标）': 'Rate Hz (actual / target)',
    '请求（成功 / 总数）': 'Requests (ok / total)',
    '失败（IK / 忙 / 超时 / 其他）': 'Failures (IK / busy / timeout / other)',
    '延迟 ms（平均 / 最大 / P95）': 'Latency ms (avg / max / P95)',
    '周期落后次数': 'Late periods',
    'IK 100Hz 负载测试（固件 0x42，结果不执行）': 'IK 100 Hz load test (firmware 0x42, results not executed)',
    '只发送固件 IK 查询请求，不会下发任何运动帧。固件 IK 在后台主循环执行，负载以实际速率/延迟/忙/超时体现；运行期间请勿同时执行 move_p/笛卡尔规划（共用固件后台求解槽）。STM32 健康见上方分组与状态条。': 'Only firmware IK query requests are sent; no motion frames are issued. Firmware IK runs in the background main loop, so load shows up as actual rate / latency / busy / timeout; do not run move_p/Cartesian planning concurrently (shared background solver slot). See the STM32 health group above and the status strip.',
    '失败: {err}': 'Failed: {err}',
    '运行中': 'Running',
    '未运行': 'Not running',
    '[INFO] IK 100Hz 负载测试开始（仅调用固件 IK，不执行结果）': '[INFO] IK 100 Hz load test started (firmware IK only, results not executed)',
    '[INFO] IK 负载测试停止中…': '[INFO] Stopping IK load test…',
    '[WARN] IK 负载测试：未连接': '[WARN] IK load test: not connected',
    '[ERR] IK 负载测试失败: {err}': '[ERR] IK load test failed: {err}',
    '[OK] IK 负载测试结束: {n} 次 / {hz:.1f} Hz / 平均 {avg:.2f} ms / 最大 {mx:.2f} ms / 慢拍 {late}': '[OK] IK load test finished: {n} requests / {hz:.1f} Hz / avg {avg:.2f} ms / max {mx:.2f} ms / late {late}',
})

EN.update({
    '当前位姿（基线）': 'Current pose (baseline)',
    '小扰动（目标每拍变化）': 'Small perturbation (target changes every tick)',
    '大扰动（压力）': 'Large perturbation (stress)',
    '当前位姿：目标=当前 TCP，IK 求解最简单（基线）。\n小扰动：目标位姿每拍按圆周/正弦偏移 ±3cm / ±0.08rad（更接近真实跟踪负载）。\n大扰动：±10cm / ±0.30rad（压力测试，可能部分目标不可达/变慢）。': 'Current pose: target = current TCP, simplest IK solve (baseline).\nSmall: target pose oscillates by a circle/sine ±3 cm / ±0.08 rad every tick (closer to real tracking load).\nLarge: ±10 cm / ±0.30 rad (stress; some targets may be unreachable or slow).',
    '固件 IK 耗时 µs（平均 / 最大）': 'Firmware IK time µs (avg / max)',
    'IK 占空比 %（平均 / 最大）': 'IK duty % (avg / max)',
    '估算总负载（控制拍 + IK）': 'Estimated total load (control loop + IK)',
    '目标': 'Target',
    '只发送固件 IK 查询请求，不会下发任何运动帧。固件 IK 在后台主循环执行；固件 DWT 周期统计给出真实求解耗时与占空比（= 耗时 ÷ 10ms 周期），估算总负载 = 控制拍负载 + IK 平均占空比（老化轨迹可代表下发/控制环负载）。运行期间请勿同时执行 move_p/笛卡尔规划（共用固件后台求解槽）。': 'Only firmware IK query requests are sent; no motion frames are issued. Firmware IK runs in the background main loop; firmware DWT cycle stats give real solve time and duty (= time / 10 ms period), and estimated total load = control-loop load + IK average duty (the aging trajectory represents the downlink/control-loop load). Do not run move_p/Cartesian planning concurrently (shared background solver slot).',
})

EN.update({
    '估算总负载（控制拍 + IK）': 'Estimated total load (control loop + IK)',
    'STM32 健康：{status} · 总负载 {total}（控制 {ctrl} + IK {ik}） · 控制拍峰值 {peak} · 详情见 参数→诊断': 'STM32 health: {status} · total load {total} (control {ctrl} + IK {ik}) · control peak {peak} · details: Parameters → Diagnostics',
})

EN.update({
    '{total}%（控制拍 {ctrl}% + IK {ik}%）': '{total}% (control loop {ctrl}% + IK {ik}%)',
})

EN.update({
    '[WARN] IK 负载测试：机械臂处于使能态；长耗时目标会暂时阻塞主循环状态上报（控制拍仍运行），建议失能后做负载测试': '[WARN] IK load test: arm is enabled; slow IK targets temporarily block main-loop status reporting (the control loop keeps running); disable the arm before load testing',
})
