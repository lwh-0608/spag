# -*- coding: utf-8 -*-
"""JFC 服务组合 · 演示版版式层。

骨架只借《JFC CSCV Service Deck v2（现场档案版）》的页型语法
（眉标 / 大标题 / 英文副题 / 主张句 / 证据块 / 边界注记 / 页脚），配色另起一套：
梅紫主色 + 莓红辅色 + 石墨中性色，纸面用冷调石白；深底页用墨紫黑，全篇无绿色。

本模块只提供壳与块：令牌、文字、线条、图片、页脚。内容与页序在 build.py。
"""
import os
import tempfile

from lxml import etree
from PIL import Image, ImageEnhance
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

# ---------------------------------------------------------------- 令牌
# 品牌色取自 JFC 标志：标志蓝 + 暖墨黑；纸面用米白，辅色用琥珀、珊瑚。
# 章节/支柱靠蓝（含深蓝）与暖色区分，不再使用绿色页面。
W, H = 13.333, 7.5
MARGIN = 0.78
CONTENT_TOP = 1.86
FOOT_Y = H - 0.62

INK = RGBColor(0x1F, 0x1A, 0x24)        # 墨紫黑
INK_SOFT = RGBColor(0x45, 0x3D, 0x4C)
MUTED = RGBColor(0x7A, 0x71, 0x81)
PAPER = RGBColor(0xF6, 0xF3, 0xF7)      # 冷调石白
CARD = RGBColor(0xFF, 0xFF, 0xFF)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

PLUM = RGBColor(0x5A, 0x3A, 0x78)       # 主色：梅紫
PLUM_D = RGBColor(0x37, 0x22, 0x4C)
PLUM_L = RGBColor(0xB9, 0xA3, 0xD0)
PLUM_PALE = RGBColor(0xEE, 0xE7, 0xF6)

BERRY = RGBColor(0xA0, 0x3A, 0x57)      # 辅色：莓红
BERRY_D = RGBColor(0x6E, 0x23, 0x40)
BERRY_L = RGBColor(0xD7, 0x9B, 0xB0)
BERRY_PALE = RGBColor(0xF8, 0xE8, 0xEE)

SLATE = RGBColor(0x3F, 0x4A, 0x55)      # 中性色：石板灰蓝
SLATE_D = RGBColor(0x26, 0x2E, 0x36)
SLATE_L = RGBColor(0x9A, 0xA6, 0xB2)
SLATE_PALE = RGBColor(0xE9, 0xED, 0xF1)

SAND = RGBColor(0xC9, 0xB1, 0x8C)       # 图表第四色：浅沙
LINE = RGBColor(0xE3, 0xDD, 0xE8)
LINE_DARK = RGBColor(0x4A, 0x40, 0x55)
INK_BG = RGBColor(0x17, 0x11, 0x1F)     # 深底页：墨紫黑，不用纯黑也不用深绿

# 兼容旧引用（图表与页面里按 TEAL/CORAL 取主/辅色）
TEAL, TEAL_D, TEAL_L, TEAL_PALE = PLUM, PLUM_D, PLUM_L, PLUM_PALE
BLUE, BLUE_D, BLUE_L, BLUE_PALE = PLUM, PLUM_D, PLUM_L, PLUM_PALE
AMBER, AMBER_D, AMBER_L, AMBER_PALE = BERRY, BERRY_D, BERRY_L, BERRY_PALE
CORAL, CORAL_D, CORAL_L, CORAL_PALE = SLATE, SLATE_D, SLATE_L, SLATE_PALE

CN = "Hiragino Sans GB"
EN = "Arial"
EN_MONO = "Menlo"

SZ_EYEBROW, SZ_H1_CN, SZ_H1_EN = 9.5, 33, 13.5
SZ_LEAD_CN, SZ_LEAD_EN = 14.5, 10.5
SZ_CARD_CN, SZ_CARD_EN = 15, 9.5
SZ_BODY_CN, SZ_BODY_EN = 11.5, 9
SZ_NOTE_CN, SZ_NOTE_EN = 9, 7.8
SZ_KPI = 46

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
PHOTOS = os.path.join(ASSETS, "photos")
LOGO_COLOR = os.path.join(ASSETS, "jfc_logo_color.png")
LOGO_WHITE = os.path.join(ASSETS, "jfc_logo_white.png")


# ---------------------------------------------------------------- 文字
def _font(run, *, size=None, bold=None, color=None, cn=CN, en=EN,
          spc=None, italic=None, caps_off=True, latin=None):
    """中英分别落字体：英文 Arial，中文冬青黑体简体（macOS 自带、有真体字重）。"""
    f = run.font
    if size is not None:
        f.size = Pt(size)
    if bold is not None:
        f.bold = bold
    if italic is not None:
        f.italic = italic
    if color is not None:
        f.color.rgb = color
    f.name = latin or en
    rPr = run._r.get_or_add_rPr()
    rPr.set("lang", "zh-CN")
    rPr.set("altLang", "en-US")
    if spc is not None:
        rPr.set("spc", str(int(spc)))
    if caps_off:
        rPr.set("cap", "none")
    latin = rPr.find(qn("a:latin"))
    for tag in ("a:ea", "a:cs"):
        el = rPr.find(qn(tag))
        if el is None:
            el = etree.SubElement(rPr, qn(tag))
        el.set("typeface", cn if tag == "a:ea" else en)
    if latin is not None:  # 保持 schema 顺序：latin 在前
        rPr.remove(latin)
        rPr.insert(list(rPr).index(rPr.find(qn("a:ea"))), latin)
    return run


def para(tf, first=False, align=PP_ALIGN.LEFT, space_before=0, space_after=0,
         line=1.16, indent=0):
    p = tf.paragraphs[0] if first else tf.add_paragraph()
    p.alignment = align
    p.line_spacing = line
    p.space_before = Pt(space_before)
    p.space_after = Pt(space_after)
    return p


def pair(tf, cn, en=None, *, first=False, size_cn=SZ_BODY_CN, size_en=SZ_BODY_EN,
         color_cn=INK, color_en=MUTED, bold_cn=False, bold_en=False,
         align=PP_ALIGN.LEFT, gap_cn_en=1.5, space_before=0, space_after=7,
         line=1.18, spc=None, cn_font=CN, en_font=EN, en_sep_pt=None):
    """中在上、英在下，英文小一号且偏浅——JFC 硬规则。"""
    p = para(tf, first=first, align=align, space_before=space_before,
             space_after=gap_cn_en, line=line)
    r = p.add_run()
    r.text = cn
    _font(r, size=size_cn, bold=bold_cn, color=color_cn, cn=cn_font, spc=spc,
          latin=cn_font)
    if en:
        p2 = tf.add_paragraph()
        p2.alignment = align
        p2.line_spacing = line
        p2.space_before = Pt(0)
        p2.space_after = Pt(space_after)
        r2 = p2.add_run()
        r2.text = en
        _font(r2, size=size_en, bold=bold_en, color=color_en, en=en_font,
              spc=en_sep_pt)
    else:
        p.space_after = Pt(space_after)
    return p


def textbox(slide, x, y, w, h, wrap=True, anchor=MSO_ANCHOR.TOP):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = wrap
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = 0
    tf.margin_top = tf.margin_bottom = 0
    return tf


def single(tf, text, *, first=False, size=11, color=INK, bold=False,
           align=PP_ALIGN.LEFT, spc=None, en_font=EN, cn_font=CN,
           space_after=0, line=1.15, italic=None):
    p = para(tf, first=first, align=align, space_after=space_after, line=line)
    r = p.add_run()
    r.text = text
    _font(r, size=size, bold=bold, color=color, en=en_font, cn=cn_font,
          spc=spc, italic=italic)
    return p


# ---------------------------------------------------------------- 形与线
def _no_style(sh):
    el = sh._element
    style = el.find(qn("p:style"))
    if style is not None:
        el.remove(style)


def rect(slide, x, y, w, h, *, fill=None, line=None, line_w=0.9,
         shape=MSO_SHAPE.RECTANGLE, dash=None):
    sh = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    _no_style(sh)
    sh.shadow.inherit = False
    if fill is None:
        sh.fill.background()
    else:
        sh.fill.solid()
        sh.fill.fore_color.rgb = fill
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = line
        sh.line.width = Pt(line_w)
        if dash:
            sh.line.dash_style = dash
    if sh.has_text_frame:
        sh.text_frame.word_wrap = True
    return sh


def mix(c1, c2, t=0.5):
    """两个 RGBColor 线性混合；t=0 取 c1，t=1 取 c2。"""
    return RGBColor(int(c1[0] + (c2[0] - c1[0]) * t),
                    int(c1[1] + (c2[1] - c1[1]) * t),
                    int(c1[2] + (c2[2] - c1[2]) * t))


def tint(c, t=0.12):
    """把颜色按 t 混入米白纸面，用作卡片底。"""
    return mix(PAPER, c, t)


def shade(c, t=0.18):
    return mix(c, RGBColor(0, 0, 0), t)


def grad_rect(slide, x, y, w, h, c1, c2, *, angle=90, a1=1.0, a2=1.0):
    """线性渐变矩形（用于封面/章节页的色带与柔化过渡）。"""
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y),
                                Inches(w), Inches(h))
    _no_style(sh)
    sh.shadow.inherit = False
    sh.line.fill.background()
    fill = sh.fill
    fill.gradient()
    stops = fill.gradient_stops
    for stop, color, alpha in ((stops[0], c1, a1), (stops[1], c2, a2)):
        stop.color.rgb = color
        srgb = stop.color._xFill.find(qn("a:srgbClr"))
        if srgb is not None and alpha < 1.0:
            el = etree.SubElement(srgb, qn("a:alpha"))
            el.set("val", str(int(alpha * 100000)))
    try:
        fill.gradient_angle = angle
    except Exception:
        pass
    return sh


def chip(slide, x, y, color, *, w=0.30, h=0.085):
    """眉标前的小色块，用来给每一章/每一支柱建立色彩身份。"""
    return rect(slide, x, y, w, h, fill=color)


def hline(slide, x, y, w, color=LINE, weight=1.0):
    ln = slide.shapes.add_connector(1, Inches(x), Inches(y), Inches(x + w), Inches(y))
    _no_style(ln)
    ln.shadow.inherit = False
    ln.line.color.rgb = color
    ln.line.width = Pt(weight)
    return ln


def vline(slide, x, y, h, color=LINE, weight=1.0):
    ln = slide.shapes.add_connector(1, Inches(x), Inches(y), Inches(x), Inches(y + h))
    _no_style(ln)
    ln.shadow.inherit = False
    ln.line.color.rgb = color
    ln.line.width = Pt(weight)
    return ln


def bg(slide, fill=PAPER):
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0,
                                Inches(W), Inches(H))
    sh.shadow.inherit = False
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    sh.line.fill.background()
    # 置于底层
    sp = sh._element
    tree = sp.getparent()
    tree.remove(sp)
    tree.insert(2, sp)
    return sh


# ---------------------------------------------------------------- 图片
def _cover_crop(im, ratio, fx=0.5, fy=0.5):
    """按目标比例裁切；fx/fy 决定取景位置（0=左/上，1=右/下）。"""
    w, h = im.size
    target = ratio
    cur = w / h
    if cur > target:
        new_w = int(h * target)
        left = int((w - new_w) * fx)
        return im.crop((left, 0, left + new_w, h))
    new_h = int(w / target)
    top = int((h - new_h) * fy)
    return im.crop((0, top, w, top + new_h))


def photo(slide, path, x, y, w, h, *, desat=0.62, darkness=0.0, fx=0.5, fy=0.5):
    """按框裁切填充；轻微去饱和 + 冷调阴影，让不同来源的照片统一到同一套色。"""
    im = Image.open(path).convert("RGB")
    im = _cover_crop(im, w / h, fx, fy)
    im = ImageEnhance.Color(im).enhance(desat)
    im = ImageEnhance.Brightness(im).enhance(1.02)
    if darkness:
        im = ImageEnhance.Brightness(im).enhance(1.0 - darkness)
    # 目标像素：192 ppi 足够屏显与投影
    tw_px = int(w * 192)
    im = im.resize((tw_px, int(tw_px / (w / h))), Image.LANCZOS)
    fd, tmp = tempfile.mkstemp(suffix=".jpg")
    os.close(fd)
    im.save(tmp, quality=90, optimize=True)
    pic = slide.shapes.add_picture(tmp, Inches(x), Inches(y), Inches(w), Inches(h))
    os.unlink(tmp)
    return pic


def grade_photo(src, dst, *, desat=0.70, shadow_tint=(0.22, 0.14, 0.26),
                lift=0.02, warm_high=0.03):
    """一次性预处理：降饱和 + 冷阴影 + 微暖高光。统一素材色温，不改肤色结构。"""
    im = Image.open(src).convert("RGB")
    im = ImageEnhance.Color(im).enhance(desat)
    im = ImageEnhance.Contrast(im).enhance(1.04)
    # 用 numpy 做柔和分离色调
    import numpy as np
    a = np.asarray(im).astype(np.float32) / 255.0
    luma = a @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
    shade = np.clip(1.0 - luma, 0, 1) ** 1.6
    for c, s in enumerate(shadow_tint):
        a[..., c] = a[..., c] * (1 - lift * shade) + s * lift * shade * 3.2
    high = np.clip(luma, 0, 1) ** 2.2
    for c, s in enumerate((1.0, 0.985, 0.955)):
        a[..., c] = a[..., c] + (s - a[..., c]) * warm_high * high
    a = np.clip(a, 0, 1)
    Image.fromarray((a * 255).astype("uint8")).save(dst, quality=94, optimize=True)
    return dst


# ---------------------------------------------------------------- 页壳
def eyebrow(slide, num, en, cn, *, color=TEAL, y=0.56, x=MARGIN):
    # 页顶细色带：每页用自己那一章的颜色，读起来有节奏
    rect(slide, 0, 0, W, 0.085, fill=color)
    chip(slide, x, y + 0.045, color, w=0.24, h=0.085)
    tf = textbox(slide, x + 0.36, y, 8.9, 0.28)
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = f"{num} / {en.upper()} · {cn}"
    _font(r, size=SZ_EYEBROW, color=color, spc=180, bold=True, en=EN)
    return tf


def h1(slide, cn, en, *, x=MARGIN, y=0.92, w=10.8, color=INK, en_color=MUTED,
       size_cn=SZ_H1_CN, size_en=SZ_H1_EN, rule=None):
    tf = textbox(slide, x, y, w, 1.0)
    pair(tf, cn, en, first=True, size_cn=size_cn, size_en=size_en,
         color_cn=color, color_en=en_color, bold_cn=True, gap_cn_en=4,
         space_after=0, line=1.06)
    if rule is not None:
        hline(slide, x, y + 1.02, 0.86, rule, 3.0)
    return tf


def note(slide, cn, en, *, x=MARGIN, y=H - 1.30, w=11.8, color=MUTED):
    tf = textbox(slide, x, y, w, 0.46)
    single(tf, cn, first=True, size=SZ_NOTE_CN, color=color, space_after=1)
    if en:
        single(tf, en, size=SZ_NOTE_EN, color=color)
    return tf


def footer(slide, section_en, section_cn, page, total, *, dark=False):
    line_color = LINE_DARK if dark else LINE
    text_color = RGBColor(0x9A, 0x9E, 0xAB) if dark else MUTED
    hline(slide, MARGIN, FOOT_Y - 0.16, W - 2 * MARGIN, line_color, 0.75)
    logo = LOGO_WHITE if dark else LOGO_COLOR
    if os.path.exists(logo):
        slide.shapes.add_picture(logo, Inches(MARGIN), Inches(FOOT_Y - 0.07),
                                 height=Inches(0.24))
        x_txt = MARGIN + 1.06
    else:
        x_txt = MARGIN
    tf = textbox(slide, x_txt, FOOT_Y + 0.01, 3.4, 0.24)
    single(tf, "JAZZFRONT CONSULTING · 广州玄墨商业咨询有限公司", first=True,
           size=7.2, color=text_color, spc=40)
    tf2 = textbox(slide, 5.2, FOOT_Y + 0.01, 4.2, 0.24)
    single(tf2, f"{section_en.upper()} · {section_cn}", first=True, size=7.2,
           color=text_color, align=PP_ALIGN.CENTER, spc=60)
    tf3 = textbox(slide, W - MARGIN - 1.5, FOOT_Y + 0.01, 1.5, 0.24)
    single(tf3, f"{page:02d} / {total:02d}", first=True, size=8, color=text_color,
           align=PP_ALIGN.RIGHT, spc=60, en_font=EN_MONO)


def add_slide(prs, fill=PAPER):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg(slide, fill)
    return slide


def new_deck():
    prs = Presentation()
    prs.slide_width = Inches(W)
    prs.slide_height = Inches(H)
    return prs


# ---------------------------------------------------------------- 小构件
def card(slide, x, y, w, h, *, fill=CARD, line=LINE, accent=None, accent_w=0.05):
    rect(slide, x, y, w, h, fill=fill, line=line, line_w=0.75)
    if accent:
        rect(slide, x, y, accent_w, h, fill=accent)


def badge(slide, x, y, w, h, label, *, fill=TEAL, color=WHITE, size=8.5, spc=80):
    sh = rect(slide, x, y, w, h, fill=fill)
    tf = sh.text_frame
    tf.margin_left = tf.margin_right = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    single(tf, label, first=True, size=size, color=color, bold=True,
           align=PP_ALIGN.CENTER, spc=spc)
    return sh


def kpi(slide, x, y, w, number, unit, cn, en, *, color=INK, num_color=TEAL,
        num_size=SZ_KPI):
    tf = textbox(slide, x, y, w, 0.86)
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = number
    _font(r, size=num_size, bold=True, color=num_color, en=EN, cn=CN)
    if unit:
        r2 = p.add_run()
        r2.text = unit
        _font(r2, size=num_size * 0.42, bold=True, color=num_color, en=EN, cn=CN)
    tf2 = textbox(slide, x, y + 0.82, w, 0.6)
    pair(tf2, cn, en, first=True, size_cn=11, size_en=8.2, color_cn=INK_SOFT,
         color_en=MUTED, gap_cn_en=1, space_after=0, bold_cn=True)
    return tf


def arrow_right(slide, x, y, size=0.34, color=TEAL):
    sh = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x), Inches(y),
                                Inches(size), Inches(size * 0.62))
    sh.shadow.inherit = False
    sh.fill.solid()
    sh.fill.fore_color.rgb = color
    sh.line.fill.background()
    return sh
