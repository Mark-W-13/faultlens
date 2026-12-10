# xv6-riscv upstream baseline

This directory vendors the MIT xv6-riscv teaching kernel as an unmodified baseline
for FaultLens.

- Upstream: https://github.com/mit-pdos/xv6-riscv
- Branch: `riscv`
- Commit: `fa2ddcb7ca87a77af579380a6eafd5aff163b44f`
  ("usertests: bound the zero-length pipe read regression test")
- License: MIT (see `LICENSE` in this directory)
- Vendored via the `gitclone.com` mirror because github.com is not reachable from
  the development machine. The source tree was copied without `.git/` and built
  once to verify it boots in QEMU.

## Policy

1. The baseline is kept **pristine** as the first commit of this repository.
   FaultLens kernel changes are applied on top and are visible in the git history
   and in `patches/` (generated at each milestone).
2. When we need to modify xv6 files, the commit message names the file and the
   reason. The final report includes a diff summary against this baseline.
3. Upstream `README` and `LICENSE` are preserved. Do not remove them.
4. Build artifacts are ignored by the root `.gitignore`; do not commit them.
