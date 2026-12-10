#!/usr/bin/env bash
# Start xv6 in QEMU (interactive).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
XV6="$ROOT/third_party/xv6-riscv"
CPUS="${CPUS:-3}"
MEM="${MEM:-128M}"

if [[ ! -f "$XV6/kernel/kernel" || ! -f "$XV6/fs.img" ]]; then
  echo "未构建，请先运行 make build" >&2
  exit 1
fi

exec qemu-system-riscv64 \
  -machine virt -bios none \
  -kernel "$XV6/kernel/kernel" \
  -m "$MEM" -smp "$CPUS" -nographic \
  -global virtio-mmio.force-legacy=false \
  -drive file="$XV6/fs.img",if=none,format=raw,id=x0 \
  -device virtio-blk-device,drive=x0,bus=virtio-mmio-bus.0
