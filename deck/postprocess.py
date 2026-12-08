# -*- coding: utf-8 -*-
"""中英同号后处理。

owner 口径（2026-12-08）：中英文字大小相同，用行距与颜色区分，不再「英文小一号」。
生成时各页仍按旧习惯写死字号，这里统一收口：同一文本框里「中文段 + 紧跟的英文段」
视为一对，把英文段设为与中文段同号，并在英文段前加一点间距；颜色不变（英文仍偏浅），
这样大小一致、层次靠空白和色彩区分。

标题（>= 24pt 的中文段）不参与：画面标题仍是「大中文 + 次一级英文」的展示层级。
"""
import copy

from pptx.util import Pt

CN_MIN, CN_MAX = "\u4e00", "\u9fff"
TITLE_FLOOR = 24.0      # 中文 >= 该字号视为展示标题，不做同号
EN_GAP_PT = 3.5         # 英文段前的额外间距


def _has_cjk(text):
    return any(CN_MIN <= ch <= CN_MAX for ch in text)


def _para_size(p):
    sizes = [r.font.size.pt for r in p.runs if r.font.size is not None]
    return max(sizes) if sizes else None


def _set_para_size(p, size):
    for r in p.runs:
        r.font.size = Pt(size)


def _encode(tf, size_map):
    """把一对（中文段, 英文段）的英文段调成同号。"""
    paras = list(tf.paragraphs)
    last_cn = None
    for p in paras:
        text = "".join(r.text for r in p.runs)
        if not text.strip():
            continue
        size = _para_size(p)
        if _has_cjk(text):
            last_cn = size
            continue
        if last_cn is None or size is None:
            continue
        if last_cn >= TITLE_FLOOR:      # 展示标题：保持层级
            last_cn = None
            continue
        if abs(size - last_cn) > 0.05:
            _set_para_size(p, last_cn)
            size_map.append((round(size, 1), round(last_cn, 1)))
        if p.space_before is None or p.space_before < Pt(EN_GAP_PT):
            p.space_before = Pt(EN_GAP_PT)
        last_cn = None


def equalize(prs):
    size_map = []
    for slide in prs.slides:
        for sh in slide.shapes:
            if sh.has_text_frame:
                _encode(sh.text_frame, size_map)
    # 表格单元格也走一遍（本稿暂未使用表格，留作扩展）
    changed = {}
    for old, new in size_map:
        changed[(old, new)] = changed.get((old, new), 0) + 1
    return changed
