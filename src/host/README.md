# src/host

宿主机侧的 campaign runner 与分析工具。

- `campaign.py`：启动 QEMU、等待 shell、发送 `fi_run` 命令、解析 `FI_RESULT`、超时/panic 判定。
- `scheduler.py`：随机策略与覆盖引导策略（UCB）。
- `analyze.py`：汇总 CSV、计算指标、生成图表。
- `qemu.py`：QEMU 进程封装（串口、超时、退出码）。

## 原则

- 所有实验配置显式记录 seed、model、point、rate、workload、timeout。
- 原始串口日志写 `experiments/results/raw/`（gitignored）。
- 汇总结果写 `experiments/results/summary.csv` / `.json`，可入库。
- 不在 runner 里硬编码路径；用 `--repo-root` 或环境变量。
