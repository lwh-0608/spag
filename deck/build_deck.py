# -*- coding: utf-8 -*-
"""JFC 服务组合 · 演示版（16 页）。

内容精简自《JFC 服务组合 v5.4 CN-EN》18 页文件；骨架沿用 CSCV 现场档案版
（眉标 / 大标题 / 英文副题 / 主张 / 证据 / 边界注记 / 页脚），配色另起一套。

    python3 build_deck.py            # 产出 ../deliverables/JFC服务组合_演示版.pptx
"""
import os
import sys

from lxml import etree

from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import jfc_charts as C  # noqa: E402
import postprocess  # noqa: E402
import jfc_deck as D  # noqa: E402
from jfc_deck import (AMBER, AMBER_D, AMBER_L, AMBER_PALE, BLUE, BLUE_D,  # noqa: E402
                      BLUE_L, BLUE_PALE, CARD, CORAL, CORAL_D, CORAL_L,
                      CORAL_PALE, INK, INK_BG, INK_SOFT, LINE, MARGIN, MUTED,
                      PAPER, TEAL, TEAL_D, TEAL_L, TEAL_PALE, WHITE, W, H,
                      badge, card, chip, eyebrow, footer, grad_rect, h1,
                      hline, kpi, mix, note, pair, photo, rect, shade, single,
                      textbox, tint, vline)

HERE = os.path.dirname(os.path.abspath(__file__))
PH = os.path.join(HERE, "..", "assets", "photos")
OUT = os.path.join(HERE, "..", "deliverables", "JFC服务组合_演示版.pptx")

TOTAL = 16
PHOTO_FX = {"divider2.jpg": 0.70, "divider1.jpg": 0.45}

# 每页的色彩身份：I 蓝 · II 深蓝 · III 琥珀 · IV 珊瑚
PAGE_COLOR = {1: BLUE, 2: BLUE, 3: BLUE, 4: BLUE, 5: BLUE, 6: BLUE, 7: BLUE,
              8: BLUE_D, 9: BLUE, 10: BLUE_D, 11: AMBER, 12: CORAL,
              13: BLUE_D, 14: AMBER, 15: CORAL, 16: CORAL}
DEEP = {BLUE: BLUE_D, BLUE_D: INK_BG, AMBER: AMBER_D, CORAL: CORAL_D}
SECTIONS = {
    1: ("cover", "封面"),
    2: ("contents", "目录"),
    3: ("chapter i", "我们是谁"),
    4: ("who we are", "公司概览"),
    5: ("who we are", "四大支柱"),
    6: ("who we are", "核心引擎"),
    7: ("who we are", "三大赛道"),
    8: ("chapter ii", "我们卖什么"),
    9: ("what we sell", "支柱一"),
    10: ("what we sell", "支柱二"),
    11: ("what we sell", "支柱三"),
    12: ("what we sell", "支柱四"),
    13: ("what we sell", "补充服务"),
    14: ("how we deliver", "合规框架"),
    15: ("why jfc", "交付与承诺"),
    16: ("why jfc", "为什么是 JFC"),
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
    """页脚的四色小条：把品牌色系一次说完，用在封面与结尾。"""
    n = 4
    w = W / n
    for i, c in enumerate((BLUE, BLUE_D, AMBER, CORAL)):
        rect(s, i * w, y, w, h, fill=c)


def pageno(i):
    return TOTAL


# ------------------------------------------------------------------ 01 封面
def slide_cover(prs):
    s = D.add_slide(prs, INK_BG)
    cover = os.path.join(PH, "cover.jpg")
    if os.path.exists(cover):
        photo(s, cover, 0, 0, W, H, desat=0.62, fx=0.56, fy=0.42)
        veil(s, 0, 0, W, H, BLUE_D, 0.38)
        # 左半幅再压一层品牌蓝，保证标题可读
        grad_rect(s, 0, 0, W * 0.70, H, BLUE_D, BLUE_D, angle=0, a1=0.74, a2=0.06)
    if os.path.exists(D.LOGO_WHITE):
        s.shapes.add_picture(D.LOGO_WHITE, Inches(MARGIN), Inches(0.5),
                             height=Inches(0.52))
    tf = textbox(s, W - MARGIN - 3.4, 0.54, 3.4, 0.7)
    single(tf, "SERVICE PORTFOLIO · 服务组合", first=True, size=8.4,
           color=WHITE, spc=220, bold=True, align=PP_ALIGN.RIGHT)
    single(tf, "2026 年 3 月 · VERSION 1.0", size=8.4, color=RGBColor(0x7E, 0x84, 0x95),
           spc=220, align=PP_ALIGN.RIGHT, space_after=0)

    tf = textbox(s, MARGIN, 1.62, 8.6, 0.36)
    single(tf, "广州玄墨商业咨询有限公司 · JAZZFRONT CONSULTING", first=True,
           size=9.4, color=AMBER_L, spc=140)

    tf = textbox(s, MARGIN - 0.04, 2.12, 9.6, 1.5)
    single(tf, "服务组合", first=True, size=64, color=WHITE, bold=True,
           spc=60, line=1.0)
    tf2 = textbox(s, MARGIN, 3.32, 9.6, 0.5)
    single(tf2, "JFC Service Portfolio", first=True, size=24,
           color=BLUE_L, space_after=0)

    hline(s, MARGIN, 4.02, 1.5, AMBER, 2.4)
    hline(s, MARGIN + 1.62, 4.02, 0.5, WHITE, 2.4)

    tf = textbox(s, MARGIN, 4.30, 8.2, 1.0)
    single(tf, "跨文化素养、职业战略与包容性领导力，合成一个系统。", first=True,
           size=17.5, color=WHITE, line=1.28, space_after=6)
    single(tf, "Cross-cultural fluency, career strategy and inclusive leadership — "
               "one integrated system.", size=10.5,
           color=RGBColor(0xC8, 0xCD, 0xD8), line=1.3, space_after=0)

    color_strip(s, H - 0.075)
    meta = [("主体", "JAZZFRONT CONSULTING 广州玄墨商业咨询有限公司"),
            ("创始人", "Jonathan Paets"),
            ("版本", "2026 年 3 月 · 精简自 18 页服务组合文件"),
            ("联系", "jfc.consulting@outlook.com +86 135 3406 5454")]
    y = 5.72
    for i, (k, v) in enumerate(meta):
        x = MARGIN + i * 3.04
        tf = textbox(s, x, y, 2.98, 0.62)
        single(tf, k.upper(), first=True, size=7.6, color=RGBColor(0x6F, 0xC4, 0xBE), spc=200)
        single(tf, v, size=8.0, color=RGBColor(0xD5, 0xD9, 0xE2), line=1.25, space_after=0)
    return s


# ------------------------------------------------------------------ 02 目录
def slide_contents(prs):
    s = D.add_slide(prs)
    eyebrow(s, "00", "Contents", "目录", color=BLUE)
    h1(s, "这份演示讲四件事", "Four chapters, one argument", )
    tf = textbox(s, MARGIN, 1.78, 10.6, 0.5)
    single(tf, "先把结构说清，再讲卖什么、怎么合规交付，最后说为什么是 JFC。",
           first=True, size=12.5, color=INK_SOFT, space_after=2)
    single(tf, "Structure first, then the offer, the licensing position, and the difference.",
           size=9, color=MUTED, space_after=0)

    items = [
        ("01", "我们是谁", "Who We Are",
         "13 项服务 · 4 大支柱 · 1 个引擎", "Thirteen services, four pillars, one engine"),
        ("02", "我们卖什么", "What We Sell",
         "支柱一至四 + 五项补充服务", "Four pillars plus five supplemental offerings"),
        ("03", "如何合规交付", "How We Deliver",
         "IC 92% · EC 8%", "92% Information Consulting · 8% EC"),
        ("04", "为什么是 JFC", "Why JFC",
         "五条差异 · 成果承诺", "Five edges and the results commitment"),
    ]
    w, gap = 2.78, 0.22
    y = 2.70
    pages = ["P.04 – 08", "P.09 – 13", "P.14 – 15", "P.16"]
    hues = [BLUE, BLUE_D, AMBER, CORAL]
    for i, (num, cn, en, l1, l2) in enumerate(items):
        x = MARGIN + i * (w + gap)
        col = hues[i]
        card(s, x, y, w, 3.02, fill=tint(col, 0.07), line=LINE)
        rect(s, x, y, w, 0.09, fill=col)
        tf = textbox(s, x + 0.24, y + 0.30, w - 0.45, 0.4)
        single(tf, num, first=True, size=11, color=col, bold=True, spc=200)
        tf = textbox(s, x + 0.24, y + 0.72, w - 0.45, 0.5)
        single(tf, cn, first=True, size=17, color=INK, bold=True, space_after=2)
        single(tf, en, size=17, color=MUTED, space_after=0)
        hline(s, x + 0.24, y + 1.66, w - 0.48, LINE, 0.75)
        tf = textbox(s, x + 0.24, y + 1.78, w - 0.45, 1.0)
        single(tf, l1, first=True, size=9.6, color=INK_SOFT, line=1.3, space_after=3)
        single(tf, l2, size=9.6, color=MUTED, line=1.25, space_after=0)
        tf = textbox(s, x + 0.24, y + 2.62, w - 0.45, 0.24)
        single(tf, pages[i], first=True, size=7.4, color=col, spc=120, bold=True)
    footer(s, *SECTIONS[2], 2, TOTAL)
    return s


# ------------------------------------------------------------------ 03 章节 I
def slide_divider(prs, roman, cn, en, claim_cn, claim_en, stats, page,
                  photo_file, section_en, section_cn, hue=BLUE):
    base = DEEP.get(hue, BLUE_D)
    s = D.add_slide(prs, base)
    pth = os.path.join(PH, photo_file)
    if os.path.exists(pth):
        photo(s, pth, 7.32, 0, W - 7.32, H, desat=0.52,
              fx=PHOTO_FX.get(photo_file, 0.5))
        veil(s, 7.32, 0, W - 7.32, H, base, 0.42)
        grad_rect(s, 6.9, 0, 1.6, H, base, base, angle=0, a1=1.0, a2=0.0)

    chip(s, MARGIN, 1.40, AMBER, w=0.16, h=0.36)
    tf = textbox(s, MARGIN + 0.28, 1.34, 6.0, 0.36)
    single(tf, "CHAPTER " + roman, first=True, size=9, color=AMBER_L, spc=260, bold=True)
    tf = textbox(s, MARGIN - 0.04, 1.74, 6.3, 1.4)
    single(tf, cn, first=True, size=50, color=WHITE, bold=True, line=1.04, space_after=6)
    accent = BLUE_L if hue in (BLUE, BLUE_D) else hue
    single(tf, en, size=17, color=accent, space_after=0)
    hline(s, MARGIN, 3.66, 1.5, accent, 3.0)
    tf = textbox(s, MARGIN, 3.92, 6.1, 0.9)
    single(tf, claim_cn, first=True, size=13.4, color=RGBColor(0xE6, 0xE8, 0xEE),
           line=1.4, space_after=4)
    single(tf, claim_en, size=9.2, color=RGBColor(0xA8, 0xAE, 0xBD), line=1.3, space_after=0)

    yy = 5.32
    for i, (num, unit, cn2, en2) in enumerate(stats):
        xx = MARGIN + i * 2.06
        tf = textbox(s, xx, yy, 2.0, 0.52)
        p = tf.paragraphs[0]
        r = p.add_run()
        r.text = num
        D._font(r, size=29, bold=True, color=WHITE, en=D.EN)
        if unit:
            r2 = p.add_run()
            r2.text = unit
            D._font(r2, size=11, bold=True, color=AMBER_L, en=D.EN)
        tf = textbox(s, xx, yy + 0.54, 2.0, 0.44)
        single(tf, cn2, first=True, size=9.4, color=RGBColor(0xD5, 0xD9, 0xE2), space_after=1)
        single(tf, en2, size=7.4, color=RGBColor(0x8A, 0x90, 0xA0), space_after=0)
    footer(s, section_en, section_cn, page, TOTAL, dark=True)
    return s


# ------------------------------------------------------------------ 04 公司概览
def slide_overview(prs):
    s = D.add_slide(prs)
    eyebrow(s, "01", "Who We Are", "公司概览", color=BLUE)
    h1(s, "我们卖的不是三份清单，是一个系统", "Not three service lists — one delivery system", )
    tf = textbox(s, MARGIN, 1.80, 7.2, 0.6)
    single(tf, "13 项核心服务落在四大支柱；5 项补充服务与 B2TS 引擎单独计数。",
           first=True, size=11.8, color=INK_SOFT, line=1.3, space_after=2)
    single(tf, "Thirteen core services across four pillars; supplemental and B2TS are "
               "counted separately.", size=9.6, color=MUTED, line=1.3)

    kx, ky = MARGIN, 2.62
    kpis = [("13", " 项", "核心服务", "Core services", BLUE),
            ("92", "%", "可在营业执照下交付", "Deliverable under business registration", BLUE_D),
            ("5", " 项", "补充服务", "Supplemental offerings", AMBER_D),
            ("1", "", "B2TS 引擎", "Stand-alone engine", CORAL)]
    for i, (num, unit, cn, en, col) in enumerate(kpis):
        x = kx + (i % 2) * 3.55
        y = ky + (i // 2) * 1.86
        rect(s, x - 0.18, y - 0.10, 3.34, 1.42, fill=tint(col, 0.08), line=None)
        rect(s, x - 0.16, y - 0.10, 0.06, 1.42, fill=col)
        kpi(s, x, y, 3.3, num, unit, cn, en, num_color=col, num_size=44)
    hline(s, MARGIN, 6.10, 6.9, LINE, 0.75)
    tf = textbox(s, MARGIN, 6.20, 6.9, 0.4)
    single(tf, "全部服务均为咨询、教练或核验性质，绝无课堂教学。", first=True,
           size=9.2, color=MUTED, space_after=0)

    # 环形：13 项服务分布
    x0, y0, cw = 7.75, 1.72, 4.55
    rect(s, x0 - 0.22, y0 - 0.12, cw + 0.5, 4.42, fill=CARD, line=LINE, line_w=0.75)
    tf = textbox(s, x0, y0 + 0.02, cw, 0.4)
    single(tf, "13 项核心服务的分布", first=True, size=10.6, color=INK, bold=True, space_after=1)
    single(tf, "Where the thirteen services sit", size=8, color=MUTED, space_after=0)
    C.doughnut(s, x0 - 0.06, y0 + 0.38, cw + 0.1, 3.3,
               ["支柱一", "支柱二", "支柱三", "支柱四"],
               [23, 31, 38, 8],
               [BLUE, BLUE_D, AMBER_D, CORAL],
               hole=58, label_fmt='0%', label_size=10, legend_size=8.4)
    tf = textbox(s, x0, y0 + 3.78, cw, 0.5)
    single(tf, "口径：按 13 项核心服务计；补充服务与 B2TS 不计入。", first=True,
           size=7.6, color=MUTED, line=1.25, space_after=1)
    single(tf, "Basis: 13 core services only.", size=7, color=MUTED, space_after=0)
    footer(s, *SECTIONS[4], 4, TOTAL)
    return s


# ------------------------------------------------------------------ 05 四大支柱
def slide_pillars(prs):
    s = D.add_slide(prs)
    eyebrow(s, "01", "Who We Are", "四大支柱", color=BLUE)
    h1(s, "13 项服务，落在四个支柱", "Thirteen services across four pillars", )
    tf = textbox(s, MARGIN, 1.80, 7.0, 0.5)
    single(tf, "支柱一至三由 JFC 直接交付；支柱四是唯一的海外服务。", first=True,
           size=11.6, color=INK_SOFT, line=1.3, space_after=2)
    single(tf, "Pillars 1–3 are delivered directly; Pillar 4 is the only overseas service.",
           size=8.6, color=MUTED, space_after=0)

    rows = [("支柱三", "中小企业业务发展", "Pillar 3 · SME Business Development", "5", "IC 80% · 4 IC + 1 EC", AMBER),
            ("支柱二", "职业发展", "Pillar 2 · Career Advancement", "4", "IC 100% · 4 IC", BLUE_D),
            ("支柱一", "全球准备", "Pillar 1 · Global Readiness", "3", "IC 100% · 3 IC", BLUE),
            ("支柱四", "中国供应链核验", "Pillar 4 · CSCV", "1", "IC 100% · 1 IC", CORAL)]
    y = 2.62
    for i, (num, cn, en, cnt, mix, col) in enumerate(rows):
        yy = y + i * 0.94
        card(s, MARGIN, yy, 5.55, 0.80, fill=tint(col, 0.07))
        rect(s, MARGIN, yy, 0.055, 0.80, fill=col)
        tf = textbox(s, MARGIN + 0.22, yy + 0.13, 1.0, 0.3)
        single(tf, num, first=True, size=8.4, color=col, bold=True, spc=80)
        tf = textbox(s, MARGIN + 1.02, yy + 0.08, 3.6, 0.68)
        single(tf, cn, first=True, size=10.8, color=INK, bold=True, space_after=1)
        single(tf, en, size=10.8, color=MUTED, space_after=1)
        single(tf, mix, size=7.6, color=INK_SOFT, space_after=0)
        tf = textbox(s, MARGIN + 4.62, yy + 0.14, 0.8, 0.5)
        single(tf, cnt, first=True, size=24, color=col, bold=True, align=PP_ALIGN.RIGHT,
               space_after=0)

    # 条形：各支柱服务数
    x0, y0 = 6.95, 1.86
    rect(s, x0 - 0.18, y0 - 0.10, 5.75, 4.30, fill=CARD, line=LINE, line_w=0.75)
    tf = textbox(s, x0, y0 + 0.04, 5.2, 0.4)
    single(tf, "各支柱的服务数", first=True, size=10.6, color=INK, bold=True, space_after=1)
    single(tf, "Services per pillar", size=8, color=MUTED, space_after=0)
    C.bar(s, x0 + 0.10, y0 + 0.50, 5.35, 3.10,
          ["支柱四 供应链核验", "支柱一 全球准备", "支柱二 职业发展", "支柱三 中小企业"],
          [1, 3, 4, 5], [CORAL, BLUE, BLUE_D, AMBER],
          max_scale=5.6, label_size=11, cat_size=8.6, gap=56)
    tf = textbox(s, x0, y0 + 3.72, 5.2, 0.42)
    single(tf, "条长以最大支柱（5 项）为基准 · 数据来源：服务组合 v5.4", first=True,
           size=7.4, color=MUTED, space_after=0)
    footer(s, *SECTIONS[5], 5, TOTAL)
    return s


# ------------------------------------------------------------------ 06 引擎流程
def slide_engine(prs):
    s = D.add_slide(prs)
    eyebrow(s, "01", "Who We Are", "核心引擎", color=BLUE)
    h1(s, "核心引擎：真实任务，双团队并行", "B2TS: real bounties, two teams in parallel", )
    tf = textbox(s, MARGIN, 1.80, 9.6, 0.6)
    single(tf, "中小企业发布真实悬赏，两支匿名团队并行交付，客户只看到审核后的成果。",
           first=True, size=11.8, color=INK_SOFT, line=1.3, space_after=2)
    single(tf, "SMEs post real bounties; two anonymised teams deliver in parallel; the client "
               "only ever sees audited work.", size=8.6, color=MUTED, space_after=0)

    steps = [("01", "发布悬赏", "Post a bounty", "任务 + 交付标准 + 验收条件"),
             ("02", "派发两支团队", "Route to 2 teams", "匿名 · 并行 · 配教练"),
             ("03", "顾问质量审核", "Consultant audit", "客户看到前先审核"),
             ("04", "客户选定优胜", "Client picks", "获胜团队获得悬赏"),
             ("05", "录用或续订", "Hire or renew", "匿名破例 · 按月续订")]
    y = 2.72
    x = MARGIN
    w_step, gap = 2.16, 0.20
    for i, (num, cn, en, d) in enumerate(steps):
        xx = x + i * (w_step + gap)
        card(s, xx, y, w_step, 1.94, fill=tint(BLUE, 0.05) if i != 2 else BLUE_PALE,
             line=LINE if i != 2 else BLUE_L)
        rect(s, xx, y, w_step, 0.055, fill=BLUE if i != 2 else BLUE)
        tf = textbox(s, xx + 0.20, y + 0.22, w_step - 0.4, 0.32)
        single(tf, num, first=True, size=10.4, color=BLUE, bold=True, spc=180)
        tf = textbox(s, xx + 0.20, y + 0.60, w_step - 0.36, 0.5)
        single(tf, cn, first=True, size=12.6, color=INK, bold=True, line=1.2, space_after=2)
        single(tf, en, size=8, color=MUTED, space_after=0)
        tf = textbox(s, xx + 0.20, y + 1.26, w_step - 0.36, 0.6)
        single(tf, d, first=True, size=8.4, color=INK_SOFT, line=1.25, space_after=0)
        if i < 4:
            D.arrow_right(s, xx + w_step + 0.012, y + 0.86, 0.176, BLUE_L)

    yy = 5.02
    stats = [("2", " 支", "每项悬赏配两支匿名团队", "Teams per bounty"),
             ("2", " 份", "客户看到前，两份成果均已审核", "Both submissions audited first"),
             ("100", "%", "远程 · 双向匿名", "Remote and anonymised")]
    for i, (num, unit, cn, en) in enumerate(stats):
        xx = MARGIN + i * 3.0
        tf = textbox(s, xx, yy, 2.8, 0.5)
        p = tf.paragraphs[0]
        r = p.add_run()
        r.text = num
        D._font(r, size=30, bold=True, color=BLUE_D, en=D.EN)
        r2 = p.add_run()
        r2.text = unit
        D._font(r2, size=12, bold=True, color=BLUE_D, en=D.EN)
        tf = textbox(s, xx, yy + 0.52, 2.8, 0.4)
        single(tf, cn, first=True, size=9.2, color=INK_SOFT, space_after=1)
        single(tf, en, size=7.6, color=MUTED, space_after=0)
    note(s, "落选方案归档留存，不作废弃；本文件不披露任何转化率。",
         "Losing submissions are archived, not wasted; no conversion rates are published.")
    footer(s, *SECTIONS[6], 6, TOTAL)
    return s


# ------------------------------------------------------------------ 07 三赛道
def slide_tracks(prs):
    s = D.add_slide(prs)
    eyebrow(s, "01", "Who We Are", "三大赛道", color=BLUE)
    h1(s, "三条赛道，一套双人领导", "Three tracks, one dual-leadership structure", )
    tf = textbox(s, MARGIN, 1.80, 9.8, 0.5)
    single(tf, "每条分布式团队都配一名团队负责人与一名专属教练；自主程度按赛道分级。",
           first=True, size=11.6, color=INK_SOFT, line=1.3, space_after=2)
    single(tf, "Every distributed team has a Team Leader and a dedicated Team Coach; "
               "ownership is graded by track.", size=8.6, color=MUTED, space_after=0)

    tracks = [("A", "执行者赛道", "Track A · Solver", "执行既定任务与客户交付",
               [("执行既定任务", 3), ("分析与结构化", 2), ("对客户交付负责", 1), ("搭建商业系统", 0)]),
              ("B", "高校学生赛道", "Track B · College", "强调分析与结构化能力",
               [("执行既定任务", 2), ("分析与结构化", 3), ("对客户交付负责", 2), ("搭建商业系统", 1)]),
              ("C", "专家赛道", "Track C · Expert", "从系统搭建到知识产权路径",
               [("执行既定任务", 0), ("分析与结构化", 3), ("对客户交付负责", 3), ("搭建商业系统", 3)])]
    w, gap = 3.72, 0.28
    for i, (letter, cn, en, desc, caps) in enumerate(tracks):
        x = MARGIN + i * (w + gap)
        hue = (BLUE, BLUE_D, AMBER)[i]
        card(s, x, 2.60, w, 3.34, fill=tint(hue, 0.06))
        rect(s, x, 2.60, w, 0.075, fill=hue)
        tf = textbox(s, x + 0.26, 2.78, 0.8, 0.32)
        single(tf, letter, first=True, size=13, color=hue, bold=True, spc=100)
        tf = textbox(s, x + 0.26, 3.12, w - 0.5, 0.66)
        single(tf, cn, first=True, size=15, color=INK, bold=True, space_after=2)
        single(tf, en, size=8.2, color=MUTED, space_after=0)
        hline(s, x + 0.26, 3.86, w - 0.52, LINE, 0.75)
        tf = textbox(s, x + 0.26, 3.94, w - 0.5, 0.4)
        single(tf, desc, first=True, size=8.6, color=INK_SOFT, line=1.25, space_after=0)
        yy = 4.42
        for j, (cap, lvl) in enumerate(caps):
            tf = textbox(s, x + 0.26, yy + j * 0.34, w - 1.35, 0.3)
            single(tf, cap, first=True, size=8.4, color=INK_SOFT, space_after=0)
            for k in range(3):
                cx = x + w - 0.92 + k * 0.20
                filled = lvl >= (k + 1)
                rect(s, cx, yy + j * 0.34 + 0.05, 0.115, 0.115,
                     fill=hue if filled else RGBColor(0xE7, 0xDF, 0xD2),
                     shape=MSO_SHAPE.OVAL)
    note(s, "分级说明：Expert / High / Medium / Basic，为内部派单与客户预期管理的示意分级。",
         "Indicative grading used for internal routing and client expectation-setting.")
    footer(s, *SECTIONS[7], 7, TOTAL)
    return s


# ------------------------------------------------------------------ 服务页
def service_rows(s, x, y, rows, *, w=6.4, row_h=0.86, gap=0.09, hue=BLUE,
                 sz=10.6, sz_detail=7.8):
    for i, (no, cn, en, detail, phase) in enumerate(rows):
        yy = y + i * (row_h + gap)
        card(s, x, yy, w, row_h, fill=tint(hue, 0.06))
        rect(s, x, yy, 0.055, row_h, fill=hue)
        tf = textbox(s, x + 0.20, yy + row_h * 0.5 - 0.12, 0.62, 0.3)
        single(tf, no, first=True, size=9, color=hue, bold=True, spc=60)
        h = row_h - 0.10
        tf = textbox(s, x + 0.82, yy + 0.07, w - 1.95, h)
        single(tf, cn, first=True, size=sz, color=INK, bold=True, space_after=1)
        single(tf, en, size=sz, color=MUTED, space_after=1)
        single(tf, detail, size=sz_detail, color=INK_SOFT, line=1.15, space_after=0)
        tf = textbox(s, x + w - 1.02, yy + 0.15, 0.86, 0.28)
        single(tf, phase, first=True, size=7.6, color=CORAL if "EC" in phase else TEAL,
               bold=True, align=PP_ALIGN.RIGHT, spc=40)


def photo_panel(s, path, x, y, w, h, cap_cn, cap_en, *, scrim=True, fx=0.5):
    if os.path.exists(path):
        photo(s, path, x, y, w, h, desat=0.70, fx=fx)
    else:
        rect(s, x, y, w, h, fill=RGBColor(0xE7, 0xE4, 0xDD))
    if cap_cn:
        if scrim:
            veil(s, x, y + h - 0.38, w, 0.38, INK, 0.58)
        tf = textbox(s, x + 0.15, y + h - 0.33, w - 0.3, 0.3)
        single(tf, cap_cn, first=True, size=7.2, color=WHITE, spc=50, space_after=0)


def slide_service(prs, page, eyebrow_args, title_cn, title_en, claim_cn, claim_en,
                  rows, photo_file, cap_cn, cap_en, note_cn, note_en, *,
                  phase_note=None, row_h=0.86, hue=BLUE, sz_name=10.6,
                  sz_detail=7.8):
    s = D.add_slide(prs)
    eyebrow(s, *eyebrow_args, color=hue)
    h1(s, title_cn, title_en)
    tf = textbox(s, MARGIN, 1.78, 7.4, 0.5)
    single(tf, claim_cn, first=True, size=11.2, color=INK_SOFT, line=1.3, space_after=2)
    single(tf, claim_en, size=8.4, color=MUTED, line=1.3, space_after=0)
    service_rows(s, MARGIN, 2.44, rows, row_h=row_h, hue=hue, sz=sz_name,
                 sz_detail=sz_detail)
    photo_panel(s, os.path.join(PH, photo_file), 7.62, 2.44, 4.95, 3.56,
                cap_cn, cap_en)
    note(s, note_cn, note_en)
    footer(s, *SECTIONS[page], page, TOTAL)
    return s


# ------------------------------------------------------------------ 10 支柱四
def slide_cscv(prs):
    s = D.add_slide(prs)
    eyebrow(s, "02", "What We Sell", "支柱四 · 中国供应链核验", color=CORAL)
    h1(s, "支柱四 · 中国供应链核验", "Pillar 4 · China Supply Chain Verification", )
    tf = textbox(s, MARGIN, 1.80, 6.6, 0.6)
    single(tf, "只向买家收费，不向工厂收费，不收佣金。", first=True, size=11.8,
           color=INK_SOFT, line=1.3, space_after=2)
    single(tf, "Buyers only: no factory fees, no rebates, no commissions.",
           size=8.6, color=MUTED, space_after=0)

    rect(s, MARGIN, 2.52, 6.62, 3.34, fill=tint(CORAL, 0.05), line=LINE, line_w=0.75)
    tf = textbox(s, MARGIN + 0.26, 2.68, 6.0, 0.4)
    single(tf, "美元定价阶梯 · 起步价", first=True, size=10.4, color=INK, bold=True, space_after=1)
    single(tf, "Pricing ladder, published entry price (USD)", size=7.8, color=MUTED, space_after=0)
    C.bar(s, MARGIN - 0.06, 3.08, 6.4, 2.4,
          ["单次报告 800 – 1,500", "季度更新 2,500", "年度复核 6,000"],
          [800, 2500, 6000], [CORAL_L, CORAL, CORAL_D],
          max_scale=7200, number_format='"$"#,##0', label_size=10, cat_size=8.8, gap=62)
    tf = textbox(s, MARGIN + 0.26, 5.52, 6.1, 0.3)
    single(tf, "单次报告为区间，条形取起步价 800 美元 · 按项目报价", first=True,
           size=7.2, color=MUTED, space_after=0)

    photo_panel(s, os.path.join(PH, "cscv_factory.jpg"), 7.62, 2.52, 4.95, 2.30,
                "示意插图：现场核验 / On-site verification", "")
    rect(s, 7.62, 4.96, 4.95, 0.90, fill=CORAL_PALE, line=CORAL, line_w=0.75)
    tf = textbox(s, 7.78, 5.06, 4.65, 0.72)
    single(tf, "打包或交叉销售时，JFC 不为该供应商谈判、不代表买家。", first=True,
           size=8.8, color=RGBColor(0x8C, 0x3A, 0x27), line=1.3, space_after=1)
    single(tf, "In a bundle or cross-sell, JFC does not negotiate for that supplier.",
           size=7.4, color=RGBColor(0x9A, 0x5A, 0x4A), space_after=0)

    note(s, "现场拍照取证、交付可据以行动的书面报告；这是 JFC 唯一的海外服务。",
         "On-site photography and an actionable written report — JFC's only overseas service.")
    footer(s, *SECTIONS[12], 12, TOTAL)
    return s


# ------------------------------------------------------------------ 14 补充服务
def slide_supplement(prs):
    s = D.add_slide(prs)
    eyebrow(s, "02", "What We Sell", "五项补充服务", color=BLUE_D)
    h1(s, "五项补充服务，门槛很低", "Five supplemental offerings, low entry", )
    tf = textbox(s, MARGIN, 1.80, 9.8, 0.5)
    single(tf, "首次免费、活跃客户享折扣，全部归入第一阶段（IC）。", first=True,
           size=11.6, color=INK_SOFT, line=1.3, space_after=2)
    single(tf, "First session free, discounts for active clients; all Phase 1 (IC).",
           size=8.6, color=MUTED, space_after=0)

    items = [("01", "EDC 英语讨论角", "English Discussion Corner", "每周两次 · 60 分钟", "50 元 / 次"),
             ("02", "节奏鼓圈", "Rhythm Drum Circle", "每周一次 · 引导式打击乐", "100 元 / 次"),
             ("03", "学习实验室", "The Learning Lab", "PC 隔间 · 活跃客户免费", "25 元 / 小时"),
             ("04", "全球人才峰会", "Global Talent Summit", "半日直播 · 主题演讲与专家小组", "300 – 500 元"),
             ("05", "JFC 录音室", "JFC Recording Studio", "全隔音 · 播客 配音 面试练习", "按时 / 包场")]
    y = 2.52
    for i, (num, cn, en, detail, price) in enumerate(items):
        yy = y + i * 0.72
        card(s, MARGIN, yy, 9.6, 0.66, fill=CARD)
        tf = textbox(s, MARGIN + 0.22, yy + 0.19, 0.5, 0.3)
        single(tf, num, first=True, size=9.4, color=BLUE_D, bold=True, spc=120)
        tf = textbox(s, MARGIN + 0.80, yy + 0.10, 3.0, 0.5)
        single(tf, cn, first=True, size=9.8, color=INK, bold=True, space_after=1)
        single(tf, en, size=9.8, color=MUTED, space_after=0)
        tf = textbox(s, MARGIN + 3.86, yy + 0.19, 3.5, 0.3)
        single(tf, detail, first=True, size=8.6, color=INK_SOFT, space_after=0)
        badge(s, MARGIN + 7.72, yy + 0.15, 1.66, 0.34, price, fill=BLUE_PALE,
              color=BLUE_D, size=8.4)

    rect(s, 10.76, 2.52, 1.82, 3.14, fill=INK_BG)
    tf = textbox(s, 10.96, 2.72, 1.44, 2.8)
    single(tf, "首次", first=True, size=8, color=BLUE_L, spc=140, space_after=2)
    single(tf, "免费", size=18, color=WHITE, bold=True, space_after=6)
    single(tf, "活跃客户", size=8, color=BLUE_L, spc=140, space_after=2)
    single(tf, "折扣", size=18, color=WHITE, bold=True, space_after=6)
    single(tf, "均不含教学成分", size=8, color=RGBColor(0xC8, 0xCD, 0xD8), line=1.3, space_after=0)
    note(s, "五项均归类为第一阶段 IC：自助、引导或产品化服务，无需办学许可证。",
         "All five are Phase 1 (IC): self-serve, facilitated or productized — no school licence.")
    footer(s, *SECTIONS[13], 13, TOTAL)
    return s


# ------------------------------------------------------------------ 15 合规
def slide_compliance(prs):
    s = D.add_slide(prs)
    eyebrow(s, "03", "How We Deliver", "合规框架", color=AMBER_D)
    h1(s, "92% 的服务，一张营业执照就能交付", "92% of the portfolio needs only a business registration", )
    tf = textbox(s, MARGIN, 1.80, 7.0, 0.5)
    single(tf, "12 项信息咨询直接交付；唯一的 EC 服务转介持牌伙伴。", first=True,
           size=11.6, color=INK_SOFT, line=1.3, space_after=2)
    single(tf, "Twelve Information Consulting services in house; the single Educational "
               "Consulting service is referred out.", size=8.6, color=MUTED, space_after=0)

    x0, y0 = MARGIN - 0.10, 2.48
    C.doughnut(s, x0, y0, 4.6, 3.30, ["信息咨询 IC", "教育咨询 EC"], [92, 8],
               [BLUE, CORAL], hole=64, label_fmt='0%', label_size=11,
               legend_size=8.6, first_angle=0)
    tf = textbox(s, x0 + 0.12, y0 + 3.30, 4.2, 0.4)
    single(tf, "13 项核心服务：12 项 IC · 1 项 EC（服务 3.2）", first=True,
           size=7.6, color=MUTED, space_after=0)

    panels = [(5.02, "第一阶段 · 信息咨询 IC", "Phase 1 · Information Consulting", BLUE, BLUE_PALE,
               ["只需营业执照，无需办学许可证", "咨询、教练、核验与协调性质", "全部 13 项中有 12 项属此列"]),
              (8.82, "第二阶段 · 教育咨询 EC", "Phase 2 · Educational Consulting", CORAL, CORAL_PALE,
               ["需办学许可证", "一律转介持牌合作伙伴", "JFC 绝不无证提供课堂教学"])]
    for x, cn, en, col, pale, lines in panels:
        rect(s, x, 2.52, 3.62, 3.12, fill=pale, line=col, line_w=0.75)
        tf = textbox(s, x + 0.24, 2.70, 3.1, 0.6)
        single(tf, cn, first=True, size=11.4, color=col, bold=True, space_after=1)
        single(tf, en, size=7.8, color=MUTED, space_after=0)
        hline(s, x + 0.24, 3.34, 3.0, col, 0.75)
        tf = textbox(s, x + 0.24, 3.48, 3.15, 1.9)
        for k, ln in enumerate(lines):
            single(tf, "· " + ln, first=(k == 0), size=8.6, color=INK_SOFT,
                   line=1.3, space_after=5)

    note(s, "PIPL 同意书先于收集数据与派单；18 岁以下执行者须持经核实的家长同意书。",
         "PIPL consent is verified before any data is collected or task assigned; solvers "
         "under 18 need verified parental consent.")
    footer(s, *SECTIONS[14], 14, TOTAL)
    return s


# ------------------------------------------------------------------ 16 交付与承诺
def slide_delivery(prs):
    s = D.add_slide(prs)
    eyebrow(s, "04", "Why JFC", "交付形式与承诺", color=CORAL)
    h1(s, "六种交付形式，同一套标准", "Six delivery formats, one standard", )
    tf = textbox(s, MARGIN, 1.80, 9.4, 0.5)
    single(tf, "先定需求，再定形式；所有形式共用同一套阶段分类与保密条款。", first=True,
           size=11.6, color=INK_SOFT, line=1.3, space_after=2)
    single(tf, "The format is chosen after scoping, not before — and never changes the standard.",
           size=8.6, color=MUTED, space_after=0)

    groups = [("现场与在线", "On-site & Virtual", "半天到多天的现场咨询；一对一或小组视频辅导。",
               "Diagnosis and leadership work", ["01 现场咨询", "02 在线辅导"]),
              ("混合与定制", "Hybrid & Blended", "自学模块配直播辅导；长期跨团队能力建设。",
               "Capability building", ["03 混合项目", "04 公开招生", "05 定制混合"]),
              ("远程悬赏", "Remote Bounties", "B2TS 平台匿名派单，双团队并行交付。",
               "Deliverable-heavy work", ["06 远程团队悬赏"])]
    w, gap = 3.72, 0.28
    for i, (cn, en, d, tag, forms) in enumerate(groups):
        x = MARGIN + i * (w + gap)
        hue = (BLUE, BLUE_D, CORAL)[i]
        card(s, x, 2.52, w, 1.92, fill=tint(hue, 0.07))
        rect(s, x, 2.52, w, 0.075, fill=hue)
        tf = textbox(s, x + 0.26, 2.72, w - 0.5, 0.6)
        single(tf, cn, first=True, size=14, color=INK, bold=True, space_after=2)
        single(tf, en, size=8.2, color=MUTED, space_after=0)
        tf = textbox(s, x + 0.26, 3.36, w - 0.5, 0.6)
        single(tf, d, first=True, size=9.2, color=INK_SOFT, line=1.35, space_after=2)
        single(tf, tag, size=7.4, color=MUTED, space_after=0)
        fy = 4.06
        for k, f in enumerate(forms):
            fw = 0.30 + 0.085 * len(f)
            badge(s, x + 0.26 + k * (fw + 0.12) if k else x + 0.26, fy, fw, 0.28, f,
                  fill=tint(hue, 0.14), color=shade(hue, 0.22), size=7.6)

    tf = textbox(s, MARGIN, 4.70, 5.4, 0.4)
    single(tf, "成果承诺", first=True, size=10.8, color=INK, bold=True, space_after=1)
    single(tf, "Our commitment to results", size=7.8, color=MUTED, space_after=0)
    commits = ["培训前后评估，量化技能提升", "清晰里程碑，逐阶段共同回顾",
               "满意度与能力提升是最终标准", "公开经核实被中小企业直接录用的人数"]
    for i, c in enumerate(commits):
        y = 5.16 + i * 0.34
        rect(s, MARGIN, y + 0.09, 0.10, 0.10, fill=CORAL, shape=MSO_SHAPE.OVAL)
        tf = textbox(s, MARGIN + 0.24, y, 6.3, 0.3)
        single(tf, c, first=True, size=9.2, color=INK_SOFT, space_after=0)

    rect(s, 7.72, 4.70, 4.85, 1.66, fill=AMBER_PALE, line=AMBER_L, line_w=0.75)
    tf = textbox(s, 7.96, 4.86, 4.4, 1.4)
    single(tf, "PIPL 闸门", first=True, size=8, color=AMBER_D, spc=160, space_after=3)
    single(tf, "未核验同意书，不分配任务、不存储数据。", size=10.6, color=INK,
           line=1.35, space_after=3)
    single(tf, "No task is assigned and no data is stored until consent is verified.",
           size=7.8, color=MUTED, line=1.3, space_after=0)
    footer(s, *SECTIONS[15], 15, TOTAL)
    return s


# ------------------------------------------------------------------ 17 结尾
def slide_closing(prs, page):
    deep = mix(INK, BLUE_D, 0.52)
    s = D.add_slide(prs, deep)
    cover = os.path.join(PH, "closing.jpg")
    if os.path.exists(cover):
        photo(s, cover, 0, 0, W, H, desat=0.58, fx=0.5)
        veil(s, 0, 0, W, H, deep, 0.58)
        grad_rect(s, 0, 0, W * 0.74, H, deep, deep, angle=0, a1=0.78, a2=0.04)
    tf = textbox(s, MARGIN, 0.92, 8.6, 0.4)
    single(tf, "04 / WHY JFC · 为什么是 JFC", first=True, size=9,
           color=AMBER_L, spc=200, bold=True)
    tf = textbox(s, MARGIN, 1.30, 8.4, 1.2)
    single(tf, "为什么是 JFC", first=True, size=38, color=WHITE, bold=True, space_after=4)
    single(tf, "Why JFC", size=14, color=AMBER_L, space_after=0)

    edges = [("精品灵活", "Boutique & Agile", "高端项目由创始合伙人亲自带，标准合同由资深从业者交付。"),
             ("双文化", "Dual-Cultural", "团队在中国与西方市场两边生活过、工作过。"),
             ("真任务生态", "Working Ecosystem", "B2TS 让“经核验的作品集”成为可交付的成果。")]
    y = 2.62
    for i, (cn, en, d) in enumerate(edges):
        yy = y + i * 1.06
        vline(s, MARGIN, yy, 0.78, RGBColor(0x3D, 0x41, 0x51), 1.0)
        tf = textbox(s, MARGIN + 0.26, yy - 0.04, 6.2, 0.7)
        single(tf, cn + "  ", first=True, size=13, color=WHITE, bold=True, space_after=1)
        single(tf, en, size=7.8, color=RGBColor(0x8A, 0x90, 0xA0), space_after=2)
        single(tf, d, size=9.2, color=RGBColor(0xD5, 0xD9, 0xE2), line=1.3, space_after=0)

    hline(s, MARGIN, 5.78, 1.2, AMBER, 2.6)
    hline(s, MARGIN + 1.32, 5.78, 0.34, CORAL, 2.6)
    tf = textbox(s, MARGIN, 5.94, 7.4, 0.5)
    single(tf, "实力优先于学历——经核验的作品集胜过一纸文凭。", first=True,
           size=12.4, color=AMBER_L, space_after=2)
    single(tf, "Proof over pedigree: a verified portfolio outweighs a diploma.",
           size=8.4, color=RGBColor(0x8A, 0x90, 0xA0), space_after=0)

    veil(s, 8.62, 1.30, 3.96, 3.52, deep, 0.72)
    rect(s, 8.62, 1.30, 3.96, 3.52, fill=None, line=RGBColor(0x3A, 0x3D, 0x4C), line_w=0.75)
    color_strip(s, H - 0.075)
    tf = textbox(s, 8.90, 1.52, 3.4, 4.2)
    single(tf, "下一步", first=True, size=8, color=AMBER_L, spc=200, space_after=8)
    single(tf, "约一次 45 分钟的范围沟通", size=12.6, color=WHITE, bold=True, line=1.35, space_after=10)
    single(tf, "jfc.consulting@outlook.com", size=9, color=RGBColor(0xE6, 0xE8, 0xEE), space_after=4)
    single(tf, "+86 135 3406 5454", size=9, color=RGBColor(0xE6, 0xE8, 0xEE), space_after=4)
    single(tf, "广州南沙区凯翔路 1 号 408 房", size=8, color=RGBColor(0x9A, 0x9E, 0xAB), line=1.3, space_after=4)
    single(tf, "Unit 408, No. 1 Kaixiang Road, Nansha, Guangzhou", size=7, color=RGBColor(0x7E, 0x84, 0x95), line=1.3)
    footer(s, "why jfc", "为什么是 JFC", page, TOTAL, dark=True)
    return s


def build():
    prs = D.new_deck()
    slide_cover(prs)                                     # 1
    slide_contents(prs)                                  # 2
    slide_divider(prs, "I", "我们是谁", "Who We Are",
                  "13 项服务、4 大支柱、1 个引擎——先把结构说清楚，再谈卖什么。",
                  "Thirteen services, four pillars, one engine: structure first.",
                  [("13", " 项", "核心服务", "Core services"),
                   ("92", "%", "信息咨询覆盖", "IC coverage"),
                   ("5", " 项", "补充服务", "Supplemental")],
                  3, "divider1.jpg", "chapter i", "我们是谁", hue=BLUE)   # 3
    slide_overview(prs)                                  # 4
    slide_pillars(prs)                                   # 5
    slide_engine(prs)                                    # 6
    slide_tracks(prs)                                    # 7
    slide_divider(prs, "II", "我们卖什么", "What We Sell",
                  "四大支柱加五项补充服务：每一项都能说清交付物、阶段与边界。",
                  "Four pillars plus five offerings, each with deliverables, phase and boundary.",
                  [("13", " 项", "支柱核心服务", "Pillar services"),
                   ("5", " 项", "补充服务", "Supplemental"),
                   ("1", " 项", "EC 服务（3.2）", "EC service")],
                  8, "divider2.jpg", "chapter ii", "我们卖什么", hue=BLUE_D)  # 8
    slide_service(prs, 9, ("02", "What We Sell", "支柱一 · 全球准备"),
                  "支柱一 · 全球准备", "Pillar 1 · Global Readiness",
                  "学生、专业人士、家庭：一条链路，从基础到文化适应，再到高级应用。",
                  "Students, professionals and families: foundation, cultural adaptation, "
                  "advanced application.",
                  [("1.1", "大学及考试准备辅导", "University & Test Preparation",
                    "模拟面试含回放 · 文书审阅 · 作品集", "IC"),
                   ("1.2", "国际文化素养", "International Cultural Fluency",
                    "行前生存指南 · 文化情景演练", "IC"),
                   ("1.3", "全球团队专业英语", "Professional English for Global Teams",
                    "高管气场 · 邮件与演示打磨", "IC")],
                  "p1_eastasian.jpg", "示意插图 · 全球准备", "Illustrative",
                  "三项均为咨询与教练性质；第一阶段不含课堂教学、监考与计分教学。",
                  "Advisory and coaching only; no classroom teaching, invigilation or graded "
                  "instruction at Phase 1.", row_h=1.12, hue=BLUE,
                  sz_name=11.2, sz_detail=8.2)
    slide_service(prs, 10, ("02", "What We Sell", "支柱二 · 职业发展"),
                  "支柱二 · 职业发展", "Pillar 2 · Career Advancement",
                  "从职场新人到高管；青年入口只有一个——2.4 启航计划，走赛道 A。",
                  "From early career to executive; the Launchpad (2.4) is the only youth entry, "
                  "via Track A.",
                  [("2.1", "面试与谈判表现", "Interview & Negotiation",
                    "模拟面试 · 薪资谈判框架", "IC"),
                   ("2.2", "包容性领导力加速", "Inclusive Leadership",
                    "360 度反馈 · 公平任务分配审计", "IC"),
                   ("2.3", "AI 韧性职业规划", "AI-Resilient Career Design",
                    "四次密集辅导 · 90 天启动计划", "IC"),
                   ("2.4", "青年启航计划 16–22 岁", "Young Adult Launchpad",
                    "职业探索 · 赛道 A 入营", "IC")],
                  "p2_black.jpg", "示意插图 · 职业发展与领导力", "Illustrative",
                  "16–17 岁申请者须在入营前提交经核实的家长同意书；所有服务均为咨询性质。",
                  "Ages 16–17 need verified parental consent before onboarding; all services "
                  "are advisory.", row_h=0.80, hue=BLUE_D)
    slide_service(prs, 11, ("02", "What We Sell", "支柱三 · 中小企业"),
                  "支柱三 · 中小企业业务发展", "Pillar 3 · SME Business Development",
                  "组合里最大的一块：5 项、38%，也是唯一跨进第二阶段的支柱。",
                  "The largest pillar: five services, 38% of the portfolio, the only one "
                  "crossing into Phase 2.",
                  [("3.1", "中小企业人员与文化学院", "SME People & Culture Academy",
                    "反馈技巧 · OKR · 胜任力面试", "IC"),
                   ("3.2", "包容性教师培训", "Inclusive Teacher Training",
                    "IC 战略咨询 · EC 转介持牌伙伴", "IC + EC"),
                   ("3.3", "工作场所氛围与 VPV", "Workplace Climate & VPV",
                    "保密氛围评估 · 领导力行动", "IC"),
                   ("3.4", "高管演讲与包容性表达", "Executive Presentation",
                    "故事讲述 · 跨文化受众", "IC"),
                   ("3.5", "任务型商业解决方案", "Task-Based Solutions · B2TS",
                    "双团队并行 · 顾问审核", "IC")],
                  "p3_team.jpg", "示意插图 · 中小企业团队", "Illustrative",
                  "服务 3.2 的课堂交付部分转介持牌合作伙伴；3.5 是 B2TS 面向中小企业的交付端。",
                  "The classroom leg of 3.2 is referred to a licensed partner; 3.5 is the "
                  "SME-facing delivery side of B2TS.", row_h=0.62, hue=AMBER,
                  sz_name=9.4, sz_detail=7.2)
    slide_cscv(prs)                                      # 12
    slide_supplement(prs)                                # 13
    slide_compliance(prs)                                # 14
    slide_delivery(prs)                                  # 15
    slide_closing(prs, 16)                               # 16

    notes = [
        "对应 v5.4 文件第 1 页封面：主体、创始人、日期、联系方式。",
        "对应第 2 页目录：四章结构。",
        "对应第 3 页：先讲结构，13 项服务、四大支柱、B2TS 引擎独立计数。",
        "对应第 3 页（公司概览 + 图 1）：四个数字与 13 项服务分布，口径按核心服务计。",
        "对应第 6–7 页：四支柱服务数（3/4/5/1）与阶段构成，支柱三含唯一 EC 服务。",
        "对应第 4 页：悬赏五阶段、两支团队、顾问审核；不披露转化率。",
        "对应第 5 页：三赛道与能力矩阵，双人领导结构。",
        "对应第 6 页起：进入「卖什么」章节。",
        "对应第 8 页：支柱一三项服务与交付边界。",
        "对应第 9 页：支柱二四项服务，2.4 是唯一青年入口（走赛道 A）。",
        "对应第 10 页：支柱三五项服务，3.2 为 IC+EC 双重分类。",
        "对应第 11 页：CSCV 美元定价阶梯与利益冲突硬规定。",
        "对应第 12 页：五项补充服务标价与权益模式。",
        "对应第 13 页：IC 92% / EC 8%，PIPL 与未成年同意书。",
        "对应第 15–16 页：六种交付形式、成果承诺与能力覆盖。",
        "对应第 17–18 页：差异化主张、对外文案与联系方式。图片来源 Pexels License"
        "（可商用、免署名），清单见 assets/photos/SOURCES.md。",
    ]
    for sl, txt in zip(prs.slides, notes):
        sl.notes_slide.notes_text_frame.text = txt

    changed = postprocess.equalize(prs)
    if changed:
        top = sorted(changed.items(), key=lambda kv: -kv[1])[:6]
        print("中英同号：", ", ".join(f"{a}→{b}pt ×{n}" for (a, b), n in top))

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    prs.save(OUT)
    print("saved", OUT, "slides:", len(prs.slides.__iter__.__self__._sldIdLst))


if __name__ == "__main__":
    build()
