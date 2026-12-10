#!/usr/bin/env python3
"""A small xv6 file-system consistency checker.

It parses the raw fs.img (no mounting) and checks:
  - superblock / layout consistency
  - inode type, size, link count, data/indirect block references
  - directory entries, duplicate names, cycles, inode link counts
  - bitmap vs referenced blocks (leaks / double allocation)

The checker is deliberately independent from the running kernel: the host
runs it after QEMU exits, so it can catch on-disk corruption.
"""

from __future__ import annotations

import argparse
import json
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

BSIZE = 1024
FSMAGIC = 0x10203040
IPB = BSIZE // 64  # sizeof(struct dinode) = 64
NDIRECT = 12
NINDIRECT = BSIZE // 4
MAXFILE = NDIRECT + NINDIRECT
ROOTINO = 1
T_DIR, T_FILE, T_DEVICE = 1, 2, 3
DIRSIZ = 14


class Fsck:
    def __init__(self, path: Path):
        self.path = path
        self.data = path.read_bytes()
        self.nblocks = len(self.data) // BSIZE
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.inodes: dict[int, dict] = {}
        self.refs: dict[int, list[int]] = defaultdict(list)
        self.indirect: set[int] = set()
        self.alloc: set[int] = set()
        self.sb: dict = {}

    # ---------- low-level ----------
    def block(self, b: int) -> bytes:
        return self.data[b * BSIZE:(b + 1) * BSIZE]

    def err(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)

    def parse_super(self) -> bool:
        if self.nblocks < 2:
            self.err("image too small")
            return False
        raw = self.block(1)[:32]
        (magic, size, nblocks, ninodes, nlog,
         logstart, inodestart, bmapstart) = struct.unpack("<8I", raw)
        self.sb = dict(magic=magic, size=size, nblocks=nblocks, ninodes=ninodes,
                       nlog=nlog, logstart=logstart, inodestart=inodestart,
                       bmapstart=bmapstart)
        if magic != FSMAGIC:
            self.err(f"bad magic 0x{magic:08x}")
            return False
        if size != self.nblocks:
            self.err(f"super.size={size} but image has {self.nblocks} blocks")
        nbitmap = size // (BSIZE * 8) + 1
        ninodeblocks = ninodes // IPB + 1
        nmeta = 2 + nlog + ninodeblocks + nbitmap
        self.data_start = nmeta
        if logstart != 2:
            self.err(f"logstart={logstart}, expected 2")
        if inodestart != 2 + nlog:
            self.err(f"inodestart={inodestart}, expected {2 + nlog}")
        if bmapstart != 2 + nlog + ninodeblocks:
            self.err(f"bmapstart={bmapstart}, expected {2 + nlog + ninodeblocks}")
        if nblocks != size - nmeta:
            self.err(f"sb.nblocks={nblocks}, expected {size - nmeta}")
        if ninodes % IPB == 0:
            self.warn(f"ninodes={ninodes} is a multiple of IPB={IPB}; mkfs adds an extra inode block")
        self.nbitmap = nbitmap
        self.ninodeblocks = ninodeblocks
        self.nmeta = nmeta
        return True

    def bitmap_bit(self, b: int) -> bool:
        if b < 0 or b >= self.sb["size"]:
            return False
        word = self.block(self.sb["bmapstart"] + b // (BSIZE * 8))
        return bool(word[(b % (BSIZE * 8)) // 8] & (1 << (b % 8)))

    def load_bitmap(self) -> None:
        self.alloc = {b for b in range(self.sb["size"]) if self.bitmap_bit(b)}
        for b in range(self.nmeta):
            if b not in self.alloc:
                self.err(f"metadata block {b} not marked allocated")
        for b in range(self.sb["size"], self.nblocks):
            if b in self.alloc:
                self.err(f"bitmap bit set beyond fs size: {b}")

    def read_inode(self, i: int) -> dict:
        off = self.sb["inodestart"] * BSIZE + i * 64
        raw = self.data[off:off + 64]
        typ, major, minor, nlink = struct.unpack_from("<hhhh", raw, 0)
        size = struct.unpack_from("<I", raw, 8)[0]
        addrs = list(struct.unpack_from("<13I", raw, 12))
        return dict(ino=i, type=typ, major=major, minor=minor, nlink=nlink,
                    size=size, addrs=addrs)

    # ---------- checks ----------
    def check_inode(self, ino: dict) -> None:
        i = ino["ino"]
        typ = ino["type"]
        if typ not in (0, T_DIR, T_FILE, T_DEVICE):
            self.err(f"inode {i}: bad type {typ}")
            return
        if typ == 0:
            if ino["nlink"] != 0 or ino["size"] != 0 or any(ino["addrs"]):
                self.err(f"inode {i}: free inode has nlink/size/addrs")
            return
        if not (0 <= ino["nlink"] <= 32767):
            self.err(f"inode {i}: bad nlink {ino['nlink']}")
        if ino["size"] > MAXFILE * BSIZE:
            self.err(f"inode {i}: size {ino['size']} > MAXFILE*BSIZE")

        if typ == T_DEVICE:
            if ino["size"] != 0 or any(ino["addrs"]):
                self.err(f"inode {i}: device has data")
            return

        blocks: list[int] = []
        for a in ino["addrs"][:NDIRECT]:
            if a:
                blocks.append(a)
        indirect = ino["addrs"][NDIRECT]
        if indirect:
            if indirect < self.data_start or indirect >= self.sb["size"]:
                self.err(f"inode {i}: indirect block {indirect} out of range")
            else:
                if indirect not in self.alloc:
                    self.err(f"inode {i}: indirect block {indirect} not allocated")
                if indirect in self.indirect or indirect in self.refs:
                    self.err(f"inode {i}: indirect block {indirect} reused")
                self.indirect.add(indirect)
                raw = self.block(indirect)
                for k in range(NINDIRECT):
                    a = struct.unpack_from("<I", raw, k * 4)[0]
                    if a:
                        blocks.append(a)

        need = (ino["size"] + BSIZE - 1) // BSIZE if ino["size"] else 0
        if len(blocks) != need:
            self.err(f"inode {i}: size {ino['size']} needs {need} blocks, has {len(blocks)}")
        for b in blocks:
            if b < self.data_start or b >= self.sb["size"]:
                self.err(f"inode {i}: data block {b} out of range")
                continue
            if b not in self.alloc:
                self.err(f"inode {i}: data block {b} not in bitmap")
            self.refs[b].append(i)
        ino["blocks"] = blocks
        self.inodes[i] = ino

    def read_dir(self, ino: dict) -> list[tuple[int, str]]:
        out: list[tuple[int, str]] = []
        data = b"".join(self.block(b) for b in ino["blocks"])
        for off in range(0, min(len(data), ino["size"]), 16):
            inum = struct.unpack_from("<H", data, off)[0]
            name_raw = data[off + 2:off + 2 + DIRSIZ]
            if inum == 0:
                continue
            name = name_raw.split(b"\0", 1)[0].decode("utf-8", "replace")
            out.append((inum, name))
        return out

    def check_dirs(self) -> None:
        link_count: Counter = Counter()
        visited: set[int] = set()

        def walk(i: int, path: str) -> None:
            if i not in self.inodes:
                self.err(f"dir {path}: inode {i} not allocated")
                return
            ino = self.inodes[i]
            if ino["type"] != T_DIR:
                self.err(f"dir {path}: inode {i} type {ino['type']} is not dir")
                return
            if i in visited:
                self.err(f"dir {path}: cycle/duplicate reference to inode {i}")
                return
            visited.add(i)
            names: set[str] = set()
            for inum, name in self.read_dir(ino):
                if inum >= self.sb["ninodes"]:
                    self.err(f"dir {path}: entry {name!r} -> inode {inum} out of range")
                    continue
                if not name:
                    self.err(f"dir {path}: empty name -> inode {inum}")
                    continue
                if name in names:
                    self.err(f"dir {path}: duplicate name {name!r}")
                names.add(name)
                link_count[inum] += 1
                child = self.read_inode(inum)
                if child["type"] == T_DIR and name not in (".", ".."):
                    walk(inum, path.rstrip("/") + "/" + name)

        walk(ROOTINO, "/")

        for i in range(1, self.sb["ninodes"]):
            ino = self.read_inode(i)
            if ino["type"] == 0:
                if link_count[i]:
                    self.err(f"free inode {i} has {link_count[i]} directory links")
            elif ino["type"] == T_DIR:
                # xv6 keeps directory nlink at 1 (mkfs/ialloc) even though
                # "." and ".." are real directory entries; do not require an
                # exact match, only that the directory is referenced.
                if link_count[i] < 1:
                    self.err(f"directory inode {i} has no directory entry")
            else:
                if link_count[i] != ino["nlink"]:
                    self.err(f"inode {i}: nlink={ino['nlink']} but {link_count[i]} dir links")

    def check_blocks(self) -> None:
        for b, owners in self.refs.items():
            if len(owners) > 1:
                self.err(f"block {b} referenced by multiple inodes: {owners}")
        for b in sorted(self.alloc):
            if b >= self.data_start and b not in self.refs and b not in self.indirect:
                self.err(f"allocated data block {b} is not referenced (leak)")

    def run(self) -> dict:
        if not self.parse_super():
            return self.result()
        self.load_bitmap()
        for i in range(1, self.sb["ninodes"]):
            self.check_inode(self.read_inode(i))
        self.check_dirs()
        self.check_blocks()
        return self.result()

    def result(self) -> dict:
        return {
            "path": str(self.path),
            "ok": not self.errors,
            "errors": self.errors,
            "warnings": self.warnings,
            "stats": {
                "blocks": self.nblocks,
                "data_start": getattr(self, "data_start", None),
                "allocated": len(self.alloc),
                "referenced": len(self.refs),
                "inodes": len(self.inodes),
                "errors": len(self.errors),
                "warnings": len(self.warnings),
            },
        }


def check_fs(path: str | Path) -> dict:
    return Fsck(Path(path)).run()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    res = check_fs(args.image)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"{res['path']}: {'OK' if res['ok'] else 'CORRUPT'}")
        for e in res["errors"]:
            print("  ERROR:", e)
        for w in res["warnings"]:
            print("  WARN:", w)
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
