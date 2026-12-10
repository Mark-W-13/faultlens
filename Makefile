SHELL := /bin/bash
ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
XV6 := $(ROOT)/third_party/xv6-riscv
TOOLPREFIX ?= riscv64-linux-gnu-
JOBS ?= $(shell nproc 2>/dev/null || echo 4)

.PHONY: all setup build run test clean exp plots patches help

all: build

help:
	@echo "FaultLens targets:"
	@echo "  make setup    检查依赖"
	@echo "  make build    构建 xv6 + FaultLens"
	@echo "  make run      QEMU 启动（交互）"
	@echo "  make test     运行 smoke/回归测试"
	@echo "  make exp      运行实验（CONFIG=...）"
	@echo "  make plots    生成图表"
	@echo "  make patches  导出相对 xv6 baseline 的补丁"
	@echo "  make clean    清理构建产物"

setup:
	bash scripts/setup.sh

build:
	bash scripts/build.sh

run: build
	bash scripts/run.sh

test:
	bash tests/smoke.sh

exp:
	bash scripts/exp.sh "$(CONFIG)"

plots:
	python3 src/host/analyze.py --input experiments/results --plots

patches:
	bash scripts/export_patches.sh

clean:
	$(MAKE) -C $(XV6) clean
	rm -rf build
