#!/usr/bin/env python3
"""FaultLens campaign runner.

Boots one QEMU instance per run, sends a `fi_run` command, parses the
`FI_RESULT` JSON line, and writes a tidy CSV/JSON summary plus raw logs.

Strategies:
  - random:   pick a fault point uniformly at random
  - coverage: prefer points whose associated error path has not been observed
              yet (a simple coverage-guided scheduler)

The same run budget, seeds, rates and workloads are used for both strategies
so the comparison is fair.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import random
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fsck import check_fs  # noqa: E402
from qemu import QemuConfig, QemuSession  # noqa: E402

# Fault point -> model (must match kernel/fi.h).
POINT_MODEL = {
    1: 1, 2: 1, 3: 1, 4: 1, 5: 1, 6: 1, 7: 1, 8: 1, 12: 1,
    9: 2, 10: 2,
    11: 3,
}

# Fault point -> associated error-path IDs (must match kernel/fi.h).
POINT_EPS = {
    1: {1},        # EP_KALLOC_FAIL
    2: {2},        # EP_ALLOCPROC_TRAPFRAME
    3: {3},        # EP_ALLOCPROC_PAGETABLE
    4: {4, 15},    # EP_FORK_UVMCOPY, EP_FORK_ALLOC
    5: {5},        # EP_EXEC_LOADSEG
    6: {6},        # EP_PIPEALLOC
    7: {7},        # EP_FILEALLOC
    8: {8},        # EP_OPEN_NAMEI
    9: {9},        # EP_COPYIN_PARTIAL
    10: {10},      # EP_COPYOUT_PARTIAL
    11: {11},      # EP_DISK_STATUS
    12: {12},      # EP_BGET_NOBUF
}

RESULT_RE = re.compile(r"FI_RESULT (\{[^\n]*\})")


def git_commit(repo: Path) -> str:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", "--short", "HEAD"],
            text=True,
        )
        return out.strip()
    except Exception:
        return "unknown"


def parse_result(text: str) -> dict | None:
    m = RESULT_RE.search(text)
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except json.JSONDecodeError:
        return None


def ep_set(bitmap: int) -> set[int]:
    out = set()
    i = 0
    while bitmap:
        if bitmap & 1:
            out.add(i)
        bitmap >>= 1
        i += 1
    return out


def choose_workload(point: int, index: int) -> str:
    """Pick a workload that actually exercises the selected fault point."""
    if point == 1:
        return ["alloc", "exec"][index % 2]  # many kalloc calls
    if point in (2, 3, 4):
        return ["alloc", "exec"][index % 2]  # allocproc / fork paths
    if point == 5:
        return "exec"
    if point == 6:
        return "pipe"
    if point in (7, 8, 12):
        return "file"
    if point in (9, 10):
        return ["file", "pipe"][index % 2]
    if point == 11:
        return "file"
    model = POINT_MODEL.get(point, 1)
    if model == 3:
        return "file"
    if model == 2:
        return ["file", "pipe"][index % 2]
    return ["alloc", "exec", "file", "pipe"][index % 4]


def choose_point(
    strategy: str,
    covered: set[int],
    points: list[int],
    rng: random.Random,
    stats: dict[int, dict] | None = None,
    total: int = 0,
) -> int:
    if strategy == "baseline":
        return 1
    if strategy == "random":
        return rng.choice(points)
    if strategy == "coverage":
        uncovered = [p for p in points if not (POINT_EPS.get(p, set()) & covered)]
        if uncovered:
            return rng.choice(uncovered)
        return rng.choice(points)
    if strategy == "ucb":
        # UCB1 over "new EP bits discovered by this point"; untried points
        # first, then reward average + exploration bonus.
        stats = stats or {}
        untried = [p for p in points if stats.get(p, {}).get("runs", 0) == 0]
        if untried:
            return rng.choice(untried)
        best_score = -1.0
        best: list[int] = []
        for p in points:
            s = stats[p]
            avg = s["reward"] / s["runs"]
            bonus = math.sqrt(2.0 * math.log(total + 1) / s["runs"])
            score = avg + bonus
            if score > best_score + 1e-12:
                best_score = score
                best = [p]
            elif abs(score - best_score) <= 1e-12:
                best.append(p)
        return rng.choice(best)
    raise ValueError(f"unknown strategy: {strategy}")


def run_one(
    cfg: dict,
    point: int,
    model: int,
    workload: str,
    rate: int,
    seed: int,
    iters: int,
    raw_dir: Path,
    run_id: str,
) -> dict:
    kernel = str(Path(cfg["kernel"]).resolve())
    fs = str(Path(cfg["fs"]).resolve())
    timeout = float(cfg.get("timeout", 20))

    qcfg = QemuConfig(
        kernel=kernel,
        fs=fs,
        smp=int(cfg.get("smp", 1)),
        mem=str(cfg.get("mem", "128M")),
        command_timeout=timeout,
    )

    t0 = time.monotonic()
    error = ""
    text = ""
    marker = False
    template = cfg.get("cmd_template")
    if template:
        command = str(template).format(
            workload=workload, model=model, point=point,
            rate=rate, seed=seed, iters=iters,
        )
    else:
        command = f"fi_run run {workload} {model} {point} {rate} {seed} {iters}"

    try:
        with QemuSession(qcfg) as sess:
            try:
                marker, text = sess.run_command(command, timeout=timeout)
            except Exception:
                # Preserve whatever the serial console produced before the
                # failure (boot messages are useful for diagnosis).
                text = sess.text()
                raise
    except Exception as exc:  # QEMU missing, boot failure, etc.
        error = f"{type(exc).__name__}: {exc}"

    duration_ms = int((time.monotonic() - t0) * 1000)
    raw_dir.mkdir(parents=True, exist_ok=True)
    (raw_dir / f"{run_id}.log").write_text(text, encoding="utf-8", errors="replace")

    result = parse_result(text)
    outcome = "RECOVERED"
    injections = 0
    bitmap = 0
    kalloc_delta = 0
    disk_errors = 0
    contract_code = 0
    bget_waits = 0
    fs_ok = True
    fs_errors: list[str] = []
    notes = error

    if cfg.get("fsck"):
        try:
            fs_res = check_fs(fs)
            fs_ok = bool(fs_res["ok"])
            fs_errors = list(fs_res["errors"])
        except Exception as exc:
            fs_ok = False
            fs_errors = [f"fsck exception: {type(exc).__name__}: {exc}"]

    if "panic" in text:
        outcome = "PANIC"
    elif result is None:
        outcome = "HANG" if not error else "ERROR"
    else:
        injections = int(result.get("injections", 0))
        bitmap = int(result.get("ep_bitmap", 0))
        kalloc_delta = int(result.get("kalloc_pages", 0)) - int(result.get("kalloc_base", 0))
        disk_errors = int(result.get("disk_errors", 0))
        contract_code = int(result.get("contract_code", 0))
        bget_waits = int(result.get("bget_waits", 0))
        if kalloc_delta != 0:
            outcome = "LEAK"
        elif contract_code != 0:
            outcome = "CONTRACT"
        elif cfg.get("fsck") and not fs_ok:
            outcome = "FS_CORRUPT"

    eps = ep_set(bitmap)
    if outcome == "PANIC":
        # The point was exercised even though no statistics were returned.
        eps |= POINT_EPS.get(point, set())

    return {
        "run_id": run_id,
        "strategy": cfg["_strategy"],
        "point": point,
        "model": model,
        "workload": workload,
        "rate": rate,
        "seed": seed,
        "iters": iters,
        "injections": injections,
        "ep_bitmap": bitmap,
        "ep_ids": " ".join(str(x) for x in sorted(eps)),
        "kalloc_delta": kalloc_delta,
        "disk_errors": disk_errors,
        "contract_code": contract_code,
        "bget_waits": bget_waits,
        "fs_ok": fs_ok,
        "fs_errors": " | ".join(fs_errors),
        "outcome": outcome,
        "duration_ms": duration_ms,
        "commit": cfg["_commit"],
        "notes": notes,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", default="experiments/results")
    args = ap.parse_args()

    cfg_path = Path(args.config)
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    repo = Path(cfg.get("repo", ".")).resolve()
    for key in ("kernel", "fs"):
        p = Path(cfg[key])
        cfg[key] = str(p if p.is_absolute() else (repo / p).resolve())

    out_dir = Path(args.out)
    raw_dir = out_dir / "raw"
    out_dir.mkdir(parents=True, exist_ok=True)

    points = [int(x) for x in cfg["points"]]
    strategies = list(cfg.get("strategies", ["random", "coverage"]))
    seeds = [int(x) for x in cfg.get("seeds", [1])]
    rates = [int(x) for x in cfg.get("rates", [8])]
    max_runs = int(cfg.get("max_runs", 24))
    iters = int(cfg.get("iters", 8))

    all_rows: list[dict] = []
    meta = {
        "config": str(cfg_path),
        "commit": git_commit(repo),
        "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "kernel": str(Path(cfg["kernel"]).resolve()),
        "fs": str(Path(cfg["fs"]).resolve()),
    }

    replicates = int(cfg.get("replicates", 1))
    scheduler_seed = str(cfg.get("scheduler_seed", ""))
    for strategy in strategies:
        cfg["_strategy"] = strategy
        cfg["_commit"] = meta["commit"]
        for rep in range(replicates):
            covered: set[int] = set()
            stats: dict[int, dict] = {p: {"runs": 0, "reward": 0} for p in points}
            rng = random.Random(f"faultlens:{strategy}:{scheduler_seed}:{rep}")

            for i in range(max_runs):
                total = sum(s["runs"] for s in stats.values())
                point = choose_point(strategy, covered, points, rng, stats, total)
                model = POINT_MODEL[point] if strategy != "baseline" else 0
                if cfg.get("fixed_workload"):
                    workload = str(cfg["fixed_workload"])
                elif strategy == "baseline":
                    wl = cfg.get("workloads", ["alloc", "exec", "file", "pipe", "mixed"])
                    workload = wl[i % len(wl)]
                else:
                    workload = choose_workload(point, i)
                rate = rates[i % len(rates)]
                if cfg.get("fixed_seed"):
                    seed = seeds[0]
                else:
                    seed = seeds[i % len(seeds)] * 1000 + i
                run_id = f"{cfg['name']}-{strategy}-r{rep}-{i:03d}-p{point}"

                row = run_one(cfg, point, model, workload, rate, seed, iters, raw_dir, run_id)
                row["replicate"] = rep
                all_rows.append(row)

                run_eps = ep_set(int(row["ep_bitmap"])) | set(
                    int(x) for x in str(row["ep_ids"]).split() if x
                )
                reward = len(run_eps - covered)
                covered |= run_eps
                stats[point]["runs"] += 1
                stats[point]["reward"] += reward
                print(
                    f"[{strategy}/r{rep}] {i+1}/{max_runs} p{point} m{model} {workload} "
                    f"rate=1/{rate} seed={seed} -> {row['outcome']} "
                    f"inj={row['injections']} eps={sorted(run_eps)} new={reward}",
                    flush=True,
                )

    csv_path = out_dir / "summary.csv"
    fieldnames = list(all_rows[0].keys()) if all_rows else []
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_rows)

    meta["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    meta["runs"] = len(all_rows)
    (out_dir / "summary.json").write_text(
        json.dumps({"meta": meta, "rows": all_rows}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"\nwrote {csv_path} and {out_dir / 'summary.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
