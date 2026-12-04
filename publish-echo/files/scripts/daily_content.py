"""每日物料生成：海报 + 文案，推飞书，你手动发。

为什么不做自动发布：2026-12-03 平台警告明确点名「自动发布」，
这是风险最高、收益最低的动作。物料自动化，发布人工。

    python scripts/daily_content.py                 # 生成今天的一份
    python scripts/daily_content.py --count 2       # 生成两份
    python scripts/daily_content.py --watch         # 每天 09:30 自动生成并推送
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import yaml  # noqa: E402

from scripts._common import Ctx  # noqa: E402
from scripts.make_poster import PRESETS, build_html, render  # noqa: E402
from xhs.notify import Notifier  # noqa: E402

# 内容池：每天轮换一个角度，不重复
ANGLES = [
    {
        "hook": "英语讨论角",
        "big_en": "WHAT IS IT?",
        "title": "南沙英语讨论角｜18-22岁 免费",
        "sub": "不教语法，只让你开口",
        "points": ["每周一场，90 分钟", "限 15 人，人人说上话",
                   "18-22 岁都能来", "完全免费"],
        "body": [
            "这里不是补习班。不教语法，不留作业，也不承诺分数。",
            "一群人在一块儿，围绕旅行、学习、生活的话题真的开口说英语。",
            "每场限 15 人，所以每个人都轮得到说话。",
            "带场的是 Jon，十多年英语外教经验，我们自己人。",
        ],
        "cta": "想来的私信我，主页有联系方式",
        "topics": ["英语角", "广州南沙", "英语口语"],
        "up_label": "首期开放",
        "up_topics": ["限 15 个位置", "报满即止", "完全免费"],
    },
    {
        "hook": "为什么要办",
        "big_en": "WHY WE DO THIS",
        "title": "在南沙，找个能开口说英语的地方",
        "sub": "会做题和会说话，是两件事",
        "points": ["真实场景，不是考试", "有人带，不怕冷场",
                   "每周固定一场", "说错了也没人笑"],
        "body": [
            "很多人英语不差，就是没机会开口。",
            "背了十年单词，真到要说话的时候，脑子里一片空白。",
            "所以我们每周办一场讨论角，只做一件事：让你在真人面前把英语说出口。",
            "说错了有人接，卡住了可以用中文问。",
        ],
        "cta": "想试试的私信我",
        "topics": ["英语学习", "南沙", "口语练习"],
        "up_label": "你会遇到",
        "up_topics": ["没人打分", "不用准备", "来了就能说"],
    },
    {
        "hook": "18-22 岁",
        "big_en": "WHO IT'S FOR",
        "title": "大学生和刚毕业的，这场适合你",
        "sub": "在读书还是刚工作，都能来",
        "points": ["18-22 岁都可以", "在读或刚工作都行",
                   "每周一场 90 分钟", "限 15 人，免费"],
        "body": [
            "青少场现在是首期，还在招。",
            "如果你在读大学，或者刚毕业一两年，这个年龄正好。",
            "不用准备什么，人来就行。第一次来基本都会紧张，正常。",
        ],
        "cta": "私信我说下你大几，我帮你排",
        "topics": ["大学生", "英语角", "南沙"],
        "up_label": "首期开放",
        "up_topics": ["限 15 个位置", "报满即止", "完全免费"],
    },
    {
        "hook": "成人场第6期",
        "big_en": "EVERY THURSDAY",
        "title": "职场人练口语，每周四晚固定一场",
        "sub": "汇率、合同、客户关系，聊真的",
        "points": ["每周四 19:00-21:00", "已经办了 6 期",
                   "Jon 带场，外教十多年", "聊工作里的真场景"],
        "body": [
            "成人场已经办到第 6 期了。",
            "聊的不是课本话题，是汇率、合同、客户关系这些工作里真会遇到的事。",
            "每周四晚上 7 点到 9 点，固定时间。",
            "带场的 Jon 有十多年英语外教经验。",
        ],
        "cta": "想来的私信我，拉你进群",
        "audience": "adult",
        "topics": ["商务英语", "职场", "广州南沙"],
        "up_label": "往期聊过",
        "up_topics": ["谁因为汇率亏过钱", "已签的合同能不能改", "客户关系还是合同重要"],
    },
    {
        "hook": "第一次来",
        "big_en": "FIRST TIME?",
        "question": "会紧张吗？",
        "title": "第一次来英语角，紧张很正常",
        "sub": "先听也行，没人催你开口",
        "points": ["先听两轮再开口也行", "卡住可以直接说中文",
                   "每场 15 人，没人被落下", "全程免费，不用准备"],
        "body": [
            "第一次来的人，十个里有九个说自己紧张。",
            "这里不是课堂：不点名，不纠错，也没有标准答案。",
            "你可以先听，想说了再说；卡住了用中文问，没人会觉得奇怪。",
            "一场 90 分钟，15 个人，每个人都有机会把话说完整。",
        ],
        "cta": "想来的私信我，我拉你进本周这场",
        "topics": ["英语角", "广州南沙", "社恐友好"],
        "up_label": "第一次来",
        "up_topics": ["先听也行", "中文可以", "不用准备"],
    },
]


def recent_used(days: int = 7, root: str = "content/daily",
                exclude: str | Path | None = None) -> set[str]:
    """最近 days 天已经用过的标题 / 开场（2026-12-04：用户说「这是旧物料」）。"""
    used: set[str] = set()
    base = Path(root)
    if not base.exists():
        return used
    today = dt.date.today()
    skip = Path(exclude).resolve() if exclude else None
    for p in base.glob("*/manifest.json"):
        if skip and p.parent.resolve() == skip:
            continue
        try:
            m = json.loads(p.read_text("utf-8"))
        except (OSError, ValueError):
            continue
        try:
            d = dt.date.fromisoformat(m.get("date") or p.parent.name)
        except ValueError:
            continue
        if not (0 <= (today - d).days <= days):
            continue
        for it in m.get("items") or []:
            if it.get("title"):
                used.add(str(it["title"]).strip())
            if it.get("hook"):
                used.add(str(it["hook"]).strip())
    return used


# 全部角度最近都用过时，换一套说法，避免原样再发一遍
# 变体只是在原角度上换开场说法，不能引入原角度没有的事实。
# 2026-12-04 审批抓到：「再聊一次」写了"上次没聊完的话题"、"换一批人接着聊"，
# 但青年场是首期还没开过——这是凭空造出"上一场"，属于编造。
VARIANTS = [
    {"hook": "这周聊什么", "big_en": "THIS WEEK",
     "prefix": "本周｜", "sub": "话题每周换，人来就行",
     # 别写"已经准备好了"——基线里没有"话题已定"这条，属于承诺未落地的事
     "lead": "每周话题不一样，坐下来跟着聊就行。"},
    {"hook": "第一次来", "big_en": "FIRST TIME?",
     "prefix": "新手｜", "sub": "没人打分，说错也没人笑",
     "lead": "第一次来基本都会紧张，这很正常，没人会盯着你看。"},
    {"hook": "开口就行", "big_en": "JUST SPEAK",
     "prefix": "开口｜", "sub": "不用准备，来了就聊",
     "lead": "不用提前准备什么，坐下来跟着聊就行。"},
]


def variant_of(angle: dict, idx: int) -> dict:
    v = dict(angle)
    cfg = VARIANTS[idx % len(VARIANTS)]
    v["hook"] = cfg["hook"]
    v["big_en"] = cfg["big_en"]
    v["title"] = (cfg["prefix"] + angle["title"])[:20]
    v["sub"] = cfg["sub"]
    v["body"] = [cfg["lead"]] + list(angle["body"][1:])
    v["_variant"] = True
    return v


def pick_angles(count: int = 1, fresh: bool = True,
                days: int = 7, exclude: str | Path | None = None,
                audience: str = "youth") -> list[dict]:
    """优先选最近没用过的角度；不够时换说法；再不够才允许重复。

    exclude：本次输出目录（重做物料时不能把自己上一版算成「用过」）。
    """
    used = recent_used(days, exclude=exclude) if fresh else set()
    # 只从目标受众的角度里选。青年场在招募期时把成人场角度选出来是错的——
    # 以前靠 sort 排序，池子空了照样会选到 adult，排序不起作用。
    pool = [a for a in ANGLES
            if a.get("audience", "youth") == audience
            and a["title"][:20] not in used and a["hook"] not in used]
    picked = pool[:count]
    if len(picked) < count:
        # 用过的角度换说法，不换受众
        for i, a in enumerate(ANGLES):
            if len(picked) >= count:
                break
            if a.get("audience", "youth") != audience:
                continue
            if any(x is a for x in picked):
                continue
            v = variant_of(a, i)
            if v["title"] not in used:
                picked.append(v)
    if len(picked) < count:                      # 兜底：仍不够才重复原角度
        for a in ANGLES:
            if len(picked) >= count:
                break
            if a.get("audience", "youth") != audience:
                continue
            if any(x is a for x in picked):
                continue
            picked.append(a)
    return picked


# 文案结构：一句钩子 + 一行事实 + 一行地点 + 一句行动 + 话题。
# 2026-12-04 用户反馈「过于复杂，不方便阅读」——原来 201 字、5 段正文，
# 手机上要划三屏。核心信息其实只有四件事：是什么、多少钱、在哪、怎么来。
BODY_TEMPLATE = """{hook}

{fact}
📍 {addr}
{cta}

{topics}"""


def build_body(angle: dict, facts: dict | None = None) -> str:
    """拼正文。一句话说清是什么，其余全部压成一行事实。"""
    from pathlib import Path as _P
    try:
        import yaml as _y
        fp = _P("data/facts.yaml")
        f = (facts or (_y.safe_load(fp.read_text("utf-8")) if fp.exists() else {})) or {}
    except Exception:
        f = {}

    venue = (f.get("venue") or {})
    addrp = venue.get("address") or "广州南沙蕉门建滔广场 凯翔路1号401单元"
    cap = (f.get("capacity") or {}).get("limit") or 15
    age = (f.get("age") or {})
    core = age.get("young_core") or [18, 22]
    price = (f.get("pricing") or {}).get("current") or "免费"

    # 钩子取 body 的第一句：那是每个角度写来开场的话，
    # 后面的句子是展开说明，拿来做第一行会像没头没尾的补充
    hook = (angle.get("body") or ["一群人真的开口说英语"])[0]
    if len(hook) > 34:
        hook = hook.split("。")[0] + "。"

    # 只放硬信息。别再塞 sub —— 它常和钩子句重复（"不教语法"出现过两次）
    fact = f"{core[0]}-{core[1]} 岁｜限 {cap} 人｜{price}｜每周一场"

    return BODY_TEMPLATE.format(
        hook=hook.strip(),
        fact=fact,
        addr=addrp,
        cta=(angle.get("cta") or "想来的私信我").strip(),
        topics=" ".join(f"#{x}" for x in angle.get("topics", [])[:3]),
    )


def poster_cfg(angle: dict) -> dict:
    c = dict(PRESETS["young"])
    c["big"] = angle["hook"][:9]
    c["big_en"] = angle.get("big_en", "FREE ENGLISH")
    c["sub"] = angle["sub"]
    if angle.get("question"):
        c["question"] = angle["question"]
    c["col1"] = [("•", x) for x in angle["points"][:2]]
    c["col2"] = [("•", x) for x in angle["points"][2:]] or c["col2"]
    c["topics_label"] = angle.get("up_label", "首期开放")
    c["topics"] = angle.get("up_topics", ["限 15 个位置", "报满即止", "完全免费"])
    return c


async def produce(count: int = 1, outdir: str | Path | None = None,
                  fresh: bool = True) -> list[dict]:
    out = Path(outdir) if outdir else (
        Path("content/daily") / dt.date.today().isoformat())
    out.mkdir(parents=True, exist_ok=True)

    items = []
    for i, angle in enumerate(pick_angles(count, fresh=fresh, exclude=out)):
        title = angle["title"][:20]
        body = build_body(angle)
        img = out / f"poster-{i+1}.png"
        await render(build_html(poster_cfg(angle)), img)
        items.append({"title": title, "body": body, "image": str(img),
                      "topics": angle["topics"], "hook": angle["hook"],
                      "variant": bool(angle.get("_variant"))})
    (out / "manifest.json").write_text(
        json.dumps({"date": dt.date.today().isoformat(), "items": items,
                    "fresh": fresh}, ensure_ascii=False, indent=2), "utf-8")
    return items


def push(cfg: dict, items: list[dict], outdir: Path) -> None:
    """有飞书应用凭证就直发图片，没有就退回文字 + 路径。"""
    n = Notifier(cfg)
    fs = (cfg.get("notify", {}) or {}).get("feishu_app", {}) or {}
    app_id = fs.get("app_id", "")
    app_secret = fs.get("app_secret", "")
    chat_id = fs.get("chat_id", "") or (cfg.get("notify", {}) or {}).get("target_chat_id", "")

    if app_id and app_secret and chat_id:
        import asyncio
        from xhs.feishu_image import FeishuApp

        # 发到话题线程：用户要的是在「本线程」里看到物料，不是刷主群。
        # thread_message_id 是线程的根消息 id，飞书只认 reply_in_thread 这条路。
        # 线程目标要用解析器，不能直接读 config：
        # 群里每开一个新线程说"把物料发回来"，目标就该跟着变，
        # 写死 config 永远落在 12-03 那条旧线程上（这就是"没传回本线程"的根因）。
        from xhs.thread_target import resolve as _resolve_thread
        thread_root, _src = _resolve_thread(cfg)
        if thread_root:
            print(f"[content] 回传线程目标 = {thread_root}（来源 {_src}）")
        else:
            print("[content] 没有线程目标，发到群主区")

        async def send_all():
            app = FeishuApp(app_id, app_secret)
            for i, it in enumerate(items, 1):
                await app.upload_and_send(chat_id, it["image"], thread_root)
                text = n._format(f"【{i}】{it['title']}",
                                 it["body"].replace("\n\n", "\n"))
                if thread_root:
                    ok = await app.reply_text(thread_root, text)
                    if not ok:                      # 线程失败退回群，不能丢
                        n.send(f"【{i}】{it['title']}", it["body"].replace("\n\n", "\n"))
                else:
                    n.send(f"【{i}】{it['title']}", it["body"].replace("\n\n", "\n"))
                await asyncio.sleep(1)
        asyncio.run(send_all())
        tail = n._format(f"📦 {dt.date.today():%m-%d} 物料 {len(items)} 条已发，图片在上方",
                         "复制文案 + 保存图片，手动发布")
        if thread_root:
            import asyncio as _a
            from xhs.feishu_image import FeishuApp as _FA

            async def _tail():
                app = _FA(app_id, app_secret)
                if not await app.reply_text(thread_root, tail):
                    n.send(f"📦 {dt.date.today():%m-%d} 物料 {len(items)} 条已发",
                           "复制文案 + 保存图片，手动发布")
            _a.run(_tail())
        else:
            n.send(f"📦 {dt.date.today():%m-%d} 物料 {len(items)} 条已发，图片在上方",
                   "复制文案 + 保存图片，手动发布")
        return

    # 没凭证：文字 + 路径
    lines = []
    for i, it in enumerate(items, 1):
        lines.append(f"【{i}】{it['title']}")
        lines.append(it["body"].replace("\n\n", "\n"))
        lines.append(f"配图：{it['image']}")
        if i < len(items):
            lines.append("")
    lines.append("")
    lines.append("要直接看到图片，需要飞书应用凭证（见 config 的 notify.feishu_app）")
    n.send(f"📦 {dt.date.today():%m-%d} 今日物料（{len(items)} 条）", lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=1)
    ap.add_argument("--watch", action="store_true")
    ap.add_argument("--at", default="09:30")
    ap.add_argument("--out-dir", default="",
                    help="物料输出目录，默认 content/daily/<今天>")
    ap.add_argument("--no-fresh", action="store_true",
                    help="允许重复最近用过的选题（默认自动避开）")
    ap.add_argument("--no-push", action="store_true",
                    help="只生成不回传（配合 echo_publish 手动回传）")
    ap.add_argument("--config", default="config.yaml")
    args = ap.parse_args()

    from xhs import config as cfgmod
    cfg = cfgmod.load(args.config)

    def run_once():
        outdir = (Path(args.out_dir) if args.out_dir
                  else Path("content/daily") / dt.date.today().isoformat())
        items = asyncio.run(produce(args.count, outdir=outdir,
                                    fresh=not args.no_fresh))
        if args.no_push:
            print("[content] --no-push：只生成，不回传")
        else:
            push(cfg, items, outdir)
        print(f"[content] 生成 {len(items)} 条 → {outdir}")
        for it in items:
            print(f"  · {it['title']}  {it['image']}")

    if not args.watch:
        run_once()
        return 0

    hh, mm = (int(x) for x in args.at.split(":"))
    print(f"[content] 常驻，每天 {args.at} 生成并推飞书")
    while True:
        now = dt.datetime.now()
        target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if target <= now:
            target += dt.timedelta(days=1)
        wait = (target - now).total_seconds()
        print(f"[content] 下次 {target:%m-%d %H:%M}")
        time.sleep(min(wait, 3600))
        if abs((dt.datetime.now() - target).total_seconds()) < 90:
            try:
                run_once()
            except Exception as e:
                print(f"[content] 失败 {e!r}")


if __name__ == "__main__":
    raise SystemExit(main())
