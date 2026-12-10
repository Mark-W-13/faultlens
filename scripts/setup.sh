#!/usr/bin/env bash
# FaultLens dependency check.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

need=()
for t in make git python3 qemu-system-riscv64 riscv64-linux-gnu-gcc; do
  if command -v "$t" >/dev/null 2>&1; then
    printf 'OK   %-28s %s\n' "$t" "$(command -v "$t")"
  else
    printf 'MISS %-28s\n' "$t"
    need+=("$t")
  fi
done

echo
qemu-system-riscv64 --version 2>/dev/null | head -1 || true
riscv64-linux-gnu-gcc --version 2>/dev/null | head -1 || true
python3 --version 2>/dev/null || true

if ((${#need[@]})); then
  echo
  echo "缺少依赖：${need[*]}"
  echo "Ubuntu/WSL2 安装："
  echo "  sudo apt-get update"
  echo "  sudo apt-get install -y qemu-system-misc gcc-riscv64-linux-gnu device-tree-compiler make python3 git"
  exit 1
fi

echo
if python3 -c "import matplotlib" >/dev/null 2>&1; then
  echo "OK   python3-matplotlib $(python3 -c 'import matplotlib; print(matplotlib.__version__)')"
else
  echo "OPT  python3-matplotlib 未安装；make plots 需要它："
  echo "     sudo apt-get install -y python3-matplotlib"
fi

echo
echo "依赖检查通过。仓库根目录：$ROOT"
