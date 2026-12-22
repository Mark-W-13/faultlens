# OS2026-FaultLens

**FaultLens：面向教学内核的覆盖引导故障注入与鲁棒性评测框架**

> 以可复现故障注入覆盖内核错误路径，以恢复语义判定失败边界，以最小加固闭环验证鲁棒性。

FaultLens 以 MIT xv6-riscv 为基线，在分配、用户拷贝、块 I/O 等内核边界注入可复现故障，
用**错误路径覆盖率**驱动测试调度，用**恢复语义 oracle** 判定内核是 panic、挂死、泄漏、
文件系统损坏，还是干净地返回错误；并针对暴露出的错误路径提交最小加固。

- 赛道：2026 全国大学生计算机系统能力大赛 · 操作系统设计赛 · 华东区域赛 · 操作系统原理赛道
- 作品形态：模块实验创新 / OS 系统工具开发
- 基线：xv6-riscv `fa2ddcb`（MIT）
- 许可证：MIT

## 参赛信息

| 项 | 内容 |
|---|---|
| 高校名称 | 复旦大学 |
| 队伍ID | T2026102469913944 |
| 队伍名 | W13 |
| 选题方向 | 操作系统原理赛道（故障注入 / 恢复语义 / 错误路径加固） |
| 项目名称 | FaultLens（GitLab 项目名：`OS2026-FaultLens`） |
| 指导教师 | 赵进 |
| 参赛队员 | 糜佳超（个人参赛） |

**提交仓库地址（提交时只使用这一行，不要附加空格、标点或其他字符）：**

https://gitlab.eduxiji.net/T2026102469913944/project3331746-430007

## 题目内容

FaultLens 以 MIT xv6-riscv 为基线，在分配、用户拷贝、块 I/O 等内核边界注入可复现故障，
用错误路径覆盖率驱动测试调度，用恢复语义 oracle 判定内核是 panic、挂死、泄漏、
文件系统损坏，还是干净地返回错误；并针对暴露出的错误路径提交最小加固。

## 提交材料

- 设计文档：[docs/FaultLens-design.pdf](docs/FaultLens-design.pdf)（55 页，含设计思路、代码实现、实验结果与边界）
- 完整工程：本仓库；构建与运行见 [快速开始](#3-快速开始)
- 演示视频：待补充（完成后在本文档与设计文档中放百度网盘链接）

## 1. 问题

教学内核通常假设资源永远充足、用户指针始终有效、磁盘 I/O 永远成功、中断不会丢失。
真实系统里这些假设都会失败，而错误处理路径往往：

- 没有被测试覆盖；
- 失败时 `panic`、挂死或泄漏资源；
- 半途失败导致状态不一致（部分写入、部分 fork、部分 pipe）；
- 成为资源耗尽 DoS 的入口。

现有的故障注入工具（FAIL*、CrashMonkey、syzkaller 等）主要面向 Linux 或大型系统，
较重、难移植，与操作系统课程实验脱节。FaultLens 想补上这一块：
**轻量、可复现、可解释、能给出错误路径覆盖率，并能直接用于教学实验。**

## 2. 方法

```
┌─────────────────────────────────────────────────────────────┐
│  Host: campaign runner / scheduler / analysis               │
│  - 配置矩阵、种子、QEMU 启停、串口解析、CSV/JSON、图表        │
│  - 随机策略 vs 覆盖引导（贪心 MVP；E2c 也测试 UCB）           │
└───────────────▲───────────────────────────────┬─────────────┘
                │ 串口 JSON/日志                 │ QEMU -kernel/-drive
┌───────────────┴───────────────────────────────▼─────────────┐
│  User: fi_run / workloads                                   │
│  - 调用 fi_arm/fi_stats/fi_reset（受控 syscall）             │
│  - 执行 fork/exec/file/pipe/malloc 工作负载                  │
│  - 输出每次运行的故障点、覆盖率、结果                         │
└───────────────▲───────────────────────────────┬─────────────┘
                │ syscall                       │
┌───────────────┴───────────────────────────────▼─────────────┐
│  Kernel: xv6 + FaultLens patch                              │
│  - fi.c/fi.h：故障点表、PRNG、计数器、错误路径标记            │
│  - hooks：kalloc / copyin,out / virtio_disk_rw / fork / ...  │
│  - oracle hooks：panic、alloc 记账、FS 一致性、watchdog       │
└─────────────────────────────────────────────────────────────┘
```

### 2.1 故障模型（MVP）

| ID | 模型 | 注入点 | 期望行为 |
|---|---|---|---|
| F1 | 分配失败 | `kalloc()` 返回 0 | 调用者清理并返回 -1 |
| F2 | 用户拷贝半途失败 | `copyin/copyout` 在第 k 字节失败 | syscall 返回 -1，状态不残留 |
| F3 | 块 I/O 错误 | `virtio_disk_rw` / 中断 status != 0 | 重试；持久错误 fail-stop（完整 EIO 传播为后续） |
| F4（设计目标，未实现） | 中断/定时器丢失 | 定时器中断丢弃 | watchdog 检测并诊断 |

### 2.2 错误路径覆盖

在 xv6 中标注 10–15 个错误分支（`EP_*`），例如：

- `EP_KALLOC_FAIL` / `EP_UVMALLOC` / `EP_FORK_ALLOC`
- `EP_ALLOCPROC_TRAPFRAME` / `EP_ALLOCPROC_PAGETABLE`
- `EP_FORK_UVMCOPY` / `EP_EXEC_LOADSEG`
- `EP_PIPEALLOC` / `EP_FILEALLOC` / `EP_OPEN_NAMEI`
- `EP_COPYIN_PARTIAL` / `EP_COPYOUT_PARTIAL`
- `EP_DISK_STATUS` / `EP_BGET_NOBUF`

覆盖率 = 已命中的 `EP_*` 数 / 已布防故障点关联的 `EP_*` 总数。

### 2.3 恢复语义 oracle

当前 MVP 每次运行判定：

- `PANIC`：串口出现 panic / QEMU 异常退出；
- `HANG`：超过超时仍无 prompt；
- `LEAK`：`kalloc` 记账未回到基线；
- `CONTRACT`：分配失败后 `sbrk` break 变化，或失败 `fork` 留下可 `wait` 的子进程（`E8`）；
- `FS_CORRUPT`：运行后用 host 端 `fsck.py` 检查 fs.img 失败（E10）；
- `RECOVERED`：干净失败且无上述问题。

`FS_CORRUPT` 已实现基础版本（superblock/布局/inode/目录/位图/泄漏/双重分配），
但不做日志重放，也不检查数据内容；`CONTRACT` 目前只覆盖 `sbrk`/`fork` 子集。
边界详见 `docs/03-架构设计.md` 与 `docs/06-安全与鲁棒性.md`。

## 3. 快速开始

### 依赖

- WSL2 Ubuntu 24.04（或原生 Linux）
- `qemu-system-riscv64 >= 7.2`
- `riscv64-linux-gnu-gcc`（或 `riscv64-unknown-elf-gcc`）
- `make`、`python3 >= 3.10`、`git`

```bash
# Ubuntu
sudo apt-get update
sudo apt-get install -y qemu-system-misc gcc-riscv64-linux-gnu \
    device-tree-compiler make python3 git
```

### 构建与运行

```bash
make build          # 构建 FaultLens 内核镜像 + 用户程序
make run            # QEMU 启动，进入 xv6 shell
make test           # 运行基础回归测试

# 构建实验变体
scripts/build_variant.sh hardened
FI_DISK_HARDEN=0 scripts/build_variant.sh baseline-disk
FI_BGET_WAIT=0 scripts/build_variant.sh baseline-bget
FI_ENABLE=0 scripts/build_variant.sh no-fi

# 运行实验（E2/E7 等）
python3 src/host/campaign.py --config experiments/configs/e2_random_vs_coverage.json \
    --out experiments/results/e2
python3 src/host/analyze.py --input experiments/results/e2 \
    --out experiments/results/e2/analysis
```

### 轻量输出与详细报告

`fi_run run ...` 结束时会先输出一行适合直接阅读的摘要，`FI_RESULT` JSON 仍然保留给 host 工具：

```text
FI_SUMMARY outcome=RECOVERED model=3 point=11 rate=1/32 seed=55014 injections=6 eps=11 leak=0 contract=0 bget_waits=0
FI_RESULT {...}
```

需要看某个实验的详细报告时，不重跑 QEMU：

```bash
python3 src/host/report.py --input experiments/results/e7_hardened
python3 src/host/report.py --input experiments/results/e7_hardened --logs
make report INPUT=experiments/results/e7_hardened
```

`report.py` 汇总 outcome、注入次数、EP、按 strategy/point/rate 的统计；加 `--logs` 会附带少量串口日志中的 panic 摘要。

> MVP 已完成并跑通：E0 基线、E2/E2b/E2c 随机 vs 覆盖引导 vs UCB、E4 安全矩阵、E6 开销、E7 磁盘加固 before/after、E8 契约 oracle、E9 bget 自然耗尽 before/after、E10 FS 一致性 oracle、E11/E12/E13 补充实验。
> 当前版本为可运行版本；未完成项在 `docs/05-测试与实验.md`、`docs/06-安全与鲁棒性.md` 中明确标注。

## 4. 仓库结构

```
faultlens/
├── README.md
├── LICENSE
├── .gitignore
├── Makefile                 # 顶层编排
├── docs/                    # 设计、测试、安全、消融、AI、参考
├── third_party/
│   └── xv6-riscv/           # pristine baseline (MIT) + UPSTREAM.md
├── src/
│   ├── kernel/              # FaultLens 内核新文件 / patch 素材
│   ├── user/                # fi_run、workloads
│   └── host/                # campaign runner、analysis
├── patches/                 # 相对 xv6 baseline 的补丁（按里程碑生成）
├── scripts/                 # setup/build/run/exp 辅助脚本
├── experiments/
│   ├── configs/             # 实验配置
│   ├── results/             # 汇总结果（raw 不入库）
│   └── README.md
└── tests/                   # 回归测试
```

## 5. 结果摘要

### 5.1 随机 vs 覆盖引导（E2，24 runs/策略）

| 策略 | 唯一 EP | 注入次数 | RECOVERED | PANIC | LEAK |
|---|---:|---:|---:|---:|---:|
| random | 13 | 103 | 21 | 3 | 0 |
| coverage | **14** | **56** | 21 | 3 | 0 |

覆盖引导用约 54% 的注入覆盖更多错误路径，并命中 random 未命中的 `EP_COPYOUT_PARTIAL`。
控制变量 E2b（固定 `workload=mixed`）同样得到 14 EP/73 inj vs 13 EP/118 inj，方向一致，排除了 workload 组合的混淆。

但 **E2c 多副本（3 策略 × 2 reps × 16 runs）没有复现这个效率优势**：三种策略都达到 14 EP，注入次数 random 90、coverage 98、UCB 136。因此这里把它作为**负结果**报告：覆盖反馈能帮助更早发现 rare EP，但不能宣称稳定的注入效率优势；调度器仍需改进。

![覆盖增长](experiments/results/e2/analysis/coverage_cumulative.png)

### 5.2 磁盘加固 before/after（E7）

| 变体 | 恢复 | panic |
|---|---:|---:|
| baseline-disk（`FI_DISK_HARDEN=0`） | 0/10 | 10/10 |
| hardened（`FI_DISK_HARDEN=1`） | **4/10** | 6/10 |
| **E12 补充（瞬态 1/16、1/32）** | **20/20** | 0/20 |

瞬态错误（rate 1/16、1/32）可重试恢复；持久错误（rate 1/4、1/8、1）在最多 3 次尝试（2 次重试）后 fail-stop。

### 5.3 其他

- **E0 基线**：10/10 RECOVERED，无泄漏。
- **E4 安全/鲁棒性**：6/6 PASS（错误 magic、分配耗尽、bget 注入 panic（forced，模拟旧行为）、磁盘持久/瞬态错误）。
- **E5 确定性**：同 seed/workload 6/6 结果一致。
- **E6 开销**：15 次重复中位 ticks 28 vs 22（+27.3%）；5 次 pilot 曾为 25 vs 23（+8.7%）。QEMU 噪声大，整体只能给出 10%–30% 量级。
- **E8 契约 oracle**：12/12 RECOVERED，0 次 `CONTRACT` 违约；覆盖 `sbrk`/`fork` 子集。
- **E9 bget 自然耗尽**：10 次重复，baseline 10/10 panic；hardened 10/10 等待后完成（`waits=1`）。
- **E10 FS 一致性**：12/12 运行 fsck 通过；`fsck_test` 能检出 bitmap 泄漏、nlink 不一致、坏目录项。
- **E11/E12 补充**：F2 部分拷贝 20/20 恢复（18 次有效注入）；F3 瞬态磁盘 20/20 恢复（239 次注入）。
- **E13 磁盘错误率敏感性**：1/2–1/8 每档 5/5 panic，1/16–1/32 每档 5/5 恢复；与 E7/E12 的边界一致。
- **E14 2-hart 磁盘 pilot**：10/10 恢复、107 次注入；仅 rate 1/16、1/32 的小规模探索。
- **E15 F2 部分拷贝 rate 敏感性**：25/25 恢复，19/25 有效注入、76 次注入（point 10）。

完整表格、图表与分析见：

- [测试与实验](docs/05-测试与实验.md)
- [安全与鲁棒性](docs/06-安全与鲁棒性.md)
- [消融实验](docs/07-消融实验.md)
- [补充实验与统计](docs/11-补充实验统计.md)（补充数据、置信区间与统计图）

## 6. 文档索引

| 文档 | 内容 |
|---|---|
| [00 工作流记忆](docs/00-工作流记忆.md) | 决策、约定、每日进展、风险 |
| [01 背景与调研](docs/01-背景与调研.md) | 竞赛、往期作品、问题定义 |
| [02 需求与设计](docs/02-需求与设计.md) | 功能/非功能需求、接口、验收 |
| [03 架构设计](docs/03-架构设计.md) | 三层架构、故障点、oracle、设计图 |
| [04 实现细节](docs/04-实现细节.md) | 代码地图、hook、磁盘重试、限制 |
| [05 测试与实验](docs/05-测试与实验.md) | 环境、矩阵、E0–E13 |
| [06 安全与鲁棒性](docs/06-安全与鲁棒性.md) | 威胁模型、边界、bget/磁盘/拷贝 |
| [07 消融实验](docs/07-消融实验.md) | 覆盖反馈、加固、确定性、开销 |
| [08 AI 使用说明](docs/08-AI使用说明.md) | AI 参与范围与验证 |
| [09 参考资料](docs/09-参考资料.md) | 论文、工具、往期作品与差异 |
| [10 提交与推送](docs/10-提交与推送.md) | GitLab HTTPS 远程推送/验证命令 |
| [11 补充实验统计](docs/11-补充实验统计.md) | E11/E12/E13、Wilson CI、E6 噪声修正、统计图 |
| [12 教学使用说明](docs/12-教学使用说明.md) | 学习闭环、错误路径地图、预测问题、分层任务、轻量 CLI |
| [13 最终验证记录](docs/13-最终验证记录.md) | 12/22 冻结检查、验证命令与结论边界 |

## 7. AI 使用与参考说明

- 本项目使用 AI 辅助调研、设计讨论、代码草稿、文档润色与实验脚本生成。
- 所有 AI 生成的代码均经过人工阅读、修改、编译与测试；具体范围与环节见 `docs/08-AI使用说明.md`。
- 参考的往期作品、论文、开源项目在 `docs/09-参考资料.md` 中逐条列出，并说明“借鉴点”与“差异”。
- 基线 xv6 的来源、commit 与许可证见 `third_party/xv6-riscv/UPSTREAM.md`。

## 8. 团队

- 队长/开发：Mark-W-13（糜佳超，复旦大学）
- 指导教师：赵进

## 9. 许可证

MIT。第三方组件遵循其原始许可证（xv6-riscv 为 MIT）。
