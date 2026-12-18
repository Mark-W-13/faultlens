#!/usr/bin/env bash
# FaultLens teaching CLI test: default FI_SUMMARY must be present and parseable.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
XV6="$ROOT/third_party/xv6-riscv"
LOG="${TMPDIR:-/tmp}/faultlens-cli.log"

bash "$ROOT/scripts/build.sh" >/dev/null

set +e
( sleep 1
  echo "fi_run run file 3 11 32 55014 8"
  sleep 4
  echo "echo CLI_OK"
  sleep 2
) | timeout 20 qemu-system-riscv64 \
  -machine virt -bios none \
  -kernel "$XV6/kernel/kernel" \
  -m 128M -smp 1 -nographic \
  -global virtio-mmio.force-legacy=false \
  -drive file="$XV6/fs.img",if=none,format=raw,id=x0 \
  -device virtio-blk-device,drive=x0,bus=virtio-mmio-bus.0 >"$LOG" 2>&1
rc=$?
set -e

if grep -q "FI_SUMMARY outcome=RECOVERED" "$LOG" && \
   grep -q "FI_RESULT {" "$LOG" && \
   grep -q "CLI_OK" "$LOG"; then
  echo "[cli] PASS (qemu rc=$rc)"
  exit 0
fi

echo "[cli] FAIL (qemu rc=$rc)" >&2
tail -40 "$LOG" >&2
exit 1
