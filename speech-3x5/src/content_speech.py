#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""内容层：《五分钟讲清：我们帮谁、什么时候别找我们》——3.1–3.5 演讲口播稿 v1.0

版式：jfc_theme.py（服务组合体 A4 竖版）
图：jfc_standards.py 的 pie() / columns()（符合 R8/R9/R11/R12）
口径：服务组合 v5.4 p09；2026 价表；本册办法页周期承诺。案例与数字不外推。
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from jfc_theme import page, head, table, note, esc  # noqa: E402
from jfc_standards import pie, columns  # noqa: E402

VERSION = "v1.0"
DATE_EN = "December 8, 2026"
DATE_CN = "2026 年 12 月 8 日"
EMAIL = "jfc.consulting@outlook.com"
PHONE = "+86 135 3406 5454"
ADDR_EN = "Unit 408, No. 1 Kaixiang Road, Nansha, Guangzhou, China"
ADDR_CN = "广州南沙区凯翔路 1 号 408 房"
FOOT = "JFC · PLAIN-WORDS SPEECH"
TOTAL = 6

NO_CHART_JUSTIFICATION = None  # 本册有真实口径数据，未使用 R14 豁免

COLORS = ("#1E5FA8", "#C8963E", "#123C6E", "#A9C4E4", "#5B6779")


def script_block(t: str, cn_title: str, en_title: str, cn: str, en: str) -> str:
    """一个口播段：时间码 + 小标题 + 中文口播 + 英文提示（不是逐句译稿）。"""
    return (
        f'<div style="border-left:.9mm solid #1E5FA8;background:#F6F8FB;'
        f'border-radius:0 1.6mm 1.6mm 0;padding:4.4mm 5mm;margin-bottom:4.4mm">'
        f'<div style="display:flex;align-items:baseline;gap:2.4mm;margin-bottom:1.6mm">'
        f'<span style="font-size:6.4pt;font-weight:700;color:#FFFFFF;background:#1E5FA8;'
        f'border-radius:2mm;padding:.7mm 2mm;letter-spacing:.06em">{esc(t)}</span>'
        f'<span style="font-size:9.2pt;font-weight:700;color:#1B2A4A">{esc(cn_title)}</span>'
        f'<span style="font-size:7pt;color:#5B6779">{esc(en_title)}</span>'
        f'</div>'
        f'<p class="cn" style="margin-bottom:1.6mm;font-size:10.2pt;line-height:1.95">{esc(cn)}</p>'
        f'<p class="en" style="margin-bottom:0;font-size:7.6pt;line-height:1.55">{esc(en)}</p>'
        f'</div>'
    )


# ── 01 封面 ────────────────────────────────────────────────────────────────
def cover() -> str:
    inner = f'''
<div class="cover-full">
  <div class="frame"></div>
  <div class="top">
    <div><img class="logo" src="assets/jfc_logo_white.png" alt="JAZZFRONT CONSULTING"><div class="brand-cn">广州玄墨商业咨询有限公司</div></div>
    <div class="pill"><i></i>SPEECH SCRIPT · 演讲口播稿 · 5 MIN</div>
  </div>
  <div class="main">
    <div class="title">Five Minutes,<br><em>Plain Words.</em></div>
    <div class="sub">Who we help, what we actually do, and when we are the wrong call — spoken, not written.
      <span class="cn">我们帮谁、到底做什么、什么情况下别找我们——用说的，不用写的。</span></div>
    <div class="gold"></div>
    <div class="note">Five services, five sentences each. The last sentence is always the same: what we will not do.
      <span class="cn">五项服务，每项五句话；最后一句永远一样——我们不做什么。</span></div>
  </div>
  <div class="meta4">
    <div><div class="k">Use · 用途</div><div class="v">Say it out loud<span class="cn">照着念即可</span></div></div>
    <div><div class="k">Length · 时长</div><div class="v">5 minutes + Q&amp;A<span class="cn">五分钟，另加问答</span></div></div>
    <div><div class="k">Date · 日期</div><div class="v">{DATE_EN}<span class="cn">{DATE_CN}</span></div></div>
    <div><div class="k">Contact · 联系</div><div class="v">{EMAIL}<span class="cn">{PHONE}</span></div></div>
  </div>
  <div class="bottom">
    <div>{ADDR_EN}<br>{ADDR_CN}</div>
    <div class="r">PLAIN-WORDS SPEECH<br>{VERSION.upper()} · {TOTAL} PAGES · CN-EN</div>
  </div>
</div>'''
    return page(inner, cover=True)


# ── 02 一页看完 ────────────────────────────────────────────────────────────
def at_a_glance() -> str:
    p = pie(
        [("Advisory & coaching", "咨询与辅导", 2), ("Assessment", "评估", 1),
         ("Framework & rubrics", "框架与量规", 1), ("Task subscription", "任务订阅", 1)],
        title_en="Five services by delivery form", title_cn="五项服务按交付形态（共 5 项）",
        src_en="Service Portfolio v5.4, p09 — counted by service line, not by revenue.",
        src_cn="服务组合 v5.4 第 9 页，按服务条数计，不按金额。",
        unit=" 项", size_mm=38, colors=COLORS)

    c = columns(
        [("3.1 Academy", "文化学院", 8, "8 周"),
         ("3.2 Training", "教师培训", 12, "12 周"),
         ("3.3 Climate", "氛围路线图", 12, "12 周"),
         ("3.4 Speech", "演讲", 6, "6 周"),
         ("3.5 Tasks", "任务订阅", 4, "4 周")],
        title_en="Longest cycle we promise", title_cn="我们承诺的最长周期",
        src_en="Method pages of this book — the outer bound we commit to in writing.",
        src_cn="本册办法页；书面承诺的上限，不是平均工期。",
        unit="周", height_mm=26, colors=COLORS)

    rows = [
        [("You have people, but nobody taught them how to lead", "有人，但没人教过他怎么带人"),
         ("You want us to carry your legal liability", "要我们替你担法律责任")],
        [("You have a standard, but it never reaches the front line", "有标准，但落不到一线"),
         ("You need a certificate, a licence or academic credit", "要证书、要资质、要学分")],
        [("You have work, but hiring three people for it makes no sense", "有活，但为这点活招三个人不划算"),
         ("You want the numbers made to look better", "要我们把数字做得好看")],
        [("You have to speak in public and it comes out muddled", "要对外讲话，但讲不清"),
         ("You only want to buy one workshop and listen", "只想买一节课听听")],
    ]
    inner = f'''<div class="pad">
  {head("00", "AT A GLANCE · 一页看完", "What We Sell, In One Page", "我们卖什么，一页看完", cn_block=True)}
  <p class="cn" style="font-size:9pt">五项服务，说到底是四种交付形态；周期从四周到十二周。找不到自己的情况，就直接看右下角那两栏——那是最省时间的部分。</p>
  <p class="en">Four delivery forms behind five services, four to twelve weeks each. If you cannot place yourself, read the two columns at the bottom — that is the fastest part.</p>

  <div class="grid2" style="margin:1mm 0 3.2mm;align-items:start">
    {p}
    {c}
  </div>

  <div class="card" style="padding:0;overflow:hidden">
    {table(
        [("Find us when · 该找我们", ""), ("Do not call us when · 别找我们", "")],
        rows, widths=["50%", "50%"],
    )}
  </div>

  <div class="note" style="margin-top:2.6mm">
    <div class="t">One sentence to remember · 记住一句就够</div>
    <div class="en">We sell a result you can check — and we say up front what we will not do, because that is what saves you the meeting.</div>
    <div class="cn">我们卖的是一件能验收的结果；我们把「不做什么」先说清楚，因为那才替你省时间。</div>
  </div>
</div>'''
    return page(inner, num=2, total=TOTAL, footer_text=FOOT)


# ── 03 口播稿① 开场 + 3.1 + 3.2 ────────────────────────────────────────────
def script_one() -> str:
    blocks = "".join([
        script_block("0:00", "开场：三句话", "Opening — three sentences",
                     "大家好，我只讲五分钟。讲三件事：我们帮谁、帮什么、什么情况下帮不了。"
                     "第三件最有用——听完您就知道该不该再约我们。",
                     "Five minutes, three things: who we help, what we do, and when we cannot help. The third one saves you a meeting."),
        script_block("0:40", "3.1 教管理者怎么带人", "3.1 Teaching managers to lead",
                     "第一件，教管理者带人。就三样：怎么给反馈、怎么定目标、怎么面试。再加半天，讲我们公司做事的标准，让新人知道这里怎么办事。"
                     "什么时候用：人不多，但总在走人；招人招不上来；面试全靠老板凭感觉。"
                     "我们不做什么：不替你评绩效等级，不替你劝退谁，也不发资格证书。",
                     "Three skills — feedback, goals, interviews — plus half a day on how we work. Use it when people keep leaving or hiring stalls. We do not grade staff, do not advise dismissals, and issue no certificates."),
        script_block("1:30", "3.2 给老师一套统一的上课办法", "3.2 One teaching standard",
                     "第二件，给老师一套统一的上课办法。我们写三样东西：一节课分几层、怎么算上得好、上课该说什么话。"
                     "什么时候用：有一批老师，各上各的，家长开始比较；或者集团要统一标准，还要能培训自己的讲师。"
                     "这里有一条硬线：我们不站讲台。上课要办学许可，我们没有；所以框架、教研、培训老师我们做，真进课堂上课，转给有证的伙伴，合同签在他们名下。",
                     "We write the framework, the rubric and the classroom language. Hard line: we do not teach. Classroom delivery needs a school licence we do not hold, so it goes to a licensed partner under their contract."),
    ])
    inner = f'''<div class="pad">
  {head("01", "SPEECH · 口播稿 ① 0:00–2:20", "Opening, 3.1 and 3.2", "开场、3.1、3.2", cn_block=True)}
  <p class="cn" style="font-size:8.6pt">下面三页是照着念的稿子，方括号是时间码。英文一行是给同传或双语场合的提示，不是逐句译稿。</p>
  <p class="en">Three pages to read aloud; the time codes are your pacing. The English line is a cue for interpretation, not a word-for-word script.</p>
  {blocks}
</div>'''
    return page(inner, num=3, total=TOTAL, footer_text=FOOT)


# ── 04 口播稿② 3.3 + 3.4 + 3.5 ────────────────────────────────────────────
def script_two() -> str:
    blocks = "".join([
        script_block("2:20", "3.3 匿名问真话，再定三件事", "3.3 Ask anonymously, then fix three things",
                     "第三件，替你把真话问出来。匿名问卷加小范围访谈，找出最该改的三件事，写成领导要做的动作，做完发一个牌子。"
                     "什么时候用：你怀疑人心散了，但拿不出证据；或者总部要数据、客户验厂要问。"
                     "怎么保证是真话：问卷不记工号；少于八个人的组不单独出报告；访谈我们主持，HR 不在场；数据九十天后销毁。"
                     "我们不做什么：不替你取证打官司，不查某个人的错，不给员工排名。那个牌子是我们的认可，不是政府认证。",
                     "Anonymous survey plus small interviews, three actions, then a badge. We protect the truth: no employee numbers, no groups under eight, HR out of the room, data destroyed after 90 days. Not litigation evidence, not a misconduct investigation, not a ranking."),
        script_block("3:40", "3.4 把话讲短", "3.4 Make it short",
                     "第四件，把话讲短。一个主张、三根支柱、九条证据；二十页以内、十八分钟；再练两遍，录像回看。"
                     "什么时候用：要路演、要对外发布、要见海外客户，或者上次答问被剪成短视频。"
                     "我们不做什么：不帮你把数字做好看，也不替你定对外口径——那是法务和投资者关系的事。",
                     "One claim, three pillars, nine proofs; twenty pages, eighteen minutes, two recorded rehearsals. Not spin, and not disclosure wording — that belongs to legal and IR."),
        script_block("4:20", "3.5 活交上来，两个队各做一版", "3.5 Two teams, you pick",
                     "第五件，按月订阅。你把活交上来，我们拆成任务，两个队各做一版，我们审，你挑。"
                     "什么时候用：有活，但为这点活招三个人不划算；或者活是一阵一阵的。"
                     "我们不做什么：不接要资质的事——法律、审计、医疗、学分；也不上传你的客户名单和机密。",
                     "A monthly subscription: you submit work, we scope it, two blind teams each deliver, we audit, you pick. Not for licensed work — legal, audit, medical, academic credit — and no client data is uploaded."),
    ])
    inner = f'''<div class="pad">
  {head("02", "SPEECH · 口播稿 ② 2:20–5:00", "3.3, 3.4 and 3.5", "3.3、3.4、3.5", cn_block=True)}
  <p class="cn" style="font-size:8.6pt">每一项都按同一个顺序说：是什么、什么时候用、我们不做什么。第三句别省，客户最记得住的就是它。</p>
  <p class="en">Same order every time: what it is, when to use it, what we will not do. Never drop the third — it is the line people repeat.</p>
  {blocks}

  <div class="card" style="border-left:1mm solid #C8963E">
    <h3>Five in one breath · 一口气记下五项<span class="cn">上台前默念这三行</span></h3>
    <div style="font-size:9pt;line-height:1.9;color:#1B2A4A">
      3.1 教带人 · 3.2 给尺子 · 3.3 问真话 · 3.4 讲短 · 3.5 借人手
      <span style="display:block;font-size:7.4pt;color:#5B6779;line-height:1.55;margin-top:1.2mm">
        Teach them to lead · give teachers a ruler · ask the truth anonymously · make it short · borrow hands by the month. Five phrases, five services — say them before you walk in.</span>
    </div>
  </div>
</div>'''
    return page(inner, num=4, total=TOTAL, footer_text=FOOT)


# ── 05 口播稿③ 适用范围 + 怎么开始 ─────────────────────────────────────────
def script_three() -> str:
    inner = f'''<div class="pad">
  {head("03", "SPEECH · 口播稿 ③ 5:00–6:30", "Where It Applies — The Useful Part", "适用范围——最有用的部分", cn_block=True)}
  <p class="cn" style="font-size:9pt">这一段是全篇最该慢慢讲的地方。四种情况找我们，四种情况别找我们，一句话讲完怎么开始。</p>
  <p class="en">Slow down here. Four situations to call us, four to save your time, then one sentence on how to start.</p>

  {script_block("5:00", "四种情况，找我们", "Four reasons to call us",
                "第一种：有人，但不会带。第二种：有标准，但落不下去。第三种：有活，但招人不划算。"
                "第四种：要对外讲话，讲不清。这四种我们做过，也验收得出来。",
                "People who cannot lead; standards that never land; work that cannot justify a hire; a message that will not come out straight.")}

  {script_block("5:40", "四种情况，别找我们", "Four reasons not to",
                "第一种：想让我们替你担法律责任。第二种：要证书、要资质、要学分。第三种：要我们把数字做得好看。"
                "第四种：只想买一节课听听。这四种我们做不了，硬做对您没好处。",
                "Legal cover; certificates and licences; better-looking numbers; a single workshop to try us out. We cannot do these, and pretending would cost you more.")}

  <div class="card" style="margin:0 0 3mm">
    <h3>How it starts · 怎么开始<span class="cn">五步，不用一次决定</span></h3>
    {table(
        [("Step", "步骤"), ("What you get", "你会拿到"), ("How long", "多久")],
        [[("01", ""), ("30-minute call — what triggered it, which service", "30 分钟谈一次：什么触发的、选哪一项"), ("30 min", "半小时")],
         [("02", ""), ("One-page scope and a written price band", "一页范围 + 书面价格带"), ("2 days", "两个工作日")],
         [("03", ""), ("One module or one task batch, paid, as a pilot", "先做一个模块或一批任务，付费试做"), ("2–4 weeks", "两到四周")],
         [("04", ""), ("Quarterly contract if the pilot holds", "试做站得住，再签季度合同"), ("3–6 months", "3–6 个月")],
         [("05", ""), ("Re-test with the same measure", "三个月后用同一把尺子复测"), ("90 days", "90 天")]],
        widths=["10%", "62%", "28%"], num_cols=(0, 2),
    )}
  </div>

  <div class="note blue">
    <div class="t">Closing line · 收尾一句</div>
    <div class="en">We are not selling a course. We are selling a result you can check — and when it is done, you can carry it on without us.</div>
    <div class="cn">我们卖的不是课，是一件能验收的结果；做完之后，您自己接得下去。</div>
  </div>
</div>'''
    return page(inner, num=5, total=TOTAL, footer_text=FOOT)


# ── 06 被问到怎么答 ────────────────────────────────────────────────────────
def qa() -> str:
    qs = [
        ("你们和培训机构有什么不同？", "Different from a training company?",
         "培训机构卖学时和证书，我们卖方法和验收线。做完您手里有能用的东西，不是一张纸。",
         "They sell hours and certificates; we sell a method and an acceptance line. You end up with something usable, not a piece of paper."),
        ("一定要签一年吗？", "Do we have to sign for a year?",
         "不用。三到六个月起，先做一个模块试。试做不满意，就停在那儿最便宜。",
         "No. Three to six months, and start with one paid module. Stopping after the pilot is the cheapest outcome."),
        ("大概多少钱？", "What does it cost?",
         "按价表条目报区间：一线城市按月费区间，单次项目上浮两到三成，同一类三项以上有折扣。区间不是报价，谈完范围才出价。",
         "A band, not a quote: Tier 1 monthly bands, plus 20–30% for a single project, minus 10–15% for three or more from one category."),
        ("我们公司小，能用吗？", "We are small — does this fit?",
         "能。四十人的公司做过：只买一个模块，八个人上两天课。小公司的好处是决策快，一周就能定。",
         "Yes. A 40-person company bought one module for eight managers. Small firms decide in a week."),
        ("员工的真话，会不会被认出来？", "Could staff be identified?",
         "不会。问卷不记工号，少于八个人不单独出报告，访谈 HR 不在场，数据九十天销毁。",
         "No employee numbers, no group under eight, HR outside the room, data destroyed after 90 days."),
        ("你们能直接上课吗？", "Can you teach in our classroom?",
         "不能，上课要办学许可。我们写框架、做教研、培训老师；真上课转给有证的伙伴。",
         "Not the classroom — that needs a school licence. We write the framework, coach teachers, and refer delivery to a licensed partner."),
    ]
    body = ""
    for i, (q_cn, q_en, a_cn, a_en) in enumerate(qs, 1):
        body += (
            f'<div style="padding:3.2mm 0;border-bottom:.22mm solid #DCE3EC">'
            f'<div style="display:flex;gap:2.4mm;align-items:baseline">'
            f'<span style="font-size:7.6pt;font-weight:700;color:#1E5FA8">Q{i}</span>'
            f'<span style="font-size:9.2pt;font-weight:700;color:#1B2A4A">{esc(q_cn)}</span>'
            f'<span style="font-size:6.9pt;color:#8A94A3">{esc(q_en)}</span></div>'
            f'<p class="cn" style="margin:1.2mm 0 0 6.6mm;font-size:9pt;line-height:1.75">{esc(a_cn)}</p>'
            f'<p class="en" style="margin:.8mm 0 0 6.6mm;font-size:7.1pt;line-height:1.5">{esc(a_en)}</p>'
            f'</div>'
        )
    inner = f'''<div class="pad">
  {head("04", "Q&amp;A · 被问到怎么答", "Six Questions, Short Answers", "六个问题，短答", cn_block=True)}
  <p class="cn" style="font-size:9pt">下面六个问题，基本覆盖第一次会谈里客户会问的全部。答完不要再补充，补充会把简单的答案讲复杂。</p>
  <p class="en">Six answers cover the first meeting. Stop after the answer — adding more makes a simple answer complicated.</p>
  {body}

  <div class="note" style="margin-top:3.4mm">
    <div class="t">被问住的时候 · When you do not know</div>
    <div class="en">Say: "I will confirm that and come back tomorrow." Do not improvise a number — one invented figure costs more than one day of waiting.</div>
    <div class="cn">就说这一句：「这个我回去确认，明天回您。」现场不要临时编数字——编一个数，比等一天贵得多。</div>
  </div>
</div>'''
    return page(inner, num=6, total=TOTAL, footer_text=FOOT)


PAGES = [cover, at_a_glance, script_one, script_two, script_three, qa]
