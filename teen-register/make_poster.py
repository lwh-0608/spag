#!/usr/bin/env python3
"""A4 首场体验海报（18–22 岁，300dpi，含报名二维码）。"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent
QR = Image.open(BASE / "teen_register_qr.png").convert("RGB")
OUT = BASE / "teen_register_poster_A4.png"
F = "/Users/a1-6/Library/Fonts/PingFangSC/PingFangSC-Regular.ttf"
FB = "/Users/a1-6/Library/Fonts/PingFangSC/PingFangSC-Semibold.ttf"
NAVY, GOLD, GRAY, CREAM = "#1B2A4A", "#C8963E", "#6E7684", "#F6F5F1"

W, H = 2480, 3508
img = Image.new("RGB", (W, H), "white")
d = ImageDraw.Draw(img)
f = lambda p, s: ImageFont.truetype(p, s)

d.rectangle([0, 0, W, 520], fill=NAVY)
d.rectangle([0, 520, W, 536], fill=GOLD)
d.text((160, 150), "JAZZFRONT CONSULTING", font=f(F, 46), fill="#C9D2E4")
d.text((160, 235), "JFC Teen Voices", font=f(FB, 96), fill="white")
d.text((160, 370), "青年英语角", font=f(F, 62), fill="#E8D9B8")

d.text((160, 660), "让英语真的", font=f(FB, 130), fill=NAVY)
d.text((160, 820), "被用出去", font=f(FB, 130), fill=NAVY)
d.text((160, 1010), "每周六 15:00–16:30 · 18–22 岁 · 12 人小班", font=f(F, 50), fill=GRAY)

items = [
    ("90 分钟", "每场一个真实任务：演讲、辩论、提案"),
    ("60 秒", "每个人都有一段英文表达，录像留档"),
    ("12 人", "按基础分三组，人人开口"),
    ("可旁听", "可旁听，现场至少 2 名工作人员"),
]
y = 1200
for k, v in items:
    d.rectangle([160, y, 2320, y + 190], fill=CREAM)
    d.text((220, y + 55), k, font=f(FB, 64), fill=GOLD)
    d.text((560, y + 65), v, font=f(F, 44), fill=NAVY)
    y += 220

d.text((160, y + 40), "不是提分班 · 不布置作业 · 不承诺分数", font=f(F, 48), fill=GRAY)
d.line([160, y + 150, 2320, y + 150], fill="#E5E3DC", width=3)
d.text((160, y + 210), "首场体验场 · 周六 15:00（日期待定）", font=f(FB, 56), fill=NAVY)

qr = QR.resize((720, 720), Image.NEAREST)
img.paste(qr, (160, y + 320))
d.text((960, y + 360), "扫码报名", font=f(FB, 88), fill=NAVY)
d.text((960, y + 490), "名额 12 · 填写约 2 分钟", font=f(F, 46), fill=GRAY)
d.text((960, y + 580), "手机 + 微信（选填）", font=f(F, 42), fill=GRAY)
d.text((960, y + 660), "datafusion.a.pinggy.link", font=f(F, 34), fill=GRAY)
d.text((960, y + 708), "/teen-register", font=f(F, 34), fill=GRAY)

d.line([160, 3320, 2320, 3320], fill="#E5E3DC", width=3)
d.text((160, 3360), "JFC · 广州南沙", font=f(F, 40), fill=GRAY)
d.text((1760, 3360), "Teen Voices", font=f(F, 40), fill=GRAY)
img.save(OUT, dpi=(300, 300))
print("saved", OUT, OUT.stat().st_size // 1024, "KB")
