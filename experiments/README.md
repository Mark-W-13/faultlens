# experiments

实验配置、汇总结果与复现说明。

```
configs/    实验矩阵 YAML/JSON（入库）
results/    汇总 CSV/JSON/图表（入库）；raw/ 原始日志（gitignore）
```

## 当前实验

| ID | 名称 | 状态 |
|---|---|---|
| E1 | 基线：正常内核 | 待跑 |
| E2 | 随机 vs 覆盖引导 | 待跑 |
| E3 | 故障模型对比 | 待跑 |
| E4 | 安全/鲁棒性 | 待跑 |
| E5 | 消融 | 待跑 |
| E6 | 开销 | 待跑 |
| E7 | 加固 before/after | 待跑 |

## 复现

```bash
make exp CONFIG=experiments/configs/e2_random_vs_guided.yaml
```

每次运行必须记录 git commit、QEMU 版本、工具链版本、seed。
