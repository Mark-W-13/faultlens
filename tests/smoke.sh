#!/usr/bin/env bash
# FaultLens smoke test: build + boot xv6 + run a shell command.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
XV6="$ROOT/third_party/xv6-riscv"
LOG="${TMPDIR:-/tmp}/faultlens-smoke.log"

bash "$ROOT/scripts/build.sh" >/dev/null

set +e
( sleep 1; echo "fi_run ping"; sleep 1; echo "echo SMOKE_OK"; sleep 1 ) | timeout 20 qemu-system-riscv64 \
  -machine virt -bios none \
  -kernel "$XV6/kernel/kernel" \
  -m 128M -smp 3 -nographic \
  -global virtio-mmio.force-legacy=false \
  -drive file="$XV6/fs.img",if=none,format=raw,id=x0 \
  -device virtio-blk-device,drive=x0,bus=virtio-mmio-bus.0 >"$LOG" 2>&1
rc=$?
set -e

if grep -q "FI_PING 1" "$LOG" && grep -q "SMOKE_OK" "$LOG"; then
  echo "[smoke] PASS (qemu rc=$rc)"
  exit 0
fi

echo "[smoke] FAIL (qemu rc=$rc)" >&2
tail -40 "$LOG" >&2
exit 1
