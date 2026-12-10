#!/usr/bin/env python3
"""Generate FaultLens design diagrams as PNGs (matplotlib, no external deps)."""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "assets"
OUT.mkdir(parents=True, exist_ok=True)

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Noto Sans SC"]
plt.rcParams["axes.unicode_minus"] = False


def box(ax, x, y, w, h, text, fc="#eef2ff", ec="#4c78a8", fs=11, bold=False):
    p = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.02,rounding_size=0.08",
        linewidth=1.5, edgecolor=ec, facecolor=fc,
    )
    ax.add_patch(p)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
            fontsize=fs, fontweight="bold" if bold else "normal", wrap=True)


def arrow(ax, x1, y1, x2, y2, text="", color="#333333", style="-|>", rad=0.0):
    a = FancyArrowPatch(
        (x1, y1), (x2, y2),
        arrowstyle=style, mutation_scale=14, linewidth=1.4,
        color=color, connectionstyle=f"arc3,rad={rad}",
    )
    ax.add_patch(a)
    if text:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.12, text,
                ha="center", va="bottom", fontsize=9, color="#444444")


def architecture():
    fig, ax = plt.subplots(figsize=(12, 7.5))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 7.5)
    ax.axis("off")

    # Host layer
    ax.text(0.2, 7.0, "Host（宿主机 / WSL2）", fontsize=13, fontweight="bold", color="#1f4e79")
    box(ax, 0.2, 5.75, 3.5, 0.9, "Campaign Runner\n随机 / 覆盖引导调度\n种子·配置·超时", fc="#e8f1fb")
    box(ax, 4.0, 5.75, 3.5, 0.9, "QEMU Session\n启动 / 串口 / 终止\npanic·hang 判定", fc="#e8f1fb")
    box(ax, 7.8, 5.75, 3.8, 0.9, "Analysis\nCSV/JSON 汇总\n覆盖率·恢复率·图表", fc="#e8f1fb")

    # User layer
    ax.text(0.2, 5.1, "User（xv6 用户态）", fontsize=13, fontweight="bold", color="#1f4e79")
    box(ax, 0.2, 3.95, 3.4, 0.9, "fi_run\narm / workload / stats\n输出 FI_RESULT JSON", fc="#eaf7ee", ec="#2e7d32")
    box(ax, 3.8, 3.95, 3.2, 0.9, "workloads\nalloc · exec · file\npipe · mixed", fc="#eaf7ee", ec="#2e7d32")
    box(ax, 7.2, 3.95, 4.4, 0.9, "sys_fi 调用\nARM / STATS / RESET / PING\n控制调用 suspend 自身注入", fc="#eaf7ee", ec="#2e7d32")

    # Kernel layer
    ax.text(0.2, 3.3, "Kernel（xv6-riscv + FaultLens patch）", fontsize=13, fontweight="bold", color="#1f4e79")
    box(ax, 0.2, 1.9, 2.5, 1.1, "故障点表\nkalloc / allocproc\nfork / exec / pipe\nfile / open / bget", fc="#fff4e6", ec="#e07b00")
    box(ax, 2.9, 1.9, 2.4, 1.1, "确定性 PRNG\nxorshift64*\n种子复现\n注入计数", fc="#fff4e6", ec="#e07b00")
    box(ax, 5.5, 1.9, 2.5, 1.1, "错误路径位图\nEP_* 命中\n覆盖率统计\nkalloc 记账", fc="#fff4e6", ec="#e07b00")
    box(ax, 8.2, 1.9, 3.4, 1.1, "Hook + Oracle\ncopyin/out 半途失败\nvirtio 磁盘错误重试\npanic/hang/leak/FS", fc="#fff4e6", ec="#e07b00")

    # Bottom: tested kernel boundaries
    box(ax, 0.2, 0.45, 5.6, 0.85, "测试对象：分配器 · 进程/exec · 管道 · 文件系统 · 块设备", fc="#f5f5f5", ec="#777777", fs=10)
    box(ax, 6.1, 0.45, 5.5, 0.85, "安全边界：FI_ENABLE 编译开关 · magic token · 参数校验", fc="#f5f5f5", ec="#777777", fs=10)

    # Arrows
    arrow(ax, 1.95, 5.75, 1.95, 4.85, "命令/配置")
    arrow(ax, 5.75, 5.75, 5.75, 4.85, "启动 QEMU/读串口")
    arrow(ax, 10.0, 5.75, 9.3, 4.85, "结果/日志")
    arrow(ax, 1.95, 3.95, 1.95, 3.0, "syscall")
    arrow(ax, 4.9, 3.95, 4.9, 3.0, "触发 hook")
    arrow(ax, 8.6, 3.95, 8.6, 3.0, "stats")
    arrow(ax, 2.7, 2.45, 3.4, 2.45, "")
    arrow(ax, 5.3, 2.45, 5.5, 2.45, "")
    arrow(ax, 8.0, 2.45, 8.2, 2.45, "")

    ax.text(6.0, 7.3, "FaultLens 三层架构", ha="center", fontsize=18, fontweight="bold", color="#1f4e79")
    plt.tight_layout()
    fig.savefig(OUT / "architecture.png", dpi=180)
    plt.close(fig)


def sequence():
    fig, ax = plt.subplots(figsize=(12, 8.4))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 8.4)
    ax.axis("off")

    actors = [
        ("Host\nrunner", 1.2),
        ("fi_run\n(user)", 3.2),
        ("sys_fi\n(kernel)", 5.2),
        ("hook\n(kalloc/copy/disk)", 7.4),
        ("EP/oracle\n(kernel)", 9.8),
    ]
    top, bottom = 7.2, 0.7
    for name, x in actors:
        box(ax, x - 0.8, top, 1.6, 0.55, name, fc="#e8f1fb", fs=10, bold=True)
        ax.plot([x, x], [top, bottom], color="#999999", linestyle="--", linewidth=1)

    def msg(x1, x2, y, text, color="#333333"):
        arrow(ax, x1, y, x2, y, text, color=color)

    msg(1.2, 3.2, 6.4, "boot + send command")
    msg(3.2, 5.2, 5.9, "fi_arm(model, point, rate, seed)")
    msg(5.2, 7.4, 5.4, "arm state (lock)")
    msg(3.2, 7.4, 4.8, "workload syscall → hook", color="#2e7d32")
    msg(7.4, 9.8, 4.2, "inject failure / mark EP", color="#c62828")
    msg(9.8, 5.2, 3.6, "counter / bitmap", color="#c62828")
    msg(3.2, 5.2, 3.0, "fi_stats()")
    msg(5.2, 3.2, 2.4, "copyout FI_RESULT", color="#2e7d32")
    msg(3.2, 1.2, 1.8, "serial line FI_RESULT", color="#2e7d32")
    msg(1.2, 1.2, 1.2, "parse → outcome (RECOVERED/PANIC/...)", color="#1f4e79")

    ax.text(6.0, 8.0, "一次故障注入实验的时序", ha="center", fontsize=18,
            fontweight="bold", color="#1f4e79")
    ax.text(6.0, 0.35, "每个 run 独立 QEMU；panic 不污染下一次 run", ha="center",
            fontsize=10, color="#666666")
    plt.tight_layout()
    fig.savefig(OUT / "sequence.png", dpi=180)
    plt.close(fig)


def oracle():
    fig, ax = plt.subplots(figsize=(10, 6.5))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6.5)
    ax.axis("off")

    box(ax, 4.0, 3.0, 2.0, 0.8, "RUNNING\n执行 workload", fc="#e8f1fb", fs=11, bold=True)

    targets = [
        ("PANIC\npanic / 异常退出", 1.0, 5.2, "#e45756"),
        ("HANG\n超时无结果", 4.0, 5.2, "#72b7b2"),
        ("RECOVERED\n干净失败/完成", 7.0, 5.2, "#4c78a8"),
        ("LEAK\nkalloc 未回基线", 1.0, 1.2, "#f58518"),
        ("FS_CORRUPT\n一致性检查失败", 4.0, 1.2, "#b279a2"),
        ("CONTRACT\n返回值/状态残留", 7.0, 1.2, "#8c6bb1"),
    ]
    for label, x, y, color in targets:
        box(ax, x, y, 2.0, 0.75, label, fc="#ffffff", ec=color, fs=10)
        arrow(ax, 5.0, 3.0 if y > 3 else 3.0, x + 1.0, y + 0.0,
              color=color, rad=0.1 if y > 3 else -0.1)

    ax.text(5.0, 0.55, "判定顺序：panic → hang → leak → FS → contract → recovered",
            ha="center", fontsize=10, color="#666666")
    ax.text(5.0, 6.1, "Oracle 状态机", ha="center", fontsize=18,
            fontweight="bold", color="#1f4e79")
    plt.tight_layout()
    fig.savefig(OUT / "oracle.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    architecture()
    sequence()
    oracle()
    print("wrote", OUT / "architecture.png", OUT / "sequence.png", OUT / "oracle.png")
