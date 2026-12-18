SHELL := /bin/bash
ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
XV6 := $(ROOT)/third_party/xv6-riscv
TOOLPREFIX ?= riscv64-linux-gnu-
JOBS ?= $(shell nproc 2>/dev/null || echo 4)

.PHONY: all setup build variants run test clean exp plots report patches security bget fsck overhead help

all: build

help:
	@echo "FaultLens targets:"
	@echo "  make setup    检查依赖"
	@echo "  make build    构建 xv6 + FaultLens"
	@echo "  make run      QEMU 启动（交互）"
	@echo "  make test     运行 smoke/回归测试"
	@echo "  make variants 构建 hardened/baseline-disk/no-fi 三个变体"
	@echo "  make exp      运行实验（CONFIG=...）"
	@echo "  make plots    生成图表"
	@echo "  make report   INPUT=experiments/results/e7_hardened 生成可读报告"
	@echo "  make security 运行安全/鲁棒性矩阵"
	@echo "  make bget     运行 bget 自然耗尽 before/after"
	@echo "  make fsck     校验 xv6 fsck（干净镜像 + 3 种损坏）"
	@echo "  make overhead 运行注入层开销测试"
	@echo "  make patches  导出相对 xv6 baseline 的补丁"
	@echo "  make clean    清理构建产物"

setup:
	bash scripts/setup.sh

build:
	bash scripts/build.sh

variants:
	bash scripts/build_variant.sh hardened
	FI_DISK_HARDEN=0 bash scripts/build_variant.sh baseline-disk
	FI_BGET_WAIT=0 bash scripts/build_variant.sh baseline-bget
	FI_ENABLE=0 bash scripts/build_variant.sh no-fi

run: build
	bash scripts/run.sh

test:
	bash tests/smoke.sh
	bash tests/cli_test.sh

exp:
	bash scripts/exp.sh "$(CONFIG)"

plots:
	bash scripts/plots.sh

report:
	python3 src/host/report.py --input "$(INPUT)"

security:
	python3 src/host/security_test.py

bget:
	python3 src/host/bget_test.py

fsck:
	python3 src/host/fsck_test.py

overhead:
	python3 src/host/overhead_test.py

patches:
	bash scripts/export_patches.sh

clean:
	$(MAKE) -C $(XV6) clean
	rm -rf build
