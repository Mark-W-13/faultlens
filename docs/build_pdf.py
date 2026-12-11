#!/usr/bin/env python3
"""Build a single submission PDF from the Markdown docs.

Pipeline: Markdown -> HTML (python-markdown) -> PDF (headless Chrome).
Requires `markdown` and Chrome/Edge.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
OUT_HTML = DOCS / "FaultLens-design.html"
OUT_PDF = DOCS / "FaultLens-design.pdf"

ORDER = [
    "01-背景与调研.md",
    "02-需求与设计.md",
    "03-架构设计.md",
    "04-实现细节.md",
    "05-测试与实验.md",
    "06-安全与鲁棒性.md",
    "07-消融实验.md",
    "08-AI使用说明.md",
    "09-参考资料.md",
]

TITLE = """
<div class="title-page">
  <div class="kicker">2026 全国大学生计算机系统能力大赛 · 操作系统设计赛</div>
  <div class="kicker">华东区域赛 · 操作系统原理赛道</div>
  <h1 class="title">OS2026-FaultLens</h1>
  <div class="subtitle">FaultLens：面向教学内核的覆盖引导故障注入与鲁棒性评测框架</div>
  <div class="quote">以可复现故障注入覆盖内核错误路径，以恢复语义判定失败边界，以最小加固闭环验证鲁棒性。</div>
  <table class="meta">
    <tr><td>高校名称</td><td>复旦大学</td></tr>
    <tr><td>队伍ID</td><td>T2026102469913944</td></tr>
    <tr><td>队伍名</td><td>W13</td></tr>
    <tr><td>选题方向</td><td>操作系统原理赛道（故障注入 / 恢复语义 / 错误路径加固）</td></tr>
    <tr><td>项目名称</td><td>FaultLens（GitLab 项目名：OS2026-FaultLens）</td></tr>
    <tr><td>作者</td><td>糜佳超（个人参赛）</td></tr>
    <tr><td>指导教师</td><td>赵进</td></tr>
    <tr><td>基线</td><td>xv6-riscv fa2ddcb（MIT）</td></tr>
    <tr><td>文档版本</td><td>v1.0 · 2026-12-11</td></tr>
  </table>
  <div class="footer-note">源代码、实验数据与复现脚本见提交仓库：<br>
  https://gitlab.eduxiji.net/T2026102469913944/project3331746-430007</div>
</div>
"""

ABSTRACT = """
# 摘要

教学内核（xv6、rCore 等）通常假设内存分配永远成功、用户指针始终有效、磁盘 I/O 永远成功。
真实系统里这些假设都会失败，而错误处理路径往往缺少测试，失败时表现为 panic、挂死、
资源泄漏或部分状态不一致。FaultLens 以 MIT xv6-riscv 为基线，构建了一套轻量的
**故障注入 + 错误路径覆盖 + 恢复语义 oracle** 框架：

- 在 `kalloc`、`copyin/copyout`、`virtio` 磁盘、allocproc/fork/exec/pipe/file/open/bget
  等边界注入可复现故障；
- 用手工标注的 15 个错误路径（EP）作为覆盖率单位，用确定性 PRNG + 种子复现；
- 用 panic/hang/leak/contract 多维 oracle 判定“是否恢复”，而不只是“是否崩溃”；
- 用覆盖引导选择注入点，并与随机策略对比；
- 针对暴露出的磁盘错误 panic 面，实现“重试 3 次 + 持久错误 fail-stop”的最小加固。

实验（E0–E7）显示：在相同 24-run 预算下，覆盖引导覆盖 14 个 EP、使用 56 次注入；
随机策略覆盖 13 个 EP、使用 103 次注入。磁盘加固把瞬态错误场景的恢复率从 0/10 提升到 4/10，
同时保留持久错误的 fail-stop 语义。安全矩阵（错误 magic、分配耗尽、bget 耗尽、磁盘错误）
6/6 通过；同 seed 重复 6/6 结果一致。

本文档说明问题、设计、实现、实验、安全边界、消融、AI 使用与参考资料。
"""


def add_page_numbers(pdf: Path) -> None:
    """Stamp a simple page number on every page except the cover."""
    try:
        import fitz  # PyMuPDF
    except Exception:
        return
    doc = fitz.open(pdf)
    for i, page in enumerate(doc):
        if i == 0:
            continue
        text = str(i + 1)
        page.insert_text(
            (page.rect.width / 2 - 5, page.rect.height - 16),
            text,
            fontsize=9,
            fontname="helv",
            color=(0.45, 0.45, 0.45),
        )
    tmp = pdf.with_suffix(".numbered.pdf")
    doc.save(tmp)
    doc.close()
    tmp.replace(pdf)


def main() -> int:
    md = markdown.Markdown(
        extensions=["tables", "fenced_code", "toc", "attr_list"],
        extension_configs={"toc": {"title": "目录", "toc_depth": "1-2"}},
    )

    doc_texts = [(DOCS / name).read_text(encoding="utf-8") for name in ORDER]
    full_md = TITLE + "\n\n" + ABSTRACT + "\n\n[TOC]\n\n" + "\n\n".join(doc_texts)
    html_body = md.convert(full_md)

    css = """
    @page { size: A4; margin: 17mm 15mm 16mm 15mm; }
    body { font-family: "Microsoft YaHei", "SimHei", "Noto Sans SC", sans-serif;
           font-size: 10.2pt; line-height: 1.62; color: #222; }
    .title-page { text-align: center; padding-top: 42mm; page-break-after: always; }
    .title-page .kicker { font-size: 11pt; color: #555; margin: 4px 0; }
    .title-page .title { font-size: 34pt; color: #1f4e79; border: none;
                         page-break-before: avoid; margin: 18mm 0 4mm 0; }
    .title-page .subtitle { font-size: 15pt; color: #333; margin-bottom: 6mm; }
    .title-page .quote { font-size: 11pt; color: #666; font-style: italic; margin-bottom: 16mm; }
    .title-page table.meta { width: 62%; margin: 0 auto; font-size: 10pt; }
    .title-page table.meta td { border: none; padding: 4px 8px; text-align: left; }
    .title-page table.meta td:first-child { color: #666; width: 28%; }
    .footer-note { margin-top: 18mm; font-size: 9pt; color: #888; }
    h1 { font-size: 17pt; color: #1f4e79; border-bottom: 2px solid #1f4e79;
         padding-bottom: 3px; margin-top: 0; page-break-before: always; }
    h1:first-of-type { page-break-before: avoid; }
    h2 { font-size: 13pt; color: #1f4e79; margin-top: 14px; }
    h3 { font-size: 11.5pt; color: #333; margin-top: 12px; }
    p { margin: 5px 0; text-align: justify; }
    ul, ol { margin: 4px 0 6px 0; padding-left: 20px; }
    li { margin: 2px 0; }
    table { border-collapse: collapse; width: 100%; margin: 8px 0;
            font-size: 8.8pt; page-break-inside: avoid; }
    th, td { border: 1px solid #999; padding: 4px 6px; vertical-align: top; }
    th { background: #eef2ff; color: #1f4e79; }
    code { font-family: Consolas, "Courier New", monospace; font-size: 8.8pt;
           background: #f5f5f5; padding: 1px 3px; border-radius: 3px; }
    pre { background: #f7f7f7; border-left: 3px solid #4c78a8; padding: 8px 10px;
          white-space: pre-wrap; word-break: break-all; font-size: 8.6pt; }
    pre code { background: transparent; padding: 0; }
    img { max-width: 100%; display: block; margin: 10px auto; }
    blockquote { border-left: 3px solid #bbb; margin: 8px 0; padding: 2px 10px;
                 color: #555; background: #fafafa; }
    .doc { page-break-after: always; }
    .doc:last-child { page-break-after: auto; }
    a { color: #1f4e79; text-decoration: none; }
    """

    html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>OS2026-FaultLens 设计与实现</title>
<style>{css}</style></head><body>
{html_body}
</body></html>
"""
    OUT_HTML.write_text(html, encoding="utf-8")
    print("wrote", OUT_HTML)

    chrome = None
    for cand in [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]:
        if Path(cand).exists():
            chrome = cand
            break
    if not chrome:
        print("Chrome/Edge not found; HTML generated, PDF not built.", file=sys.stderr)
        return 1

    tmp_pdf = Path.home() / "faultlens-design.pdf"
    cmd = [
        chrome,
        "--headless",
        "--disable-gpu",
        "--no-sandbox",
        "--allow-file-access-from-files",
        "--no-pdf-header-footer",
        f"--print-to-pdf={tmp_pdf}",
        OUT_HTML.as_uri(),
    ]
    print("running:", " ".join(cmd))
    subprocess.run(cmd, check=True)
    if tmp_pdf.exists():
        OUT_PDF.write_bytes(tmp_pdf.read_bytes())
        add_page_numbers(OUT_PDF)
        print("wrote", OUT_PDF, OUT_PDF.stat().st_size, "bytes")
    else:
        print("PDF not produced", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
