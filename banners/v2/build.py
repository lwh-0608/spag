# -*- coding: utf-8 -*-
"""Build the v2 alternative direction (ENGLISH BOLD) and its review previews.

Deliverables:
    banners/v2/png/<brand>-<format>.png (+ @2x)
    banners/v2/preview/safe-zones/*.png        safe-area proofs
    banners/v2/preview/contact-sheet-v2.png    all ten v2 banners
    banners/v2/preview/mockups/*.png           v1.2 vs v2 LinkedIn/X/FB/YT mockups
    banners/v2/qa/report.md / report.json

Run from the ticket root:
    /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 banners/v2/build.py
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
KIT = ROOT / "banners" / "kit"
V2 = ROOT / "banners" / "v2"
sys.path.insert(0, str(KIT))
sys.path.insert(0, str(KIT / "tools"))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

import render as R  # noqa: E402
from platform_specs import ORDER, PLATFORMS  # noqa: E402

# reuse the kit's banner checks
_spec = importlib.util.spec_from_file_location("kitbuild", KIT / "tools" / "build.py")
kitbuild = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(kitbuild)
check_banner = kitbuild.check_banner

BRANDS = ["jfc", "cscv"]
BRAND_LABEL = {"jfc": "JFC · ICE EDITORIAL", "cscv": "CSCV · NAVY BOLD"}


def _cjk(text: str) -> int:
    return sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")


# ---------------------------------------------------------------- mockups
def _mockup_html(brand: str, fmt: str) -> str:
    from preview import IDENTITY, SUBTITLE  # noqa: E402  (kit preview module)

    spec = PLATFORMS[fmt]
    w, h = spec["canvas"]
    border = w / 1000
    banner_h = round(1000 * h / w)
    idn = IDENTITY[brand]
    state_label, platform = SUBTITLE[fmt]
    before = f"../../../../banners/{brand}/png/{fmt}.png"
    after = f"../../../../banners/v2/png/{brand}-{fmt}.png"
    logo = "../../../../banners/kit/assets/logo-color.png"
    avatar_style = (' style="width:190px;height:190px;margin-top:-110px"'
                    if fmt == "linkedin-personal" else "")

    def col(state: str, src: str, label: str) -> str:
        return f"""
      <div class="col">
        <p class="state state--{state}">{label}</p>
        <div class="card">
          <div class="banner" style="height:{banner_h}px"><img src="{src}" alt="{brand} {fmt}"></div>
          <div class="identity">
            <div class="avatar"{avatar_style}><img src="{logo}" alt="logo"></div>
            <h1>{idn['name']}</h1>
            <p class="sub">{idn['sub_cn']}</p>
            <p class="sub">{idn['sub_en']}</p>
            <p class="meta">{idn['meta']}</p>
            <span class="tag">{idn['tag']}</span>
          </div>
        </div>
      </div>"""

    return f"""<!doctype html>
<html><head><meta charset="utf-8">
<link rel="stylesheet" href="mockup.css">
</head><body>
<div class="sheet">
  <div class="sheet-head">
    <div class="sheet-title">{platform} · {state_label} — {BRAND_LABEL[brand]}</div>
    <div class="sheet-note">interface mockup, not an actual platform screenshot · 界面示意图</div>
  </div>
  <div class="pair">
    {col('before', before, 'BEFORE · v1.2 — bilingual')}
    {col('after', after, 'AFTER · v2 — all English, logo top-right')}
  </div>
  <p class="caption"><b>Before:</b> v1.2 bilingual template. <b>After:</b> the v2 English-Bold direction —
  one language, larger type, company logo at the top-right, fewer elements.</p>
</div>
</body></html>"""


def build_mockups(browser):
    out = V2 / "preview" / "mockups"
    out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "preview" / "mockups" / "src" / "mockup.css", out / "mockup.css")
    made = []
    for brand in BRANDS:
        for fmt in ORDER:
            spec = PLATFORMS[fmt]
            w, h = spec["canvas"]
            banner_h = round(1000 * h / w)
            sheet_h = 36 + 60 + banner_h + 300 + 60
            html = out / f"{brand}-{fmt}.html"
            html.write_text(_mockup_html(brand, fmt), encoding="utf-8")
            dest = out / f"{brand}-{fmt}-v1-v2.png"
            R.render_page(browser, html, dest, 2160, sheet_h, dsf=2)
            made.append(dest)
    return made


# ---------------------------------------------------------------- fonts
def _font(size: int, weight: str = "regular"):
    p = "/System/Library/Fonts/Avenir Next.ttc"
    idx = {"regular": 7, "medium": 5, "bold": 0, "demi": 2}[weight]
    try:
        return ImageFont.truetype(p, size, index=idx)
    except Exception:
        return ImageFont.load_default()


# ---------------------------------------------------------------- sheet
def contact_sheet():
    pad = 40
    cols = 5
    cell_w = (2400 - 2 * pad) // cols
    box_w, box_h = cell_w - 24, 190
    row_h = 300
    H = 230 + 2 * (row_h + 46) + 70
    sheet = Image.new("RGB", (2400, H), "#0b1420")
    d = ImageDraw.Draw(sheet)
    f_title = _font(56, "bold")
    f_sub = _font(21, "medium")
    f_brand = _font(27, "bold")
    f_cell = _font(15, "medium")
    f_small = _font(14, "regular")
    d.text((pad, 50), "JFC / CSCV · V2", font=f_title, fill="#e7f0fd")
    d.text((pad, 116), "ENGLISH BOLD — alternative banner direction", font=f_title, fill="#ffffff")
    d.text((pad, 178), "all English · larger, clearer type · company logo top-right · 5 formats × 2 brands · December 2026",
           font=f_sub, fill="#7ea6ff")
    for row, brand in enumerate(BRANDS):
        y = 230 + row * (row_h + 46)
        d.text((pad, y), BRAND_LABEL[brand], font=f_brand,
               fill={"jfc": "#7ea6ff", "cscv": "#ff7a45"}[brand])
        for col, fmt in enumerate(ORDER):
            png = V2 / "png" / f"{brand}-{fmt}.png"
            if not png.exists():
                continue
            x = pad + col * cell_w
            im = Image.open(png).convert("RGB")
            im.thumbnail((box_w, box_h), Image.LANCZOS)
            bx = x + (cell_w - 24 - im.width) // 2
            by = y + 48 + (box_h - im.height) // 2
            sheet.paste(im, (bx, by))
            d.rectangle([x + 2, y + 44, x + cell_w - 22, y + 48 + box_h + 4],
                        outline="#22303f", width=1)
            spec = PLATFORMS[fmt]
            d.text((x + 2, y + 48 + box_h + 16), spec["name_en"], font=f_cell, fill="#c9d2de")
            d.text((x + 2, y + 48 + box_h + 40),
                   f"{spec['canvas'][0]}×{spec['canvas'][1]} px · PNG", font=f_small, fill="#6f7f92")
    d.text((pad, H - 48),
           "v2 is an alternative direction for review; the full bilingual v1.2 kit remains in banners/{jfc,cscv}/png.",
           font=f_small, fill="#6f7f92")
    out = V2 / "preview" / "contact-sheet-v2.png"
    sheet.save(out, optimize=True)
    return out


# ---------------------------------------------------------------- main
def main() -> int:
    results = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            for brand in BRANDS:
                results[brand] = {}
                for fmt in ORDER:
                    html = V2 / "src" / f"{brand}-{fmt}.html"
                    png = V2 / "png" / f"{brand}-{fmt}.png"
                    r = R.render_one(browser, html, png, fmt)
                    probe = r["probe"]
                    checks = [c for c in check_banner(brand, fmt, html, png, probe)
                              if c["name"] not in ("bilingual", "lang_pairs")]
                    # v2 is English-only by design: check for zero CJK instead of bilingual
                    cjk = _cjk(probe["bodyText"])
                    checks.append({"name": "english_only", "ok": cjk == 0,
                                   "detail": f"cjk chars={cjk}", "level": "fail" if cjk else "pass"})
                    fails = [c for c in checks if not c["ok"] and c["level"] == "fail"]
                    warns = [c for c in checks if not c["ok"] and c["level"] == "warn"]
                    results[brand][fmt] = {
                        "status": "fail" if fails else ("warn" if warns else "pass"),
                        "checks": checks,
                    }
                    overlay = V2 / "preview" / "safe-zones" / f"{brand}-{fmt}-safe.png"
                    R.render_one(browser, html, overlay, fmt, overlay=True)
            mockups = build_mockups(browser)
        finally:
            browser.close()

    sheet = contact_sheet()

    # report
    qa = V2 / "qa"
    qa.mkdir(parents=True, exist_ok=True)
    (qa / "report.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = ["# V2 (English Bold) — QA report", "",
             "Alternative direction: all English, larger type, logo top-right. Same platform canvas and safe areas as v1.2.", "",
             "| brand | format | status | detail |", "|---|---|---|---|"]
    total = fails_total = 0
    for brand in BRANDS:
        for fmt in ORDER:
            r = results[brand][fmt]
            total += 1
            bad = [c for c in r["checks"] if not c["ok"] and c["level"] == "fail"]
            wrn = [c for c in r["checks"] if not c["ok"] and c["level"] == "warn"]
            fails_total += 1 if bad else 0
            detail = "; ".join(f"**{c['name']}**: {c['detail']}" for c in bad[:4]) if bad else (
                "; ".join(f"warn {c['name']}: {c['detail']}" for c in wrn[:2]) if wrn else "all checks pass")
            lines.append(f"| {brand} | `{fmt}` | {r['status']} | {detail} |")
    lines += ["", f"**{total} v2 banners checked, {fails_total} with failures.**",
              f"Preview: `{sheet.relative_to(ROOT)}`; mockups: {len(mockups)} in `banners/v2/preview/mockups/`."]
    (qa / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0 if fails_total == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
