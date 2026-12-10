# tests

回归测试与安全矩阵。

- `smoke.sh`：构建 + QEMU 启动 + `fi_run ping` + `echo SMOKE_OK`，确认内核、syscall、shell 正常。
- `../src/host/security_test.py`：6 个独立 QEMU 用例：
  - `badarm` / `badreset`：错误 magic 被拒绝；
  - `alloc_exhaustion`：分配耗尽后 `FI_RESULT` 正常、无泄漏、shell 仍能 `fi_run ping`；
  - `bget_exhaustion`：注入模拟的 bget panic（预期发现）；
  - `disk_persistent` / `disk_transient`：持久 fail-stop / 瞬态恢复。

## 运行

```bash
# 先构建 hardened 变体
scripts/build_variant.sh hardened

bash tests/smoke.sh
python3 src/host/security_test.py
```

测试失败时应输出可复现命令与关键串口片段；raw log 在 `experiments/results/*/raw/`。
