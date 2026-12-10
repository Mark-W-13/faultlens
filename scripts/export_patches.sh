#!/usr/bin/env bash
# Export our changes against the pristine xv6 baseline.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

BASE="$(git rev-list --max-parents=0 HEAD | tail -1)"
OUT="patches/faultlens.patch"
mkdir -p patches

git diff --binary "$BASE"..HEAD -- third_party/xv6-riscv > "$OUT"
echo "[patches] $OUT"
git diff --stat "$BASE"..HEAD -- third_party/xv6-riscv
