#!/usr/bin/env bash
# Build xv6 + FaultLens.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
XV6="$ROOT/third_party/xv6-riscv"
TOOLPREFIX="${TOOLPREFIX:-riscv64-linux-gnu-}"
JOBS="${JOBS:-$(nproc 2>/dev/null || echo 4)}"
FI_ENABLE="${FI_ENABLE:-1}"
FI_DISK_HARDEN="${FI_DISK_HARDEN:-1}"
FI_BGET_WAIT="${FI_BGET_WAIT:-1}"

if [[ ! -d "$XV6" ]]; then
  echo "缺少 xv6 基线：$XV6" >&2
  exit 1
fi

echo "[build] xv6 = $XV6"
echo "[build] TOOLPREFIX = $TOOLPREFIX, JOBS = $JOBS"
echo "[build] FI_ENABLE = $FI_ENABLE, FI_DISK_HARDEN = $FI_DISK_HARDEN, FI_BGET_WAIT = $FI_BGET_WAIT"

make -C "$XV6" clean >/dev/null
make -C "$XV6" -j"$JOBS" TOOLPREFIX="$TOOLPREFIX" \
  FI_ENABLE="$FI_ENABLE" FI_DISK_HARDEN="$FI_DISK_HARDEN" FI_BGET_WAIT="$FI_BGET_WAIT" \
  kernel/kernel fs.img

echo "[build] done:"
ls -lh "$XV6/kernel/kernel" "$XV6/fs.img"
