#!/usr/bin/env bash
# Build one FaultLens variant and copy the kernel + fs image into
# build/variants/<name>/ so campaigns can run without rebuilding.
#
# Usage:
#   scripts/build_variant.sh hardened
#   FI_DISK_HARDEN=0 scripts/build_variant.sh baseline-disk
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NAME="${1:?usage: build_variant.sh <name>}"
FI_ENABLE="${FI_ENABLE:-1}"
FI_DISK_HARDEN="${FI_DISK_HARDEN:-1}"
FI_BGET_WAIT="${FI_BGET_WAIT:-1}"
OUT="$ROOT/build/variants/$NAME"

mkdir -p "$OUT"

FI_ENABLE="$FI_ENABLE" FI_DISK_HARDEN="$FI_DISK_HARDEN" FI_BGET_WAIT="$FI_BGET_WAIT" \
  bash "$ROOT/scripts/build.sh"

cp "$ROOT/third_party/xv6-riscv/kernel/kernel" "$OUT/kernel"
cp "$ROOT/third_party/xv6-riscv/fs.img" "$OUT/fs.img"

echo "[variant] $NAME -> $OUT (FI_ENABLE=$FI_ENABLE, FI_DISK_HARDEN=$FI_DISK_HARDEN)"
