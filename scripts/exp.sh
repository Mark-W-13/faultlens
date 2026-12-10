#!/usr/bin/env bash
# Run one experiment config (placeholder until campaign runner lands).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONFIG="${1:-}"
if [[ -z "$CONFIG" ]]; then
  echo "用法: scripts/exp.sh experiments/configs/<config>.yaml" >&2
  exit 1
fi
if [[ ! -f "$CONFIG" ]]; then
  echo "配置不存在: $CONFIG" >&2
  exit 1
fi
echo "[exp] config = $CONFIG"
python3 "$ROOT/src/host/campaign.py" --config "$CONFIG"
