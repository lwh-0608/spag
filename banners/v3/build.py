# -*- coding: utf-8 -*-
"""Build the v3 bold concept directions (A/B/C × JFC/CSCV, LinkedIn personal)."""
from __future__ import annotations
import importlib.util, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
KIT = ROOT / "banners" / "kit"; V3 = ROOT / "banners" / "v3"
sys.path.insert(0, str(KIT)); sys.path.insert(0, str(KIT / "tools"))
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright
import render as R
from platform_specs import PLATFORMS
_spec = importlib.util.spec_from_file_location("kitbuild", KIT / "tools" / "build.py")
kb = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(kb)

CONCEPTS = {
    "a": ("A · DIAGONAL CUT", "split field, rotated colour band"),
    "b": ("B · POSTER STACK", "full-bleed colour, oversized stacked type"),
    "c": ("C · CIRCLE FIELD", "large geometric field, cropped letters"),
}
BRANDS = ["jfc", "cscv"]

def font(size, weight="bold"):
    p = "/System/Library/Fonts/Avenir Next.ttc"
    idx = {"regular": 7, "medium": 5, "bold": 0, "demi": 2}[weight]
    try: return ImageFont.truetype(p, size, index=idx)
    except Exception: return ImageFont.load_default()

def main():
    results = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        try:
            for key in CONCEPTS:
                for brand in BRANDS:
                    html = V3 / "src" / f"{key}-{brand}.html"
                    png = V3 / "png" / f"{key}-{brand}.png"
                    r = R.render_one(b, html, png, "linkedin-personal")
                    checks = [c for c in kb.check_banner(brand, "linkedin-personal", html, png, r["probe"])
                              if c["name"] not in ("bilingual", "lang_pairs", "fonts_loaded")]
                    fonts = r["probe"]["fonts"]
                    need = ["avenir"] if brand == "jfc" else ["archivo", "mono", "pingfang"]
                    miss = [f for f in need if not fonts.get(f)]
                    checks.append({"name": "fonts_loaded", "ok": not miss,
                                   "detail": f"missing={miss}", "level": "fail" if miss else "pass"})
                    from_v = r["probe"]
                    cjk = sum(1 for ch in from_v["bodyText"] if "\u4e00" <= ch <= "\u9fff")
                    checks.append({"name": "english_only", "ok": cjk == 0, "detail": f"cjk={cjk}",
                                   "level": "fail" if cjk else "pass"})
                    bad = [c for c in checks if not c["ok"] and c["level"] == "fail"]
                    results[f"{key}-{brand}"] = {"status": "fail" if bad else "pass", "checks": checks}
        finally:
            b.close()

    # board
    pad, gap = 40, 24
    col_w = 760
    row_h = 300
    W = pad*2 + col_w*3 + gap*2
    H = 150 + 2*(row_h+20) + 70
    board = Image.new("RGB", (W, H), "#0b1420"); d = ImageDraw.Draw(board)
    f_title = font(52); f_sub = font(20, "medium"); f_cell = font(17, "medium"); f_small = font(14, "regular")
    d.text((pad, 36), "JFC / CSCV · V3 BOLD CONCEPTS", font=f_title, fill="#e7f0fd")
    d.text((pad, 100), "three bolder, irregular directions · LinkedIn personal 1584×396 · all English · logo top-right",
           font=f_sub, fill="#7ea6ff")
    for ci, (key, (title, note)) in enumerate(CONCEPTS.items()):
        x = pad + ci*(col_w+gap)
        d.text((x, 146), title, font=f_cell, fill="#ffffff")
        d.text((x, 168), note, font=f_small, fill="#8a94a3")
        for ri, brand in enumerate(BRANDS):
            y = 150 + 34 + ri*(row_h+20)
            png = V3/"png"/f"{key}-{brand}.png"
            if not png.exists(): continue
            im = Image.open(png).convert("RGB"); im.thumbnail((col_w, 200), Image.LANCZOS)
            board.paste(im, (x, y))
            d.rectangle([x, y, x+col_w, y+im.height], outline="#22303f", width=1)
    out = V3/"preview"/"concept-board.png"; out.parent.mkdir(parents=True, exist_ok=True)
    board.save(out, optimize=True)

    # report
    qa = V3/"qa"; qa.mkdir(exist_ok=True)
    (qa/"report.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    lines=["# V3 bold concepts — QA", "", "| concept | status | detail |", "|---|---|---|"]
    fails=0
    for k,v in results.items():
        bad=[c for c in v["checks"] if not c["ok"] and c["level"]=="fail"]
        fails += 1 if bad else 0
        lines.append(f"| `{k}` | {v['status']} | {'; '.join(c['name']+': '+c['detail'] for c in bad[:3]) if bad else 'all checks pass'} |")
    lines += ["", f"**{len(results)} concepts, {fails} with failures.**", f"Board: {out.relative_to(ROOT)}"]
    (qa/"report.md").write_text("\n".join(lines)+"\n", encoding="utf-8")
    print("\n".join(lines))
    return 0 if fails==0 else 1

if __name__ == "__main__":
    raise SystemExit(main())
