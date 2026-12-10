# src/kernel

FaultLens 内核侧新增文件与设计说明。

- `fi.c` / `fi.h`：故障点表、确定性 PRNG、计数器、错误路径位图、syscall 实现。
- 对 xv6 基线文件的修改（hook、EP 标记）直接在 `third_party/xv6-riscv/` 中进行，
  每个里程碑导出补丁到 `patches/`。

## 约定

- 所有 hook 必须可被编译期开关 `FI_ENABLE` 关闭；关闭时行为与 xv6 基线一致。
- 不在中断/锁的临界区做复杂打印；统计使用每 CPU 或原子/关中断保护。
- 任何可能失败的新路径都要有 `EP_*` 标记，便于覆盖率统计。
- 不修改 xv6 的对外语义，除非是明确的加固 patch 并在文档中说明。
