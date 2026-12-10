# scripts

构建、运行、实验辅助脚本。

- `setup.sh`：检查 WSL/Linux 依赖（qemu、riscv 工具链、python）。
- `build.sh`：构建 xv6 + FaultLens。
- `run.sh`：启动 QEMU。
- `exp.sh`：运行一个实验配置。
- `export_patches.sh`：导出相对 xv6 baseline 的补丁到 `patches/`。

所有脚本使用 `set -euo pipefail`，从仓库根目录运行。
