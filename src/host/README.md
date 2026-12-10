# src/host

宿主机侧的 campaign runner 与分析工具。

- `qemu.py`：QEMU 进程/串口会话封装（boot、命令、超时、panic 检测）。
- `campaign.py`：experiment 配置矩阵、随机/覆盖引导调度（贪心 MVP）、CSV/JSON、raw log。
- `analyze.py`：按 strategy/model 汇总、生成覆盖率/结局图。
- `security_test.py`：6 个安全/鲁棒性用例（授权、分配耗尽、bget、磁盘）。
- `overhead_test.py`：`hardened` vs `no-fi` 的 uptime ticks 开销。
- `debug_qemu.py`：调试串口捕获的小工具。

## 原则

- 每个 run 独立 QEMU，独立 raw log；panic 不污染下一次 run。
- 所有实验配置显式记录 seed、model、point、rate、workload、timeout。
- 原始串口日志写 `experiments/results/<name>/raw/`（gitignored）。
- 汇总结果写 `experiments/results/<name>/summary.csv` / `.json`，可入库。
- 不在 runner 里硬编码仓库路径；用 `--config` / `--out` 或环境变量。

## 调度策略

`campaign.py` 当前实现两种策略：

- `random`：在 points 中均匀随机。
- `coverage`：优先选择关联 EP 尚未出现在全局 covered 集合的点；全部覆盖后退化为随机。

这是“覆盖引导的贪心 MVP”，不是 UCB；UCB/收益模型是 docs 中的 future work。
