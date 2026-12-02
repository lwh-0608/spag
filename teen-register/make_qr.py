#!/usr/bin/env python3
"""make_qr.py — 青少年英语角报名二维码（含 A5 桌卡）

用法：
    python3 make_qr.py                 # 用默认公网地址生成并解码校验
    python3 make_qr.py --url URL       # 换地址（例如隧道域名变化时）
    python3 make_qr.py --check         # 只解码校验已有 PNG

规格沿用《二维码印刷规范》：纠错 H、静区 4 模块、码点深蓝 #1B2A4A、
静区纯白；输出同时给 1200px 方图与 A5 300dpi 桌卡。
"""
import argparse
import sys
from pathlib import Path

import qrcode
from PIL import Image, ImageDraw, ImageFont
from qrcode.constants import ERROR_CORRECT_H

BASE = Path(__file__).resolve().parent
DEFAULT_URL = "https://datafusion.a.pinggy.link/teen-register"
QR_ONLY = BASE / "teen_register_qr.png"
DESK_CARD = BASE / "teen_register_deskcard_A5.png"

NAVY = "#1B2A4A"
GOLD = "#C8963E"
GRAY = "#6E7684"
FONT_BOLD = "/Users/a1-6/Library/Fonts/PingFangSC/PingFangSC-Semibold.ttf"
FONT_TEXT = "/Users/a1-6/Library/Fonts/PingFangSC/PingFangSC-Regular.ttf"


def build_qr(url: str, box: int = 12, border: int = 4) -> Image.Image:
    qr = qrcode.QRCode(error_correction=ERROR_CORRECT_H, box_size=box, border=border)
    qr.add_data(url)
    qr.make(fit=True)
    return qr.make_image(fill_color=NAVY, back_color="white").convert("RGB")


def decode(path: Path) -> str:
    """解码校验：OpenCV 的 QRCodeDetector（本机没装 zbar 共享库）。"""
    import cv2
    import numpy as np
    img = cv2.imread(str(path))
    data, _, _ = cv2.QRCodeDetector().detectAndDecode(img)
    if data:
        return data
    # 兜底：放大后再试一次（A5 桌卡里的码相对画布很小）
    big = cv2.resize(img, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST)
    data, _, _ = cv2.QRCodeDetector().detectAndDecode(big)
    return data or ""


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_TEXT, size)


def build_deskcard(qr_img: Image.Image, url: str) -> Image.Image:
    """A5 竖版 300dpi：标题 + 二维码 + 三步说明 + 底部品牌行。"""
    W, H = 1748, 2480
    card = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(card)

    d.rectangle([0, 0, W, 26], fill=GOLD)
    d.text((120, 150), "JAZZFRONT CONSULTING", font=font(40), fill=NAVY)
    d.text((120, 230), "JFC Teen Voices", font=font(72), fill=NAVY)
    d.text((120, 330), "青少年英语角 · 活动报名", font=font(52), fill=GRAY)
    d.line([120, 430, W - 120, 430], fill=GOLD, width=4)

    qr_size = 1000
    qr_img = qr_img.resize((qr_size, qr_size), Image.NEAREST)
    card.paste(qr_img, ((W - qr_size) // 2, 520))

    y = 1600
    steps = [
        "1  扫码填写报名表（约 2 分钟）",
        "2  选择想参加的场次",
        "3  活动前我们会电话或微信确认",
    ]
    for s in steps:
        d.text((160, y), s, font=font(46), fill=NAVY)
        y += 96

    d.text((160, y + 40), "家长可全程旁听 · 现场至少 2 名成年工作人员", font=font(36), fill=GRAY)
    d.text((160, y + 120), "不是提分班：每场孩子带走一段能说给别人听的表达", font=font(36), fill=GRAY)

    d.line([120, H - 260, W - 120, H - 260], fill="#E5E3DC", width=3)
    d.text((120, H - 210), url, font=font(30), fill=GRAY)
    d.text((W - 520, H - 210), "JFC · 广州南沙", font=font(30), fill=GRAY)
    return card


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    if args.check:
        for p in (QR_ONLY, DESK_CARD):
            if not p.exists():
                print(f"missing {p.name}")
                return 1
            got = decode(p)
            print(f"{p.name}: {'OK' if got == args.url else 'MISMATCH'} -> {got}")
            if got != args.url:
                return 1
        return 0

    qr_img = build_qr(args.url)
    qr_img.save(QR_ONLY)
    build_deskcard(qr_img, args.url).save(DESK_CARD, dpi=(300, 300))
    print(f"url: {args.url}")
    for p in (QR_ONLY, DESK_CARD):
        got = decode(p)
        print(f"{p.name}: {p.stat().st_size // 1024} KB · decode={'OK' if got == args.url else 'MISMATCH'}")
        if got != args.url:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
