# FaultLens

**面向教学内核的覆盖引导故障注入与鲁棒性评测框架**

> 把“会不会崩”变成“崩在哪、为什么、能否恢复、如何修”。

FaultLens 以 MIT xv6-riscv 为基线，在分配、用户拷贝、块 I/O 等内核边界注入可复现故障，
用**错误路径覆盖率**驱动测试调度，用**恢复语义 oracle** 判定内核是 panic、挂死、泄漏、
文件系统损坏，还是干净地返回错误；并针对暴露出的错误路径提交最小加固。

- 赛道：2026 全国大学生计算机系统能力大赛 · 操作系统设计赛 · 华东区域赛 · 操作系统原理赛道
- 作品形态：模块实验创新 / OS 系统工具开发
- 目标提交：2026-12-24
- 基线：xv6-riscv `fa2ddcb`（MIT）
- 许可证：MIT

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
│  - 随机策略 vs 覆盖引导策略（UCB）                           │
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
| F3 | 块 I/O 错误 | `virtio_disk_rw` / 中断 status != 0 | 标记 EIO、只读/降级、不 panic |
| F4（可选） | 中断/定时器丢失 | 定时器中断丢弃 | watchdog 检测并诊断 |

### 2.2 错误路径覆盖

在 xv6 中标注 10–15 个错误分支（`EP_*`），例如：

- `EP_ALLOCPROC_TRAPFRAME` / `EP_ALLOCPROC_PAGETABLE`
- `EP_FORK_UVMCOPY` / `EP_EXEC_LOADSEG`
- `EP_PIPEALLOC` / `EP_FILEALLOC`
- `EP_OPEN_NAMEI` / `EP_OPEN_CREATE`
- `EP_COPYIN_ARG` / `EP_COPYOUT_FD`
- `EP_DISK_STATUS` / `EP_BGET_NOBUF`

覆盖率 = 已命中的 `EP_*` 数 / 已布防故障点关联的 `EP_*` 总数。

### 2.3 恢复语义 oracle

每次运行判定：

- `PANIC`：串口出现 panic / QEMU 异常退出；
- `HANG`：超过超时仍无 prompt；
- `LEAK`：`kalloc` 记账未回到基线；
- `FS_CORRUPT`：运行后文件系统一致性检查失败；
- `CONTRACT`：syscall 失败但返回值 >= 0，或失败后状态残留；
- `RECOVERED`：干净失败且无上述问题。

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
make exp            # 运行实验矩阵（见 experiments/README.md）
make plots          # 生成图表
```

> 当前仓库处于 MVP 开发阶段，`make` 目标会随里程碑逐步落地。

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

## 5. 实验（待补）

| 实验 | 目的 | 指标 |
|---|---|---|
| E1 | 基线 | 通过率、开销 |
| E2 | 随机 vs 覆盖引导 | EP 覆盖率、缺陷数/千次注入 |
| E3 | 故障模型对比 | panic/hang/leak/FS 损坏比例 |
| E4 | 安全/鲁棒性 | 未授权 fi、资源耗尽、坏指针、磁盘错误 |
| E5 | 消融 | 去掉覆盖反馈 / leak oracle / 确定性种子 |
| E6 | 开销 | fi off/on |
| E7 | 修复验证 | 加固 before/after |

结果与图表将放在 `experiments/results/`，并在 `docs/05-测试与实验.md` 中分析。

## 6. AI 使用与参考说明

- 本项目使用 AI 辅助调研、设计讨论、代码草稿、文档润色与实验脚本生成。
- 所有 AI 生成的代码均经过人工阅读、修改、编译与测试；具体范围与环节见 `docs/08-AI使用说明.md`。
- 参考的往期作品、论文、开源项目在 `docs/09-参考资料.md` 中逐条列出，并说明“借鉴点”与“差异”。
- 基线 xv6 的来源、commit 与许可证见 `third_party/xv6-riscv/UPSTREAM.md`。

## 7. 团队

- 队长/开发：Mark-W-13（糜佳超，复旦大学）
- 指导教师：赵进

## 8. 许可证

MIT。第三方组件遵循其原始许可证（xv6-riscv 为 MIT）。
