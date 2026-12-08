# -*- coding: utf-8 -*-
"""演示版自检：页数、图文结构、越界、必配图、关键数字、备注。

    python3 qa/check_deck.py
退出码 0 = 全部通过。
"""
import os
import re
import sys

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.util import Emu

HERE = os.path.dirname(os.path.abspath(__file__))
DECK = os.path.join(HERE, "..", "deliverables", "JFC服务组合_演示版.pptx")

CN = re.compile(r"[\u4e00-\u9fff]")
FAILS = []
WARNS = []


def run():
    prs = Presentation(DECK)
    slides = list(prs.slides)
    print(f"slides: {len(slides)}  size: {Emu(prs.slide_width).inches:.2f} x "
          f"{Emu(prs.slide_height).inches:.2f} in")
    if len(slides) != 16:
        FAILS.append(f"页数应为 16，实际 {len(slides)}")
    if abs(Emu(prs.slide_width).inches - 13.333) > 0.01:
        FAILS.append("画布不是 16:9 13.333in")

    SW, SH = Emu(prs.slide_width).inches, Emu(prs.slide_height).inches
    charts, pics, doughnuts, bars = 0, 0, 0, 0
    for i, s in enumerate(slides, 1):
        text = []
        for sh in s.shapes:
            if sh.left is not None and sh.top is not None:
                l, t = Emu(sh.left).inches, Emu(sh.top).inches
                r, b = l + Emu(sh.width).inches, t + Emu(sh.height).inches
                if l < -0.02 or t < -0.02 or r > SW + 0.02 or b > SH + 0.02:
                    if sh.shape_type == MSO_SHAPE_TYPE.PICTURE and (l <= 0.01 and t <= 0.01):
                        pass  # 满版照片允许贴边
                    else:
                        WARNS.append(f"p{i}: 形状越界 {sh.name} "
                                     f"({l:.2f},{t:.2f})-({r:.2f},{b:.2f})")
            if sh.has_chart:
                charts += 1
                ct = sh.chart.chart_type
                if "DOUGHNUT" in str(ct):
                    doughnuts += 1
                if "BAR" in str(ct):
                    bars += 1
            if sh.shape_type == MSO_SHAPE_TYPE.PICTURE:
                pics += 1
            if sh.has_text_frame:
                text.append(sh.text_frame.text)
        body = "".join(text)
        cn_chars = len(CN.findall(body))
        if cn_chars > 420:
            FAILS.append(f"p{i}: 中文 {cn_chars} 字，超出精简上限 420")
        if not s.has_notes_slide or not s.notes_slide.notes_text_frame.text.strip():
            FAILS.append(f"p{i}: 缺演讲者备注")
        for bad in ("TODO", "None", "占位", "Lorem"):
            if bad in body:
                FAILS.append(f"p{i}: 出现占位文本 {bad!r}")

    if charts < 4:
        FAILS.append(f"原生图表应 ≥4，实际 {charts}")
    if doughnuts < 2:
        FAILS.append(f"环形/饼图应 ≥2，实际 {doughnuts}")
    if bars < 2:
        FAILS.append(f"条形/柱状图应 ≥2，实际 {bars}")
    if pics < 8:
        FAILS.append(f"图片（含徽标）应 ≥8，实际 {pics}")

    chart_text = []
    for s in slides:
        for sh in s.shapes:
            if sh.has_chart:
                for plot in sh.chart.plots:
                    cats = list(plot.categories)
                    chart_text += [str(c) for c in cats]
                    for ser in plot.series:
                        chart_text += [f"{v:,.0f}" for v in ser.values if v is not None]
    alltext = "\n".join(
        [sh.text_frame.text for s in slides for sh in s.shapes if sh.has_text_frame]
        + chart_text)
    facts = ["13 项", "92%", "12 项", "8%", "800", "2,500", "6,000",
             "3.5", "2.4", "PIPL", "CSCV"]
    for f in facts:
        if f not in alltext:
            FAILS.append(f"关键口径缺失：{f}")

    print(f"charts={charts} doughnut={doughnuts} bar={bars} pictures={pics}")
    print(f"全篇中文 {len(CN.findall(alltext))} 字（含图例/页脚）")
    if WARNS:
        print("\nWARN:")
        for w in WARNS:
            print(" -", w)
    if FAILS:
        print("\nFAIL:")
        for f in FAILS:
            print(" -", f)
        return 1
    print("\nPASS: 全部检查通过")
    return 0


if __name__ == "__main__":
    sys.exit(run())
