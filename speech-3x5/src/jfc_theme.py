#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""JFC 文件模版 · 版式层（服务组合体 / A4 竖版 17 页）

只做三件事：
  1. 定义设计令牌（色板 / 字号 / 间距 / 页壳）
  2. 提供可复用组件（页头、表格、KPI、条形、环图、提示框、页脚）
  3. 用 Playwright/Chromium 把 HTML 打成 A4 PDF，并回读检查

内容永远放在 content 模块里；改名、换数据、换页序都不动这个文件。
"""
from __future__ import annotations

import html as _html
from pathlib import Path

# ── 设计令牌 ────────────────────────────────────────────────────────────────
NAVY = "#0E2242"          # 封面 / 深底
INK = "#1B2A4A"           # 主文字
BLUE = "#1E5FA8"          # 品牌蓝（强调 / 数字）
BLUE_D = "#123C6E"        # 次级蓝
BLUE_L = "#A9C4E4"        # 浅蓝（图表）
BLUE_XL = "#E8F0FA"       # 极浅蓝底
GOLD = "#C8963E"          # 金（分隔线 / 封面）
GOLD_L = "#E8C766"
GREY = "#5B6779"          # 英文正文
GREY_L = "#8A94A3"        # 注释
LINE = "#DCE3EC"          # 描边
PANEL = "#F6F8FB"         # 卡片底
WHITE = "#FFFFFF"

PAGE_W, PAGE_H = 210, 297          # mm
PAD_X, PAD_TOP, PAD_BOT = 17, 13, 12.5

FONT_STACK = ('"Helvetica Neue", "PingFang SC", "Hiragino Sans GB", '
              '"Heiti SC", Arial, sans-serif')

CSS = f"""
@page {{ size: A4; margin: 0; }}
* {{ box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
html, body {{ margin: 0; padding: 0; background: #fff; }}
body {{ font-family: {FONT_STACK}; color: {INK}; font-size: 8.6pt; line-height: 1.42;
       font-kerning: normal; }}
.page {{ width: {PAGE_W}mm; height: {PAGE_H}mm; position: relative; overflow: hidden;
        background: #fff; page-break-after: always; }}
.page:last-child {{ page-break-after: auto; }}
.pad {{ position: absolute; left: {PAD_X}mm; right: {PAD_X}mm; top: {PAD_TOP}mm;
       bottom: {PAD_BOT}mm; display: flex; flex-direction: column; }}
.pad > *:not(.spacer) {{ flex-shrink: 0; }}

/* ── 页头 ───────────────────────────────────────────────────────────── */
.head {{ display: flex; align-items: flex-start; gap: 3.6mm; margin-bottom: 3.2mm; }}
.secnum {{ width: 10.6mm; height: 10.6mm; flex: 0 0 10.6mm; border-radius: 2.1mm;
       background: linear-gradient(145deg, #2A6BB0 0%, {BLUE_D} 55%, {NAVY} 100%);
       color: #fff; font-size: 14pt; font-weight: 700; line-height: 10.6mm;
       text-align: center; letter-spacing: .01em; }}
.head-copy {{ padding-top: .2mm; min-width: 0; }}
.eyebrow {{ font-size: 6.3pt; font-weight: 700; letter-spacing: .19em; color: {BLUE};
           text-transform: uppercase; margin-bottom: 1.1mm; white-space: nowrap;
           overflow: hidden; text-overflow: ellipsis; }}
.h1 {{ font-size: 17pt; line-height: 1.14; font-weight: 700; color: {NAVY};
      letter-spacing: -.005em; }}
.h1 .cn.block {{ display:block; margin-left:0; margin-top:1.1mm; font-size:10.6pt; color:{GREY}; }}
.h1 .cn {{ font-size: 11.6pt; font-weight: 500; color: {INK}; margin-left: 2.4mm;
          letter-spacing: .01em; }}
.rule {{ width: 26mm; height: 1.05mm; background: {GOLD}; margin: 2mm 0 3mm; }}
.rule.full {{ width: 100%; height: .28mm; background: {LINE}; margin: 2.2mm 0 3.2mm; }}

/* ── 文本 ───────────────────────────────────────────────────────────── */
p {{ margin: 0 0 2.8mm; }}
p.en + p.cn {{ margin-top: .6mm; }}
p.cn + p.en {{ margin-top: 3.6mm; }}
.en {{ color: {GREY}; font-size: 8.7pt; line-height: 1.5; }}
.cn {{ color: {INK}; font-size: 8.3pt; line-height: 1.6; }}
.lead {{ font-size: 9pt; color: {INK}; }}
.lead .en {{ font-size: 9pt; color: {INK}; }}
.muted {{ color: {GREY_L}; font-size: 7.3pt; line-height: 1.45; }}
.small {{ font-size: 7.9pt; line-height: 1.55; }}
b, strong {{ font-weight: 700; color: {NAVY}; }}
.blue {{ color: {BLUE}; }}

/* ── 卡片 / 栅格 ────────────────────────────────────────────────────── */
.card {{ background: {PANEL}; border: .25mm solid {LINE}; border-radius: 2mm;
        padding: 4mm 4.4mm; }}
.card.white {{ background: #fff; }}
.card h3 {{ margin: 0 0 1.6mm; font-size: 9.6pt; color: {NAVY}; font-weight: 700; }}
.card h3 .cn {{ font-size: 8.4pt; font-weight: 500; margin-left: 1.6mm; }}
.card .cap {{ font-size: 7.2pt; color: {GREY_L}; line-height: 1.42; }}
.grid2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 5mm; }}
.grid3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 3.4mm; }}
.grid4 {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 3.2mm; }}
.col {{ display: flex; flex-direction: column; }}
.gap2 {{ gap: 2mm; }} .gap3 {{ gap: 3mm; }} .gap4 {{ gap: 4mm; }}
.flex1 {{ flex: 1 1 auto; min-height: 0; }}
.spacer {{ flex: 1 1 auto; }}

/* ── KPI ────────────────────────────────────────────────────────────── */
.kpi {{ border-left: .9mm solid {BLUE}; background: {PANEL}; padding: 2.5mm 3.4mm 2.6mm;
        border-radius: 0 1.6mm 1.6mm 0; }}
.kpi .v {{ font-size: 20pt; font-weight: 700; color: {BLUE}; line-height: 1; }}
.kpi .v small {{ font-size: 10pt; margin-left: .6mm; }}
.kpi .l {{ margin-top: 1.5mm; font-size: 7.4pt; color: {INK}; font-weight: 600; line-height: 1.32; }}
.kpi .l .cn {{ display: block; font-size: 7.1pt; color: {GREY}; font-weight: 400; margin-top: .3mm; }}

/* ── 表格 ───────────────────────────────────────────────────────────── */
table {{ width: 100%; border-collapse: collapse; font-size: 7.8pt; line-height: 1.44; }}
thead th {{ background: {BLUE_D}; color: #fff; font-weight: 700; text-align: left;
            padding: 1.9mm 2.2mm; font-size: 7.4pt; letter-spacing: .01em; }}
tbody td {{ padding: 1.6mm 2.3mm; border-bottom: .22mm solid {LINE}; vertical-align: top; }}
tbody tr:nth-child(even) td {{ background: #F8FAFD; }}
tbody tr.total td {{ background: {BLUE_XL}; font-weight: 700; color: {NAVY}; }}
td .cn, th .cn {{ display: block; font-size: 6.9pt; color: {GREY}; font-weight: 400; margin-top: .35mm; }}
thead th .cn {{ color: #D6E3F3; }}
td.num, th.num {{ text-align: center; white-space: nowrap; }}
td.phase {{ color: {BLUE}; font-weight: 700; white-space: nowrap; }}

/* ── 条形图 ─────────────────────────────────────────────────────────── */
.bar-row {{ display: grid; grid-template-columns: 52mm 1fr 15mm; align-items: center;
           gap: 2.4mm; margin-bottom: 2.1mm; }}
.bar-row .name {{ font-size: 7.5pt; color: {INK}; line-height: 1.3; }}
.bar-row .name .cn {{ display: block; font-size: 6.9pt; color: {GREY}; }}
.bar-row.compact {{ grid-template-columns: 34mm 1fr 16mm; gap: 2mm; }}
.bar-row.compact .name {{ font-size: 7.1pt; }}
.track {{ height: 4.1mm; background: #EDF1F7; border-radius: 2.05mm; overflow: hidden; }}
.fill {{ height: 100%; background: {BLUE}; border-radius: 2.05mm; }}
.fill.light {{ background: {BLUE_L}; }}
.fill.gold {{ background: {GOLD}; }}
.bar-row .val {{ font-size: 7.3pt; color: {BLUE}; font-weight: 700; text-align: right; white-space: nowrap; }}

/* ── 要点块 ───────────────────────────────────────────────────── */
.chips {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 3mm; margin: 1mm 0 3.6mm; }}
.chip {{ background: {PANEL}; border: .22mm solid {LINE}; border-top: .9mm solid {BLUE};
  border-radius: 1.6mm; padding: 2.8mm 3mm; }}
.chip .t {{ font-size: 8.2pt; font-weight: 700; color: {NAVY}; line-height: 1.3; }}
.chip .d {{ margin-top: 1mm; font-size: 7.3pt; line-height: 1.45; color: {GREY}; }}
.chip .d .cn {{ display: block; font-size: 7.1pt; color: {INK}; margin-top: .6mm; line-height: 1.5; }}
.chips.three {{ grid-template-columns: repeat(3, 1fr); }}

/* ── 要点列表 ───────────────────────────────────────────────────── */
ul.bullets {{ margin: 0 0 3mm; padding-left: 4.2mm; }}
ul.bullets li {{ font-size: 8.7pt; line-height: 1.55; color: {GREY}; margin-bottom: 1.8mm; }}
ul.bullets li::marker {{ color: {BLUE}; }}
ul.bullets li b {{ color: {NAVY}; }}
ul.bullets li .cn {{ display: block; font-size: 8.25pt; line-height: 1.62; color: {INK}; margin-top: .5mm; }}

/* ── 提示框 ─────────────────────────────────────────────────────────── */
.note {{ border-left: 1mm solid {GOLD}; background: #FBF7EC; padding: 3mm 3.8mm;
        border-radius: 0 1.6mm 1.6mm 0; }}
.note .t {{ font-size: 7.8pt; color: {INK}; font-weight: 700; }}
.note .en {{ font-size: 7.5pt; color: {GREY}; }}
.note .cn {{ font-size: 7.4pt; color: {INK}; }}
.note.blue {{ border-left-color: {BLUE}; background: {BLUE_XL}; }}
.note.red {{ border-left-color: #B03A2E; background: #FBF0EE; }}

/* ── 封面 ───────────────────────────────────────────────────────────── */
.cover {{ background: {NAVY}; color: #fff; }}
.cover .left {{ position: absolute; left: 0; top: 0; width: 122mm; height: 297mm;
               padding: 20mm 14mm 14mm 16mm; display: flex; flex-direction: column;
               background:
                 radial-gradient(circle at 96% 8%, rgba(200,150,62,.16) 0 26mm, transparent 26.4mm),
                 radial-gradient(circle at 100% 100%, rgba(30,95,168,.30) 0 52mm, transparent 52.4mm),
                 linear-gradient(160deg, #10294F 0%, {NAVY} 62%, #0A1A33 100%); }}
.cover .left:after {{ content: ""; position: absolute; inset: 0;
                     background-image: linear-gradient(rgba(255,255,255,.045) .2mm, transparent .2mm),
                                       linear-gradient(90deg, rgba(255,255,255,.045) .2mm, transparent .2mm);
                     background-size: 10mm 10mm; opacity: .5; pointer-events: none; }}
.cover .pill {{ position: relative; z-index: 1; display: inline-flex; align-items: center; gap: 2mm;
               border: .25mm solid rgba(255,255,255,.28); border-radius: 4mm;
               padding: 1.5mm 3.4mm; font-size: 6.2pt; letter-spacing: .12em;
               color: #E9EFF8; text-transform: uppercase; align-self: flex-start; }}
.cover .pill i {{ width: 1.7mm; height: 1.7mm; border-radius: 50%; background: {GOLD_L};
                 display: inline-block; }}
.cover .title {{ position: relative; z-index: 1; margin-top: 30mm; font-size: 34pt;
                line-height: 1.02; font-weight: 700; letter-spacing: -.02em; color: #fff; }}
.cover .title em {{ font-style: normal; color: {GOLD_L}; }}
.cover .sub {{ position: relative; z-index: 1; margin-top: 5.4mm; font-size: 9.2pt;
              line-height: 1.6; color: #D9E3F1; max-width: 88mm; }}
.cover .sub .cn {{ display:block; color: #B9C8DC; font-size: 8.2pt; margin-top: 1.2mm; }}
.cover .gold {{ position: relative; z-index: 1; width: 23mm; height: 1.1mm; background: {GOLD};
               margin: 6.4mm 0 6.2mm; }}
.cover .meta {{ position: relative; z-index: 1; display: grid; grid-template-columns: 1fr 1fr;
               gap: 4.2mm 6mm; border-top: .22mm solid rgba(255,255,255,.18);
               padding-top: 4.4mm; }}
.cover .meta .k {{ font-size: 5.9pt; letter-spacing: .17em; color: #93A8C4; text-transform: uppercase; }}
.cover .meta .v {{ margin-top: 1.1mm; font-size: 8.3pt; color: #fff; line-height: 1.38; }}
.cover .meta .v .cn {{ display:block; color: #B9C8DC; font-size: 7.4pt; margin-top:.5mm; line-height:1.35; }}
.cover .brand {{ position: relative; z-index: 1; margin-top: auto; display: flex;
                align-items: center; gap: 3mm; }}
.cover .addr {{ position: relative; z-index: 1; margin-top: 3.2mm; font-size: 6.4pt;
               color: #93A8C4; line-height: 1.5; }}
.cover .right {{ position: absolute; right: 0; top: 0; width: 88mm; height: 297mm; overflow: hidden;
                background: #0A1A33; }}
.cover .right .shot {{ position: relative; width: 88mm; height: 144mm; overflow: hidden; }}
.cover .right .shot img {{ width: 100%; height: 100%; object-fit: cover; filter: grayscale(.92) contrast(1.04) brightness(.92); }}
.cover .right .shot:after {{ content: ""; position: absolute; inset: 0;
                            background: linear-gradient(180deg, rgba(14,34,66,.30), rgba(14,34,66,.05) 40%, rgba(14,34,66,.55)); }}
.cover .right .seam {{ height: .5mm; background: linear-gradient(90deg, {GOLD}, {GOLD_L}, {GOLD}); }}
.cover .right .cap {{ position: absolute; left: 0; right: 0; bottom: 0; padding: 7mm 6mm 6mm;
                     background: linear-gradient(0deg, rgba(8,20,40,.96), rgba(8,20,40,.72) 55%, transparent);
                     color: #fff; z-index: 3; }}
.cover .right .cap .t {{ font-size: 7.2pt; font-weight: 700; letter-spacing: .02em; }}
.cover .right .cap .cn {{ font-size: 6.8pt; color: #C6D4E6; margin-top: .8mm; line-height: 1.45; }}
.cover .right .tag {{ position: absolute; top: 7mm; right: 6mm; z-index: 3; font-size: 5.7pt;
                     letter-spacing: .16em; color: #fff; background: rgba(14,34,66,.55);
                     border: .22mm solid rgba(255,255,255,.35); padding: 1.2mm 2.4mm;
                     border-radius: 3mm; }}

/* ── 封面（无插图 · 官方 logo） ─────────────────────────────────── */
.cover-full {{ position: absolute; inset: 0; overflow: hidden; color: #fff;
  background:
    radial-gradient(circle at 88% 8%, rgba(200,150,62,.16) 0 34mm, transparent 34.4mm),
    radial-gradient(circle at 2% 100%, rgba(30,95,168,.38) 0 62mm, transparent 62.4mm),
    linear-gradient(160deg, #122C55 0%, {NAVY} 58%, #08162C 100%); }}
.cover-full:before {{ content: ""; position: absolute; inset: 0;
  background-image: linear-gradient(rgba(255,255,255,.045) .2mm, transparent .2mm),
                    linear-gradient(90deg, rgba(255,255,255,.045) .2mm, transparent .2mm);
  background-size: 10mm 10mm; opacity: .55; }}
.cover-full .frame {{ position: absolute; inset: 8mm; border: .18mm solid rgba(200,150,62,.42); }}
.cover-full .top {{ position: absolute; left: 18mm; right: 18mm; top: 16mm;
  display: flex; justify-content: space-between; align-items: flex-start; }}
.cover-full .logo {{ width: 55mm; display: block; }}
.cover-full .brand-cn {{ margin-top: 2.2mm; padding-top: 1.8mm; border-top: .35mm solid {GOLD};
  font-size: 7.3pt; letter-spacing: .14em; color: #D9E3F1; }}
.cover-full .pill {{ display: inline-flex; align-items: center; gap: 2mm; margin-top: 1.6mm;
  border: .25mm solid rgba(255,255,255,.28); border-radius: 4mm; padding: 1.5mm 3.4mm;
  font-size: 6.1pt; letter-spacing: .12em; color: #E9EFF8; text-transform: uppercase; }}
.cover-full .pill i {{ width: 1.7mm; height: 1.7mm; border-radius: 50%; background: {GOLD_L}; display: inline-block; }}
.cover-full .main {{ position: absolute; left: 18mm; right: 18mm; top: 92mm; }}
.cover-full .title {{ font-size: 39pt; line-height: 1.02; font-weight: 700; letter-spacing: -.02em; color: #fff; }}
.cover-full .title em {{ font-style: normal; color: {GOLD_L}; }}
.cover-full .sub {{ margin-top: 6mm; font-size: 9.4pt; line-height: 1.6; color: #D9E3F1; max-width: 125mm; }}
.cover-full .sub .cn {{ display: block; color: #B9C8DC; font-size: 8.4pt; margin-top: 1.4mm; }}
.cover-full .gold {{ width: 24mm; height: 1.1mm; background: {GOLD}; margin: 7mm 0 0; }}
.cover-full .note {{ margin-top: 12mm; max-width: 128mm; padding: 0 0 0 4mm;
  background: transparent; border: 0; border-left: .7mm solid rgba(200,150,62,.65);
  border-radius: 0; font-size: 8.2pt; line-height: 1.6; color: #A9BCD4; }}
.cover-full .note .cn {{ display: block; margin-top: 1.2mm; font-size: 7.8pt; color: #8FA6C2; }}
.cover-full .meta4 {{ position: absolute; left: 18mm; right: 18mm; bottom: 38mm;
  display: grid; grid-template-columns: 1.05fr 1.5fr .95fr 1.25fr; gap: 6mm;
  border-top: .22mm solid rgba(255,255,255,.18); padding-top: 4.6mm; }}
.cover-full .meta4 .k {{ font-size: 5.9pt; letter-spacing: .17em; color: #93A8C4; text-transform: uppercase; }}
.cover-full .meta4 .v {{ margin-top: 1.2mm; font-size: 8.4pt; color: #fff; line-height: 1.4; }}
.cover-full .meta4 .v .cn {{ display: block; color: #B9C8DC; font-size: 7.3pt; margin-top: .4mm; line-height: 1.35; }}
.cover-full .bottom {{ position: absolute; left: 18mm; right: 18mm; bottom: 14mm;
  display: flex; justify-content: space-between; align-items: flex-end;
  font-size: 6.3pt; color: #93A8C4; line-height: 1.55; }}
.cover-full .bottom .r {{ text-align: right; letter-spacing: .12em; }}

/* ── 页脚 ───────────────────────────────────────────────────────────── */
.foot {{ position: absolute; left: {PAD_X}mm; right: {PAD_X}mm; bottom: 5mm;
        display: flex; align-items: center; justify-content: space-between;
        border-top: .22mm solid {LINE}; padding-top: 1.7mm; font-size: 6.3pt; color: {GREY_L};
        letter-spacing: .14em; }}
.foot .l {{ display: flex; align-items: center; gap: 2mm; }}
.flogo {{ height: 4.1mm; width: auto; display: block; }}
.mark {{ width: 4.4mm; height: 4.4mm; border-radius: 1mm; display: inline-flex;
        align-items: center; justify-content: center; font-weight: 700; font-size: 8pt;
        color: #fff; background: linear-gradient(145deg, #2A6BB0, {NAVY}); }}

/* ── 组件补充 ───────────────────────────────────────────────────────── */
.pill-tag {{ display: inline-block; border-radius: 3mm; padding: .9mm 2.4mm; font-size: 6.4pt;
            font-weight: 700; background: {BLUE_XL}; color: {BLUE}; }}
.two-col {{ column-count: 2; column-gap: 8mm; }}
.toc-row {{ display: grid; grid-template-columns: 10mm 1fr 12mm; align-items: baseline;
           padding: 2.55mm 0; border-bottom: .22mm solid {LINE}; }}
.toc-row .n {{ font-size: 8.2pt; font-weight: 700; color: {BLUE}; }}
.toc-row .tt {{ font-size: 8.9pt; color: {INK}; }}
.toc-row .tt .en {{ font-size: 7.5pt; color: {GREY}; margin-left: 1.4mm; }}
.toc-row .pg {{ text-align: right; font-size: 8pt; color: {BLUE}; font-weight: 700; }}
.toc-row .tt .cn {{ font-size: 7.4pt; color: {GREY}; margin-top: .3mm; }}

/* 低密度页：内容少时整体放大一档，避免半页空白 */
.roomy p {{ margin-bottom: 3.1mm; }}
.roomy .small {{ font-size: 8.7pt; line-height: 1.58; }}
.roomy .card {{ padding: 4.6mm 4.6mm; }}
.roomy .card h3 {{ font-size: 10.2pt; }}
.roomy .note {{ padding: 3.4mm 4mm; }}
.roomy table {{ font-size: 8.3pt; }}
.roomy tbody td {{ padding: 2.6mm 2.4mm; }}
.roomy .h1 {{ font-size: 18pt; }}

/* 高密度页：步骤表 + 两张卡 + 两条注记时的收紧档（不改字号阶梯，只压行高与留白） */
.tight p {{ margin-bottom: 2.2mm; }}
.tight table {{ font-size: 7.35pt; line-height: 1.38; }}
.tight thead th {{ padding: 1.5mm 2mm; font-size: 7.15pt; }}
.tight tbody td {{ padding: 1.15mm 2mm; }}
.tight .card {{ padding: 3.2mm 3.6mm; }}
.tight .note {{ padding: 2.4mm 3.2mm; }}
.tight .note .en {{ font-size: 7.2pt; line-height: 1.42; }}
.tight .note .cn {{ font-size: 7.1pt; line-height: 1.5; }}
"""


def esc(s: str) -> str:
    return _html.escape(s, quote=False)


def page(inner: str, num: int | None = None, total: int = 17, cover: bool = False,
         cls: str = "", footer_text: str = "JFC SERVICE PORTFOLIO") -> str:
    foot = ""
    if not cover:
        foot = (f'<div class="foot"><div class="l"><span class="mark">J</span>'
                f'<span>{footer_text}</span></div>'
                f'<div>{num:02d}</div></div>')
    return f'<section class="page {cls}">{inner}{foot}</section>'


def head(num: str | int, eyebrow: str, en: str, cn: str = "",
         cn_block: bool = False) -> str:
    cn_html = ""
    if cn:
        cn_html = (f'<span class="cn block">{esc(cn)}</span>' if cn_block
                   else f'<span class="cn">{esc(cn)}</span>')
    return (f'<div class="head"><div class="secnum">{num}</div>'
            f'<div class="head-copy"><div class="eyebrow">{esc(eyebrow)}</div>'
            f'<div class="h1">{esc(en)}{cn_html}</div></div></div>'
            f'<div class="rule"></div>')


def kpi(value: str, en: str, cn: str, unit: str = "") -> str:
    u = f"<small>{esc(unit)}</small>" if unit else ""
    return (f'<div class="kpi"><div class="v">{esc(value)}{u}</div>'
            f'<div class="l">{esc(en)}<span class="cn">{esc(cn)}</span></div></div>')


def bar_row(name_en: str, name_cn: str, pct: float, val: str, light: bool = False,
            gold: bool = False, compact: bool = False, color: str | None = None,
            val_w: str | None = None) -> str:
    cls = "fill light" if light else ("fill gold" if gold else "fill")
    w = max(0.0, min(100.0, pct))
    row_cls = 'bar-row compact' if compact else 'bar-row'
    style = f' style="width:{w:.1f}%;background:{color}"' if color else f' style="width:{w:.1f}%"'
    row_style = f' style="grid-template-columns:34mm 1fr {val_w}"' if val_w else ""
    return (f'<div class="{row_cls}"{row_style}><div class="name">{esc(name_en)}'
            f'<span class="cn">{esc(name_cn)}</span></div>'
            f'<div class="track"><div class="{cls}"{style}></div></div>'
            f'<div class="val">{esc(val)}</div></div>')


def table(headers: list[tuple[str, str]], rows: list[list[str]], widths: list[str] | None = None,
          phase_col: int | None = None, total_row: bool = False,
          num_cols: tuple[int, ...] = ()) -> str:
    cols = ""
    if widths:
        cols = "<colgroup>" + "".join(f'<col style="width:{w}">' for w in widths) + "</colgroup>"
    th = ""
    for i, (en, cn) in enumerate(headers):
        klass = "num" if i in num_cols else ""
        cn_html = f'<span class="cn">{esc(cn)}</span>' if cn else ""
        th += f'<th class="{klass}">{esc(en)}{cn_html}</th>'
    body = ""
    for r_i, row in enumerate(rows):
        tr_cls = ' class="total"' if total_row and r_i == len(rows) - 1 else ""
        body += f"<tr{tr_cls}>"
        for c_i, cell in enumerate(row):
            if isinstance(cell, tuple):
                en, cn = cell
                content = esc(en) + (f'<span class="cn">{esc(cn)}</span>' if cn else "")
            else:
                content = cell
            klass = []
            if c_i in num_cols:
                klass.append("num")
            if phase_col is not None and c_i == phase_col:
                klass.append("phase")
            body += f'<td class="{" ".join(klass)}">{content}</td>'
        body += "</tr>"
    return f'<table>{cols}<thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>'


def note(title_en: str, en: str, cn: str, tone: str = "") -> str:
    return (f'<div class="note {tone}"><div class="t">{esc(title_en)}</div>'
            f'<div class="en">{esc(en)}</div><div class="cn">{esc(cn)}</div></div>')


def donut(segments: list[tuple[float, str]], label: str, sub: str,
          size_mm: float = 32.0) -> str:
    """多段环图 / 饼图（矢量·可回读）。segments = [(百分比, 颜色), …]，合计 100。"""
    r, c = 20.0, 25.0
    circ = 2 * 3.14159265 * r
    parts = ""
    acc = 0.0
    for pct, color in segments:
        dash = circ * pct / 100.0
        gap = circ - dash
        parts += (f'<circle cx="{c}" cy="{c}" r="{r}" fill="none" stroke="{color}" stroke-width="9" '
                  f'stroke-dasharray="{dash:.2f} {gap:.2f}" stroke-dashoffset="{-acc / 100 * circ:.2f}" '
                  f'transform="rotate(-90 {c} {c})"/>')
        acc += pct
    # class="jfc-ring"：jfc_standards 的 R8 闸门按此识别环图（环图是饼图同族）
    return f'''<div class="jfc-ring" style="display:inline-block;line-height:0">
<svg viewBox="0 0 50 50" width="{size_mm}mm" height="{size_mm}mm">
  <circle cx="{c}" cy="{c}" r="{r}" fill="none" stroke="#EDF1F7" stroke-width="9"/>
  {parts}
  <text x="{c}" y="{c - 0.6}" text-anchor="middle" font-size="8" font-weight="700"
        fill="{NAVY}" font-family="Helvetica Neue, Arial">{esc(label)}</text>
  <text x="{c}" y="{c + 4}" text-anchor="middle" font-size="3" fill="{GREY}"
        font-family="Helvetica Neue, Arial">{esc(sub)}</text>
</svg></div>'''


def columns(rows: list[tuple[str, str, float, str]], max_v: float,
            height_mm: float = 34.0, unit: str = "") -> str:
    """柱状图：rows = [(英文标签, 中文标签, 值, 颜色)]；柱高按 max_v 归一。"""
    cells = ""
    for en, cn, v, color in rows:
        h = max(0.0, min(100.0, v / max_v * 100)) if max_v else 0
        cells += (
            f'<div style="flex:1 1 0;display:flex;flex-direction:column;justify-content:flex-end;'
            f'align-items:center;gap:0">'
            f'<div style="font-size:8pt;font-weight:700;color:{color};margin-bottom:1mm">{esc(_fmtnum(v))}{esc(unit)}</div>'
            f'<div style="width:58%;height:{height_mm * h / 100:.1f}mm;background:{color};'
            f'border-radius:1mm 1mm 0 0"></div>'
            f'<div style="width:100%;text-align:center;font-size:6.6pt;color:{INK};line-height:1.3;'
            f'margin-top:1.4mm;padding-top:1mm;border-top:.2mm solid {LINE}">{esc(en)}'
            f'<span style="display:block;color:{GREY};font-size:6.3pt">{esc(cn)}</span></div>'
            f'</div>'
        )
    return (f'<div style="display:flex;align-items:flex-end;gap:3mm;height:{height_mm + 16}mm">'
            f'{cells}</div>')


def range_bar(name_en: str, name_cn: str, lo: float, hi: float, max_v: float,
              unit: str = "", color: str = BLUE) -> str:
    """区间条形：在统一量程上画出 下限—上限 的一段（价表区间用）。"""
    left = max(0.0, min(100.0, lo / max_v * 100))
    width = max(0.6, min(100.0 - left, (hi - lo) / max_v * 100))
    return (
        f'<div style="display:grid;grid-template-columns:44mm 1fr 26mm;gap:2.4mm;'
        f'align-items:center;margin-bottom:1.7mm">'
        f'<div style="font-size:7.3pt;color:{INK};line-height:1.28">{esc(name_en)}'
        f'<span style="display:block;font-size:6.7pt;color:{GREY}">{esc(name_cn)}</span></div>'
        f'<div style="height:3.6mm;background:#EDF1F7;border-radius:1.8mm;position:relative">'
        f'<div style="position:absolute;left:{left:.1f}%;width:{width:.1f}%;top:0;bottom:0;'
        f'background:{color};border-radius:1.8mm"></div></div>'
        f'<div style="font-size:7pt;color:{INK};font-weight:700;text-align:right;white-space:nowrap">'
        f'{esc(_fmtnum(lo))}–{esc(_fmtnum(hi))}{esc(unit)}</div>'
        f'</div>'
    )


def _fmtnum(v: float) -> str:
    return f"{v:g}"


def ring(pct: float, label: str, sub: str) -> str:
    """SVG 环图（矢量、无渐变，打印稳定）"""
    r, c = 20.0, 25.0
    circ = 2 * 3.14159265 * r
    dash = circ * pct / 100.0
    return f'''<svg viewBox="0 0 50 50" width="30mm" height="30mm">
  <circle cx="{c}" cy="{c}" r="{r}" fill="none" stroke="#E6EDF6" stroke-width="7"/>
  <circle cx="{c}" cy="{c}" r="{r}" fill="none" stroke="{BLUE}" stroke-width="7"
          stroke-dasharray="{dash:.2f} {circ - dash:.2f}" stroke-linecap="butt"
          transform="rotate(-90 {c} {c})"/>
  <text x="{c}" y="{c - 1}" text-anchor="middle" font-size="9" font-weight="700"
        fill="{BLUE}" font-family="Helvetica Neue, Arial">{esc(label)}</text>
  <text x="{c}" y="{c + 4.2}" text-anchor="middle" font-size="3.1" fill="{GREY}"
        font-family="Helvetica Neue, Arial">{esc(sub)}</text>
</svg>'''


def render(html: str, pdf_path: Path, png_dir: Path | None = None,
           html_path: Path | None = None) -> Path:
    """HTML → A4 PDF（Playwright/Chromium）；可选逐页 PNG 预览。"""
    from playwright.sync_api import sync_playwright
    pdf_path = Path(pdf_path)
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1240, "height": 1754})
        if html_path:
            pg.goto(Path(html_path).resolve().as_uri(), wait_until="load")
        else:
            pg.set_content(html, wait_until="load")
        pg.emulate_media(media="print")
        pg.pdf(path=str(pdf_path), format="A4", print_background=True,
               margin={"top": "0", "bottom": "0", "left": "0", "right": "0"},
               prefer_css_page_size=True)
        if png_dir:
            png_dir = Path(png_dir)
            png_dir.mkdir(parents=True, exist_ok=True)
            n = pg.locator("section.page").count()
            for i in range(n):
                pg.locator("section.page").nth(i).screenshot(
                    path=str(png_dir / f"p{i+1:02d}.png"))
        b.close()
    return pdf_path


def standalone_html(body: str) -> str:
    return (f"<!DOCTYPE html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
            f"<title>JFC Service Portfolio</title><style>{CSS}</style></head>"
            f"<body>{body}</body></html>")
