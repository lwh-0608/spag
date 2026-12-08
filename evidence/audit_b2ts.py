#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""对《B2TS 内部指南 v1.0》做规范体检（不重出 PDF，只审 HTML）。

用法：python3 audit_b2ts.py
产物：evidence/b2ts_v1.0_audit.json
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
TEMPLATE = Path(os.environ.get(
    "JFC_TEMPLATE_DIR",
    str(Path.home() / "Desktop/JFC知识库/_模板/JFC 文件模版 · 服务组合体"))).expanduser()
sys.path.insert(0, str(TEMPLATE))
sys.path.insert(0, str(PKG / "standards"))

import content_b2ts  # noqa: E402
from jfc_standards import audit_html, format_report  # noqa: E402
from jfc_theme import standalone_html  # noqa: E402

html = standalone_html("".join(fn() for fn in content_b2ts.PAGES))
report = audit_html(html, doc_name="B2TS_Program_Internal_Guide_v1.0")
print(format_report(report))
for row in report["pages"]:
    print(f"  p{row['page']:02d} chars={row['chars']:4d} paras={row['paras']:2d} "
          f"table={int(row['table'])} pie={row['pie']} col={row['column']}")
(HERE / "b2ts_v1.0_audit.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
