# experiments

实验配置、汇总结果与复现说明。

```
configs/    实验配置（JSON，入库）
results/    汇总 CSV/JSON/图表（入库）；*/raw/ 原始串口日志（gitignore）
```

## 当前实验

| ID | 名称 | 配置/脚本 | 状态 |
|---|---|---|---|
| E0 | 无故障基线 | `configs/e0_baseline.json` | 完成，10/10 RECOVERED |
| E1 | 小规模 pilot | `configs/e1_pilot.json` | 完成（runner / 点覆盖验证） |
| E2 | 随机 vs 覆盖引导 | `configs/e2_random_vs_coverage.json` | 完成，24 runs/策略 |
| E2b | 控制变量（固定 mixed） | `configs/e2b_controlled.json` | 完成，14/73 vs 13/118 |
| E2c | 多副本 + UCB | `configs/e2c_ucb.json` | 完成，三策略均 14 EP；90/98/136 注入（负结果） |
| E3 | 故障模型对比 | 由 E2 按 model 汇总 | 完成（见 docs/05） |
| E4 | 安全/鲁棒性矩阵 | `src/host/security_test.py` | 完成，6/6 PASS |
| E5 | 确定性重复 | `configs/e5_repeat.json` | 完成，6/6 一致 |
| E6 | 注入层开销 | `src/host/overhead_test.py` | 完成，15 reps 中位 +27.3% ticks（10%–30% 量级） |
| E7 | 磁盘加固 before/after | `configs/e7_baseline_disk.json` / `e7_hardened.json` | 完成，0/10 → 4/10 |
| E8 | 契约 oracle（sbrk/fork） | `configs/e8_contract.json` | 完成，12/12 无违约 |
| E9 | bget 自然耗尽 before/after | `src/host/bget_test.py` | 完成，baseline 10/10 panic → hardened 10/10 wait |
| E10 | FS 一致性 oracle | `configs/e10_fsck.json` + `src/host/fsck_test.py` | 完成，12/12 fsck 通过；3/3 损坏检出 |
| E11 | 补充 F2 部分拷贝 | `configs/e11_f2.json` | 完成，20/20 恢复，18 次有效注入 |
| E12 | 补充 F3 瞬态磁盘 | `configs/e12_disk_transient.json` | 完成，20/20 恢复，239 次注入 |
| E13 | 磁盘错误率敏感性 | `configs/e13_disk_rate.json` | 完成，1/2–1/8 5/5 panic；1/16–1/32 5/5 恢复 |
| E14 | 2-hart 磁盘 pilot | `configs/e14_smp2_disk.json` | 完成，10/10 恢复，107 注入 |
| E15 | F2 部分拷贝 rate 敏感性 | `configs/e15_f2_rate.json` | 完成，25/25 恢复，19/25 有效注入 |

## 复现

```bash
# 先构建变体
scripts/build_variant.sh hardened
FI_DISK_HARDEN=0 scripts/build_variant.sh baseline-disk
FI_BGET_WAIT=0 scripts/build_variant.sh baseline-bget
FI_ENABLE=0 scripts/build_variant.sh no-fi

# 运行一个 campaign
python3 src/host/campaign.py \
  --config experiments/configs/e2_random_vs_coverage.json \
  --out experiments/results/e2

# 生成图表
python3 src/host/analyze.py \
  --input experiments/results/e2 \
  --out experiments/results/e2/analysis
```

或：

```bash
make exp CONFIG=experiments/configs/e2_random_vs_coverage.json
make plots
```

每次运行必须记录 git commit、QEMU 版本、工具链版本、seed；CSV 的 `commit` 列由 `campaign.py` 自动写入。
raw 串口日志不入库，但本地保留在 `results/<name>/raw/`，可用同配置重跑复现。
