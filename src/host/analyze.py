#!/usr/bin/env python3
"""Analyze FaultLens campaign results and generate plots.

Usage:
    python src/host/analyze.py --input experiments/results/e2 --out experiments/results/e2/analysis
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

EP_NAMES = {
    1: "kalloc_fail",
    2: "allocproc_trapframe",
    3: "allocproc_pagetable",
    4: "fork_uvmcopy",
    5: "exec_loadseg",
    6: "pipealloc",
    7: "filealloc",
    8: "open_namei",
    9: "copyin_partial",
    10: "copyout_partial",
    11: "disk_status",
    12: "bget_nobuf",
    13: "syscall_contract",
    14: "uvmalloc",
    15: "fork_alloc",
}


def read_rows(input_dir: Path) -> list[dict]:
    csv_path = input_dir / "summary.csv"
    if not csv_path.exists():
        raise SystemExit(f"missing {csv_path}")
    with csv_path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def ep_set(row: dict) -> set[int]:
    return {int(x) for x in str(row.get("ep_ids", "")).split() if x.strip()}


def summarize(rows: list[dict]) -> dict:
    by_strategy: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_strategy[row["strategy"]].append(row)

    out: dict = {"runs": len(rows), "strategies": {}}
    for strategy, srows in by_strategy.items():
        cov: set[int] = set()
        cum: list[int] = []
        outcomes: Counter = Counter()
        injections = 0
        for row in srows:
            cov |= ep_set(row)
            cum.append(len(cov))
            outcomes[row["outcome"]] += 1
            try:
                injections += int(row["injections"])
            except ValueError:
                pass
        out["strategies"][strategy] = {
            "runs": len(srows),
            "unique_eps": sorted(cov),
            "unique_ep_count": len(cov),
            "cumulative_coverage": cum,
            "outcomes": dict(outcomes),
            "injections": injections,
            "recovered": outcomes.get("RECOVERED", 0),
            "panic": outcomes.get("PANIC", 0),
            "leak": outcomes.get("LEAK", 0),
            "contract": outcomes.get("CONTRACT", 0),
            "fs_corrupt": outcomes.get("FS_CORRUPT", 0),
            "hang": outcomes.get("HANG", 0),
            "error": outcomes.get("ERROR", 0),
        }

    by_model: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_model[row["model"]].append(row)
    out["models"] = {}
    for model, mrows in by_model.items():
        c = Counter(r["outcome"] for r in mrows)
        out["models"][model] = {
            "runs": len(mrows),
            "outcomes": dict(c),
            "unique_eps": sorted({e for r in mrows for e in ep_set(r)}),
        }
    return out


def plot_cumulative(summary: dict, outdir: Path) -> None:
    plt.figure(figsize=(8, 4.5))
    for strategy, s in summary["strategies"].items():
        ys = s["cumulative_coverage"]
        xs = list(range(1, len(ys) + 1))
        plt.step(xs, ys, where="post", label=strategy, linewidth=2)
    plt.xlabel("campaign run")
    plt.ylabel("cumulative error paths covered")
    plt.title("Coverage growth: random vs coverage-guided")
    plt.ylim(bottom=0)
    plt.grid(alpha=0.3)
    plt.legend()
    plt.tight_layout()
    plt.savefig(outdir / "coverage_cumulative.png", dpi=160)
    plt.close()


def plot_outcomes(summary: dict, outdir: Path) -> None:
    strategies = list(summary["strategies"].keys())
    outcomes = ["RECOVERED", "PANIC", "LEAK", "CONTRACT", "FS_CORRUPT", "HANG", "ERROR"]
    plt.figure(figsize=(7, 4))
    bottom = [0] * len(strategies)
    colors = {
        "RECOVERED": "#4c78a8",
        "PANIC": "#e45756",
        "LEAK": "#f58518",
        "CONTRACT": "#8c6bb1",
        "FS_CORRUPT": "#b279a2",
        "HANG": "#72b7b2",
        "ERROR": "#b279a2",
    }
    for outcome in outcomes:
        vals = [summary["strategies"][s]["outcomes"].get(outcome, 0) for s in strategies]
        if not any(vals):
            continue
        plt.bar(strategies, vals, bottom=bottom, label=outcome, color=colors[outcome])
        bottom = [b + v for b, v in zip(bottom, vals)]
    plt.ylabel("runs")
    plt.title("Outcomes by strategy")
    plt.legend()
    plt.tight_layout()
    plt.savefig(outdir / "outcomes.png", dpi=160)
    plt.close()


def plot_ep_bar(summary: dict, outdir: Path) -> None:
    strategies = list(summary["strategies"].keys())
    vals = [summary["strategies"][s]["unique_ep_count"] for s in strategies]
    plt.figure(figsize=(6, 4))
    bars = plt.bar(strategies, vals, color=["#8c8c8c", "#4c78a8"])
    for bar, val in zip(bars, vals):
        plt.text(bar.get_x() + bar.get_width() / 2, val + 0.1, str(val), ha="center")
    plt.ylabel("unique error paths")
    plt.title("Final error-path coverage")
    plt.ylim(0, max(vals) + 2)
    plt.tight_layout()
    plt.savefig(outdir / "ep_coverage.png", dpi=160)
    plt.close()


def plot_models(summary: dict, outdir: Path) -> None:
    models = sorted(summary["models"].keys(), key=lambda x: int(x))
    if not models:
        return
    recovered = [summary["models"][m]["outcomes"].get("RECOVERED", 0) for m in models]
    panic = [summary["models"][m]["outcomes"].get("PANIC", 0) for m in models]
    leak = [summary["models"][m]["outcomes"].get("LEAK", 0) for m in models]
    labels = [f"M{m}" for m in models]
    plt.figure(figsize=(7, 4))
    plt.bar(labels, recovered, label="RECOVERED", color="#4c78a8")
    plt.bar(labels, panic, bottom=recovered, label="PANIC", color="#e45756")
    plt.bar(labels, leak, bottom=[a + b for a, b in zip(recovered, panic)],
            label="LEAK", color="#f58518")
    plt.ylabel("runs")
    plt.title("Outcomes by fault model")
    plt.legend()
    plt.tight_layout()
    plt.savefig(outdir / "per_model.png", dpi=160)
    plt.close()


def write_markdown(summary: dict, outdir: Path) -> None:
    lines = ["# Campaign summary", ""]
    lines.append(f"- total runs: {summary['runs']}")
    lines.append("")
    lines.append("| strategy | runs | unique EPs | recovered | panic | leak | contract | fs_corrupt | injections |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for strategy, s in summary["strategies"].items():
        lines.append(
            f"| {strategy} | {s['runs']} | {s['unique_ep_count']} | {s['recovered']} | "
            f"{s['panic']} | {s['leak']} | {s['contract']} | {s['fs_corrupt']} | {s['injections']} |"
        )
    lines.append("")
    for strategy, s in summary["strategies"].items():
        names = [EP_NAMES.get(e, f"EP{e}") for e in s["unique_eps"]]
        lines.append(f"- **{strategy}** covered: {', '.join(names)}")
    lines.append("")
    (outdir / "summary.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    input_dir = Path(args.input)
    outdir = Path(args.out) if args.out else input_dir / "analysis"
    outdir.mkdir(parents=True, exist_ok=True)

    rows = read_rows(input_dir)
    summary = summarize(rows)
    (outdir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    write_markdown(summary, outdir)

    plot_cumulative(summary, outdir)
    plot_outcomes(summary, outdir)
    plot_ep_bar(summary, outdir)
    plot_models(summary, outdir)

    print(f"analysis written to {outdir}")
    for strategy, s in summary["strategies"].items():
        print(
            f"  {strategy}: runs={s['runs']} eps={s['unique_ep_count']} "
            f"recovered={s['recovered']} panic={s['panic']} leak={s['leak']} "
            f"injections={s['injections']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
