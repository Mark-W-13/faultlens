"""Minimal QEMU session wrapper for xv6 experiments.

The runner boots one QEMU instance per experiment run, waits for the xv6 shell
prompt, sends a command, and collects serial output until a marker or timeout.
One instance per run keeps campaigns independent: a panic cannot poison the
next run.
"""

from __future__ import annotations

import shutil
import subprocess
import threading
import time
from dataclasses import dataclass, field


class QemuError(RuntimeError):
    pass


@dataclass
class QemuConfig:
    kernel: str
    fs: str
    smp: int = 1
    mem: str = "128M"
    boot_timeout: float = 10.0
    command_timeout: float = 20.0
    extra_args: list[str] = field(default_factory=list)


class QemuSession:
    def __init__(self, cfg: QemuConfig):
        self.cfg = cfg
        self.proc: subprocess.Popen[str] | None = None
        self._lines: list[str] = []
        self._lock = threading.Lock()
        self._reader: threading.Thread | None = None

    def __enter__(self) -> "QemuSession":
        self.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def start(self) -> None:
        qemu = shutil.which("qemu-system-riscv64")
        if not qemu:
            raise QemuError("qemu-system-riscv64 not found in PATH")

        cmd = [
            qemu,
            "-machine", "virt",
            "-bios", "none",
            "-kernel", self.cfg.kernel,
            "-m", self.cfg.mem,
            "-smp", str(self.cfg.smp),
            "-nographic",
            "-global", "virtio-mmio.force-legacy=false",
            "-drive", f"file={self.cfg.fs},if=none,format=raw,id=x0",
            "-device", "virtio-blk-device,drive=x0,bus=virtio-mmio-bus.0",
        ] + list(self.cfg.extra_args)

        self.proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()

    def _read_loop(self) -> None:
        assert self.proc is not None and self.proc.stdout is not None
        for line in self.proc.stdout:
            with self._lock:
                self._lines.append(line)

    def text(self) -> str:
        with self._lock:
            return "".join(self._lines)

    def wait_for(self, needle: str, timeout: float, start: int = 0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if needle in self.text()[start:]:
                return True
            if self.proc is not None and self.proc.poll() is not None:
                # Drain whatever is left in the pipe.
                time.sleep(0.05)
                if needle in self.text()[start:]:
                    return True
                return False
            time.sleep(0.02)
        return False

    def send(self, command: str) -> None:
        assert self.proc is not None and self.proc.stdin is not None
        self.proc.stdin.write(command + "\n")
        self.proc.stdin.flush()

    def run_command(
        self,
        command: str,
        marker: str = "FI_RESULT",
        timeout: float | None = None,
    ) -> tuple[bool, str]:
        """Boot, wait for the shell, send one command, collect output.

        Returns (marker_found, output_since_command).
        """
        timeout = timeout if timeout is not None else self.cfg.command_timeout

        # `$ ` has no trailing newline, so a line-oriented reader may not see
        # it until the first command is echoed. `init: starting sh` is a
        # reliable, newline-terminated boot marker.
        if not self.wait_for("init: starting sh", self.cfg.boot_timeout):
            if not self.wait_for("$ ", 0.5):
                raise QemuError("xv6 shell prompt not found during boot")
        time.sleep(0.2)

        start = len(self.text())
        self.send(command)

        # Wait for the result marker, a panic, or a timeout.
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            chunk = self.text()[start:]
            if marker in chunk or "panic" in chunk:
                break
            if self.proc is not None and self.proc.poll() is not None:
                break
            time.sleep(0.02)

        # Give the UART a moment to flush the rest of the line.
        time.sleep(0.1)
        chunk = self.text()[start:]
        return (marker in chunk), chunk

    def close(self) -> None:
        if self.proc is None:
            return
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=2)
        self.proc = None
