# -*- coding: utf-8 -*-
"""JFC 支柱三 3.1–3.5 · 演示版（16 页，16:9）。

内容精简自《JFC 支柱三 3.1–3.5 双例手册 v1.2》（A4 17 页）；版式只借
《JFC CSCV Service Deck v2（现场档案版）》的页型骨架，配色另起一套
（梅紫 / 莓红 / 石墨，冷调石白纸面，全篇无绿色）。

    python3 build.py            # 产出 ../deliverables/JFC_支柱三_3.1-3.5_演示版.pptx
"""
import os
import sys

from lxml import etree

from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import content as T  # noqa: E402
import jfc_charts as C  # noqa: E402
import jfc_deck as D  # noqa: E402
from jfc_deck import (BERRY, BERRY_D, BERRY_L, CARD, INK, INK_BG, INK_SOFT, LINE,  # noqa: E402
                      MARGIN, MUTED, PAPER, PLUM, PLUM_D, PLUM_L, PLUM_PALE,
                      SAND, SLATE, SLATE_D, SLATE_L, SLATE_PALE, WHITE, W, H,
                      badge, card, chip, eyebrow, footer, grad_rect, h1,
                      hline, kpi, mix, note, pair, photo, rect, shade, single,
                      textbox, tint, vline)

HERE = os.path.dirname(os.path.abspath(__file__))
PH = os.path.join(HERE, "..", "assets", "photos")
OUT = os.path.join(HERE, "..", "deliverables", "JFC_支柱三_3.1-3.5_演示版.pptx")

TOTAL = 16
HUE = {"PLUM": PLUM, "BERRY": BERRY, "SLATE": SLATE}
DEEP = {"PLUM": PLUM_D, "BERRY": BERRY_D, "SLATE": SLATE_D}

SECTIONS = {
    1: ("cover", "封面"),
    2: ("how to use", "怎么用"),
    3: ("five services", "五项服务"),
    4: ("worked cases", "3.1 双例"),
    5: ("method", "3.1 办法"),
    6: ("worked cases", "3.2 双例"),
    7: ("method", "3.2 办法"),
    8: ("worked cases", "3.3 双例"),
    9: ("method", "3.3 办法"),
    10: ("worked cases", "3.4 双例"),
    11: ("method", "3.4 办法"),
    12: ("worked cases", "3.5 双例"),
    13: ("method", "3.5 办法"),
    14: ("data view", "组合与阶段构成"),
    15: ("data view", "价格带与周期"),
    16: ("next steps", "组合与下一步"),
}

ALPHA = "{http://schemas.openxmlformats.org/drawingml/2006/main}alpha"


def veil(slide, x, y, w, h, color, alpha=0.72):
    sh = rect(slide, x, y, w, h, fill=color)
    srgb = sh._element.spPr.solidFill.find(
        "{http://schemas.openxmlformats.org/drawingml/2006/main}srgbClr")
    a = etree.SubElement(srgb, ALPHA)
    a.set("val", str(int(alpha * 100000)))
    return sh


def color_strip(s, y, h=0.075):
    for i, c in enumerate((PLUM, BERRY, SLATE, PLUM_L)):
        rect(s, i * W / 4, y, W / 4, h, fill=c)


# ------------------------------------------------------------------ 01 封面
def slide_cover(prs):
    s = D.add_slide(prs, INK_BG)
    p = os.path.join(PH, "cover.jpg")
    if os.path.exists(p):
        photo(s, p, 0, 0, W, H, desat=0.58, fx=0.56, fy=0.40)
        veil(s, 0, 0, W, H, INK_BG, 0.34)
        grad_rect(s, 0, 0, W * 0.74, H, PLUM_D, PLUM_D, angle=0, a1=0.80, a2=0.04)
    s.shapes.add_picture(D.LOGO_WHITE, Inches(MARGIN), Inches(0.50), height=Inches(0.52))
    tf = textbox(s, W - MARGIN - 4.2, 0.54, 4.2, 0.7)
    single(tf, "PILLAR 3 · SERVICES 3.1–3.5 · 支柱三", first=True, size=8.4,
           color=WHITE, spc=200, bold=True, align=PP_ALIGN.RIGHT)
    single(tf, "WORKED EXAMPLES · 双例手册 · 演示版", size=8.4,
           color=RGBColor(0xA9, 0x9C, 0xB8), spc=160, align=PP_ALIGN.RIGHT)

    tf = textbox(s, MARGIN, 1.66, 8.6, 0.36)
    single(tf, "广州玄墨商业咨询有限公司 · JAZZFRONT CONSULTING", first=True,
           size=9.4, color=PLUM_L, spc=120)

    tf = textbox(s, MARGIN - 0.04, 2.10, 9.8, 1.5)
    single(tf, T.TITLE_CN, first=True, size=60, color=WHITE, bold=True,
           spc=40, line=1.02)
    tf2 = textbox(s, MARGIN, 3.24, 9.6, 0.5)
    single(tf2, T.TITLE_EN, first=True, size=20, color=PLUM_L)

    hline(s, MARGIN, 3.94, 1.5, BERRY, 2.4)
    hline(s, MARGIN + 1.62, 3.94, 0.5, WHITE, 2.4)

    tf = textbox(s, MARGIN, 4.20, 8.4, 1.0)
    single(tf, "同一项服务卖两次：中小企业买能用的工具，大企业买能重复的标准。",
           first=True, size=17.5, color=WHITE, line=1.28, space_after=6)
    single(tf, "The same service, sold twice — tools for an SME, a repeatable standard "
               "for a large enterprise.", size=10.5,
           color=RGBColor(0xC9, 0xC1, 0xD2), line=1.3)

    color_strip(s, H - 0.075)
    meta = [("范围 · SCOPE", "3.1 – 3.5 · 五项服务 · 十个案例"),
            ("来源 · SOURCE", "双例手册 v1.2 · A4 17 页 → 演示 16 页"),
            ("日期 · DATE", "2026 年 12 月 8 日 · VERSION 1.0"),
            ("联系 · CONTACT", f"{T.EMAIL} · {T.PHONE}")]
    for i, (k, v) in enumerate(meta):
        x = MARGIN + i * 3.04
        tf = textbox(s, x, 5.72, 2.98, 0.62)
        single(tf, k, first=True, size=7.6, color=PLUM_L, spc=180)
        single(tf, v, size=7.6, color=RGBColor(0xD5, 0xCF, 0xDA), line=1.25)
    return s


# ------------------------------------------------------------------ 02 怎么用
def slide_howto(prs):
    s = D.add_slide(prs)
    eyebrow(s, "00", "How to Use", "怎么用", color=PLUM)
    h1(s, "同一项服务，卖两次", "The same service, sold twice")
    tf = textbox(s, MARGIN, 1.80, 11.4, 0.46)
    single(tf, "中小企业买「下周一就能用的工具」，大企业买「离开我们也能重复的标准」。",
           first=True, size=12.4, color=INK_SOFT, space_after=2)
    single(tf, "An SME buys a working tool; a large enterprise buys a standard it can repeat "
               "without us.", size=8.8, color=MUTED)

    # 左：两类买方对照
    x, y, w = MARGIN, 2.52, 7.55
    card(s, x, y, w, 3.34, fill=CARD)
    rect(s, x, y, w, 0.055, fill=PLUM)
    cols = [(x + 0.28, 2.30), (x + 2.66, 1.42), (x + 4.26, 2.96)]
    heads = [("维度 · Dimension", INK_SOFT), ("中小企业 · SME 20–200", PLUM),
             ("大企业 · Large 500+", BERRY)]
    for (hx, hw), (txt, col), i in zip(cols, heads, range(3)):
        tf = textbox(s, hx, y + 0.24, hw, 0.3)
        single(tf, txt, first=True, size=8.0, color=col, bold=True,
               spc=40 if i else 20)
    hline(s, x + 0.24, y + 0.62, w - 0.48, LINE, 0.75)
    for r, (label, sme, ent) in enumerate(T.BUYER_ROWS):
        ry = y + 0.76 + r * 0.64
        if r:
            hline(s, x + 0.24, ry - 0.08, w - 0.48, LINE, 0.5)
        tf = textbox(s, x + 0.28, ry + 0.02, 2.28, 0.5)
        single(tf, label, first=True, size=8.4, color=INK_SOFT)
        tf = textbox(s, x + 2.66, ry, 1.48, 0.5)
        single(tf, sme, first=True, size=10.6, color=PLUM_D, bold=True, line=1.15)
        tf = textbox(s, x + 4.26, ry, 3.02, 0.5)
        single(tf, ent, first=True, size=10.6, color=BERRY_D, bold=True, line=1.15)

    # 右：五项服务共用的形状
    x2, y2, w2 = 8.52, 2.52, 4.03
    card(s, x2, y2, w2, 3.34, fill=tint(PLUM, 0.06))
    tf = textbox(s, x2 + 0.26, y2 + 0.22, w2 - 0.5, 0.44)
    single(tf, "五项服务共用的形状", first=True, size=10.0, color=INK, bold=True)
    single(tf, "The shape all five services share", size=7.6, color=MUTED)
    for i, (num, cn, en) in enumerate(T.FIVE_STEPS):
        yy = y2 + 0.78 + i * 0.48
        tf = textbox(s, x2 + 0.26, yy, 0.5, 0.3)
        single(tf, num, first=True, size=8.6, color=PLUM, bold=True, spc=60)
        tf = textbox(s, x2 + 0.78, yy - 0.01, 1.5, 0.32)
        single(tf, cn, first=True, size=11.4, color=INK, bold=True)
        tf = textbox(s, x2 + 2.24, yy + 0.03, 1.6, 0.3)
        single(tf, en, first=True, size=7.8, color=MUTED)
    tf = textbox(s, x2 + 0.26, y2 + 3.02, w2 - 0.5, 0.3)
    single(tf, "交付物与证明不同，步骤相同。", first=True, size=7.4, color=MUTED)

    note(s, "价格口径：一线城市（T1）3–6 个月合同的月费区间；单次工作坊上浮 20%–35%；"
            "同一类别三项及以上享 10%–15% 折扣。案例中的金额只表示落在价表哪一档，不是报价。",
         "Bands only: Tier 1 monthly bands under a 3–6 month contract; single workshops "
         "+20%–35%; three or more items from one category −10%–15%.", y=6.06)
    footer(s, *SECTIONS[2], 2, TOTAL)
    return s


# ------------------------------------------------------------------ 03 章节页
def slide_divider(prs):
    s = D.add_slide(prs, INK_BG)
    p = os.path.join(PH, "divider1.jpg")
    if os.path.exists(p):
        photo(s, p, 7.42, 0, W - 7.42, H, desat=0.50, fx=0.44)
        veil(s, 7.42, 0, W - 7.42, H, INK_BG, 0.40)
        grad_rect(s, 6.90, 0, 1.7, H, INK_BG, INK_BG, angle=0, a1=1.0, a2=0.0)

    chip(s, MARGIN, 1.34, BERRY, w=0.16, h=0.36)
    tf = textbox(s, MARGIN + 0.28, 1.28, 6.0, 0.34)
    single(tf, "PILLAR 3 · 支柱三", first=True, size=9, color=PLUM_L, spc=240, bold=True)

    tf = textbox(s, MARGIN - 0.04, 1.70, 6.4, 1.5)
    single(tf, "五项服务", first=True, size=48, color=WHITE, bold=True, line=1.04)
    single(tf, "十个案例", size=48, color=PLUM_L, bold=True, line=1.04)
    tf = textbox(s, MARGIN, 3.62, 6.2, 0.5)
    single(tf, "Five services, ten worked cases, five methods", first=True,
           size=15, color=WHITE)
    hline(s, MARGIN, 4.16, 1.5, BERRY, 3.0)
    tf = textbox(s, MARGIN, 4.32, 6.1, 0.7)
    single(tf, "每项服务两页：左页两个案例，右页一套办法。", first=True,
           size=12.2, color=RGBColor(0xD9, 0xD2, 0xE0), line=1.3, space_after=3)
    single(tf, "Two pages per service: the two cases, then the method.", size=8.6,
           color=RGBColor(0xA6, 0x9C, 0xB2))

    for i, sv in enumerate(T.SERVICES):
        yy = 4.92 + i * 0.27
        tf = textbox(s, MARGIN, yy, 0.62, 0.24)
        single(tf, sv["no"], first=True, size=8.2, color=PLUM_L, bold=True, spc=60)
        tf = textbox(s, MARGIN + 0.62, yy - 0.015, 5.4, 0.24)
        single(tf, f"{sv['cn']}", first=True, size=9.0, color=RGBColor(0xE6, 0xE1, 0xEA))
        tf = textbox(s, MARGIN + 4.80, yy - 0.005, 1.10, 0.24)
        single(tf, sv["stage"], first=True, size=6.8, color=RGBColor(0xA6, 0x9C, 0xB2),
               align=PP_ALIGN.RIGHT)

    hline(s, MARGIN, 6.36, 5.9, RGBColor(0x3A, 0x2E, 0x46), 0.75)
    tf = textbox(s, MARGIN, 6.44, 6.0, 0.3)
    single(tf, "5 项服务 · 10 个合成示例案例 · 4 项仅 IC · 1 项含 EC 转介",
           first=True, size=8.4, color=RGBColor(0xC5, 0xBC, 0xCD))
    footer(s, *SECTIONS[3], 3, TOTAL, dark=True)
    return s


# ------------------------------------------------------------------ 04 双例页
def slide_cases(prs, sv, page):
    s = D.add_slide(prs)
    hue = HUE[sv["hue"]]
    deep = PLUM_D if sv["hue"] == "PLUM" else BERRY_D if sv["hue"] == "BERRY" else SLATE_D
    eyebrow(s, f"{page:02d}", f"Pillar 3 · Service {sv['no']} · {sv['stage']}", "双例",
            color=hue)
    h1(s, sv["cn"], sv["en"], w=8.0)
    ph = os.path.join(PH, sv["photo"] or "")
    if not sv["photo"]:
        # 图示表达：这一项卖的是减法，用两组数字替代照片
        card(s, 9.02, 0.86, 3.53, 1.52, fill=tint(hue, 0.08))
        tfp = textbox(s, 9.20, 0.98, 3.2, 0.24)
        single(tfp, "同一套服务，卖的是减法", first=True, size=7.4, color=deep, bold=True)
        for i, (a, b, unit) in enumerate([("60", "20", "页"), ("45", "18", "分钟")]):
            yy = 1.30 + i * 0.46
            tfp = textbox(s, 9.20, yy, 0.72, 0.36)
            single(tfp, a, first=True, size=18, color=MUTED, bold=True, align=PP_ALIGN.RIGHT)
            tfp = textbox(s, 9.96, yy + 0.05, 0.4, 0.3)
            single(tfp, "→", first=True, size=12, color=hue, bold=True)
            tfp = textbox(s, 10.32, yy, 0.72, 0.36)
            single(tfp, b, first=True, size=18, color=deep, bold=True)
            tfp = textbox(s, 11.06, yy + 0.08, 1.3, 0.28)
            single(tfp, "页数 · pages" if i == 0 else "时长 · minutes", first=True,
                   size=6.6, color=MUTED)
        tfp = textbox(s, 9.20, 2.16, 3.2, 0.2)
        single(tfp, "3.4 的交付物：一套叙事骨架 + 20 页以内的稿子。", first=True,
               size=6.2, color=MUTED)
    if sv["photo"] and os.path.exists(ph):
        photo(s, ph, 9.02, 0.86, 3.53, 1.52, desat=0.62, fx=0.5)
        veil(s, 9.02, 2.14, 3.53, 0.24, INK_BG, 0.62)
        tfp = textbox(s, 9.16, 2.185, 3.3, 0.18)
        single(tfp, "示意插图 · Illustrative", first=True, size=6.0,
               color=RGBColor(0xD8, 0xD2, 0xDE))
    tf = textbox(s, MARGIN, 1.80, 8.0, 0.44)
    single(tf, sv["claim_cn"], first=True, size=12.4, color=INK_SOFT, space_after=2)
    single(tf, sv["claim_en"], size=8.8, color=MUTED)

    cw, gap = 5.73, 0.31
    y, ch = 2.44, 3.54
    for i, cs in enumerate(sv["cases"]):
        x = MARGIN + i * (cw + gap)
        card(s, x, y, cw, ch, fill=CARD)
        rect(s, x, y, cw, 0.055, fill=hue if i == 0 else deep)
        tf = textbox(s, x + 0.26, y + 0.20, cw - 0.5, 0.24)
        single(tf, cs["tag"], first=True, size=7.4, color=hue if i == 0 else deep,
               bold=True, spc=60)
        tf = textbox(s, x + 0.26, y + 0.46, cw - 0.5, 0.44)
        single(tf, cs["title"], first=True, size=13.4, color=INK, bold=True, line=1.15)
        tf = textbox(s, x + 0.26, y + 0.80, cw - 0.5, 0.24)
        single(tf, cs["title_en"], first=True, size=7.4, color=MUTED)
        hline(s, x + 0.26, y + 1.10, cw - 0.52, LINE, 0.75)
        for r, (label, cn, en) in enumerate(cs["rows"]):
            ry = y + 1.16 + r * 0.585
            tf = textbox(s, x + 0.26, ry, cw - 0.5, 0.2)
            single(tf, label, first=True, size=6.6, color=deep, bold=True, spc=100)
            tf = textbox(s, x + 0.26, ry + 0.185, cw - 0.5, 0.2)
            single(tf, cn, first=True, size=8.4, color=INK_SOFT, line=1.15)
            tf = textbox(s, x + 0.26, ry + 0.395, cw - 0.5, 0.18)
            single(tf, en, first=True, size=6.5, color=MUTED, line=1.1)

    note(s, sv["note_cn"], sv["note_en"], y=6.10, color=INK_SOFT)
    footer(s, *SECTIONS[page], page, TOTAL)
    return s


# ------------------------------------------------------------------ 05 办法页
def slide_method(prs, sv, page):
    s = D.add_slide(prs)
    hue = HUE[sv["hue"]]
    deep = PLUM_D if sv["hue"] == "PLUM" else BERRY_D if sv["hue"] == "BERRY" else SLATE_D
    eyebrow(s, f"{page:02d}", f"Pillar 3 · Service {sv['no']} · Method", "办法", color=hue)
    h1(s, f"{sv['no']} 的交付办法", f"How we deliver {sv['no']}")
    tf = textbox(s, MARGIN, 1.80, 11.6, 0.40)
    single(tf, f"六步一闸门，{sv['cycle']}走完；每一步都可停、可验收。",
           first=True, size=12.2, color=INK_SOFT, space_after=2)
    single(tf, f"Six steps, a gate on each; the cycle we commit to is {sv['cycle']}.",
           size=8.6, color=MUTED)

    n = 6
    sw = (W - 2 * MARGIN - 5 * 0.155) / n
    y, sh_ = 2.42, 2.06
    for i, (num, cn, week, what, gate) in enumerate(sv["steps"]):
        x = MARGIN + i * (sw + 0.155)
        card(s, x, y, sw, sh_, fill=tint(hue, 0.05) if i % 2 == 0 else CARD)
        rect(s, x, y, sw, 0.05, fill=hue)
        tf = textbox(s, x + 0.17, y + 0.16, sw - 0.32, 0.22)
        single(tf, num, first=True, size=8.6, color=hue, bold=True, spc=80)
        tf = textbox(s, x + 0.17, y + 0.42, sw - 0.32, 0.5)
        single(tf, cn, first=True, size=12.4, color=INK, bold=True, line=1.12)
        tf = textbox(s, x + 0.17, y + 0.78, sw - 0.32, 0.2)
        single(tf, week, first=True, size=7.2, color=MUTED)
        tf = textbox(s, x + 0.17, y + 1.02, sw - 0.30, 0.72)
        single(tf, what, first=True, size=7.9, color=INK_SOFT, line=1.18)
        hline(s, x + 0.17, y + 1.74, sw - 0.34, LINE, 0.6)
        tf = textbox(s, x + 0.17, y + 1.80, sw - 0.30, 0.22)
        single(tf, "闸门 · " + gate, first=True, size=6.6, color=deep, bold=True)

    # 角色 / 验收
    ry, rh = 4.66, 1.30
    card(s, MARGIN, ry, 6.10, rh, fill=CARD)
    tf = textbox(s, MARGIN + 0.24, ry + 0.14, 5.6, 0.24)
    single(tf, "角色分工 · Who does what", first=True, size=8.6, color=hue, bold=True, spc=40)
    for i, r in enumerate(sv["roles"]):
        tf = textbox(s, MARGIN + 0.24, ry + 0.44 + i * 0.22, 5.7, 0.22)
        single(tf, "· " + r, first=True, size=7.6, color=INK_SOFT)

    card(s, MARGIN + 6.27, ry, 5.50, rh, fill=CARD)
    tf = textbox(s, MARGIN + 6.51, ry + 0.14, 5.0, 0.24)
    single(tf, "验收线 · How we judge it", first=True, size=8.6, color=deep, bold=True, spc=40)
    for i, c in enumerate(sv["checks"]):
        tf = textbox(s, MARGIN + 6.51, ry + 0.44 + i * 0.22, 5.1, 0.22)
        single(tf, "%02d " % (i + 1) + c, first=True, size=7.6, color=INK_SOFT)

    note(s, "价格带 · " + sv["price_cn"], "Boundary · " + sv["boundary_cn"],
         y=6.10, color=MUTED)
    footer(s, *SECTIONS[page], page, TOTAL)
    return s


# ------------------------------------------------------------------ 14 数据 I
def slide_data1(prs):
    s = D.add_slide(prs)
    eyebrow(s, "14", "Data View", "组合与阶段构成", color=PLUM)
    h1(s, "组合的形状：12 项 IC，1 项 EC", "The shape of the portfolio")
    tf = textbox(s, MARGIN, 1.80, 11.4, 0.44)
    single(tf, "13 项核心服务里 92% 凭营业执照即可交付，只有 3.2 的课堂教学一段要转介持牌伙伴。",
           first=True, size=12.2, color=INK_SOFT, space_after=2)
    single(tf, "92% of the thirteen core services need no school licence; only 3.2 carries "
               "an EC classroom leg.", size=8.6, color=MUTED)

    # 左：环图
    card(s, MARGIN, 2.48, 5.72, 3.42, fill=CARD)
    tf = textbox(s, MARGIN + 0.26, 2.64, 5.0, 0.4)
    single(tf, "13 项服务的阶段构成", first=True, size=10.4, color=INK, bold=True)
    single(tf, "Phase mix · 12 IC / 1 EC", size=7.8, color=MUTED)
    C.doughnut(s, MARGIN + 0.16, 3.06, 3.05, 2.62,
               ["IC 咨询 · Consulting", "EC 教学 · Education"], [12, 1],
               [PLUM, BERRY], hole=58, label_fmt='0%', label_size=10,
               legend=False)
    tx = MARGIN + 3.30
    for i, (k, en, cn) in enumerate([("12", "ICs only · no school licence", "仅 IC，无需办学许可"),
                                     ("1", "EC leg · via a licensed partner", "含 EC，转介持牌伙伴"),
                                     ("13", "core services in total", "核心服务合计")]):
        yy = 3.14 + i * 0.78
        tf = textbox(s, tx, yy, 0.9, 0.4)
        single(tf, k, first=True, size=19, color=PLUM if i < 2 else INK, bold=True)
        tf = textbox(s, tx + 0.92, yy + 0.03, 1.5, 0.5)
        single(tf, cn, first=True, size=7.8, color=INK_SOFT, line=1.15)
        single(tf, en, size=6.6, color=MUTED, line=1.1)
    tf = textbox(s, MARGIN + 0.26, 5.62, 5.2, 0.2)
    single(tf, "口径：按 13 项核心服务计，补充服务与 B2TS 引擎不计入。Source: 服务组合 v5.4 p09/p12",
           first=True, size=6.4, color=MUTED)

    # 右：柱状图
    card(s, MARGIN + 5.94, 2.48, 5.83, 3.42, fill=CARD)
    tf = textbox(s, MARGIN + 6.20, 2.64, 5.2, 0.4)
    single(tf, "四大支柱的服务数", first=True, size=10.4, color=INK, bold=True)
    single(tf, "Services per pillar · 3 / 4 / 5 / 1", size=7.8, color=MUTED)
    C.column(s, MARGIN + 6.06, 3.02, 5.55, 2.44,
             ["支柱一 全球准备", "支柱二 职业发展", "支柱三 中小企业", "支柱四 供应链核验"],
             [3, 4, 5, 1], [PLUM_L, PLUM, BERRY, SLATE], max_scale=6.2,
             label_size=11, cat_size=7.6, gap=66)
    tf = textbox(s, MARGIN + 6.20, 5.50, 5.3, 0.3)
    single(tf, "支柱三占 5/13 = 38%，是唯一含 EC 项的支柱。Source: 服务组合 v5.4",
           first=True, size=6.8, color=MUTED)

    note(s, "这两张图只回答「组合长什么样」，不回答「哪项更值」；服务之间没有可比价。",
         "Two charts, one question: what the portfolio looks like — not which service is worth more.",
         y=6.06)
    footer(s, *SECTIONS[14], 14, TOTAL)
    return s


# ------------------------------------------------------------------ 15 数据 II
def band_chart(slide, x, y, w, h, rows):
    data = CategoryChartData()
    data.categories = [cn for cn, _, _ in rows]
    data.add_series("下限 · Low", [lo for _, lo, _ in rows])
    data.add_series("上限 · High", [hi for _, _, hi in rows])
    gf = slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(x), Inches(y),
                                Inches(w), Inches(h), data)
    ch = gf.chart
    ch.has_title = False
    C._no_frame(ch)
    C._text_style(ch, size=8, color=MUTED)
    plot = ch.plots[0]
    plot.gap_width = 52
    plot.overlap = -12
    for i, ser in enumerate(plot.series):
        ser.format.fill.solid()
        ser.format.fill.fore_color.rgb = (PLUM_L, PLUM)[i]
        ser.format.line.fill.background()
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format = '0.#'
    dl.number_format_is_linked = False
    dl.font.size = Pt(7.4)
    dl.font.name = D.EN
    dl.font.bold = True
    dl.font.color.rgb = INK
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    va = ch.value_axis
    va.visible = False
    va.has_major_gridlines = False
    ca = ch.category_axis
    ca.has_major_gridlines = False
    ca.format.line.color.rgb = LINE
    ca.format.line.width = Pt(0.75)
    ca.tick_labels.font.size = Pt(7.2)
    ca.tick_labels.font.color.rgb = INK_SOFT
    from pptx.enum.chart import XL_TICK_MARK
    ca.major_tick_mark = XL_TICK_MARK.NONE
    ca.minor_tick_mark = XL_TICK_MARK.NONE
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.TOP
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(7.6)
    ch.legend.font.color.rgb = MUTED
    return ch


def slide_data2(prs):
    s = D.add_slide(prs)
    eyebrow(s, "15", "Data View", "价格带与周期", color=BERRY)
    h1(s, "价格带看区间，周期看承诺", "Bands for price, weeks for commitment")
    tf = textbox(s, MARGIN, 1.80, 11.4, 0.42)
    single(tf, "数字全部取自 2026 价表与办法页，无估算；区间不是报价。",
           first=True, size=12.2, color=INK_SOFT, space_after=2)
    single(tf, "Every figure comes from the 2026 price sheet and the method pages; a band is "
               "not a quotation.", size=8.6, color=MUTED)

    card(s, MARGIN, 2.46, 8.30, 3.46, fill=CARD)
    tf = textbox(s, MARGIN + 0.24, 2.60, 7.6, 0.4)
    single(tf, "一线城市月费区间 · 千元 CNY", first=True, size=10.2, color=INK, bold=True)
    single(tf, "Tier 1 monthly bands · 3–6 month contract · single workshops +20%–35%",
           size=7.4, color=MUTED)
    band_chart(s, MARGIN + 0.10, 2.98, 8.06, 2.82, T.DATA["bands"])

    card(s, MARGIN + 8.50, 2.46, 3.27, 3.46, fill=tint(BERRY, 0.05))
    tf = textbox(s, MARGIN + 8.72, 2.60, 2.9, 0.4)
    single(tf, "我们承诺的最长周期", first=True, size=9.6, color=INK, bold=True)
    single(tf, "Longest cycle, weeks", size=7.2, color=MUTED)
    C.column(s, MARGIN + 8.56, 3.00, 3.12, 1.92,
             ["3.1", "3.2", "3.3", "3.4", "3.5"], [8, 12, 12, 6, 4],
             [PLUM, BERRY, SLATE, PLUM_L, SAND],
             max_scale=14, label_size=9, cat_size=8, gap=48)
    for i, (cn, en) in enumerate([("3.2 与 3.3 最长，均 12 周", "12 weeks for 3.2 and 3.3"),
                                  ("3.5 按月循环，此处按 4 周计", "3.5 runs monthly — 4 weeks here")]):
        tf = textbox(s, MARGIN + 8.72, 5.06 + i * 0.40, 2.9, 0.38)
        single(tf, cn, first=True, size=7.4, color=INK_SOFT, line=1.15)
        single(tf, en, size=6.4, color=MUTED)

    note(s, "读法：区间不是报价，两根条形也不能当两项服务的价差——3.2 与 3.3 用的条目组合不同。",
         "A band is not a quotation; never read two bars as the price gap between two services.",
         y=6.06)
    footer(s, *SECTIONS[15], 15, TOTAL)
    return s


# ------------------------------------------------------------------ 16 结尾
def slide_closing(prs):
    s = D.add_slide(prs, INK_BG)
    p = os.path.join(PH, "divider2.jpg")
    if os.path.exists(p):
        photo(s, p, 9.05, 0, W - 9.05, H, desat=0.52, fx=0.44, fy=0.42)
        veil(s, 9.05, 0, W - 9.05, H, INK_BG, 0.42)
        grad_rect(s, 8.5, 0, 1.6, H, INK_BG, INK_BG, angle=0, a1=1.0, a2=0.0)

    chip(s, MARGIN, 0.92, BERRY, w=0.16, h=0.32)
    tf = textbox(s, MARGIN + 0.28, 0.87, 6.4, 0.3)
    single(tf, "NEXT STEPS · 下一步", first=True, size=9, color=PLUM_L, spc=220, bold=True)
    tf = textbox(s, MARGIN - 0.04, 1.24, 7.8, 0.8)
    single(tf, "三个组合，一条采购顺序", first=True, size=36, color=WHITE, bold=True)
    tf = textbox(s, MARGIN, 1.92, 7.8, 0.34)
    single(tf, "Three bundles, one buying sequence", first=True, size=12, color=PLUM_L)

    for i, (num, en, cn, desc) in enumerate(T.BUNDLES):
        yy = 2.44 + i * 0.86
        rect(s, MARGIN, yy, 7.7, 0.76, fill=RGBColor(0x24, 0x1B, 0x30))
        rect(s, MARGIN, yy, 0.05, 0.76, fill=(PLUM, BERRY, SLATE_L)[i])
        tf = textbox(s, MARGIN + 0.22, yy + 0.10, 0.5, 0.24)
        single(tf, num, first=True, size=10, color=PLUM_L, bold=True, spc=60)
        tf = textbox(s, MARGIN + 0.72, yy + 0.08, 3.0, 0.62)
        single(tf, en, first=True, size=9.2, color=WHITE, bold=True, space_after=1)
        single(tf, cn, size=7.6, color=RGBColor(0xB7, 0xAC, 0xC2))
        tf = textbox(s, MARGIN + 3.86, yy + 0.14, 3.7, 0.5)
        single(tf, desc, first=True, size=7.4, color=RGBColor(0xC9, 0xC0, 0xD2), line=1.25)

    tf = textbox(s, MARGIN, 5.10, 7.8, 0.3)
    single(tf, "采购五步 · how it starts", first=True, size=8, color=PLUM_L, spc=160, bold=True)
    for i, (num, cn, d) in enumerate(T.BUY_SEQUENCE):
        xx = MARGIN + i * 1.56
        tf = textbox(s, xx, 5.40, 1.5, 0.24)
        single(tf, num, first=True, size=9.6, color=BERRY_L, bold=True, spc=60)
        tf = textbox(s, xx, 5.66, 1.48, 0.44)
        single(tf, cn, first=True, size=8.2, color=WHITE, bold=True, line=1.15)
        single(tf, d, size=6.2, color=RGBColor(0xA6, 0x9C, 0xB2), line=1.12)

    hline(s, MARGIN, 6.20, 7.7, RGBColor(0x3A, 0x2E, 0x46), 0.75)
    tf = textbox(s, MARGIN, 6.27, 7.7, 0.5)
    single(tf, "把触发点和买方类型发来，两个工作日内回一页范围。",
           first=True, size=8.6, color=WHITE, space_after=1)
    single(tf, f"{T.EMAIL} · {T.PHONE}", size=8, color=PLUM_L, bold=True)
    footer(s, *SECTIONS[16], 16, TOTAL, dark=True)
    return s


# ------------------------------------------------------------------ build
def main():
    prs = D.new_deck()
    slide_cover(prs)
    slide_howto(prs)
    slide_divider(prs)
    page = 4
    for sv in T.SERVICES:
        slide_cases(prs, sv, page)
        slide_method(prs, sv, page + 1)
        page += 2
    slide_data1(prs)
    slide_data2(prs)
    slide_closing(prs)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    prs.save(OUT)
    print(f"saved {OUT}  slides={len(prs.slides._sldIdLst)}")


if __name__ == "__main__":
    main()
