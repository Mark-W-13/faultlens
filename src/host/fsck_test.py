#!/usr/bin/env python3
"""E10: validate the xv6 fsck checker (clean image + 3 corruptions)."""

from __future__ import annotations

import json
import shutil
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fsck import BSIZE, FSMAGIC, T_FILE, check_fs  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "experiments/results/e10_fsck"
RAW = OUT / "raw"
BASE = ROOT / "build/variants/hardened/fs.img"


def read_super(data: bytes) -> dict:
    vals = struct.unpack("<8I", data[BSIZE:BSIZE + 32])
    keys = ["magic", "size", "nblocks", "ninodes", "nlog",
            "logstart", "inodestart", "bmapstart"]
    return dict(zip(keys, vals))


def find_free_data_block(data: bytes, sb: dict) -> int:
    nbitmap = sb["size"] // (BSIZE * 8) + 1
    ninodeblocks = sb["ninodes"] // 16 + 1
    data_start = 2 + sb["nlog"] + ninodeblocks + nbitmap
    for b in range(data_start, sb["size"]):
        byte = data[sb["bmapstart"] * BSIZE + b // 8]
        if not (byte & (1 << (b % 8))):
            return b
    raise RuntimeError("no free data block")


def flip_bitmap(data: bytearray, sb: dict, b: int) -> None:
    off = sb["bmapstart"] * BSIZE + b // 8
    data[off] |= 1 << (b % 8)


def find_file_inode(data: bytes, sb: dict) -> int:
    for i in range(1, sb["ninodes"]):
        off = sb["inodestart"] * BSIZE + i * 64
        typ, major, minor, nlink = struct.unpack_from("<hhhh", data, off)
        if typ == T_FILE and nlink > 0:
            return i
    raise RuntimeError("no file inode")


def find_dir_entry(data: bytes, sb: dict) -> int:
    # root inode 1, first data block
    off = sb["inodestart"] * BSIZE + 1 * 64
    addr = struct.unpack_from("<I", data, off + 12)[0]
    if addr == 0:
        raise RuntimeError("root has no data block")
    base = addr * BSIZE
    for k in range(0, BSIZE, 16):
        inum = struct.unpack_from("<H", data, base + k)[0]
        if inum != 0:
            return base + k
    raise RuntimeError("no directory entry")


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    base = BASE.read_bytes()
    sb = read_super(base)
    cases = {}

    clean = check_fs(BASE)
    cases["clean"] = {"ok": clean["ok"], "errors": clean["errors"]}

    # 1) bitmap leak: mark a free data block allocated
    data = bytearray(base)
    b = find_free_data_block(data, sb)
    flip_bitmap(data, sb, b)
    p = RAW / "bitmap-leak.img"
    p.write_bytes(data)
    r = check_fs(p)
    cases["bitmap_leak"] = {"ok": r["ok"], "errors": r["errors"]}

    # 2) nlink mismatch: bump a file inode nlink
    data = bytearray(base)
    i = find_file_inode(data, sb)
    off = sb["inodestart"] * BSIZE + i * 64 + 6
    nlink = struct.unpack_from("<h", data, off)[0]
    struct.pack_into("<h", data, off, nlink + 1)
    p = RAW / "nlink-mismatch.img"
    p.write_bytes(data)
    r = check_fs(p)
    cases["nlink_mismatch"] = {"ok": r["ok"], "errors": r["errors"]}

    # 3) bad directory entry: point an entry at an out-of-range inode
    data = bytearray(base)
    e = find_dir_entry(data, sb)
    struct.pack_into("<H", data, e, 9999)
    p = RAW / "bad-dirent.img"
    p.write_bytes(data)
    r = check_fs(p)
    cases["bad_dirent"] = {"ok": r["ok"], "errors": r["errors"]}

    expect = {
        "clean": True,
        "bitmap_leak": False,
        "nlink_mismatch": False,
        "bad_dirent": False,
    }
    passed = all(cases[k]["ok"] == expect[k] for k in expect)
    try:
        commit = subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], text=True
        ).strip()
    except Exception:
        commit = "unknown"
    (OUT / "fsck_test.json").write_text(
        json.dumps({"commit": commit, "base": str(BASE), "cases": cases,
                    "expect": expect, "pass": passed}, indent=2),
        encoding="utf-8",
    )
    for k, v in cases.items():
        print(f"{k}: ok={v['ok']} expected={expect[k]} errors={v['errors'][:2]}")
    print("PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
