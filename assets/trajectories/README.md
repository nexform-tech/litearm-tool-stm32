# Aging trajectories

- `traj_aging_all.csv` — 空载老化轨迹（约 12.5 s/轮，200 Hz），来自
  `nexform-bench/assets/trajectories/traj_aging_all.csv`。
- CSV 需要 `t`、`q1..q7` 与 `dq1..dq7`（或 `dqd1..dqd7`）列；外部轨迹可在
  「老化测试」页用 [选择轨迹 CSV…] 载入。
- 环境变量 `LITEARM_TOOL_TRAJECTORIES` 可指向自定义轨迹目录覆盖随包资产。
