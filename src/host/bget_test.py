#!/usr/bin/env python3
"""E9: buffer-cache exhaustion before/after.

`fi_run holdtest 30` holds all NBUF buffers, forks a child that needs a buffer,
waits for it to block, then releases. Baseline panics; hardened waits and
completes (bget_waits > 0).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qemu import QemuConfig, QemuSession  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "experiments/results/e9_bget"
RAW = OUT / "raw"
REPEATS = int(os.getenv("BGET_REPEATS", "3"))
VARIANTS = ["baseline-bget", "hardened"]


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    rows = []
    for variant in VARIANTS:
        kernel = ROOT / f"build/variants/{variant}/kernel"
        fs = ROOT / f"build/variants/{variant}/fs.img"
        for i in range(REPEATS):
            cfg = QemuConfig(kernel=str(kernel), fs=str(fs), command_timeout=15)
            text = ""
            try:
                with QemuSession(cfg) as sess:
                    _, text = sess.run_command("fi_run holdtest 30", marker="waits=", timeout=15)
            except Exception as exc:
                text = f"EXCEPTION {type(exc).__name__}: {exc}"

            (RAW / f"{variant}-{i}.log").write_text(text, encoding="utf-8", errors="replace")
            m = re.search(r"FI_HOLDTEST (OK|FAIL) waits=(\d+)", text)
            if "panic" in text:
                outcome = "PANIC"
                waits = 0
            elif m:
                outcome = "WAIT_OK" if m.group(1) == "OK" and int(m.group(2)) > 0 else "FAIL"
                waits = int(m.group(2))
            else:
                outcome = "TIMEOUT"
                waits = 0

            rows.append({
                "variant": variant,
                "run": i,
                "outcome": outcome,
                "waits": waits,
            })
            print(f"{variant} run {i + 1}: {outcome} waits={waits}")

    summary = {}
    for variant in VARIANTS:
        vrows = [r for r in rows if r["variant"] == variant]
        summary[variant] = {
            "runs": len(vrows),
            "wait_ok": sum(r["outcome"] == "WAIT_OK" for r in vrows),
            "panic": sum(r["outcome"] == "PANIC" for r in vrows),
            "waits_total": sum(r["waits"] for r in vrows),
        }
    try:
        commit = subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], text=True
        ).strip()
    except Exception:
        commit = "unknown"

    (OUT / "bget.json").write_text(
        json.dumps(
            {"commit": commit, "repeats": REPEATS, "variants": VARIANTS,
             "summary": summary, "rows": rows},
            indent=2,
        ),
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
