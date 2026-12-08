#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""构建《五分钟讲清：我们帮谁、什么时候别找我们》演讲口播稿。

用法：
    /usr/local/bin/python3.13 build_speech.py
产物：
    out/JFC_Speech_3x5_Plain_Words_v1.0_CN-EN.pdf
    out/html/index.html   （jfc_standards 闸门读它）
    out/png/p01.png …
三道闸门：
    1. 几何溢出（PagePlaywright 量 DOM）
    2. 文字层（pdftotext 回读）
    3. 信息分层与图表规范（jfc_standards.py --strict，FAIL 即退出 1）
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "src"
sys.path.insert(0, str(SRC))

import content_speech as content  # noqa: E402
import jfc_standards  # noqa: E402
from jfc_theme import render, standalone_html  # noqa: E402

OUT = HERE / "out"
HTML_DIR = OUT / "html"
PDF_NAME = "JFC_Speech_3x5_Plain_Words_v1.0_CN-EN.pdf"


def build() -> Path:
    body = "".join(fn() for fn in content.PAGES)
    html = standalone_html(body)
    HTML_DIR.mkdir(parents=True, exist_ok=True)
    dst_assets = HTML_DIR / "assets"
    if dst_assets.exists():
        shutil.rmtree(dst_assets)
    shutil.copytree(SRC / "assets", dst_assets)
    html_path = HTML_DIR / "index.html"
    html_path.write_text(html, encoding="utf-8")
    pdf = OUT / PDF_NAME
    render(html, pdf, png_dir=OUT / "png", html_path=html_path)
    return pdf


def audit_geometry() -> int:
    from playwright.sync_api import sync_playwright

    html_path = HTML_DIR / "index.html"
    bad = 0
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1240, "height": 1754})
        pg.goto(html_path.resolve().as_uri(), wait_until="load")
        pg.emulate_media(media="print")
        report = pg.evaluate("""() => {
          const out = [];
          document.querySelectorAll('section.page').forEach((sec, i) => {
            const pr = sec.getBoundingClientRect();
            const pad = sec.querySelector('.pad');
            const items = [];
            if (pad) {
              const over = pad.scrollHeight - pad.clientHeight;
              if (over > 2) items.push(`pad overflow ${over}px`);
            }
            sec.querySelectorAll('*').forEach(el => {
              const r = el.getBoundingClientRect();
              if (r.height === 0 || r.width === 0) return;
              if (r.bottom > pr.bottom + 2) items.push(`bottom bleed ${(r.bottom-pr.bottom).toFixed(0)}px: ${el.className||el.tagName}`);
              if (r.right > pr.right + 2) items.push(`right bleed ${(r.right-pr.right).toFixed(0)}px: ${el.className||el.tagName}`);
            });
            if (items.length) out.push({page: i + 1, items: items.slice(0, 6)});
          });
          return out;
        }""")
        b.close()
    for entry in report:
        bad += 1
        print(f"  ✗ p{entry['page']:02d}: " + "; ".join(entry["items"]))
    if not bad:
        print(f"  ✓ 几何体检通过：{len(content.PAGES)} 页无溢出、无出血")
    return bad


def audit_text() -> int:
    pdf = OUT / PDF_NAME
    txt = subprocess.run(["pdftotext", "-layout", str(pdf), "-"],
                         capture_output=True, text=True).stdout
    required = ["我们帮谁", "适用范围", "别找我们", "我们不做什么", "JFC · PLAIN-WORDS SPEECH"]
    banned = ["&amp;", "None", "TODO", "{{"]
    miss = [s for s in required if s not in txt]
    leak = [s for s in banned if s in txt]
    print(f"  · 文字层 {len(txt)} 字符，{txt.count(chr(12))} 页")
    if miss:
        print("  ✗ 缺关键句：" + " / ".join(miss))
    if leak:
        print("  ✗ 污染串：" + " / ".join(leak))
    if not miss and not leak:
        print("  ✓ 文字层体检通过")
    return len(miss) + len(leak)


def audit_standard() -> int:
    html = (HTML_DIR / "index.html").read_text(encoding="utf-8")
    print("规范闸门（jfc_standards）：")
    return jfc_standards.gate(html, name="JFC 演讲口播稿 3.1–3.5",
                              justification=content.NO_CHART_JUSTIFICATION, strict=True)


if __name__ == "__main__":
    pdf = build()
    print(f"PDF: {pdf}  ({pdf.stat().st_size/1024:.0f} KB)")
    print("几何体检：")
    n = audit_geometry()
    print("文字层体检：")
    n += audit_text()
    n += audit_standard()
    sys.exit(1 if n else 0)
