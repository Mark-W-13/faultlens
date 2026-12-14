#!/usr/bin/env python3
"""Rough instrumentation overhead measurement.

Runs `fi_run baseline mixed 64` on two variants and reports xv6 uptime ticks:
  - hardened: FI_ENABLE=1, injector disarmed
  - no-fi:    FI_ENABLE=0, hooks compiled down to no-ops
"""

from __future__ import annotations

import json
import os
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qemu import QemuConfig, QemuSession  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "experiments/results/e6_overhead"
RAW = OUT / "raw"
REPEATS = int(os.getenv("OVERHEAD_REPEATS", "5"))


def run_variant(name: str) -> dict:
    kernel = ROOT / f"build/variants/{name}/kernel"
    fs = ROOT / f"build/variants/{name}/fs.img"
    ticks = []
    wall_ms = []
    for i in range(REPEATS):
        cfg = QemuConfig(kernel=str(kernel), fs=str(fs), command_timeout=30)
        with QemuSession(cfg) as sess:
            t0 = __import__("time").monotonic()
            _, text = sess.run_command("fi_run baseline mixed 64", marker="FI_RESULT", timeout=30)
            wall_ms.append(int((__import__("time").monotonic() - t0) * 1000))
        (RAW / f"{name}-{i}.log").write_text(text, encoding="utf-8", errors="replace")
        m = re.search(r"FI_TIME (\d+)", text)
        if m:
            ticks.append(int(m.group(1)))
        else:
            ticks.append(-1)
    return {
        "variant": name,
        "ticks": ticks,
        "median_ticks": statistics.median(ticks) if ticks else None,
        "wall_ms": wall_ms,
        "median_wall_ms": statistics.median(wall_ms) if wall_ms else None,
    }


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    results = [run_variant("hardened"), run_variant("no-fi")]

    base = results[1]["median_ticks"]
    diff = results[0]["median_ticks"]
    overhead = None
    if base and base > 0 and diff is not None:
        overhead = (diff - base) / base * 100.0

    data = {"repeats": REPEATS, "results": results, "tick_overhead_percent": overhead}
    (OUT / "overhead.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(json.dumps(data, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
