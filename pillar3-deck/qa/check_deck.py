# -*- coding: utf-8 -*-
"""演示版自检：页数 / 画布 / 图表 / 真人插图 / 越界 / 文字密度 / 关键口径。

    python3 qa/check_deck.py
退出码 0 = 全部通过；1 = 有 FAIL。
"""
import os
import re
import sys

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.util import Emu

HERE = os.path.dirname(os.path.abspath(__file__))
DECK = os.path.join(HERE, "..", "deliverables", "JFC_支柱三_3.1-3.5_演示版.pptx")

CN = re.compile(r"[\u4e00-\u9fff]")
FAILS = []
WARNS = []

MUST_HAVE = [
    "SME People & Culture Academy",
    "Inclusive Teacher Training",
    "Workplace Climate & VPV Roadmap",
    "Executive Presentation & Inclusive Messaging",
    "Task-Based Business Solutions",
    "IC",
    "EC",
    "价表",
    "合成示例",
]
MUST_NOT_HAVE = ["None", "TODO", "&amp;", "{", "}", "nan"]


def run():
    prs = Presentation(DECK)
    slides = list(prs.slides)
    print(f"slides: {len(slides)}  size: {Emu(prs.slide_width).inches:.2f} x "
          f"{Emu(prs.slide_height).inches:.2f} in")
    if len(slides) != 16:
        FAILS.append(f"页数应为 16，实际 {len(slides)}")
    if abs(Emu(prs.slide_width).inches - 13.333) > 0.02:
        FAILS.append("画布不是 16:9（13.333in 宽）")

    SW, SH = Emu(prs.slide_width).inches, Emu(prs.slide_height).inches
    charts = {"pie": 0, "bar": 0, "column": 0}
    pics = 0
    photo_pages = []
    all_text = []

    for i, s in enumerate(slides, 1):
        text = []
        page_pics = 0
        for sh in s.shapes:
            if sh.left is not None and sh.top is not None:
                l, t = Emu(sh.left).inches, Emu(sh.top).inches
                r, b = l + Emu(sh.width).inches, t + Emu(sh.height).inches
                if l < -0.02 or t < -0.02 or r > SW + 0.02 or b > SH + 0.02:
                    if sh.shape_type == MSO_SHAPE_TYPE.PICTURE and l <= 0.01 and t <= 0.01:
                        pass  # 满版照片允许贴边
                    else:
                        WARNS.append(f"p{i}: 形状越界 {sh.name} "
                                     f"({l:.2f},{t:.2f})-({r:.2f},{b:.2f})")
            if sh.has_chart:
                ct = str(sh.chart.chart_type)
                if "DOUGHNUT" in ct or "PIE" in ct:
                    charts["pie"] += 1
                elif "COLUMN" in ct:
                    charts["column"] += 1
                elif "BAR" in ct:
                    charts["bar"] += 1
            if sh.shape_type == MSO_SHAPE_TYPE.PICTURE:
                pics += 1
                if Emu(sh.width).inches >= 1.0:
                    page_pics += 1
            if sh.has_text_frame:
                text.append(sh.text_frame.text)
        if page_pics:
            photo_pages.append(i)
        body = "".join(text)
        all_text.append(body)
        cn_chars = len(CN.findall(body))
        if cn_chars > 420:
            WARNS.append(f"p{i}: 中文 {cn_chars} 字，超过 420 字的精简线")

    print("charts:", charts, " pictures:", pics, " pages with photos:", photo_pages)
    print("warn count:", len(WARNS))

    if charts["pie"] < 1:
        FAILS.append("缺饼图/环图（构成）")
    if charts["bar"] + charts["column"] < 1:
        FAILS.append("缺柱状图/条形图（对比）")
    # 服务页（4–13 页）每页都要有真人插图
    # 案例页必须有真人插图；3.4 案例页按规范用图示（减法面板），允许无照片
    for p in (4, 6, 8, 12):
        if p not in photo_pages:
            FAILS.append(f"p{p} 缺真人插图")
    if 10 not in photo_pages and "卖的是减法" not in all_text[9]:
        FAILS.append("p10 既缺真人插图也缺图示表达")
    if pics < 12:
        FAILS.append(f"整册照片过少：{pics}")

    joined = "\n".join(all_text)
    for key in MUST_HAVE:
        if key not in joined:
            FAILS.append(f"缺关键口径：{key}")
    for bad in MUST_NOT_HAVE:
        if bad in joined:
            FAILS.append(f"出现污染串：{bad}")

    # 合成示例声明（第 2 页脚注或第 3 页）
    if "合成示例" not in joined:
        FAILS.append("缺「合成示例」边界声明")

    print("\nFAILS:")
    for f in FAILS:
        print("  FAIL", f)
    print("WARNS:")
    for w in WARNS:
        print("  WARN", w)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(run())
