# -*- coding: utf-8 -*-
"""Build the full A-direction set (5 formats × 2 brands) + previews."""
from __future__ import annotations
import importlib.util, json, pathlib, sys
ROOT=pathlib.Path(__file__).resolve().parents[3]
KIT=ROOT/"banners/kit"; FULL=ROOT/"banners/v3/full"
sys.path.insert(0,str(KIT)); sys.path.insert(0,str(KIT/"tools"))
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright
import render as R
from platform_specs import ORDER, PLATFORMS
_spec=importlib.util.spec_from_file_location("kb",KIT/"tools/build.py")
kb=importlib.util.module_from_spec(_spec); _spec.loader.exec_module(kb)
BRANDS=["jfc","cscv"]; LABEL={"jfc":"JFC · A DIAGONAL CUT","cscv":"CSCV · A DIAGONAL CUT"}

def font(size,weight="bold"):
    p="/System/Library/Fonts/Avenir Next.ttc"; idx={"regular":7,"medium":5,"bold":0}[weight]
    try: return ImageFont.truetype(p,size,index=idx)
    except Exception: return ImageFont.load_default()

def mockup(browser,brand,fmt):
    from preview import IDENTITY, SUBTITLE
    spec=PLATFORMS[fmt]; w,h=spec["canvas"]; bh=round(1000*h/w)
    idn=IDENTITY[brand]; state,platform=SUBTITLE[fmt]
    before=f"../../../../../banners/{brand}/png/{fmt}.png"; after=f"../../../../../banners/v3/full/png/{brand}-{fmt}.png"
    logo="../../../../../banners/kit/assets/logo-color.png"
    avatar=' style="width:190px;height:190px;margin-top:-110px"' if fmt=="linkedin-personal" else ''
    col=lambda s,src,lab:f'''<div class="col"><p class="state state--{s}">{lab}</p><div class="card"><div class="banner" style="height:{bh}px"><img src="{src}"></div><div class="identity"><div class="avatar"{avatar}><img src="{logo}"></div><h1>{idn['name']}</h1><p class="sub">{idn['sub_cn']}</p><p class="sub">{idn['sub_en']}</p><p class="meta">{idn['meta']}</p><span class="tag">{idn['tag']}</span></div></div></div>'''
    html=f'''<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="mockup.css"></head><body><div class="sheet"><div class="sheet-head"><div class="sheet-title">{platform} · {state} — {LABEL[brand]}</div><div class="sheet-note">interface mockup</div></div><div class="pair">{col('before',before,'BEFORE · v1.2')}{col('after',after,'AFTER · A DIAGONAL CUT')}</div></div></body></html>'''
    out=FULL/"preview"/"mockups"; out.mkdir(parents=True,exist_ok=True)
    (out/"mockup.css").write_text((ROOT/"preview/mockups/src/mockup.css").read_text())
    hp=out/f"{brand}-{fmt}.html"; hp.write_text(html)
    sh=36+60+bh+300+60
    R.render_page(browser,hp,out/f"{brand}-{fmt}-v1-a.png",2160,sh,dsf=2)

def sheet():
    pad=40; cw=(2400-2*pad)//5; bw,bh=190,190; rh=300
    H=230+2*(rh+46)+60
    im=Image.new("RGB",(2400,H),"#0b1420"); d=ImageDraw.Draw(im)
    d.text((pad,44),"JFC / CSCV · DIRECTION A — DIAGONAL CUT",font=font(50),fill="#e7f0fd")
    d.text((pad,106),"full set · 5 formats × 2 brands · all English · logo top-right",font=font(20,"medium"),fill="#7ea6ff")
    for r,brand in enumerate(BRANDS):
        y=170+r*(rh+46); d.text((pad,y),LABEL[brand],font=font(26),fill={"jfc":"#7ea6ff","cscv":"#ff7a45"}[brand])
        for c,fmt in enumerate(ORDER):
            png=FULL/"png"/f"{brand}-{fmt}.png"; x=pad+c*cw
            if not png.exists(): continue
            imx=Image.open(png).convert("RGB"); imx.thumbnail((cw-24,bw),Image.LANCZOS)
            im.paste(imx,(x+(cw-24-imx.width)//2,y+48))
            d.text((x+2,y+48+bh+8),PLATFORMS[fmt]["name_en"],font=font(15,"medium"),fill="#c9d2de")
            d.text((x+2,y+48+bh+30),f"{PLATFORMS[fmt]['canvas'][0]}×{PLATFORMS[fmt]['canvas'][1]}",font=font(13,"regular"),fill="#6f7f92")
    out=FULL/"preview"/"contact-sheet-a.png"; im.save(out,optimize=True); return out

def main():
    res={}
    with sync_playwright() as p:
        b=p.chromium.launch()
        try:
            for brand in BRANDS:
                for fmt in ORDER:
                    html=FULL/"src"/f"{brand}-{fmt}.html"; png=FULL/"png"/f"{brand}-{fmt}.png"
                    r=R.render_one(b,html,png,fmt)
                    checks=[c for c in kb.check_banner(brand,fmt,html,png,r["probe"]) if c["name"] not in ("bilingual","lang_pairs","fonts_loaded")]
                    f=r["probe"]["fonts"]; need=["avenir"] if brand=="jfc" else ["archivo","mono","pingfang"]
                    miss=[x for x in need if not f.get(x)]
                    checks.append({"name":"fonts_loaded","ok":not miss,"detail":str(miss),"level":"fail" if miss else "pass"})
                    cjk=sum(1 for ch in r["probe"]["bodyText"] if "\u4e00"<=ch<="\u9fff")
                    checks.append({"name":"english_only","ok":cjk==0,"detail":f"cjk={cjk}","level":"fail" if cjk else "pass"})
                    bad=[c for c in checks if not c["ok"] and c["level"]=="fail"]
                    res[f"{brand}-{fmt}"]={"status":"fail" if bad else "pass","checks":checks}
                    R.render_one(b,html,FULL/"preview"/"safe-zones"/f"{brand}-{fmt}-safe.png",fmt,overlay=True)
            for brand in BRANDS:
                mockup(b,brand,"linkedin-personal")
        finally: b.close()
    board=sheet()
    qa=FULL/"qa"; qa.mkdir(exist_ok=True)
    (qa/"report.json").write_text(json.dumps(res,indent=2))
    lines=["# Direction A full set — QA","","| banner | status | detail |","|---|---|---|"]
    fails=0
    for k,v in res.items():
        bad=[c for c in v["checks"] if not c["ok"] and c["level"]=="fail"]; fails+=1 if bad else 0
        lines.append(f"| `{k}` | {v['status']} | {'; '.join(c['name']+': '+c['detail'] for c in bad[:3]) if bad else 'all checks pass'} |")
    lines+=["",f"**{len(res)} banners, {fails} with failures.**",f"Board: {board.relative_to(ROOT)}"]
    (qa/"report.md").write_text("\n".join(lines)+"\n")
    print("\n".join(lines)); return 0 if fails==0 else 1

if __name__=="__main__": raise SystemExit(main())
