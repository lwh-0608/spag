# -*- coding: utf-8 -*-
"""把下载的原图统一到同一套色温，输出 assets/photos/*.jpg（保留 raw_*.jpg 以便追溯）。

    python3 prep_photos.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from jfc_deck import grade_photo  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PH = os.path.join(HERE, "..", "assets", "photos")

# 成品名 ← 原图（Pexels ID 见 assets/photos/SOURCES.md）
MAP = {
    "cover.jpg": "raw_cover.jpg",
    "divider1.jpg": "raw_divider1.jpg",
    "divider2.jpg": "raw_divider2.jpg",
    "p1_eastasian.jpg": "raw_p1_students.jpg",
    "p2_black.jpg": "raw_p2_black.jpg",
    "p3_team.jpg": "raw_p3_sme.jpg",
    "cscv_factory.jpg": "raw_cscv_factory.jpg",
    "closing.jpg": "raw_closing.jpg",
}

# 每张的分离色调强度：室内暖光略轻，冷调场景略重
TUNE = {
    "cover.jpg": dict(desat=0.80, shadow_tint=(0.06, 0.24, 0.28), lift=0.030),
    "divider1.jpg": dict(desat=0.72, shadow_tint=(0.06, 0.24, 0.28), lift=0.034),
    "divider2.jpg": dict(desat=0.80, shadow_tint=(0.06, 0.24, 0.28), lift=0.030),
    "p1_eastasian.jpg": dict(desat=0.86, shadow_tint=(0.05, 0.20, 0.24), lift=0.022),
    "p2_black.jpg": dict(desat=0.82, shadow_tint=(0.05, 0.20, 0.24), lift=0.024),
    "p3_team.jpg": dict(desat=0.84, shadow_tint=(0.05, 0.20, 0.24), lift=0.022),
    "cscv_factory.jpg": dict(desat=0.76, shadow_tint=(0.06, 0.22, 0.26), lift=0.028),
    "closing.jpg": dict(desat=0.78, shadow_tint=(0.06, 0.24, 0.28), lift=0.028),
}


def main():
    for out, src in MAP.items():
        sp = os.path.join(PH, src)
        if not os.path.exists(sp):
            print("missing", src)
            continue
        grade_photo(sp, os.path.join(PH, out), **TUNE.get(out, {}))
        print("ok", out)


if __name__ == "__main__":
    main()
