#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""内容层：《JFC 支柱三 3.1–3.5 双例手册（中小企业 / 大企业）+ 交付办法》v1.0

版式全部来自 jfc_theme.py（JFC 文件模版 · 服务组合体，2026-12-07 定版）。
本文件只放文案与页序。

口径来源（不新造数字）：
  · 服务定义与 13 项口径 —— 《JFC 服务组合 v5.4》支柱三（p09）、许可框架（p12）
  · 价格 —— 《JFC Price Sheet》2026 年度，T1 一线城市月费区间
  · B2TS 五步与角色 —— 《B2TS Program 内部员工指南 v1.0》
  · 案例为合成示例（composite cases），客户数据脱敏，不含任何真实客户信息
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from jfc_theme import (  # noqa: E402
    page, head, kpi, table, note, esc, donut, columns, range_bar,
    BLUE, BLUE_D, BLUE_L, GOLD, GREY,
)

VERSION = "v1.2"
ISSUE_DATE_EN = "December 7, 2026"
ISSUE_DATE_CN = "2026 年 12 月 7 日"
EMAIL = "jfc.consulting@outlook.com"
PHONE = "+86 135 3406 5454"
ADDR_EN = "Unit 408, No. 1 Kaixiang Road, Nansha, Guangzhou, China"
ADDR_CN = "广州南沙区凯翔路 1 号 408 房"
FOOT = "JFC PILLAR 3 · WORKED EXAMPLES"
TOTAL = 17


# ── 共用小组件 ─────────────────────────────────────────────────────────────
def case_card(tag: str, tag_cn: str, title: str, title_cn: str, rows: list[tuple[str, str, str]],
              color: str = "#1E5FA8") -> str:
    """一个客户案例卡：标签 + 标题 + 维度行（维度 / 中文 / 英文）。"""
    body = ""
    for label, cn, en in rows:
        body += (
            f'<div style="margin-top:1.9mm">'
            f'<div style="font-size:6.4pt;font-weight:700;letter-spacing:.1em;color:{color};'
            f'text-transform:uppercase">{esc(label)}</div>'
            f'<div style="font-size:7.45pt;line-height:1.44;color:#5B6779">{esc(en)}</div>'
            f'<div style="font-size:7.7pt;line-height:1.55;color:#1B2A4A;margin-top:.25mm">{esc(cn)}</div>'
            f'</div>'
        )
    return (
        f'<div class="card white" style="border-top:1.1mm solid {color};padding:4mm 4.2mm 3.6mm">'
        f'<div class="pill-tag" style="background:{color}1A;color:{color}">{esc(tag)}</div>'
        f'<div style="margin-top:2mm;font-size:9.4pt;font-weight:700;color:#1B2A4A;line-height:1.3">'
        f'{esc(title)}</div>'
        f'<div style="font-size:7.4pt;color:#5B6779;line-height:1.4;margin-top:.6mm">{esc(title_cn)}</div>'
        f'{body}</div>'
    )


FIELD_CN = {"Profile": "画像", "Trigger": "触发点", "Scope": "采购范围",
            "Decision": "决策链", "Price": "价格", "Test": "成功判据"}


def CASE(tag: str, tag_cn: str, title: str, title_cn: str,
         rows: list[tuple[str, str, str]], color: str = "#1E5FA8") -> dict:
    """案例数据（不再直接出卡片 HTML）：由 case_table() 渲染成两例对照表。"""
    return dict(tag=tag, tag_cn=tag_cn, title=title, title_cn=title_cn,
                rows=rows, color=color)


def _short(tag: str) -> str:
    return " · ".join(tag.split(" · ")[:2])


def case_table(a: dict, b: dict) -> str:
    """两例对照表：维度 | 案例 A（中小企业） | 案例 B（大企业）。"""
    heads = [("Dimension", "维度"),
             (_short(a["tag"]), _short(a["tag_cn"])),
             (_short(b["tag"]), _short(b["tag_cn"]))]
    body = []
    for i, (label, *_rest) in enumerate(a["rows"]):
        _, acn, aen = a["rows"][i]
        _, bcn, ben = b["rows"][i]
        body.append([(FIELD_CN.get(label, label), label), (acn, aen), (bcn, ben)])
    strip = (
        f'<div style="display:grid;grid-template-columns:12% 44% 44%;gap:0;'
        f'padding:3.2mm 4mm 0">'
        f'<div></div>'
        f'<div style="padding-right:4mm;border-bottom:.22mm solid #DCE3EC;padding-bottom:2.2mm">'
        f'<b style="font-size:8.4pt;color:#1B2A4A">{esc(a["title"])}</b>'
        f'<span style="display:block;font-size:7.2pt;color:#5B6779;margin-top:.6mm">{esc(a["title_cn"])}</span></div>'
        f'<div style="padding-right:2mm;border-bottom:.22mm solid #DCE3EC;padding-bottom:2.2mm">'
        f'<b style="font-size:8.4pt;color:#1B2A4A">{esc(b["title"])}</b>'
        f'<span style="display:block;font-size:7.2pt;color:#5B6779;margin-top:.6mm">{esc(b["title_cn"])}</span></div>'
        f'</div>'
    )
    return strip + table(heads, body, widths=["12%", "44%", "44%"])


def step_table(rows: list[tuple[str, str, str, str, str]]) -> str:
    return table(
        [("Step", "步骤"), ("Timing", "周期"), ("What we do", "我们做什么"),
         ("Output", "产出"), ("Gate", "闸门")],
        [[(a, b), c, d, e, f] for a, b, c, d, e, f in rows],
        widths=["12%", "15%", "33%", "24%", "16%"], phase_col=None,
    )


def role_rows(rows: list[tuple[str, str, str]]) -> str:
    body = ""
    for who, cn, en in rows:
        body += (
            f'<div style="display:flex;gap:2.6mm;padding:1.5mm 0;border-bottom:.2mm solid #DCE3EC">'
            f'<div style="flex:0 0 30mm;font-size:7.5pt;font-weight:700;color:#123C6E;line-height:1.35">{esc(who)}</div>'
            f'<div style="flex:1 1 auto;font-size:7.15pt;line-height:1.42;color:#5B6779">{esc(en)}'
            f'<span style="display:block;font-size:7.5pt;line-height:1.55;color:#1B2A4A;margin-top:.25mm">{esc(cn)}</span></div>'
            f'</div>'
        )
    return body


def check_list(rows: list[tuple[str, str, str]]) -> str:
    body = ""
    for num, cn, en in rows:
        body += (
            f'<div style="display:flex;gap:2.4mm;padding:1.5mm 0;border-bottom:.2mm solid #DCE3EC">'
            f'<div style="flex:0 0 6mm;font-size:8pt;font-weight:700;color:#1E5FA8">{esc(num)}</div>'
            f'<div style="flex:1 1 auto;font-size:7.15pt;line-height:1.42;color:#5B6779">{esc(en)}'
            f'<span style="display:block;font-size:7.5pt;line-height:1.55;color:#1B2A4A;margin-top:.25mm">{esc(cn)}</span></div>'
            f'</div>'
        )
    return body


def price_note(title: str, en: str, cn: str) -> str:
    return note(title, en, cn)


# ── 01 封面 ────────────────────────────────────────────────────────────────
def cover() -> str:
    inner = f'''
<div class="cover-full">
  <div class="frame"></div>
  <div class="top">
    <div><img class="logo" src="assets/jfc_logo_white.png" alt="JAZZFRONT CONSULTING"><div class="brand-cn">广州玄墨商业咨询有限公司</div></div>
    <div class="pill"><i></i>PILLAR 3 · SERVICES 3.1–3.5 · 支柱三 3.1–3.5 项</div>
  </div>
  <div class="main">
    <div class="title">One Service,<br><em>Two Buyers.</em></div>
    <div class="sub">Pillar 3 in practice: two worked cases — one SME, one large enterprise — and the delivery approach for each of the five services.
      <span class="cn">支柱三实操手册：五项服务，每项两个案例（中小企业／大企业），并给出各自的交付办法。</span></div>
    <div class="gold"></div>
    <div class="note">Ten cases, five methods. Every case states what was bought, who decided, what it cost against the 2026 price sheet, and how delivery was judged.
      <span class="cn">十个案例、五套办法。每个案例写清买了什么、谁拍板、对照 2026 价表怎么计价、交付如何判定。</span></div>
  </div>
  <div class="meta4">
    <div><div class="k">Scope · 范围</div><div class="v">3.1 – 3.5<span class="cn">中小企业业务发展</span></div></div>
    <div><div class="k">Template · 模版</div><div class="v">JFC File System v5.4<span class="cn">服务组合体版式 · A4 竖版</span></div></div>
    <div><div class="k">Date · 日期</div><div class="v">{ISSUE_DATE_EN}<span class="cn">{ISSUE_DATE_CN}</span></div></div>
    <div><div class="k">Contact · 联系方式</div><div class="v">{EMAIL}<span class="cn">{PHONE}</span></div></div>
  </div>
  <div class="bottom">
    <div>{ADDR_EN}<br>{ADDR_CN}</div>
    <div class="r">PILLAR 3 · WORKED EXAMPLES<br>{VERSION.upper()} · {TOTAL} PAGES · CN-EN</div>
  </div>
</div>'''
    return page(inner, cover=True)


# ── 02 目录 ────────────────────────────────────────────────────────────────
TOC = [
    ("01", "怎么用这本手册", "How to Use This Book", "03"),
    ("02", "3.1 中小企业人员与文化学院", "3.1 SME People & Culture Academy", "04–05"),
    ("03", "3.2 包容性教师培训", "3.2 Inclusive Teacher Training", "06–07"),
    ("04", "3.3 工作场所氛围与 VPV 路线图", "3.3 Workplace Climate & VPV Roadmap", "08–09"),
    ("05", "3.4 高管演讲与包容性表达", "3.4 Executive Presentation & Inclusive Messaging", "10–11"),
    ("06", "3.5 任务型商业解决方案 · B2TS", "3.5 Task-Based Business Solutions · via B2TS", "12–13"),
    ("07", "五项服务交付总表", "Delivery Summary · All Five Services", "14"),
    ("08", "数据视图 · 组合与阶段构成", "Data View · Portfolio and Phase Mix", "15"),
    ("09", "数据视图 · 价格带与交付周期", "Data View · Price Bands and Cycle", "16"),
    ("10", "组合路径与下一步", "Bundling and Next Steps", "17"),
]


def contents() -> str:
    rows = "".join(
        f'<div class="toc-row"><div class="n">{n}</div>'
        f'<div class="tt">{esc(cn)}<span class="en">{esc(en)}</span></div>'
        f'<div class="pg">{p}</div></div>'
        for n, cn, en, p in TOC
    )
    inner = f'''<div class="pad">
  <div class="eyebrow" style="color:#1E5FA8">CONTENTS · 目录</div>
  <div class="h1" style="margin-top:1.4mm">Contents<span class="cn">目录</span></div>
  <div class="rule"></div>
  <div class="small muted" style="margin:-1mm 0 3.2mm">每项服务两页：左页两个案例（中小企业 / 大企业），右页一套交付办法。<br>
  Two pages per service: the cases, then the method. Bilingual throughout.</div>
  {rows}
  <div class="eyebrow" style="color:#1E5FA8;margin:6mm 0 1.6mm">THE TEN CASES · 十个案例</div>
  <div class="card" style="padding:0;overflow:hidden">
    {table(
        [("No.", ""), ("Service", "服务"), ("Case A · SME", "案例 A · 中小企业"), ("Case B · Large", "案例 B · 大企业"), ("Page", "页")],
        [[("3.1", ""), ("People & Culture Academy", "人员与文化学院"),
          ("40 staff; owner interviews by instinct", "40 人跨境电商业主，凭感觉面试"),
          ("800 staff; a standard its own trainers carry", "800 人集团，标准须由内部讲师承接"), ("04", "")],
         [("3.2", ""), ("Inclusive Teacher Training", "包容性教师培训"),
          ("120 students; three children unreachable", "120 名学生中心，三个接不住的孩子"),
          ("12 campuses, 900 teachers, one rubric", "12 校区，900 名教师一套标准"), ("06", "")],
         [("3.3", ""), ("Climate & VPV Roadmap", "氛围与 VPV 路线图"),
          ("150 staff; a suspicion with no evidence", "150 人 SaaS，怀疑但无证据"),
          ("3,000 staff, five plants; a group-grade number", "3,000 人五厂，总部肯认的数字"), ("08", "")],
         [("3.4", ""), ("Executive Presentation", "高管演讲与表达"),
          ("20 minutes before German distributors", "在德国经销商前讲 20 分钟"),
          ("Eight executives, twelve countries, one story", "八位高管、十二国、一个故事"), ("10", "")],
         [("3.5", ""), ("Task-Based Solutions · B2TS", "任务型解决方案"),
          ("Three hires never made: copy, analysis, content", "永远不会招的三个人：文案、分析、内容"),
          ("A quarterly queue with SLA and audit trail", "带 SLA 与留痕的季度任务队列"), ("12", "")]],
        widths=["7%", "23%", "34%", "29%", "7%"], num_cols=(0, 4),
    )}
  </div>
  <div class="spacer"></div>
  <div class="note blue" style="margin-top:2.4mm">
    <div class="t">What this document is, and is not · 本文件的边界</div>
    <div class="en">This is an internal sales-and-delivery reference. Cases are composites built to match real buyer patterns; no client name, figure or quote is taken from an actual engagement. Prices are the 2026 price-sheet bands, quoted per engagement.</div>
    <div class="cn">这是内部销售与交付参考件。案例为按真实买方模式构造的合成示例，不含任何真实客户的名称、数字或原话。价格取 2026 年价表区间，按项目报价。</div>
  </div>
</div>'''
    return page(inner, num=2, total=TOTAL, footer_text=FOOT)


# ── 03 怎么用 ──────────────────────────────────────────────────────────────
def howto() -> str:
    rows = [
        [("Headcount", "人数"), ("20–200", "20–200 人"), ("500+", "500 人以上")],
        [("Buyer", "买方"), ("Owner / GM decides alone", "老板／总经理一人拍板"),
         ("HR, L&D, DEI committee, procurement", "人力资源、学习发展、多元委员会、采购")],
        [("Trigger", "触发点"), ("A loss, a failed hire, a client demand", "走了一个人、招不上人、客户提要求"),
         ("A global standard, an audit, a report", "总部标准、审计、对外报告")],
        [("What they buy", "买什么"), ("Tools the team can use next Monday", "下周一就能用的工具"),
         ("A standard plus trainers who can carry it", "一套标准，加能把它带下去的讲师")],
        [("Budget logic", "预算逻辑"), ("One-off project, priced against a hire", "一次性项目，对标一个岗位的成本"),
         ("Annual programme, priced against headcount", "年度项目，按人头摊算")],
        [("Failure mode", "失败方式"), ("Tool is used once and abandoned", "工具用一次就搁下"),
         ("Framework issued, never practised", "框架发了，没人练")],
    ]
    inner = f'''<div class="pad">
  {head("01", "HOW TO USE · 用法", "How to Use This Book", "怎么用这本手册", cn_block=True)}
  <p class="en">The same service is sold twice, and the two sales are not the same deal. An SME buys a working tool; a large enterprise buys a standard it can repeat without us. Read each service as a pair: the case pages show what that difference looks like in money and decisions, the method page shows what JFC does either way.</p>
  <p class="cn">同一项服务要卖两次，而这两次不是同一笔生意。中小企业买的是「马上能用的工具」，大企业买的是「离开我们也能重复的标准」。每项服务按一对来读：案例页看这个差别在钱和决策上长什么样，办法页看 JFC 两边各做什么。</p>

  <div class="card" style="margin:1mm 0 3.6mm;padding:0;overflow:hidden">
    {table(
        [("Dimension", "维度"), ("SME · 20–200", "中小企业 20–200 人"), ("Large enterprise · 500+", "大企业 500 人以上")],
        rows, widths=["20%", "38%", "42%"],
    )}
  </div>

  <div class="grid3" style="margin-bottom:3.4mm">
    <div class="card white" style="border-top:.9mm solid #1E5FA8">
      <h3>Case<span class="cn">案例</span></h3>
      <div class="small" style="line-height:1.5">Six fixed fields — profile, trigger, scope bought, decision, price, success test.
        <span class="cn" style="display:block;font-size:7.1pt">六个固定字段：画像、触发点、采购范围、决策链、价格、成功判据。</span></div>
    </div>
    <div class="card white" style="border-top:.9mm solid #C8963E">
      <h3>Method<span class="cn">办法</span></h3>
      <div class="small" style="line-height:1.5">Six steps, each with a gate; then roles, acceptance lines, price band and the boundary.
        <span class="cn" style="display:block;font-size:7.1pt">六步，每步一个闸门；再给角色、验收线、价格带与边界。</span></div>
    </div>
    <div class="card white" style="border-top:.9mm solid #123C6E">
      <h3>Phase<span class="cn">阶段</span></h3>
      <div class="small" style="line-height:1.5">3.1, 3.3, 3.4, 3.5 are IC. 3.2 is IC + EC, and the classroom leg goes to a licensed partner.
        <span class="cn" style="display:block;font-size:7.1pt">3.1、3.3、3.4、3.5 属 IC。3.2 为 IC + EC，课堂教学一段转介持牌伙伴。</span></div>
    </div>
  </div>

  <div class="note red">
    <div class="t">How the numbers are used · 数字怎么用</div>
    <div class="en">Prices are monthly bands for Tier 1 cities under a 3–6 month contract; single workshops carry a 20%–35% premium, and three or more services from one category take 10%–15% off. Figures in the cases are band placements, not quotations. Headcounts differentiate the buyer; they are not a scoping rule.</div>
    <div class="cn">价格为一线城市（T1）、3–6 个月合同下的月度区间；单次工作坊上浮 20%–35%；同一类别选三项及以上享 10%–15% 折扣。案例中的金额是「落在价表哪一档」，不是报价。人数用来区分买方，不是范围界定规则。</div>
  </div>

  <div class="eyebrow" style="color:#1E5FA8;margin:5.4mm 0 2mm">THE SHAPE THEY SHARE · 五项服务共用的形状</div>
  <div class="grid4" style="grid-template-columns:repeat(5,1fr);gap:2.6mm">
    {''.join(
        f'<div class="card white" style="border-top:.9mm solid {c};padding:3mm 3.2mm">'
        f'<div style="font-size:6.2pt;font-weight:700;letter-spacing:.14em;color:{c}">{n}</div>'
        f'<div style="font-size:8pt;font-weight:700;color:#1B2A4A;margin-top:1mm;line-height:1.3">{d}</div>'
        f'<div style="font-size:7.7pt;color:#1B2A4A;margin-top:.7mm;line-height:1.3">{t}</div>'
        f'</div>'
        for n, t, d, c in [
            ("01 · DIAGNOSE", "诊断", "What is actually happening, in one page", "#1E5FA8"),
            ("02 · DESIGN", "设计", "Artifact, acceptance line, gates", "#123C6E"),
            ("03 · DELIVER", "交付", "Sessions, drafts, bounties", "#C8963E"),
            ("04 · HARDEN", "固化", "Client can repeat it without us", "#1E5FA8"),
            ("05 · RE-TEST", "复测", "Same measure, three months later", "#123C6E"),
        ]
    )}
  </div>
</div>'''
    return page(inner, num=3, total=TOTAL, footer_text=FOOT)


# ── 04 3.1 双例 ────────────────────────────────────────────────────────────
def s31_cases() -> str:
    sme = CASE(
        "SME · 40 PEOPLE · CROSS-BORDER E-COMMERCE", "中小企业 · 40 人 · 跨境电商（广州）",
        "Case A — The owner who interviews by instinct",
        "案例 A —— 靠感觉面试的老板",
        [
            ("Profile", "40 人，亚马逊 + 独立站，HR 一人兼行政，无专职招聘",
             "40 staff, Amazon plus own store; one HR person who also runs admin."),
            ("Trigger", "半年内两位核心运营离职，五个岗位招不满；老板自己面试，录用后三个月内又走一个",
             "Two core operators left within six months; five roles unfilled; the second hire in a row left inside 90 days."),
            ("Scope", "四模块六周：反馈技巧 2 场（8 名管理者）、OKR 工作坊 1 天 + 季度对齐会 1 次、三个关键岗位胜任力模型与结构化面试题库、VPV 入门半天（全员 40 人）",
             "Four modules over six weeks: feedback (2 sessions, 8 managers), a one-day OKR workshop plus one quarterly alignment, competency models and interview banks for three roles, a half-day VPV induction for all 40."),
            ("Decision", "老板一人决定；HR 只做排期。第一次会谈当场定范围",
             "The owner decides; HR schedules. Scope was fixed in the first meeting."),
            ("Price", "价表 #8 员工培训 + #10 人力资源培训；T1 月费区间落在中段，六周项目按单次上浮",
             "Price sheet #8 plus #10; mid-band at Tier 1, with the single-project premium applied."),
            ("Test", "三位岗位的面试官能独立跑完一轮结构化面试；八名管理者各完成两次真实反馈对话并留台账",
             "Three hiring managers run a structured interview unaided; eight managers each log two real feedback conversations."),
        ], color="#1E5FA8")

    ent = CASE(
        "LARGE · 800 PEOPLE · MANUFACTURING GROUP", "大企业 · 800 人 · 制造集团中国区",
        "Case B — The standard that has to survive us",
        "案例 B —— 必须离开我们也活得下去的标准",
        [
            ("Profile", "800 人，三座工厂 + 一个总部，HRBP 六人，已有 LMS 与年度培训预算",
             "800 staff across three plants and a head office; six HRBPs; an LMS and an annual training budget already exist."),
            ("Trigger", "全球总部要求中国区 12 个月内落地统一的 people-leader 能力标准；内部讲师不足，英文授课与跨文化表达是短板",
             "Group HQ requires a single people-leader standard for China within 12 months; too few internal trainers, and English delivery is the weak link."),
            ("Scope", "分层四条线：60 名一线主管（反馈与教练式对话）、90 名中层（OKR 与绩效对齐）、25 名 HRBP（面试官认证 train-the-trainer）、12 名高管（VPV 与价值观落地）；交付内部讲师手册与认证包",
             "Four tiers: 60 supervisors (feedback and coaching), 90 middle managers (OKRs and performance alignment), 25 HRBPs (interviewer certification, train-the-trainer), 12 executives (VPV and values); plus a trainer manual and certification kit."),
            ("Decision", "HR 总监发起，集团 L&D 会签，采购比价；三期合同，每期验收后才放下一期",
             "HR director sponsors, group L&D signs off, procurement compares; three phases, each released after acceptance."),
            ("Price", "价表 #8 + #9 + #10 同类别三项，享 10%–15% 折扣；按三个季度分摊",
             "Price sheet #8, #9 and #10 — three from one category, so the 10%–15% bundle discount applies, spread over three quarters."),
            ("Test", "25 名 HRBP 通过认证并能独立开课；集团内训体系接手后，第四季度不再需要 JFC 现场授课",
             "25 HRBPs certified and teaching unaided; by Q4 the internal academy runs the programme without JFC in the room."),
        ], color="#C8963E")

    inner = f'''<div class="pad">
  {head("3.1", "PILLAR 3 · SERVICE 3.1 · IC", "SME People & Culture Academy", "中小企业人员与文化学院", cn_block=True)}
  <p class="en">Four tools, two very different purchase orders: an SME buys the four modules as a rescue kit, a large enterprise buys them as a standard to be taught by its own people.</p>
  <p class="cn">四件工具，两种完全不同的采购单：中小企业把它当救火套装买，大企业把它当一套要由自己人教下去的标准买。</p>

  <div class="card" style="margin:0 0 3.2mm;padding:0;overflow:hidden">
    {case_table(sme, ent)}
  </div>

  <div class="note">
    <div class="t">What actually changes between the two · 两边真正变的只有三件事</div>
    <div class="en">Content is identical; the design changes in three places — who is in the room (8 managers versus 187 learners), who teaches the second cohort (JFC versus a certified internal trainer), and how success is proven (a logged conversation versus a certification pass list).</div>
    <div class="cn">内容一样，设计只改三处：谁坐在教室里（8 名管理者 vs 187 名学员）、第二批谁来讲（JFC vs 持证内部讲师）、成功怎么证明（一次留痕的对话 vs 一张认证名单）。</div>
  </div>
</div>'''
    return page(inner, num=4, total=TOTAL, footer_text=FOOT)


# ── 05 3.1 办法 ────────────────────────────────────────────────────────────
def s31_method() -> str:
    steps = [
        ("01", "诊断", "2 weeks · 2 周", "Three interviews plus a read of existing JDs and performance forms; we look for what managers already do, not what the handbook says.",
         "One-page diagnosis: three gaps, ranked", "Client signs the gap list"),
        ("02", "建模", "1 week · 1 周", "Five observable behaviours per role family; every behaviour must be seeable in a 30-minute interview or a weekly one-to-one.",
         "Competency model, 3 roles", "Every item is observable"),
        ("03", "设计", "1 week · 1 周", "Modules written to the gaps, not to a syllabus; each session ends with a tool the manager uses the same week.",
         "Module map and tool sheets", "One tool per session"),
        ("04", "交付", "4–6 weeks · 4–6 周", "Workshops and coaching. Feedback is practised on real, recorded cases and replayed; nobody leaves without doing it twice.",
         "Sessions plus recording library", "Two live practices each"),
        ("05", "固化", "1 week · 1 周", "Interviewer certification, an OKR alignment script the client can host, and a trainer manual where the client has an academy.",
         "Certification list, host script", "80% pass, or re-sit"),
        ("06", "回访", "Day 30 / 60 / 90 · 30/60/90 天", "Three check-ins on the log, not on satisfaction scores; we adjust the tool if the log is empty.",
         "90-day adoption note", "Log has entries"),
    ]
    inner = f'''<div class="pad">
  {head("3.1", "METHOD · 交付办法", "How We Deliver 3.1", "3.1 的交付办法", cn_block=True)}
  <p class="en">Deliver it as a six-step build with a gate on each step, so a small client can stop after step four and a large one can hand step five to its own academy.</p>
  <p class="cn">按六步建，每一步一个闸门：小客户可以走到第四步就收，大客户可以把第五步交给自己的学院。</p>

  <div class="card" style="margin:0 0 3mm;padding:0;overflow:hidden">
    {step_table(steps)}
  </div>

  <div class="grid2" style="margin-bottom:3mm">
    <div class="card">
      <h3>Who does what<span class="cn">角色分工</span></h3>
      {role_rows([
          ("JFC lead consultant", "设计与主讲；对能力模型和案例质量负责", "Designs and teaches; owns the model and the cases."),
          ("Bilingual associate", "双语材料、录像回看与台账整理", "Bilingual materials, replay sessions, log keeping."),
          ("Client HR owner", "排期、学员名单、内部通报", "Scheduling, roster, internal communication."),
          ("Line managers", "带真实案例进课堂，课后 30 天内用两次", "Bring real cases; use the tool twice within 30 days."),
      ])}
    </div>
    <div class="card">
      <h3>How we judge it<span class="cn">验收线</span></h3>
      {check_list([
          ("01", "每个岗位的面试官独立跑完一轮结构化面试", "Each role's interviewer runs one full structured interview alone."),
          ("02", "每名管理者完成两次录像回看的反馈演练", "Two recorded feedback practices per manager."),
          ("03", "90 天内至少一次由客户自己主持的 OKR 对齐会", "The client hosts at least one OKR alignment itself."),
          ("04", "大企业客户：内部讲师名单与认证记录可查", "Large clients: a trainer roster and certification record exist."),
      ])}
    </div>
  </div>

  {price_note("Price band · 价格带",
              "Price sheet #8 Employee Training (in-house) plus #10 HR Training; #9 where manager coaching is added. Tier 1 monthly bands under a 3–6 month contract.",
              "价表 #8 员工培训（企业内训）+ #10 人力资源培训；加管理者辅导时叠 #9。一线城市 3–6 个月合同的月费区间。")}

  <div class="note red" style="margin-top:2.6mm">
    <div class="t">Boundary · 边界</div>
    <div class="en">Advisory, coaching and simulation only — no individual ratings, no termination advice, no psychometrics, no promise of promotion or pay. Labour-law review of resulting policy stays with the client.</div>
    <div class="cn">仅做咨询、辅导与模拟：不评个人等级、不出解雇建议、不做心理测评、不承诺晋升或薪酬。相关制度的劳动法审查由客户负责。</div>
  </div>
</div>'''
    return page(inner, num=5, total=TOTAL, footer_text=FOOT, cls="tight")


# ── 06 3.2 双例 ────────────────────────────────────────────────────────────
def s32_cases() -> str:
    sme = CASE(
        "SME · 120 STUDENTS · PRIVATE LEARNING CENTRE", "中小企业 · 120 名学生 · 民办培训中心",
        "Case A — Three children the teachers cannot reach",
        "案例 A —— 三个老师接不住的孩子",
        [
            ("Profile", "双语培训中心，15 名教师，非学历；两个班里有三名有学习差异的学生",
             "Bilingual learning centre, 15 teachers, non-degree; three students with learning differences across two classes."),
            ("Trigger", "家长投诉「孩子被放在最后一排」；教师不知道怎么分层布置任务；中心想申请国际课程认证",
             "Parents complain a child was moved to the back row; teachers cannot differentiate tasks; the centre wants international accreditation."),
            ("Scope", "IC 部分：课程框架（三层任务设计）、四维形成性评价量规、双语课堂用语库 60 条；4 场教研工作坊（15 人）+ 2 次教案共审。课堂教学实操转介持牌伙伴",
             "IC leg: a curriculum framework with three-tier tasks, a four-dimension formative rubric, a 60-line bilingual classroom language bank, four teacher workshops and two lesson co-reviews. Classroom practice is referred to a licensed partner."),
            ("Decision", "中心负责人 + 教学主管；两轮会谈，认证时间表是决定性因素",
             "Centre owner plus academic head; two meetings, with the accreditation timetable deciding it."),
            ("Price", "价表 #14 差异化教学与包容性教学 + #15 形成性评价（同属教师培训类别两项）+ #21 面向教师的 DEI（DEI 类别）；按项目计价",
             "Price sheet #14 and #15 (two from the teacher-training category) plus #21 DEI for Teachers (DEI category); priced per project."),
            ("Test", "每名教师独立写出一份三层差异化教案；两名评审对同一课例的评分差不超过一档",
             "Every teacher writes one three-tier lesson plan; two raters score the same lesson within one band."),
        ], color="#1E5FA8")

    ent = CASE(
        "LARGE · 12 CAMPUSES · K12 GROUP", "大企业 · 12 校区 · K12 教育集团",
        "Case B — One standard, twelve campuses",
        "案例 B —— 一套标准，十二个校区",
        [
            ("Profile", "12 个校区、900 名教师、自有教研院；集团内有持证办学主体",
             "12 campuses, 900 teachers, an in-house research institute; the group holds its own school licences."),
            ("Trigger", "集团要把「包容性课堂」做成统一标准并分三级认证教师；各校区做法不一，家长跨校区比较",
             "The group wants one inclusive-classroom standard with three certification tiers; practice differs by campus and parents compare."),
            ("Scope", "IC 部分：五维十八指标的集团框架、新师/骨干/导师三级量规、分学段课堂用语库、教研院讲师认证两批各 12 人、六校区每月一次远程落地辅导。课堂教学与评卷由集团持证主体或持牌伙伴承担",
             "IC leg: a five-dimension, eighteen-indicator framework; three-tier rubrics; a stage-specific language bank; two trainer-certification cohorts of 12; monthly remote coaching for six campuses. Classroom teaching and marking stay with the group's licensed entities or a licensed partner."),
            ("Decision", "集团教研院发起，校区校长联席会通过，法务核对许可边界后才签",
             "Group research institute initiates; the campus principal council approves; legal checks the licensing boundary before signature."),
            ("Price", "价表 #14 + #15 + #11 + #12（教师培训类别四项，达三项门槛，享 10%–15% 折扣）+ #21 面向教师的 DEI；按两个学期分摊",
             "Price sheet #14, #15, #11 and #12 — four from the teacher-training category, past the three-item threshold for the 10%–15% discount — plus #21 DEI for Teachers; spread over two semesters."),
            ("Test", "24 名教研院讲师通过认证；跨校区量规一致性达 80% 课例；集团能自行开出第三批认证",
             "24 institute trainers certified; rubric agreement across campuses on 80% of observed lessons; the group runs the third cohort itself."),
        ], color="#C8963E")

    inner = f'''<div class="pad">
  {head("3.2", "PILLAR 3 · SERVICE 3.2 · IC + EC", "Inclusive Teacher Training", "包容性教师培训", cn_block=True)}
  <p class="en">The IC leg is the framework, the rubrics and the classroom language. The EC leg is the classroom itself, and it is always delivered by a licensed partner — this split is what makes the service sellable to a school.</p>
  <p class="cn">IC 一段是框架、量规与课堂用语；EC 一段是课堂本身，一律由持牌伙伴交付——正是这个切分，让这项服务对学校可卖。</p>

  <div class="card" style="margin:0 0 3.2mm;padding:0;overflow:hidden">
    {case_table(sme, ent)}
  </div>

  <div class="note red">
    <div class="t">The split, stated plainly · 切分讲清楚</div>
    <div class="en">JFC writes the framework, the rubrics and the language bank, and coaches teachers on their own lessons. JFC does not stand in front of a class, does not run formal exam marking, and does not issue teaching qualifications. Where a client wants classroom practice, we refer and coordinate; the contract for that leg is with the licensed partner.</div>
    <div class="cn">JFC 写框架、写量规、编用语库，并就教师自己的课做辅导。JFC 不站上讲台、不做正式考试评卷、不发教师资格。客户要课堂实操时，我们转介并协同，那一段的合同签在持牌伙伴名下。</div>
  </div>
</div>'''
    return page(inner, num=6, total=TOTAL, footer_text=FOOT)


# ── 07 3.2 办法 ────────────────────────────────────────────────────────────
def s32_method() -> str:
    steps = [
        ("01", "观课与盘点", "1–2 weeks · 1–2 周", "We sit in on lessons and read existing schemes of work; the record is descriptive, never a rating of the teacher.",
         "Observation notes, needs map", "No teacher is graded"),
        ("02", "框架与量规", "2 weeks · 2 周", "Co-write the framework with the academic lead; every indicator must be visible in one lesson and teachable in one workshop.",
         "Framework and rubric v1", "Academic lead signs"),
        ("03", "课堂用语库", "1 week · 1 周", "Bilingual instruction lines by stage and subject, drawn from the client's own lessons.",
         "Language bank, 60–120 lines", "Teachers recognise them"),
        ("04", "教研工作坊", "3–4 sessions · 3–4 场", "Teachers redesign one real lesson into three tiers; we coach, they rewrite.",
         "Redesigned lesson set", "One plan per teacher"),
        ("05", "量规校准", "2 weeks · 2 周", "Two raters score the same recorded lesson; we tune until the gap is one band or less.",
         "Calibration record", "80% within one band"),
        ("06", "转介与协同", "Per client · 按客户", "The classroom leg is contracted with a licensed partner; we brief, co-plan and review, and stay out of the teaching contract.",
         "Partner handover note", "Licence verified first"),
    ]
    inner = f'''<div class="pad">
  {head("3.2", "METHOD · 交付办法", "How We Deliver 3.2", "3.2 的交付办法", cn_block=True)}
  <p class="en">Run it as a framework build that ends in someone else's classroom. The first five steps are ours; step six is a verified handover, and no step ever puts a JFC consultant in front of students.</p>
  <p class="cn">把它当成一次「以别人的课堂收尾」的框架建设：前五步是我们的，第六步是核验过的移交，任何一步都不把 JFC 顾问放到学生面前。</p>

  <div class="card" style="margin:0 0 3mm;padding:0;overflow:hidden">
    {step_table(steps)}
  </div>

  <div class="grid2" style="margin-bottom:3mm">
    <div class="card">
      <h3>Who does what<span class="cn">角色分工</span></h3>
      {role_rows([
          ("JFC framework lead", "框架、量规、用语库与校准", "Framework, rubrics, language bank, calibration."),
          ("JFC education advisor", "观课记录、教研工作坊", "Observation records and teacher workshops."),
          ("Licensed partner", "课堂教学实操与评卷（另签）", "Classroom practice and marking, under its own contract."),
          ("Client academic lead", "学科判断、教师排期、内部推行", "Subject judgement, scheduling, internal adoption."),
      ])}
    </div>
    <div class="card">
      <h3>How we judge it<span class="cn">验收线</span></h3>
      {check_list([
          ("01", "每名参训教师交出一份三层差异化教案", "One three-tier lesson plan per participating teacher."),
          ("02", "两名评审对同一课例的评分差 ≤1 档，覆盖 ≥80% 课例", "Two raters agree within one band on 80% of lessons."),
          ("03", "用语库覆盖 ≥90% 的日常课堂指令", "The language bank covers at least 90% of routine instructions."),
          ("04", "持牌伙伴的许可文件在移交前归档", "The partner's licence is on file before handover."),
      ])}
    </div>
  </div>

  {price_note("Price band · 价格带",
              "Price sheet #14 Differentiated and Inclusive Teaching, #15 Assessment for Learning, #11 Lesson Development; #12 Classroom Management and #21 DEI for Teachers where the brief requires. Tier 1 monthly bands.",
              "价表 #14 差异化教学与包容性教学、#15 形成性评价、#11 互动式课程开发；范围含课堂管理与教师 DEI 时叠 #12、#21。一线城市月费区间。")}

  <div class="note red" style="margin-top:2.6mm">
    <div class="t">Boundary · 边界</div>
    <div class="en">No teaching qualification, no official assessment report, no substitute for a school running licence. Student data is minimised: observations record instruction, not faces, and no recording of minors leaves the campus without written parental consent.</div>
    <div class="cn">不发教师资格、不出具官方评估报告、不替代办学许可。学生数据最小化：观课只记录教学行为不记录面孔，未成年人影像未经家长书面同意不出校区。</div>
  </div>
</div>'''
    return page(inner, num=7, total=TOTAL, footer_text=FOOT, cls="tight")


# ── 08 3.3 双例 ────────────────────────────────────────────────────────────
def s33_cases() -> str:
    sme = CASE(
        "SME · 150 PEOPLE · SAAS", "中小企业 · 150 人 · SaaS（广州 + 远程 30 人）",
        "Case A — Everyone suspects it, nobody can prove it",
        "案例 A —— 所有人都怀疑，没人拿得出证据",
        [
            ("Profile", "150 人，工程 90 人，远程 30 人分布在四个城市；无专职 HRBP",
             "150 staff, 90 in engineering, 30 remote across four cities; no dedicated HRBP."),
            ("Trigger", "半年内三名技术骨干离职，离职面谈都说「个人发展」；管理层怀疑氛围问题，但拿不出可讨论的证据",
             "Three key engineers left in six months, each citing personal development; management suspects climate but has nothing discussable."),
            ("Scope", "保密氛围评估（匿名问卷 + 12 场一对一）+ 3 场焦点小组（每组 6–8 人）+ 差距分析 + 领导力行动计划 3 项 90 天动作 + 工作场所徽章（数字 + 亚克力铭牌）；8 周",
             "Confidential assessment (anonymous survey plus 12 one-to-ones), three focus groups of 6–8, gap analysis, a three-action 90-day leadership plan, and the Workplace Badge (digital plus acrylic plaque); eight weeks."),
            ("Decision", "创始人 + 技术合伙人；先签保密条款再谈范围，最担心的是结果被看见",
             "Founder and technical partner; confidentiality signed before scope, their main worry being exposure."),
            ("Price", "价表 #19 识别并纠正潜在 DEI 问题（企业评估）+ #20 面向管理者的 DEI；两项，按项目计价",
             "Price sheet #19 corporate assessment plus #20 DEI for Managers; two items, priced per project."),
            ("Test", "问卷回收率 ≥70%；三项行动各有责任人与 90 天里程碑；复测用同一份问卷",
             "Survey response at 70% or above; each action has an owner and a 90-day milestone; the same instrument is re-run."),
        ], color="#1E5FA8")

    ent = CASE(
        "LARGE · 3,000 PEOPLE · FOREIGN-INVESTED MANUFACTURING", "大企业 · 3,000 人 · 外资制造（五厂）",
        "Case B — The number the group will not accept",
        "案例 B —— 总部不会认的那个数字",
        [
            ("Profile", "3,000 人，五座工厂，有工会；集团年度报告要求中国区数据",
             "3,000 staff, five plants, a union; the group's annual report needs China data."),
            ("Trigger", "上一轮内部问卷回收率 38%，集团认为不可用；客户验厂开始问氛围与申诉机制",
             "The last internal survey returned 38% and was rejected as unusable; buyer audits now ask about climate and grievance channels."),
            ("Scope", "分层抽样评估（n≈600，五厂分层，含夜班）+ 工会与管理层联合焦点小组 10 场 + 差距分析（对标集团全球框架与本地劳动法要求）+ 五厂区领导力行动计划 + 按厂区颁发徽章；12 周",
             "Stratified assessment (n≈600 across five plants, night shift included), ten joint union-management focus groups, gap analysis against the group framework and local labour-law requirements, five plant action plans, badges issued by plant; twelve weeks."),
            ("Decision", "中国区 HRVP 发起，集团 DEI 办公室复核，法务与工会事前知情；预算走年度项目",
             "China HRVP initiates, group DEI reviews, legal and the union are briefed; funded as an annual programme."),
            ("Price", "价表 #19 按五个厂区计价 + #23 面向雇主的 DEI + #20；同类别三项，享折扣",
             "Price sheet #19 priced per plant, plus #23 DEI for Employers and #20; three from one category, so the discount applies."),
            ("Test", "分层回收率 ≥60% 且夜班样本不缺；五个厂区各有三项行动与季度复盘；复测与集团口径对齐",
             "Stratified response at 60% or above with night shift represented; three actions and a quarterly review per plant; the re-test matches group definitions."),
        ], color="#C8963E")

    inner = f'''<div class="pad">
  {head("3.3", "PILLAR 3 · SERVICE 3.3 · IC", "Workplace Climate & VPV Roadmap", "工作场所氛围与 VPV 路线图", cn_block=True)}
  <p class="en">The product is credible evidence plus three actions. A small client buys the first honest read of its own climate; a large client buys a number its group will accept, and a badge it can show a buyer.</p>
  <p class="cn">产品是「可信的证据 + 三条行动」。小客户买的是对自己氛围的第一次诚实读数；大客户买的是总部肯认的数字，以及一个能给客户看的徽章。</p>

  <div class="card" style="margin:0 0 3.2mm;padding:0;overflow:hidden">
    {case_table(sme, ent)}
  </div>

  <div class="note">
    <div class="t">Why confidentiality is the product · 为什么保密本身就是产品</div>
    <div class="en">Both cases fail the moment people doubt anonymity. So the rules are contractual: no employee numbers in the instrument, no group reported below eight respondents, focus groups chaired by an outside consultant with HR outside the room, and raw data destroyed 90 days after the readout.</div>
    <div class="cn">两个案例都只要有人怀疑匿名性就作废。所以规则写进合同：问卷不采集工号、少于八人的组不出报告、焦点小组由外部顾问主持且 HR 不在场、原始数据在结果汇报后 90 天销毁。</div>
  </div>
</div>'''
    return page(inner, num=8, total=TOTAL, footer_text=FOOT)


# ── 09 3.3 办法 ────────────────────────────────────────────────────────────
def s33_method() -> str:
    steps = [
        ("01", "授权与保密", "1 week · 1 周", "Written confidentiality terms, data map, destruction date, and who sees the first readout — agreed before any data exists.",
         "Signed protocol", "Protocol precedes survey"),
        ("02", "问卷设计", "1–2 weeks · 1–2 周", "Five dimensions: psychological safety, fairness, belonging, voice, growth. Items written for the client's language, tested on five people.",
         "Instrument v1, 5 dimensions", "Pilot read is clear"),
        ("03", "采集", "2 weeks · 2 周", "Anonymous link, shift-aware scheduling, no employee identifiers; response rate chased by shift, not by name.",
         "Dataset, response log", "70% / 60% threshold"),
        ("04", "焦点小组", "2–3 weeks · 2–3 周", "Six to eight per group, outside chair, HR outside the room; we ask about incidents, not opinions.",
         "Group notes, coded themes", "No group under eight"),
        ("05", "差距分析", "1 week · 1 周", "Gap against the client's own ambition or the group framework, plotted on impact against feasibility.",
         "Gap matrix, ranked", "Three actions chosen"),
        ("06", "行动计划与徽章", "2 weeks · 2 周", "Three actions with owner, milestone and measure; badge issued on evidence, then a 12-month re-test.",
         "Action plan, badge file", "Owners named in writing"),
    ]
    inner = f'''<div class="pad">
  {head("3.3", "METHOD · 交付办法", "How We Deliver 3.3", "3.3 的交付办法", cn_block=True)}
  <p class="en">Six steps, and the first one is a protocol rather than a questionnaire — the credibility of everything after it depends on that order.</p>
  <p class="cn">六步，第一步是协议而不是问卷：后面所有东西的可信度都取决于这个顺序。</p>

  <div class="card" style="margin:0 0 3mm;padding:0;overflow:hidden">
    {step_table(steps)}
  </div>

  <div class="grid2" style="margin-bottom:3mm">
    <div class="card">
      <h3>Who does what<span class="cn">角色分工</span></h3>
      {role_rows([
          ("JFC assessment lead", "协议、问卷、焦点小组主持、差距分析", "Protocol, instrument, focus groups, gap analysis."),
          ("JFC analyst", "匿名化、编码、复测可比性", "Anonymisation, coding, comparability of the re-test."),
          ("Client sponsor", "授权范围、结果首发名单、行动资源", "Mandate, first-readout list, resources for actions."),
          ("Client HR", "排期与沟通，但不进焦点小组", "Schedules and communicates, but stays out of focus groups."),
      ])}
    </div>
    <div class="card">
      <h3>How we judge it<span class="cn">验收线</span></h3>
      {check_list([
          ("01", "回收率达到 70%（中小企业）/ 60%（大企业分层）", "Response of 70% for SMEs, 60% stratified for large clients."),
          ("02", "三项行动各有责任人、里程碑与衡量口径", "Each of three actions has an owner, milestone and measure."),
          ("03", "同一问卷、同一维度，12 个月复测可比", "The 12-month re-test uses the same instrument and dimensions."),
          ("04", "徽章只发给已在证据上闭合行动的场所", "Badges only where actions are closed against evidence."),
      ])}
    </div>
  </div>

  {price_note("Price band · 价格带",
              "Price sheet #19 Identifying and Correcting Potential DEI Problems (corporate assessment), #20 DEI for Managers, #18 Dealing with DEI in the Workplace; #23 DEI for Employers where strategy work is in scope.",
              "价表 #19 识别并纠正潜在 DEI 问题（企业评估）、#20 面向管理者的 DEI、#18 职场 DEI 入门；含战略层时叠 #23 面向雇主的 DEI。")}

  <div class="note red" style="margin-top:2.6mm">
    <div class="t">Boundary · 边界</div>
    <div class="en">We do not collect evidence for litigation, do not run individual misconduct investigations, and do not rank employees. The Workplace Badge is JFC's own recognition of a documented roadmap — it is not a government or third-party certification, and it is never presented as one.</div>
    <div class="cn">不做劳动仲裁取证、不承办个人违纪调查、不给员工排名。工作场所徽章是 JFC 对「有据可查的路线图」的自有认可，不是政府或第三方认证，也绝不当作认证对外表述。</div>
  </div>
</div>'''
    return page(inner, num=9, total=TOTAL, footer_text=FOOT, cls="tight")


# ── 10 3.4 双例 ────────────────────────────────────────────────────────────
def s34_cases() -> str:
    sme = CASE(
        "SME · 60 PEOPLE · EXPORT BRAND", "中小企业 · 60 人 · 出海消费品牌",
        "Case A — Twenty minutes in front of German distributors",
        "案例 A —— 在德国经销商面前讲二十分钟",
        [
            ("Profile", "60 人，自有品牌，第一次办海外经销商大会；创始人英语能读不能说",
             "60 staff, own brand, first overseas distributor conference; the founder reads English but does not speak it."),
            ("Trigger", "三周后要在德国讲 20 分钟，现在 60 页、讲 45 分钟；同月还有一轮投资人路演",
             "Twenty minutes in Germany in three weeks; the deck is 60 pages and runs 45; an investor round sits in the same month."),
            ("Scope", "故事线重构 1 天（三幕）、演示稿压到 20 页以内（3 轮）、跨文化受众检查（数据先行、直白、去美式夸张）、录像排练 2 次、10 问 Q&A 演练；录音室按小时加购",
             "One day of story restructuring, the deck cut to 20 pages over three rounds, a cross-cultural audience check (data first, plain, no hype), two recorded rehearsals and a ten-question Q&A drill; studio time as an add-on."),
            ("Decision", "创始人直接决定；海外销售负责人给受众信息",
             "The founder decides; the export sales lead supplies the audience picture."),
            ("Price", "价表 #24 演示辅导（两个月，演示类）+ #5 商务英语 + #4 文化意识与礼仪（同属英语咨询类别两项，达门槛前先看类别）",
             "Price sheet #24 over two months (presentation category), plus #5 Business English and #4 Cultural Awareness (two from the English-consulting category)."),
            ("Test", "时长 18 分钟 ±1；前 30 秒的主张能被五位听众复述一致；10 个问题都有准备好的答案",
             "Runs 18 minutes within one; five listeners repeat the opening claim the same way; all ten questions have answers."),
        ], color="#1E5FA8")

    ent = CASE(
        "LARGE · 5,000 PEOPLE · LISTED GROUP", "大企业 · 5,000 人 · 上市集团",
        "Case B — Eight executives, twelve countries, one story",
        "案例 B —— 八位高管、十二个国家、一个故事",
        [
            ("Profile", "5,000 人，季度业绩会 + 全球全员大会（12 国，同声传译）；有 IR、法务与传播三条审线",
             "5,000 staff, quarterly results calls and a global all-hands across 12 countries with simultaneous interpretation; IR, legal and comms all review."),
            ("Trigger", "上季度 Q&A 出现「答非所问」的舆情；八位高管的说法不一致，海外员工在内部论坛质疑",
             "Last quarter's Q&A produced a bad-faith clip online; eight executives told different stories and overseas staff pushed back internally."),
            ("Scope", "八人各两次一对一 + 统一叙事骨架（一个主张、三根支柱、九条证据）+ 12 国受众适配表 + 危机问答库 30 问（按敏感度分级）+ 两轮含同传的彩排 + 讲者手册",
             "Two one-to-ones per executive, one message house (a claim, three pillars, nine proofs), a twelve-country audience map, a 30-question crisis bank graded by sensitivity, two rehearsals with interpreters, and a speaker handbook."),
            ("Decision", "CEO 办公室发起，IR 与法务对数字与口径有一票否决；传播部执行",
             "The CEO office initiates; IR and legal hold a veto on numbers and wording; comms executes."),
            ("Price", "价表 #24 按八人两次计价 + #23 面向雇主的 DEI（叙事与包容表达）+ #4 文化意识；三项分属三类，折扣按各自类别判断",
             "Price sheet #24 priced for eight executives twice over, plus #23 for narrative and inclusive messaging and #4 Cultural Awareness; three categories, so any discount is judged per category."),
            ("Test", "八人共用一套 message house；30 问全覆盖且法务签字；彩排后每人时长误差 ≤1 分钟",
             "One shared message house across eight; all 30 questions covered and signed off by legal; each speaker within a minute of target."),
        ], color="#C8963E")

    inner = f'''<div class="pad">
  {head("3.4", "PILLAR 3 · SERVICE 3.4 · IC", "Executive Presentation & Inclusive Messaging", "高管演讲与包容性表达", cn_block=True)}
  <p class="en">An SME buys one speaker's twenty minutes. A large enterprise buys eight speakers saying the same thing in twelve markets — same service, different unit of work.</p>
  <p class="cn">中小企业买的是一个人的二十分钟；大企业买的是八个人在十二个市场说同一件事——同一项服务，计量单位不同。</p>

  <div class="card" style="margin:0 0 3.2mm;padding:0;overflow:hidden">
    {case_table(sme, ent)}
  </div>

  <div class="note">
    <div class="t">Where the time goes · 时间花在哪</div>
    <div class="en">In both cases most of the work is subtraction: 60 pages to 20, 45 minutes to 18, eight different versions to one message house. The cross-cultural layer is not accent work — it is deciding what a German distributor and a Singapore analyst each need to hear first.</div>
    <div class="cn">两个案例里大部分工作是减法：60 页到 20 页、45 分钟到 18 分钟、八个版本到一套 message house。跨文化这一层不是改口音，而是决定德国经销商和新加坡分析师各自要先听到什么。</div>
  </div>
</div>'''
    return page(inner, num=10, total=TOTAL, footer_text=FOOT)


# ── 11 3.4 办法 ────────────────────────────────────────────────────────────
def s34_method() -> str:
    steps = [
        ("01", "受众与场景", "1 session · 1 次", "Ninety minutes with the speaker and whoever owns the audience; we watch the last recording before we write anything.",
         "Audience brief, one page", "Audience named, not 'general'"),
        ("02", "叙事骨架", "1 week · 1 周", "One claim, three pillars, nine proofs. If a proof cannot be sourced, it leaves the deck.",
         "Message house", "Every proof has a source"),
        ("03", "演示稿重构", "1–2 weeks · 1–2 周", "Cut to one claim per page; the deck is rebuilt around the argument, not the old order.",
         "Deck, 20 pages or fewer", "One claim per page"),
        ("04", "语言与跨文化", "1 week · 1 周", "Pace, pause, terms, and what not to joke about in this market; scripted openings, unscripted middles.",
         "Speaker notes, taboo list", "Client market lead agrees"),
        ("05", "排练", "2–3 rounds · 2–3 轮", "Recorded, then replayed frame by frame: first 30 seconds, transitions, the close. Timing is measured, not felt.",
         "Rehearsal recordings", "Within one minute of target"),
        ("06", "问答与现场", "1–2 weeks · 1–2 周", "A graded question bank, hostile questions included; optional presence at the dress rehearsal.",
         "Q&A bank, run sheet", "Legal/IR sign the facts"),
    ]
    inner = f'''<div class="pad">
  {head("3.4", "METHOD · 交付办法", "How We Deliver 3.4", "3.4 的交付办法", cn_block=True)}
  <p class="en">Six steps built on subtraction and rehearsal. The gate that matters most is step six: no claim leaves the room until the people who own the numbers have signed them.</p>
  <p class="cn">六步，靠减法与排练推进。最要紧的闸门在第六步：数字的归属方没签字，任何一句主张都不出这个房间。</p>

  <div class="card" style="margin:0 0 3mm;padding:0;overflow:hidden">
    {step_table(steps)}
  </div>

  <div class="grid2" style="margin-bottom:3mm">
    <div class="card">
      <h3>Who does what<span class="cn">角色分工</span></h3>
      {role_rows([
          ("JFC presentation coach", "叙事、演示稿、排练与问答", "Narrative, deck, rehearsal, Q&A."),
          ("JFC cross-cultural advisor", "受众适配与禁忌清单", "Audience fit and the taboo list."),
          ("Client speaker", "带真实素材，接受录像回看", "Brings real material; accepts replay."),
          ("Client IR / legal / comms", "数字与口径签字（大企业必备）", "Signs numbers and wording; mandatory for large clients."),
      ])}
    </div>
    <div class="card">
      <h3>How we judge it<span class="cn">验收线</span></h3>
      {check_list([
          ("01", "时长落在目标 ±1 分钟内，且不是靠加速", "Timing within a minute of target, not by speaking faster."),
          ("02", "五位听众能一致复述开场主张", "Five listeners repeat the opening claim the same way."),
          ("03", "每页只承载一个主张", "One claim per page, verified page by page."),
          ("04", "问答库覆盖 ≥30 问，敏感问题有法务签字", "A bank of 30 or more, with legal sign-off on sensitive answers."),
      ])}
    </div>
  </div>

  {price_note("Price band · 价格带",
              "Price sheet #24 Presentation Assistance, per speaker per month; #5 Business English and #4 Cultural Awareness where language or market etiquette is in scope; studio time as an add-on.",
              "价表 #24 演示辅导（按讲者按月）、#5 商务英语与 #4 文化意识与礼仪（涉及语言或市场礼仪时）；录音室按小时加购。")}

  <div class="note red" style="margin-top:2.6mm">
    <div class="t">Boundary · 边界</div>
    <div class="en">We do not write statements the client cannot support, do not polish figures, and do not set disclosure wording — that belongs to IR and legal. Accent work is not speech therapy, and no engagement promises a funding, sales or reputation outcome.</div>
    <div class="cn">不代写客户无法举证的说法、不修饰数字、不定披露口径——那属于 IR 与法务。口音训练不是言语治疗，任何项目都不承诺融资、销售或声誉结果。</div>
  </div>
</div>'''
    return page(inner, num=11, total=TOTAL, footer_text=FOOT, cls="tight")


# ── 12 3.5 双例 ────────────────────────────────────────────────────────────
def s35_cases() -> str:
    sme = CASE(
        "SME · 25 PEOPLE · TRADING COMPANY", "中小企业 · 25 人 · 外贸公司",
        "Case A — Three hires the company will never make",
        "案例 A —— 这家公司永远不会招的三个人",
        [
            ("Profile", "25 人外贸公司，两个业务员兼做所有文案，无市场岗",
             "25 staff, two salespeople doing all the copy; roughly RMB 30m in annual exports."),
            ("Trigger", "需要 200 条英文产品页、50 页竞品分析、每月 4 篇 LinkedIn 内容；招三个人不划算，外包又管不住质量",
             "Needs 200 English product listings, a 50-page competitor analysis and four LinkedIn posts a month; three hires do not pay back, and freelancers cannot be quality-managed."),
            ("Scope", "B2TS 月度订阅 + 悬赏范围界定（每条任务写清交付标准、验收条件、字数与源数据）+ 双团队并行两版 + 顾问审核 + 客户选定",
             "A monthly B2TS subscription, bounty scoping with written acceptance criteria for every task, two parallel teams producing two versions, consultant audit, and client selection."),
            ("Decision", "老板 + 外贸经理；订阅按月，第一个月就要看到能上架的产品页",
             "Owner plus export manager; the subscription is monthly and month one must produce listings fit to publish."),
            ("Price", "B2TS 订阅档位决定任务价值与报酬；相邻自营服务 #8 / #10 用于比价参照",
             "The subscription tier sets task value and reward; adjacent in-house services #8 and #10 serve as the price comparison."),
            ("Test", "首版选定率 ≥70%（无需返工）；单个悬赏 ≤7 个工作日；事实性错误 0",
             "70% or more selected on first version; each bounty within seven working days; zero factual errors."),
        ], color="#1E5FA8")

    ent = CASE(
        "LARGE · 800 PEOPLE · GROUP MARKETING", "大企业 · 800 人 · 集团市场部",
        "Case B — Procurement, SLA and a queue that never empties",
        "案例 B —— 采购、SLA，和一条永远清不完的队",
        [
            ("Profile", "800 人集团市场部，12 个品类，季度 40 个设计任务；采购要求三家比价与合规审查",
             "800-person group marketing function, 12 categories, 40 design tasks a quarter; procurement requires three quotes and a compliance review."),
            ("Trigger", "本地化文案与短视频脚本长期排队；外部供应商报价高、交期长；预算需要可预测的月度口径",
             "Localisation copy and short-video scripts queue for weeks; agencies are expensive and slow; the budget needs a predictable monthly line."),
            ("Scope", "企业级订阅（多席位）+ 按季度四批任务 + 双团队并行 + 顾问审核 + 客户选定 + 季度 SLA 报告 + 数据隔离（只提交脱敏 brief）",
             "An enterprise subscription with multiple seats, four task batches per quarter, dual-team delivery, consultant audit, client selection, a quarterly SLA report, and data isolation through de-identified briefs only."),
            ("Decision", "市场总监发起，采购按订阅制走比价，法务审 NDA 与数据流，信息安全加签",
             "Marketing director initiates; procurement compares on the subscription basis; legal reviews NDA and data flow; infosec signs off."),
            ("Price", "企业级订阅按席位与配额计价；与自营 #8 / #10 的人力成本并列比较",
             "Enterprise subscription priced by seats and quota; compared side by side with the labour cost of #8 and #10."),
            ("Test", "季度 SLA 达标（按时率、返工率、事实错误率）；四批任务全部在预算内闭合；数据事件 0",
             "Quarterly SLA met on timeliness, rework and factual accuracy; all four batches closed within budget; zero data incidents."),
        ], color="#C8963E")

    inner = f'''<div class="pad">
  {head("3.5", "PILLAR 3 · SERVICE 3.5 · IC", "Task-Based Business Solutions · via B2TS", "任务型商业解决方案 · 通过 B2TS 交付", cn_block=True)}
  <p class="en">Not a separate product — the SME-facing side of the B2TS engine. The SME buys capacity it will never hire; the enterprise buys a queue with an SLA and a paper trail.</p>
  <p class="cn">这不是独立产品，而是 B2TS 引擎面向中小企业的交付端。中小企业买的是永远不会招的那份人力；大企业买的是一条带 SLA 和留痕的队列。</p>

  <div class="card" style="margin:0 0 3.2mm;padding:0;overflow:hidden">
    {case_table(sme, ent)}
  </div>

  <div class="note blue">
    <div class="t">What makes it auditable · 凭什么可审计</div>
    <div class="en">Two teams work the same brief without seeing each other, a JFC consultant audits both against a written checklist, and the client picks. The losing version is not wasted: it is the evidence that the winner was chosen, not merely delivered.</div>
    <div class="cn">两支团队看同一份 brief、互不可见；JFC 顾问按书面清单审两版；客户选定。落选那一版不算浪费——它正是「优胜是选出来的、不是唯一交付」的证据。</div>
  </div>
</div>'''
    return page(inner, num=12, total=TOTAL, footer_text=FOOT)


# ── 13 3.5 办法 ────────────────────────────────────────────────────────────
def s35_method() -> str:
    steps = [
        ("01", "订阅设置", "1 week · 1 周", "Tier, seats, monthly quota, NDA and the data map; the client learns what may never be uploaded before the first task.",
         "Subscription agreement", "Data map signed"),
        ("02", "悬赏界定", "1–2 days per task · 每任务 1–2 天", "JFC Ops writes the brief: deliverable, acceptance criteria, sources, forbidden content, deadline.",
         "Bounty brief", "Acceptance criteria testable"),
        ("03", "双团队并行", "3–5 days · 3–5 天", "Two anonymised teams work the same brief with no visibility of each other; coaches check method, not answers.",
         "Two independent versions", "Both meet the brief"),
        ("04", "顾问审核", "1 day · 1 天", "A JFC consultant runs a twelve-point checklist: facts, brand voice, sources, prohibited claims, formatting.",
         "Audit note per version", "Zero factual errors"),
        ("05", "客户选定", "48 hours · 48 小时", "The client selects; if neither version passes, the bounty is re-scoped rather than patched.",
         "Selection record", "Decision in 48 hours"),
        ("06", "归档与作品集", "Ongoing · 持续", "Accepted work is de-identified into the solver portfolio; client material is deleted on the agreed schedule.",
         "Portfolio entry, deletion log", "Deletion confirmed"),
    ]
    inner = f'''<div class="pad">
  {head("3.5", "METHOD · 交付办法", "How We Deliver 3.5", "3.5 的交付办法", cn_block=True)}
  <p class="en">Six steps that turn an open-ended request into a bounded, auditable task. The single most useful discipline is step two: a brief whose acceptance criteria can be tested by someone who was not in the meeting.</p>
  <p class="cn">六步，把一个开放式请求变成有边界、可审计的任务。最有用的一条纪律在第二步：验收条件要能被一个没参加会谈的人独立判定。</p>

  <div class="card" style="margin:0 0 3mm;padding:0;overflow:hidden">
    {step_table(steps)}
  </div>

  <div class="grid2" style="margin-bottom:3mm">
    <div class="card">
      <h3>Who does what<span class="cn">角色分工</span></h3>
      {role_rows([
          ("Client sponsor", "订阅、提交任务、48 小时内选定", "Subscribes, submits, selects within 48 hours."),
          ("JFC Ops", "界定悬赏、派发两支团队、管周期", "Scopes bounties, routes two teams, runs the cycle."),
          ("JFC consultant", "十二点审核清单与交付放行", "Twelve-point audit and release."),
          ("Solver teams", "按 brief 交付，互不可见", "Deliver to brief, blind to each other."),
      ])}
    </div>
    <div class="card">
      <h3>How we judge it<span class="cn">验收线</span></h3>
      {check_list([
          ("01", "首版选定率 ≥70%，返工不计入周期", "70% or more selected on first version; rework does not count toward the cycle."),
          ("02", "单个悬赏 ≤7 个工作日闭合", "Each bounty closes within seven working days."),
          ("03", "顾问审核十二项，事实性错误 0", "Twelve-point audit, zero factual errors."),
          ("04", "客户数据按约定时点删除并留痕", "Client data deleted on schedule, with a log."),
      ])}
    </div>
  </div>

  {price_note("Price band · 价格带",
              "No price-sheet line: B2TS is sold as a subscription, with task value and solver reward following the tier. Compare against #8 Employee Training and #10 HR Training when a client asks what the same work would cost in-house.",
              "价表无对应条目：B2TS 按订阅销售，任务价值与执行者报酬随档位浮动。客户问「同样的活自营多少钱」时，用 #8 员工培训与 #10 人力资源培训作比价。")}

  <div class="note red" style="margin-top:2.6mm">
    <div class="t">Boundary · 边界</div>
    <div class="en">No work that requires a licence (legal, audit, medical, academic credit). No client PII or trade secret is uploaded; briefs are de-identified before they reach a team. Delivery is remote and coordinative, never classroom teaching. Solvers under 18 work only with verified parental consent, and AI assistance in any deliverable is disclosed in the audit note.</div>
    <div class="cn">不承接需持牌的业务（法律、审计、医疗、学历学分）。不上传客户个人信息与商业秘密，brief 到团队前一律脱敏。交付全程远程且属协调性质，绝无课堂教学。未满 18 岁的执行者须持经核实的家长同意书；交付物中使用 AI 辅助的，在审核记录中披露。</div>
  </div>
</div>'''
    return page(inner, num=13, total=TOTAL, footer_text=FOOT, cls="tight")


# ── 14 总表 ────────────────────────────────────────────────────────────────
def summary() -> str:
    rows = [
        [("3.1", ""), ("SME People & Culture Academy", "人员与文化学院"), "IC",
         ("6–8 weeks", "6–8 周"), ("Consultant + associate", "顾问 + 双语助理"),
         ("Model, tools, interview bank, certification", "模型、工具、题库、认证"),
         ("Certified interviewers; logged feedback", "认证面试官；反馈留痕"), ("#8 #9 #10", "")],
        [("3.2", ""), ("Inclusive Teacher Training", "包容性教师培训"), "IC + EC",
         ("8–12 weeks", "8–12 周"), ("Framework lead + education advisor", "框架负责人 + 教育顾问"),
         ("Framework, rubrics, language bank", "框架、量规、用语库"),
         ("Rater agreement ≥80%; plan per teacher", "评分一致性 ≥80%；人人一份教案"), ("#14 #15 #11 #12 #21", "")],
        [("3.3", ""), ("Workplace Climate & VPV Roadmap", "氛围与 VPV 路线图"), "IC",
         ("8–12 weeks", "8–12 周"), ("Assessment lead + analyst", "评估负责人 + 分析师"),
         ("Assessment, gap matrix, 3 actions, badge", "评估、差距矩阵、三项行动、徽章"),
         ("70% / 60% response; 3 owned actions", "回收 70%/60%；三项有主"), ("#19 #20 #18 #23", "")],
        [("3.4", ""), ("Executive Presentation & Inclusive Messaging", "高管演讲与表达"), "IC",
         ("2–6 weeks", "2–6 周"), ("Presentation coach + cross-cultural advisor", "演讲教练 + 跨文化顾问"),
         ("Message house, deck, Q&A bank", "叙事骨架、演示稿、问答库"),
         ("18 min ±1; one claim per page", "18 分钟 ±1；一页一主张"), ("#24 #5 #4", "")],
        [("3.5", ""), ("Task-Based Solutions · B2TS", "任务型解决方案"), "IC",
         ("Monthly cycle", "按月循环"), ("JFC Ops + consultant audit", "运营 + 顾问审核"),
         ("Bounties, two versions, audit, portfolio", "悬赏、双版本、审核、作品集"),
         ("≥70% first-version select; ≤7 days", "首版选定 ≥70%；≤7 天"), ("Subscription", "订阅")],
    ]
    inner = f'''<div class="pad">
  {head("14", "SUMMARY · 总表", "Five Services, One Delivery Grammar", "五项服务，一套交付语法", cn_block=True)}
  <p class="en">Every service runs the same shape: diagnose, design, deliver, harden, re-test. What differs is the artefact handed over and the number that proves it worked.</p>
  <p class="cn">五项服务是同一种形状：诊断、设计、交付、固化、复测。变的是交出去的东西，以及证明它起作用的那个数字。</p>

  <div class="card" style="margin:0 0 3.4mm;padding:0;overflow:hidden">
    {table(
        [("No.", ""), ("Service", "服务"), ("Phase", "阶段"), ("Cycle", "周期"),
         ("Core team", "核心团队"), ("Handover", "交付物"), ("Proof", "证明"), ("Price items", "价表条目")],
        rows, widths=["5%", "21%", "7%", "9%", "15%", "18%", "17%", "8%"], num_cols=(0,),
    )}
  </div>

  <div class="grid4" style="margin-bottom:3.4mm">
    {kpi("5", "services in Pillar 3", "支柱三服务数")}
    {kpi("10", "worked cases", "示例案例")}
    {kpi("4", "of 5 are IC-only", "四项仅 IC")}
    {kpi("1", "carries an EC leg", "一项含 EC")}
  </div>

  <div class="note">
    <div class="t">Reading the table as a sales tool · 把这张表当销售工具用</div>
    <div class="en">Column "Proof" is the sentence to say out loud in a first meeting; column "Cycle" is what to promise; column "Price items" is where the quotation comes from. If a client cannot accept the proof line, the service is the wrong one — not the price.</div>
    <div class="cn">「证明」一列是第一次会谈里要说出声的那句话；「周期」一列是可以承诺的部分；「价表条目」是报价的出处。客户若不接受那句证明，说明服务选错了，不是价格问题。</div>
  </div>
</div>'''
    return page(inner, num=14, total=TOTAL, footer_text=FOOT)


# ── 15 组合与下一步 ────────────────────────────────────────────────────────

# ── 15 数据视图 I：组合与阶段构成 ───────────────────────────────────────────
def stat_rows(rows: list[tuple[str, str, str]]) -> str:
    body = ""
    for k, en, cn in rows:
        body += (f'<div style="display:flex;justify-content:space-between;align-items:baseline;'
                 f'gap:2mm;padding:1.05mm 0;border-bottom:.2mm solid #DCE3EC">'
                 f'<div style="font-size:7.1pt;color:#5B6779;line-height:1.3">{esc(en)}'
                 f'<span style="display:block;font-size:7pt;color:#1B2A4A">{esc(cn)}</span></div>'
                 f'<div style="font-size:9.4pt;font-weight:700;color:#1E5FA8;white-space:nowrap">{esc(k)}</div>'
                 f'</div>')
    return body


def block_title(en: str, cn: str) -> str:
    return (f'<div style="font-size:9pt;font-weight:700;color:#1B2A4A;line-height:1.25">{esc(en)}'
            f'<span style="display:block;font-size:7.9pt;color:#5B6779;font-weight:500">{esc(cn)}</span></div>')


def dataview_mix() -> str:
    pillar_cols = [
        ("Pillar 1", "全球准备", 3, BLUE),
        ("Pillar 2", "职业发展", 4, BLUE_D),
        ("Pillar 3", "中小企业", 5, GOLD),
        ("Pillar 4", "供应链核验", 1, BLUE_L),
    ]
    items = [
        ("3.1 People & Culture Academy", "人员与文化学院", 3, "#1E5FA8"),
        ("3.2 Inclusive Teacher Training", "包容性教师培训", 5, "#C8963E"),
        ("3.3 Climate & VPV Roadmap", "氛围与 VPV 路线图", 4, "#123C6E"),
        ("3.4 Executive Presentation", "高管演讲与表达", 3, "#1E5FA8"),
        ("3.5 Task-Based · B2TS", "任务型解决方案", 0, "#8A94A3"),
    ]
    bar_rows = "".join(
        f'<div class="bar-row compact" style="grid-template-columns:50mm 1fr 22mm">'
        f'<div class="name">{esc(en)}<span class="cn">{esc(cn)}</span></div>'
        f'<div class="track"><div class="fill" style="width:{v / 5 * 100:.0f}%;background:{c}"></div></div>'
        f'<div class="val">{(str(v) + " 条") if v else "订阅"}</div></div>'
        for en, cn, v, c in items
    )
    inner = f'''<div class="pad">
  {head("15", "DATA VIEW · 数据视图", "Portfolio and Phase Mix", "组合与阶段构成", cn_block=True)}
  <p class="en">Three readings of the same 13-service portfolio: how much of it can be delivered on a business licence alone, where Pillar 3 sits by count, and how many price-sheet items each service needs to be quoted.</p>
  <p class="cn">同一套 13 项服务的三个读数：多少项仅凭营业执照即可交付、支柱三按数量排在哪、以及每项服务要用多少条价表条目才报得出价。</p>

  <div class="grid2" style="margin:0 0 3.4mm;align-items:stretch">
    <div class="card" style="display:flex;flex-direction:column">
      <div style="display:flex;gap:5mm;align-items:center">
        {donut([(92, BLUE), (8, GOLD)], "92%", "IC coverage", size_mm=40)}
        <div>
          {block_title("Phase mix", "13 项服务的阶段构成")}
          <div class="cap" style="margin-top:1.4mm">Blue 12 IC · gold 1 EC<br>蓝 12 项 IC，金 1 项 EC</div>
        </div>
      </div>
      <div style="margin-top:2.6mm">{stat_rows([
          ("13", "core services in total", "核心服务合计"),
          ("12", "deliverable on the business licence alone", "仅凭营业执照即可交付"),
          ("1", "EC leg, referred to a licensed partner", "EC 一段，转介持牌伙伴"),
      ])}</div>
    </div>
    <div class="card">
      {block_title("Services per pillar", "四大支柱的服务数")}
      <div class="cap" style="margin:1.4mm 0 2mm">13 core services, 3 / 4 / 5 / 1<br>13 项核心服务按 3 / 4 / 5 / 1 分布</div>
      {columns(pillar_cols, max_v=5, height_mm=30)}
      <div class="cap" style="margin-top:2mm">Pillar 3 holds 5 of 13 — 38% of the portfolio, and the only pillar with an EC item.<br>支柱三占 13 项中的 5 项——组合的 38%，也是唯一含 EC 项的支柱。</div>
    </div>
  </div>

  <div class="grid2" style="align-items:stretch;margin-bottom:3.2mm">
    <div class="card" style="display:flex;flex-direction:column">
      <div>
        {block_title("Pillar 3 in detail", "支柱三内部构成")}
        <div style="display:flex;gap:6mm;margin:2.6mm 0 2mm;align-items:flex-end">
          <div><div style="font-size:22pt;font-weight:700;color:#1E5FA8;line-height:1">4</div>
            <div style="font-size:7pt;color:#5B6779;margin-top:.6mm">IC only<span style="display:block;color:#1B2A4A">仅 IC</span></div></div>
          <div><div style="font-size:22pt;font-weight:700;color:#C8963E;line-height:1">1</div>
            <div style="font-size:7pt;color:#5B6779;margin-top:.6mm">IC + EC<span style="display:block;color:#1B2A4A">含课堂转介</span></div></div>
          <div style="font-size:7.2pt;color:#5B6779;line-height:1.45;padding-bottom:1mm">3.2 is the only one with an EC leg<br>3.2 是唯一含 EC 的一项</div>
        </div>
      </div>
      <div style="margin-top:2.4mm">{stat_rows([
          ("5", "services in Pillar 3, all delivered by JFC", "支柱三服务数，均由 JFC 直接交付"),
          ("0", "classroom hours we teach ourselves", "我们自己上的课时数"),
      ])}</div>
    </div>
    <div class="card">
      {block_title("Price-sheet items needed to quote", "报价所需的价表条目数")}
      <div class="cap" style="margin:1.4mm 0 2.2mm">More items means a longer quotation, not necessarily a higher price<br>条目多意味着报价单更长，不必然更贵</div>
      {bar_rows}
    </div>
  </div>

  <div class="note">
    <div class="t">What the shape tells a salesperson · 这张图对销售的用处</div>
    <div class="en">92% of the portfolio needs no school licence, so time-to-quote is a licensing question only for 3.2. Inside Pillar 3, 3.2 carries the widest quotation (five items) and 3.5 has no price-sheet line at all — it is subscription-priced, so never quote it from this table.</div>
    <div class="cn">组合里 92% 的服务不需要办学许可，所以「多快能报价」只在 3.2 上受许可约束。支柱三内部，3.2 的报价单最宽（五条），3.5 根本没有价表条目——它按订阅计价，不要照这张表报。</div>
  </div>
</div>'''
    return page(inner, num=15, total=TOTAL, footer_text=FOOT)


# ── 16 数据视图 II：价格带与交付周期 ───────────────────────────────────────
def dataview_price() -> str:
    bands = [
        ("#23 DEI for Employers", "面向雇主的 DEI", 48, 88, GOLD),
        ("#19 DEI Problems (assessment)", "识别并纠正 DEI 问题", 35, 68, BLUE_D),
        ("#8 Employee Training", "员工培训（企业内训）", 38, 68, BLUE),
        ("#10 HR Training", "人力资源培训", 18, 32, BLUE),
        ("#9 Employee Management", "员工管理辅导", 15.8, 28, BLUE),
        ("#24 Presentation Assistance", "演示辅导", 9.8, 18, BLUE),
        ("#11 Lesson Development", "互动式课程开发", 8.8, 15.8, BLUE_L),
        ("#14 Differentiated Teaching", "差异化与包容性教学", 7.8, 13.8, BLUE_L),
        ("#15 Assessment for Learning", "形成性评价", 6.8, 11.8, BLUE_L),
    ]
    bars = "".join(range_bar(en, cn, lo, hi, 88, unit="k", color=c) for en, cn, lo, hi, c in bands)
    cyc = [
        ("3.1 Academy", "文化学院", 8, BLUE),
        ("3.2 Training", "教师培训", 12, GOLD),
        ("3.3 Climate", "氛围路线图", 12, BLUE_D),
        ("3.4 Presentation", "高管演讲", 6, BLUE),
        ("3.5 B2TS", "按月循环", 4, BLUE_L),
    ]
    inner = f'''<div class="pad">
  {head("16", "DATA VIEW · 数据视图", "Price Bands and Delivery Cycle", "价格带与交付周期", cn_block=True)}
  <p class="en">Every figure is from the 2026 price sheet and this book's method pages — no estimates. One scale for the bands; the columns give the longest cycle we commit to.</p>
  <p class="cn">数字全部取自 2026 价表与本书办法页，无估算。区间图把锚点条目放在同一量程上；柱状图给出每项服务敢承诺的最长周期。</p>

  <div class="card" style="margin:0 0 3.2mm">
    {block_title("Tier 1 monthly bands · CNY thousands", "一线城市月费区间 · 千元")}
    <div class="cap" style="margin:1.4mm 0 2.4mm">3–6 month contract; single workshops +20%–35%; three or more items from one category −10%–15%. Bars start at the lower bound.<br>按 3–6 个月合同；单次工作坊上浮 20%–35%；同一类别三项及以上降 10%–15%。条形起点为下限。</div>
    {bars}
  </div>

  <div class="grid2" style="margin-bottom:3mm;align-items:stretch">
    <div class="card">
      {block_title("Longest cycle we commit to", "我们承诺的最长周期（周）")}
      <div class="cap" style="margin:1.4mm 0 2mm">3.5 runs on a monthly cycle, shown as 4 weeks<br>3.5 按月循环，此处按 4 周计</div>
      {columns(cyc, max_v=12, height_mm=26, unit="")}
    </div>
    <div class="card">
      {block_title("Three readings", "三个读数")}
      <div style="margin-top:1.6mm">{check_list([
          ("01", "单条最高区间是 #23（¥48k–88k），落在 3.3 的大企业项目上", "The widest single band is #23 at ¥48k–88k, used on large-enterprise 3.3 work."),
          ("02", "3.2 条目最多（5 条）、周期最长（12 周），是最重的 IC 项目", "3.2 carries the most items (five) and the longest cycle (12 weeks) — the heaviest IC project."),
          ("03", "3.5 无价表条目：按订阅计价，比价参照 #8 与 #10", "3.5 has no price-sheet line: subscription pricing, compared against #8 and #10."),
      ])}</div>
    </div>
  </div>

  <div class="note red">
    <div class="t">How not to misuse this page · 这一页不要怎么用</div>
    <div class="en">A band is not a quotation: scope, city tier and term all move the number. Never read two bars as a comparison between services — 3.2 and 3.3 use different item sets.</div>
    <div class="cn">区间不是报价：范围、城市档位、合同期都会移动这个数。不要把两根条形的长短读成两项服务的价差——3.2 与 3.3 用的条目组合不同。</div>
  </div>
</div>'''
    return page(inner, num=16, total=TOTAL, footer_text=FOOT)


def next_steps() -> str:
    bundles = [
        ("01", "SME Starter · 3.1 + 3.5", "中小企业起步包",
         "Four tools for the core team, plus a monthly task queue so the tools get used on real work instead of a shelf.",
         "核心团队四件工具，加一条月度任务队列，让工具用在真活上而不是搁在架上。", "#1E5FA8"),
        ("02", "Inclusion System · 3.3 + 3.4 + 3.2 (IC)", "包容性体系包",
         "Evidence, then the words to present it, then the classroom framework — the order a group actually adopts.",
         "先有证据，再有对外表述，再有课堂框架——这是集团真正采纳的顺序。", "#C8963E"),
        ("03", "Manager Bench · 3.1 + 3.4", "中层储备包",
         "Feedback and OKRs for managers, presentation coaching for the two who will face the client next quarter.",
         "给管理者反馈与 OKR，给下季度要见客户的那两个人做演示辅导。", "#123C6E"),
    ]
    cards = ""
    for num, title, cn, en, cn_txt, color in bundles:
        cards += (
            f'<div class="card white" style="border-left:1mm solid {color}">'
            f'<div style="display:flex;gap:2mm;align-items:baseline"><span style="font-size:14pt;font-weight:700;color:{color}">{num}</span>'
            f'<div><b style="font-size:8.8pt">{esc(title)}</b><span class="cn" style="display:block;font-size:7.6pt;color:#5B6779">{esc(cn)}</span></div></div>'
            f'<div class="small" style="margin-top:1.8mm;line-height:1.45">{esc(en)}'
            f'<span class="cn" style="display:block;font-size:7.1pt;margin-top:.6mm">{esc(cn_txt)}</span></div></div>'
        )

    inner = f'''<div class="pad">
  {head("15", "NEXT STEPS · 下一步", "Bundling and How to Start", "组合路径与怎么开始", cn_block=True)}
  <p class="en">Three bundles and one buying sequence. Bundles are illustrative, not fixed products; the sequence is the same for a 40-person company and an 800-person one, only the pace differs.</p>
  <p class="cn">三个组合、一条采购顺序。组合是示例不是固定产品；顺序对 40 人和 800 人的公司一样，只是节奏不同。</p>

  <div class="grid3" style="margin:0 0 3.4mm">{cards}</div>

  <div class="card" style="margin-bottom:3.2mm;padding:0;overflow:hidden">
    {table(
        [("Step", "步骤"), ("What happens", "做什么"), ("Who", "谁"), ("Output", "产出")],
        [
            [("01", ""), ("30-minute scoping call", "30 分钟需求会"),
             ("Which of the five, which buyer type, what triggered it now.", "五项里的哪一项、哪类买方、为什么是现在。"),
             ("Client sponsor + JFC", "客户发起人 + JFC"), ("One-page scope", "一页范围")],
            [("02", ""), ("Scope and quotation", "范围与报价"),
             ("Tier, term, price-sheet items, what is explicitly out.", "档位、周期、价表条目、明确不做什么。"),
             ("JFC", ""), ("Written quotation", "书面报价")],
            [("03", ""), ("Pilot module", "试点模块"),
             ("One module or one bounty batch, paid, delivered in two to four weeks.", "一个模块或一批悬赏，付费，两到四周交付。"),
             ("Both", "双方"), ("Working artefact", "可用的实物")],
            [("04", ""), ("Quarterly contract", "季度合同"),
             ("The full programme, on the 3–6 month basis the price sheet assumes.", "完整项目，按价表假设的 3–6 个月口径。"),
             ("Both", "双方"), ("Signed SOW", "签署的工作说明")],
            [("05", ""), ("Re-test", "复测"),
             ("Same instrument or same acceptance line, three months later.", "三个月后用同一张问卷或同一条验收线。"),
             ("JFC + client", ""), ("One-page result note", "一页结果说明")],
        ],
        widths=["7%", "21%", "38%", "16%", "18%"], num_cols=(0,),
    )}
  </div>

  <div class="grid2" style="margin-bottom:2.6mm">
    <div class="card">
      <h3>What we need from the client<span class="cn">客户需要提供</span></h3>
      {check_list([
          ("01", "一名有预算权的发起人（中小企业即老板本人）", "One sponsor with budget authority — the owner, for an SME."),
          ("02", "真实材料：旧演示稿、现有 JD、上一轮问卷", "Real material: old decks, current JDs, the last survey."),
          ("03", "一个可被检验的验收线，而不是「感觉好一点」", "An acceptance line that can be tested, not 'feels better'."),
      ])}
    </div>
    <div class="card">
      <h3>What we do not do<span class="cn">我们不做什么</span></h3>
      {check_list([
          ("01", "无许可的课堂教学、评卷与资格认定", "Classroom teaching, marking or qualifications without a licence."),
          ("02", "以咨询名义做劳动仲裁取证或员工排名", "Litigation evidence or employee ranking under a consulting label."),
          ("03", "承诺晋升、融资、销售或声誉结果", "Promises on promotion, funding, sales or reputation."),
      ])}
    </div>
  </div>

  <div class="note blue">
    <div class="t">Contact · 联系</div>
    <div class="en">Send the trigger and the buyer type; we reply with a one-page scope within two working days.</div>
    <div class="cn">把触发点和买方类型发来，两个工作日内回一页范围。</div>
    <div class="en" style="margin-top:1mm;color:#123C6E;font-weight:700">{EMAIL} · {PHONE}</div>
  </div>
</div>'''
    return page(inner, num=17, total=TOTAL, footer_text=FOOT)


PAGES = [cover, contents, howto, s31_cases, s31_method, s32_cases, s32_method,
         s33_cases, s33_method, s34_cases, s34_method, s35_cases, s35_method,
         summary, dataview_mix, dataview_price, next_steps]
