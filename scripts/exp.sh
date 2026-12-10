#!/usr/bin/env bash
# Run one experiment config and write results to experiments/results/<name>/.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONFIG="${1:-}"
if [[ -z "$CONFIG" ]]; then
  echo "用法: scripts/exp.sh experiments/configs/<config>.json" >&2
  exit 1
fi

cd "$ROOT"
if [[ ! -f "$CONFIG" ]]; then
  echo "配置不存在: $CONFIG" >&2
  exit 1
fi

NAME="$(basename "$CONFIG" .json)"
OUT="$ROOT/experiments/results/$NAME"
echo "[exp] config = $CONFIG"
echo "[exp] out    = $OUT"
python3 "$ROOT/src/host/campaign.py" --config "$CONFIG" --out "$OUT"
