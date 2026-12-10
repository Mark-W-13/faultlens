#!/usr/bin/env python3
"""Debug helper: boot one QEMU and dump the first seconds of serial output."""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qemu import QemuConfig, QemuSession  # noqa: E402

root = Path(__file__).resolve().parents[2]
cfg = QemuConfig(
    kernel=str(root / "build/variants/hardened/kernel"),
    fs=str(root / "build/variants/hardened/fs.img"),
    command_timeout=10,
)
print("kernel:", cfg.kernel, "exists:", Path(cfg.kernel).exists())
print("fs:", cfg.fs, "exists:", Path(cfg.fs).exists())
with QemuSession(cfg) as s:
    time.sleep(1)
    print("boot text:", repr(s.text()[:500]))
    found, out = s.run_command("fi_run ping", marker="FI_PING", timeout=10)
    print("found:", found)
    print("out:", repr(out[:1000]))
