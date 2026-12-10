#!/usr/bin/env python3
"""FaultLens security / robustness smoke matrix.

Each case gets a fresh QEMU boot. The script records observed markers and
whether the case met its expectation; it is intentionally simple so the same
checks can be rerun before submission.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qemu import QemuConfig, QemuSession  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
KERNEL = ROOT / "build/variants/hardened/kernel"
FS = ROOT / "build/variants/hardened/fs.img"
OUT = ROOT / "experiments/results/e4_security"
RAW = OUT / "raw"

CASES = [
    {
        "id": "auth_bad_arm",
        "cmd": "fi_run badarm",
        "expect_contains": "FI_AUTH arm=-1",
        "expect_panic": False,
    },
    {
        "id": "auth_bad_reset",
        "cmd": "fi_run badreset",
        "expect_contains": "FI_AUTH reset=-1",
        "expect_panic": False,
    },
    {
        "id": "alloc_exhaustion",
        "cmd": "fi_run run alloc 1 1 1 777 8",
        "expect_contains": "FI_RESULT",
        "expect_panic": False,
        "expect_no_leak": True,
    },
    {
        "id": "bget_exhaustion",
        "cmd": "fi_run run file 1 12 1 778 8",
        "expect_contains": "panic",
        "expect_panic": True,
    },
    {
        "id": "disk_persistent",
        "cmd": "fi_run run file 3 11 1 779 8",
        "expect_contains": "panic",
        "expect_panic": True,
    },
    {
        "id": "disk_transient",
        "cmd": "fi_run run file 3 11 32 780 8",
        "expect_contains": "FI_RESULT",
        "expect_panic": False,
    },
]


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    rows = []
    for case in CASES:
        cfg = QemuConfig(kernel=str(KERNEL), fs=str(FS), command_timeout=20)
        text = ""
        alive = None
        try:
            with QemuSession(cfg) as sess:
                _, text = sess.run_command(case["cmd"], marker="FI_RESULT", timeout=20)
                if case["id"] == "alloc_exhaustion":
                    # Verify the kernel is still able to serve the shell after
                    # the allocation-failure workload (the command echo does
                    # not contain the marker, so this is real output).
                    sess.send("fi_run ping")
                    alive = sess.wait_for("FI_PING 1", 5)
        except Exception as exc:
            text = f"EXCEPTION {type(exc).__name__}: {exc}"

        (RAW / f"{case['id']}.log").write_text(text, encoding="utf-8", errors="replace")
        has_marker = case["expect_contains"] in text
        has_panic = "panic" in text
        ok = has_marker and (has_panic == case["expect_panic"])
        if case["id"] == "alloc_exhaustion":
            ok = ok and (alive is True)

        no_leak = None
        contract_ok = None
        m = re.search(r"FI_RESULT (\{[^\n]*\})", text)
        if m:
            data = json.loads(m.group(1))
            contract_ok = int(data.get("contract_code", 0)) == 0
            ok = ok and contract_ok
            if case.get("expect_no_leak"):
                no_leak = int(data.get("kalloc_pages", 0)) == int(data.get("kalloc_base", 0))
                ok = ok and no_leak
        elif case.get("expect_no_leak"):
            ok = False

        rows.append({
            "case": case["id"],
            "command": case["cmd"],
            "expect_contains": case["expect_contains"],
            "expect_panic": case["expect_panic"],
            "has_marker": has_marker,
            "has_panic": has_panic,
            "alive": alive,
            "no_leak": no_leak,
            "contract_ok": contract_ok,
            "pass": ok,
        })
        print(
            f"{'PASS' if ok else 'FAIL'} {case['id']}: marker={has_marker} "
            f"panic={has_panic} alive={alive} leak_ok={no_leak} contract_ok={contract_ok}"
        )

    (OUT / "security.json").write_text(json.dumps({"cases": rows}, indent=2), encoding="utf-8")
    return 0 if all(r["pass"] for r in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
