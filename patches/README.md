# patches

`faultlens.patch` 是相对 **xv6-riscv 基线**（`third_party/xv6-riscv` 的初始 commit）的完整增量，
由 `scripts/export_patches.sh` 自动生成。

## 应用

在仓库根目录：

```bash
git apply --check patches/faultlens.patch
git apply patches/faultlens.patch
```

补丁路径以 `third_party/xv6-riscv/` 开头，因此必须在仓库根目录应用。

## 内容

- 新增：`kernel/fi.[ch]`、`kernel/sysfi.c`、`user/fi_run.c`
- 修改：`kalloc.c`、`proc.c`、`exec.c`、`pipe.c`、`file.c`、`sysfile.c`、`vm.c`、
  `virtio_disk.c`、`bio.c`、`buf.h`、`main.c`、`syscall.[ch]`、`user/user.h`、`user/usys.pl`、`Makefile`

## 注意

- 这是**当前 HEAD** 的快照补丁，不是按功能拆分的稳定 patch series；正式提交时以 git 历史为准。
- 重新生成：`make patches` 或 `bash scripts/export_patches.sh`。
- 基线来源、commit 与许可证见 `third_party/xv6-riscv/UPSTREAM.md`。
