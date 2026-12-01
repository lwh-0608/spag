# V2 — ENGLISH BOLD · alternative banner direction

An alternative design direction for the JFC / CSCV social banner kit, produced after the
2026-12-01 review note:

> “我们需要尝试其他设计方案，全部使用英文，字体要大且清晰，公司标志放在右侧或右上角”

So this set is **all English**, uses **larger type**, and puts the **company logo at the
top-right** of every format. It is a *proposal*: the full bilingual v1.2 kit still lives in
`banners/jfc/` and `banners/cscv/`.

## Direction

One system, two treatments — keeping each brand recognisable while clearly different from
the bilingual v1 layout:

| Brand | Treatment | Ground | Type |
|---|---|---|---|
| **JFC** | ICE EDITORIAL | light ice gradient, fine navy grid, hairline frame, faint leaf watermark | Avenir Next Demi Bold, navy; blue rule |
| **CSCV** | NAVY BOLD | brand navy field, paper grid, registration crosshairs, orange rule | Archivo 800, paper; JetBrains Mono labels |

Shared rules:
- English only — no Chinese anywhere on the banner.
- Brand colours only — no pure black ground (the CSCV dark treatment uses brand navy).
- Background interest (2026-12-01): brand-tinted diagonal rules, dot grid, soft radial glows,
  an oversized outlined wordmark (JFC / CSCV), plus CSCV registration ticks, a vertical
  `FIELD DOSSIER` label and an orange hatch block; logos enlarged again on all formats.
- Headline is the dominant element: ~2× the v1 type size, one clear message.
- Company logo top-right (not left), enlarged per the 2026-12-01 feedback; official lockup, never recoloured.
- Fewer elements than v1: eyebrow, rule, headline, one support line, mono meta.
- Same platform canvases and safe areas as v1.2 — all copy stays inside the safe area and
  outside the platform-UI blocks (avatar / page logo).
- No prices, no new claims: copy comes from the approved v1.2 English lines.

## Formats

| slug | platform | canvas |
|---|---|---|
| `linkedin-personal` | LinkedIn personal profile background | 1584×396 |
| `linkedin-company` | LinkedIn company page cover | 1512×256 |
| `x-header` | X (Twitter) header | 1500×500 |
| `facebook-cover` | Facebook page cover | 820×360 |
| `youtube-channel` | YouTube channel art | 2560×1440 |

## Files

```
banners/v2/
  css/v2.css                 shared v2 colour / type / decoration vocabulary
  src/<brand>-<format>.html  10 standalone artboards (exact canvas, absolute positions)
  png/<brand>-<format>.png   10 ready-to-upload PNGs (+ @2x)
  build.py                   render + QA + safe-zone proofs + contact sheet + mockups
  preview/
    contact-sheet-v2.png     all ten v2 banners
    safe-zones/*.png         green = must-keep, red hatch = platform UI
    mockups/*.png            v1.2 vs v2, in platform UI
  qa/report.md               automated check results
```

## Build / verify

```bash
PY=/Library/Frameworks/Python.framework/Versions/3.13/bin/python3
$PY banners/v2/build.py
```

Checks (same probe as v1.2, plus English-only): exact canvas, no overflow, critical content
inside safe area and outside platform-UI blocks, no text collisions, fonts loaded, minimum
type size, and zero CJK characters in the banner copy.

## Status

Proposal / for review. If adopted, this direction would replace the v1.2 banner set and the
guide would be updated to match; if not, the v1.2 bilingual kit stays as the delivered set.
