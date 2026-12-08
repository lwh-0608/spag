#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""规范示例页：一页 A4，演示「信息分层 + 饼图 + 柱状图」全部达标。

数据全部取自已发布的《JFC 服务组合 v5.4》与《B2TS 内部指南 v1.0》事实，
不新增、不估算：构成 = 四大支柱 13 项核心服务（5/4/3/1）；定价 = CSCV 已公布档位。

用法：
    /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 build_demo.py
产物：
    out/JFC_Doc_Standard_Sample_v1.pdf
    out/png/p01.png
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
TEMPLATE = Path(os.environ.get(
    "JFC_TEMPLATE_DIR",
    str(Path.home() / "Desktop/JFC知识库/_模板/JFC 文件模版 · 服务组合体"))).expanduser()
sys.path.insert(0, str(TEMPLATE))
sys.path.insert(0, str(PKG / "standards"))

from jfc_standards import audit_html, columns, format_report, pie  # noqa: E402
from jfc_theme import head, note, page, render, standalone_html  # noqa: E402

OUT = HERE / "out"
HTML_DIR = OUT / "html"

# ── 事实源（与 content.py / 已发布 PDF 一致）──────────────────────────────
PILLARS = [("Pillar 3 · SME Business Development", "支柱三 · 中小企业业务发展", 5),
           ("Pillar 2 · Career Advancement", "支柱二 · 职业发展", 4),
           ("Pillar 1 · Global Readiness", "支柱一 · 全球准备", 3),
           ("Pillar 4 · CSCV", "支柱四 · 供应链核验", 1)]
PRICE_TIERS = [("Single report", "单次验厂报告", 1150, "$1,150"),
               ("Quarterly updates", "季度更新", 2500, "$2,500"),
               ("Annual re-check", "年度复核与监控", 6000, "$6,000")]


def sample() -> str:
    mix = pie(
        [(en, cn, v) for en, cn, v in PILLARS],
        title_en="Service mix: 13 core services",
        title_cn="服务构成：四大支柱 13 项核心服务",
        src_en="JFC Service Portfolio v5.4, p3 service table (5 / 4 / 3 / 1 of 13).",
        src_cn="《JFC 服务组合 v5.4》p3 服务表：5 / 4 / 3 / 1，合计 13 项；不含 5 项补充服务与 B2TS。",
        size_mm=33, unit="项")

    ladder = columns(
        [(en, cn, v, label) for en, cn, v, label in PRICE_TIERS],
        title_en="CSCV price ladder",
        title_cn="CSCV 验厂定价阶梯（美元）",
        src_en="Published ranges, quoted per engagement: $800–1,500 / $2,500 / $6,000.",
        src_cn="已公布区间：单次 $800–1,500、季度 $2,500、年度 $6,000；柱高取单次区间中值 $1,150 作示意。",
        unit="USD", height_mm=30,
        colors=("#C8963E", "#1E5FA8", "#123C6E"))

    inner = f'''<div class="pad">
  {head("01", "EVIDENCE LAYER · 证据层", "What the Service Mix and the Price Ladder Actually Say",
        "服务怎么分布、验厂怎么定价", cn_block=True)}
  <p class="en">Two questions decide most JFC conversations: where the service weight sits, and what a verification costs. Both are answered on this page — one pie for composition, one column chart for comparison.</p>
  <p class="cn">JFC 的大部分对话只取决于两个问题：服务重心落在哪一支柱，以及验厂要多少钱。本页一次答完——饼图看构成，柱状图看对比。</p>

  <div class="grid2" style="margin:1mm 0 3.4mm;align-items:start">
    {mix}
    {ladder}
  </div>

  <div class="card" style="margin-bottom:3.2mm">
    <h3>Reading order<span class="cn">阅读顺序</span></h3>
    <div class="small" style="line-height:1.55">Left: 38% of the 13 core services sit in Pillar 3 (SME business development) — the commercial centre of gravity. Right: the CSCV ladder rises in three steps (×2.2, ×2.4), so scope — not discount — sets the price.
      <span class="cn" style="display:block;font-size:7.2pt;color:#5B6779">左图：13 项核心服务中 38% 落在支柱三（中小企业业务发展），这是商业重心。右图：验厂阶梯三级递增（×2.2、×2.4），决定价格的是范围，不是折扣。</span></div>
  </div>

  {note("Boundary · 边界", "Figures are published ranges, quoted per engagement; the single-report bar uses the midpoint of $800–1,500 for display only. No factory fees, rebates or commissions are included.",
        "数字为已公布区间，按项目报价；单次报告柱高仅为展示取区间中值。不含工厂费用、返点或佣金。", tone="red")}

  <div class="chips" style="margin:3mm 0 0">
    <div class="chip"><div class="t">L1 定位</div><div class="d">编号块 + 眉标 + 双行标题，读者翻到即知在第几节。</div></div>
    <div class="chip"><div class="t">L2 主张</div><div class="d">首段两句：两个问题、一页答完。全页唯一主张。</div></div>
    <div class="chip"><div class="t">L3 证据</div><div class="d">饼图看构成、柱状图看对比，各带单位与口径注。</div></div>
    <div class="chip"><div class="t">L4 边界</div><div class="d">红注写清区间口径与不含项，可被单独引用。</div></div>
  </div>
</div>'''
    return page(inner, num=1, total=1, footer_text="JFC DOC STANDARD · SAMPLE")


def build() -> Path:
    body = sample()
    html = standalone_html(body)
    HTML_DIR.mkdir(parents=True, exist_ok=True)
    html_path = HTML_DIR / "index.html"
    html_path.write_text(html, encoding="utf-8")
    pdf = OUT / "JFC_Doc_Standard_Sample_v1.pdf"
    render(html, pdf, png_dir=OUT / "png", html_path=html_path)
    return pdf


if __name__ == "__main__":
    pdf = build()
    print(f"✓ 出片：{pdf} ({pdf.stat().st_size / 1024:.0f} KB)")
    report = audit_html((HTML_DIR / "index.html").read_text(encoding="utf-8"),
                        doc_name="JFC_Doc_Standard_Sample_v1")
    print(format_report(report))
    (PKG / "evidence" / "sample_audit.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    sys.exit(1 if report["summary"]["fail"] else 0)
