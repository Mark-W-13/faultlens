#!/usr/bin/env bash
# Regenerate analysis + plots for all completed experiments.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

for name in e0 e1_pilot e2 e2b_controlled e2c_ucb e5_repeat e7_hardened e7_baseline_disk e8_contract e10_fsck; do
  dir="$ROOT/experiments/results/$name"
  if [[ -f "$dir/summary.csv" ]]; then
    echo "[plots] $name"
    python3 "$ROOT/src/host/analyze.py" --input "$dir" --out "$dir/analysis"
  fi
done
