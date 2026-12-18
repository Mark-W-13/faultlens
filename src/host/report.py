#!/usr/bin/env python3
"""FaultLens readable campaign report.

Default: one short report from an existing campaign result directory.
`--logs`: include a few raw serial-log highlights.
This command never reruns QEMU and never changes the result files.
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path


def load(input_dir: Path) -> tuple[dict, list[dict]]:
    jpath = input_dir / "summary.json"
    if jpath.exists():
        obj = json.loads(jpath.read_text(encoding="utf-8"))
        if isinstance(obj, dict) and "rows" in obj:
            rows = obj["rows"]
            meta = obj.get("meta", {})
            return meta, rows
        if isinstance(obj, list):
            return {}, obj
    cpath = input_dir / "summary.csv"
    if cpath.exists():
        with cpath.open(encoding="utf-8") as f:
            return {}, list(csv.DictReader(f))
    raise SystemExit(f"no summary.json/summary.csv in {input_dir}")


def pct(n: int, d: int) -> str:
    return f"{n / d * 100:.1f}%" if d else "-"


def outcome_line(c: Counter) -> str:
    if not c:
        return "-"
    return " / ".join(f"{k} {v}" for k, v in c.most_common())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True, help="campaign result directory")
    ap.add_argument("--logs", action="store_true", help="include raw serial-log highlights")
    ap.add_argument("--out", help="write the report to this path as well")
    args = ap.parse_args()

    d = Path(args.input)
    meta, rows = load(d)
    lines: list[str] = []
    def out(s: str = "") -> None:
        lines.append(s)

    out(f"# FaultLens report: {d.name}")
    out("")
    if meta.get("config"):
        out(f"- config: `{meta['config']}`")
    if meta.get("commit"):
        out(f"- commit: `{meta['commit']}`")
    out(f"- runs: {len(rows)}")

    outcomes = Counter(str(r.get("outcome", "")) for r in rows)
    injections = sum(int(float(r.get("injections", 0) or 0)) for r in rows)
    eps = sorted({int(x) for r in rows for x in str(r.get("ep_ids", "")).split() if x})
    out(f"- outcomes: {outcome_line(outcomes)}")
    out(f"- injections: {injections}")
    out(f"- unique EPs: {', '.join(map(str, eps)) if eps else '-'}")

    for key, title in [("strategy", "strategy"), ("point", "point"), ("rate", "rate")]:
        out("")
        out(f"## {title}")
        by = defaultdict(list)
        for r in rows:
            by[str(r.get(key, ""))].append(r)
        out("| value | runs | RECOVERED | PANIC | injections |")
        out("|---|---:|---:|---:|---:|")
        for k in sorted(by, key=lambda x: (0, int(x)) if x.isdigit() else (1, x)):
            rs = by[k]
            c = Counter(str(r.get("outcome", "")) for r in rs)
            inj = sum(int(float(r.get("injections", 0) or 0)) for r in rs)
            label = f"1/{k}" if key == "rate" else k
            out(f"| {label} | {len(rs)} | {c.get('RECOVERED', 0)} | {c.get('PANIC', 0)} | {inj} |")

    raw = d / "raw"
    logs = sorted(raw.glob("*.log")) if raw.exists() else []
    out("")
    out("## raw logs")
    out(f"- directory: `{raw}`")
    out(f"- files: {len(logs)}")
    if args.logs and logs:
        out("")
        seen = set()
        for p in logs:
            txt = p.read_text(encoding="utf-8", errors="replace")
            for line in txt.splitlines():
                if "panic" in line.lower() and line not in seen:
                    seen.add(line)
                    out(f"- `{p.name}`: {line[:200]}")
                    break
            if len(seen) >= 12:
                break

    text = "\n".join(lines) + "\n"
    print(text, end="")
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
