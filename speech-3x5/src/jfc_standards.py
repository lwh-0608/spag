#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""JFC 文档信息分层与图表规范 v1 —— 图表组件 + 合规闸门。

规范正文：`JFC 文档信息分层与图表规范 v1.md`（同目录）。
两件事：

  1. 组件：`pie()` 饼图（构成）、`columns()` 柱状图（对比）。
     纯 inline SVG/HTML，不依赖外部 CSS，插进任何 JFC 页面都能用。

  2. 闸门：`audit_html()` 对构建出的 HTML 逐页体检，把规范里可自动判定的
     规则（分层、密度、必配图、口径注）跑成 PASS/WARN/FAIL。
     构建脚本调用：`audit_html(html, justification=content.NO_CHART_JUSTIFICATION)`。

命令行：
    python3 jfc_standards.py --html out_b2ts/html/index.html
    python3 jfc_standards.py --html out_b2ts/html/index.html --strict   # 有 FAIL 则 exit 1
    python3 jfc_standards.py --html ... --json out/standards.json
"""
from __future__ import annotations

import argparse
import html as _html
import json
import math
import re
import sys
from pathlib import Path

STANDARD_VERSION = "1.0"
STANDARD_DATE = "2026-12-08"

# 阈值集中在 RULES，调阈值必须同步改规范正文并写进提交信息。
RULES = {
    "max_chars_per_page": 1800,   # R4 单页可见文字上限
    "max_paras_per_page": 8,      # R4 单页正文段落上限
    "min_pie_slices": 3,          # R13 饼图最少切片
    "max_pie_slices": 6,          # R13 饼图最多切片（超出合并为“其他”）
    "min_bars": 3,                # R13 柱状图最少柱数
    "max_bars": 8,                # R13 柱状图最多柱数
    "data_number_threshold": 3,   # 一页出现 ≥3 个数字即视为“含数据”
}

# 品牌色板（与 jfc_theme.py 对齐；本模块不 import 主题，保证可独立跑）
NAVY = "#0E2242"
INK = "#1B2A4A"
BLUE = "#1E5FA8"
BLUE_D = "#123C6E"
BLUE_L = "#A9C4E4"
GOLD = "#C8963E"
GREY = "#5B6779"
LINE = "#DCE3EC"
PANEL = "#F6F8FB"
PALETTE = (BLUE, GOLD, "#2E8B9E", BLUE_D, BLUE_L, "#7A5AA6")

FONT = '"Helvetica Neue", "PingFang SC", "Hiragino Sans GB", Arial, sans-serif'


def esc(s: object) -> str:
    return _html.escape(str(s), quote=False)


# ── 组件：饼图 ──────────────────────────────────────────────────────────────
def pie(slices: list[tuple[str, str, float]], *, title_en: str, title_cn: str,
        src_en: str, src_cn: str, size_mm: float = 42.0, unit: str = "%",
        colors: tuple[str, ...] | None = None) -> str:
    """饼图（构成）。slices = [(英文名, 中文名, 数值), ...]，3–6 片。

    图内自解释：标题中英、每片数值、图例、口径注。看图不读正文也能懂（R11/R12）。
    """
    if not (RULES["min_pie_slices"] <= len(slices) <= RULES["max_pie_slices"]):
        raise ValueError(f"饼图切片数 {len(slices)} 越界：规范要求 "
                         f"{RULES['min_pie_slices']}–{RULES['max_pie_slices']} 片")
    palette = colors or PALETTE
    total = sum(max(0.0, float(v)) for _, _, v in slices) or 1.0
    cx = cy = 50.0
    r = 33.0
    angle = -math.pi / 2
    paths = []
    for i, (_, _, value) in enumerate(slices):
        frac = max(0.0, float(value)) / total
        sweep = 2 * math.pi * frac
        x1 = cx + r * math.cos(angle)
        y1 = cy + r * math.sin(angle)
        x2 = cx + r * math.cos(angle + sweep)
        y2 = cy + r * math.sin(angle + sweep)
        large = 1 if sweep > math.pi else 0
        color = palette[i % len(palette)]
        paths.append(
            f'<path d="M{cx} {cy} L{x1:.3f} {y1:.3f} A{r} {r} 0 {large} 1 '
            f'{x2:.3f} {y2:.3f} Z" fill="{color}" stroke="#FFFFFF" stroke-width="0.5"/>')
        # 片内百分比：≥8% 才放，避免小片糊字
        pct = frac * 100
        if pct >= 8:
            mid = angle + sweep / 2
            lx = cx + r * 0.62 * math.cos(mid)
            ly = cy + r * 0.62 * math.sin(mid)
            paths.append(
                f'<text x="{lx:.2f}" y="{ly + 1.6:.2f}" text-anchor="middle" '
                f'font-size="5.6" font-weight="700" fill="#FFFFFF" '
                f'font-family="{FONT}">{pct:.0f}%</text>')
        angle += sweep

    legend = "".join(
        f'<div style="display:flex;align-items:center;gap:1.8mm;margin-bottom:1.9mm">'
        f'<span style="width:2.6mm;height:2.6mm;border-radius:0.6mm;flex:0 0 2.6mm;'
        f'background:{palette[i % len(palette)]}"></span>'
        f'<span style="flex:1;min-width:0;line-height:1.25">'
        f'<span style="font-size:7.3pt;color:{INK}">{esc(en)}</span>'
        f'<span style="display:block;font-size:6.8pt;color:{GREY}">{esc(cn)}</span></span>'
        f'<span style="font-size:7.4pt;font-weight:700;color:{BLUE};white-space:nowrap">'
        f'{float(v):g}{esc(unit)}</span></div>'
        for i, (en, cn, v) in enumerate(slices))

    return f'''<div class="jfc-chart pie-chart" data-slices="{len(slices)}"
  style="border:0.22mm solid {LINE};border-radius:1.6mm;background:#FFFFFF;
         padding:3.2mm 3.6mm;break-inside:avoid">
  <div style="line-height:1.25;margin-bottom:2.2mm">
    <span style="font-size:8.4pt;font-weight:700;color:{NAVY}">{esc(title_en)}</span>
    <span style="display:block;font-size:7.4pt;color:{GREY}">{esc(title_cn)}</span>
  </div>
  <div style="display:flex;align-items:center;gap:4mm">
    <svg viewBox="0 0 100 100" width="{size_mm}mm" height="{size_mm}mm"
         style="flex:0 0 {size_mm}mm">{"".join(paths)}</svg>
    <div style="flex:1;min-width:0">{legend}</div>
  </div>
  <div class="chart-src" style="margin-top:2mm;font-size:6.6pt;color:{GREY};line-height:1.4">
    <b>Source:</b> {esc(src_en)}<br><b>口径：</b>{esc(src_cn)}
  </div>
</div>'''


# ── 组件：柱状图 ────────────────────────────────────────────────────────────
def columns(rows: list[tuple[str, str, float, str]], *, title_en: str, title_cn: str,
            src_en: str, src_cn: str, unit: str = "", height_mm: float = 34.0,
            colors: tuple[str, ...] | None = None) -> str:
    """柱状图（对比）。rows = [(英文名, 中文名, 数值, 轴标签文字), ...]，3–8 根。"""
    if not (RULES["min_bars"] <= len(rows) <= RULES["max_bars"]):
        raise ValueError(f"柱数 {len(rows)} 越界：规范要求 "
                         f"{RULES['min_bars']}–{RULES['max_bars']} 根")
    palette = colors or (BLUE, GOLD, "#2E8B9E", BLUE_D, BLUE_L, "#7A5AA6")
    vmax = max(abs(float(r[2])) for r in rows) or 1.0
    bars, names = [], []
    for i, (en, cn, value, label) in enumerate(rows):
        h = max(1.5, abs(float(value)) / vmax * 100.0)
        color = palette[i % len(palette)]
        bars.append(
            f'<div style="flex:1;height:100%;display:flex;flex-direction:column;'
            f'justify-content:flex-end;align-items:center;min-width:0">'
            f'<div style="font-size:7.2pt;font-weight:700;color:{BLUE};margin-bottom:1.1mm;'
            f'white-space:nowrap">{esc(label)}</div>'
            f'<div style="width:100%;height:{h:.1f}%;background:{color};'
            f'border-radius:0.8mm 0.8mm 0 0"></div>'
            f'</div>')
        names.append(
            f'<div style="flex:1;min-width:0;text-align:center;line-height:1.25">'
            f'<span style="font-size:6.9pt;color:{INK}">{esc(en)}</span>'
            f'<span style="display:block;font-size:6.6pt;color:{GREY}">{esc(cn)}</span></div>')
    return f'''<div class="jfc-chart col-chart" data-bars="{len(rows)}"
  style="border:0.22mm solid {LINE};border-radius:1.6mm;background:#FFFFFF;padding:3.2mm 3.6mm">
  <div style="line-height:1.25;margin-bottom:1.4mm">
    <span style="font-size:8.4pt;font-weight:700;color:{NAVY}">{esc(title_en)}</span>
    <span style="display:block;font-size:7.4pt;color:{GREY}">{esc(title_cn)}</span>
    {f'<span style="display:block;font-size:6.6pt;color:{GREY}">Unit · 单位：{esc(unit)}</span>' if unit else ''}
  </div>
  <div style="display:flex;align-items:flex-end;gap:3mm;height:{height_mm}mm;
              border-bottom:0.3mm solid {LINE};padding-bottom:0.6mm">{"".join(bars)}</div>
  <div style="display:flex;gap:3mm;margin-top:1.6mm">{"".join(names)}</div>
  <div class="chart-src" style="margin-top:2mm;font-size:6.6pt;color:{GREY};line-height:1.4">
    <b>Source:</b> {esc(src_en)}<br><b>口径：</b>{esc(src_cn)}
  </div>
</div>'''


# ── 闸门：逐页体检 ──────────────────────────────────────────────────────────
_TAG = re.compile(r"<[^>]+>")
_STYLE = re.compile(r"<(style|script)\b.*?</\1>", re.S | re.I)
_PAGE = re.compile(r'<section class="page\b([^"]*)"(.*?)</section>', re.S)
_NUM = re.compile(r"\d{2,}|\d+(?:[.,]\d+)?\s*[%％]")
_PARA_EN = re.compile(r'<p class="en"')
_PARA_CN = re.compile(r'<p class="cn"')


def _clean_text(fragment: str) -> str:
    """正文文字量：表格与图内文字不计入密度（表格本身就是合法的密排格式）。"""
    prose = re.sub(r"<table\b.*?</table>", " ", fragment, flags=re.S | re.I)
    prose = re.sub(r'<div class="jfc-chart\b.*?</div>\s*</div>', " ", prose, flags=re.S)
    text = _TAG.sub(" ", _STYLE.sub(" ", prose))
    text = _html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def audit_html(html: str, *, justification: str | None = None,
               doc_name: str = "document") -> dict:
    """逐页跑规范闸门。返回 {pages, charts, findings, summary}。"""
    body = _STYLE.sub("", html)
    pages = list(_PAGE.finditer(body))
    findings: list[dict] = []
    charts = {"pie": 0, "col": 0, "no_src": 0}
    page_rows = []

    for idx, m in enumerate(pages, start=1):
        cls, inner = m.group(1), m.group(2)
        is_cover = "cover" in cls or "cover-full" in inner
        body_inner = inner.split('<div class="foot"')[0]   # 页脚不计入正文密度
        text = _clean_text(body_inner)
        # 构成图：本模块饼图 / 主题层环形图（环图是饼图同族，仅用于单一占比）
        n_pie = inner.count('class="jfc-chart pie-chart"') + inner.count('class="jfc-ring"')
        # 对比图：本模块垂直柱状图 / 主题层条形行（≥3 行才算一张图）
        n_bar_rows = inner.count('class="bar-row')
        n_col = inner.count('class="jfc-chart col-chart"') + (1 if n_bar_rows >= 3 else 0)
        n_chart = n_pie + n_col
        n_src = inner.count('class="chart-src"') + (1 if n_bar_rows >= 3 and 'class="cap"' in inner else 0)
        charts["pie"] += n_pie
        charts["col"] += n_col
        charts["no_src"] += max(0, inner.count('class="jfc-chart') - inner.count('class="chart-src"'))
        paras = max(len(_PARA_EN.findall(inner)), len(_PARA_CN.findall(inner)))
        numbers = len(_NUM.findall(text))
        has_table = "<table" in inner
        has_head = ('class="head"' in inner
                    or ('class="eyebrow"' in inner and 'class="h1"' in inner))
        is_data = has_table or numbers >= RULES["data_number_threshold"] or n_chart > 0
        page_rows.append({
            "page": idx, "cover": is_cover, "chars": len(text), "paras": paras,
            "numbers": numbers, "table": has_table, "head": has_head,
            "pie": n_pie, "column": n_col, "chart_src": n_src, "data": is_data,
        })

        if not is_cover and not has_head:
            findings.append({"rule": "R1", "level": "FAIL", "page": idx,
                             "msg": "缺定位层（页头/编号块）"})
        if len(text) > RULES["max_chars_per_page"]:
            findings.append({"rule": "R4", "level": "FAIL", "page": idx,
                             "msg": f"单页 {len(text)} 字符 > {RULES['max_chars_per_page']}（密排）"})
        if paras > RULES["max_paras_per_page"]:
            findings.append({"rule": "R4", "level": "FAIL", "page": idx,
                             "msg": f"单页 {paras} 段 > {RULES['max_paras_per_page']} 段（密排）"})
        if inner.count('class="jfc-chart') and n_src < n_chart:
            findings.append({"rule": "R11", "level": "FAIL", "page": idx,
                             "msg": "图缺口径/来源注（chart-src）"})
        if n_pie > 1 or n_col > 1:
            findings.append({"rule": "R13", "level": "WARN", "page": idx,
                             "msg": "同页多张同类图，考虑拆页"})

    data_pages = [p for p in page_rows if p["data"] and not p["cover"]]
    doc_data = bool(data_pages) or charts["pie"] or charts["col"]
    level = "WARN" if justification else "FAIL"
    if doc_data and charts["pie"] == 0:
        findings.append({"rule": "R8", "level": level, "page": 0,
                         "msg": "含数据但无饼图（构成）"})
    if doc_data and charts["col"] == 0:
        findings.append({"rule": "R9", "level": level, "page": 0,
                         "msg": "含数据但无柱状图（对比）"})
    if justification and (charts["pie"] == 0 or charts["col"] == 0):
        findings.append({"rule": "EXEMPT", "level": "WARN", "page": 0,
                         "msg": f"已声明豁免：{justification}"})

    fails = sum(1 for f in findings if f["level"] == "FAIL")
    summary = {
        "doc": doc_name, "standard": f"v{STANDARD_VERSION}", "pages": len(pages),
        "pie": charts["pie"], "column": charts["col"],
        "data_pages": len(data_pages), "fail": fails,
        "warn": sum(1 for f in findings if f["level"] == "WARN"),
        "verdict": "FAIL" if fails else "PASS",
    }
    return {"summary": summary, "pages": page_rows, "findings": findings}


def format_report(report: dict) -> str:
    s = report["summary"]
    lines = [f"JFC 文档规范 v{STANDARD_VERSION} · {s['doc']}",
             f"页数 {s['pages']} · 饼图 {s['pie']} · 柱状图 {s['column']} · "
             f"含数据页 {s['data_pages']}",
             f"判定：{s['verdict']}（FAIL {s['fail']} / WARN {s['warn']}）"]
    for f in report["findings"]:
        where = f"p{f['page']:02d}" if f["page"] else "全篇"
        lines.append(f"  [{f['level']}] {f['rule']} {where} {f['msg']}")
    return "\n".join(lines)


def gate(html: str, *, name: str = "document", justification: str | None = None,
         strict: bool = False) -> int:
    """构建脚本里调用：打印体检结果，strict 下 FAIL → exit 1。"""
    report = audit_html(html, justification=justification, doc_name=name)
    print(format_report(report))
    if strict and report["summary"]["fail"]:
        print("✗ 规范闸门未通过：先修 FAIL 项，或按 R14 写 NO_CHART_JUSTIFICATION。")
        return 1
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="JFC 文档规范闸门")
    ap.add_argument("--html", required=True)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json")
    ap.add_argument("--justification", default=None,
                    help="R14 豁免原文；通常由构建脚本传 content.NO_CHART_JUSTIFICATION")
    a = ap.parse_args()
    path = Path(a.html)
    report = audit_html(path.read_text(encoding="utf-8"),
                        justification=a.justification, doc_name=path.parent.parent.name or path.name)
    print(format_report(report))
    if a.json:
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"报告已写入：{a.json}")
    if a.strict and report["summary"]["fail"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
