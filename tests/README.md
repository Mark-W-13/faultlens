# tests

回归测试与 smoke test。

- `smoke.sh`：构建 + QEMU 启动 + 运行 `fi_run --ping`，确认内核与 syscall 正常。
- `fi_alloc.sh`：F1 注入，检查至少 N 次失败与 JSON 输出。
- `fi_copy.sh`：F2 部分拷贝。
- `fi_disk.sh`：F3 磁盘错误。
- 后续：单元测试（host runner 解析、oracle 判定）。

测试必须能在 CI/本地用一条命令跑完，失败时输出可复现命令与 seed。
