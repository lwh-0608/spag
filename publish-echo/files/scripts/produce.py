#!/usr/bin/env python3
"""把一张投放表变成：海报 + 标题 + 正文 + 待发布清单。

python scripts/produce.py --week content/w2026-12-08.yaml            # 只生产，不发
python scripts/produce.py --week content/w2026-12-08.yaml --publish  # 生产并发布
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import yaml  # noqa: E402

from scripts._common import Ctx  # noqa: E402
from scripts.make_poster import PRESETS, build_html, render  # noqa: E402

MAX_TITLE = 20

# 2026-12-02 事故：图里出现 AI 生成的真人形象 → 被判 AI 内容下架。
# 纯排版海报没问题，问题是"假人"。
MARKETING_WORDS = ["手慢无", "限时", "最后一批", "抢购", "秒杀", "仅剩", "倒计时", "速冲"]
MANIFEST = Path("assets/manifest.yaml")


def load_manifest() -> dict[str, dict]:
    if not MANIFEST.exists():
        return {}
    data = yaml.safe_load(MANIFEST.read_text("utf-8")) or {}
    return {str(Path(i["path"])).lower(): i for i in (data.get("images") or [])}


def compliance_check(post: dict, image: str) -> list[str]:
    """返回风险提示列表。空列表 = 安全。"""
    warns = []
    reg = load_manifest()
    hit = reg.get(str(Path(image)).lower())
    if hit and hit.get("ai_human"):
        warns.append(f"首图含 AI 生成人像，禁止发布：{hit.get('note', '')}")
    body = " ".join([post.get("title", ""), post.get("hook", ""),
                     *[str(x) for x in (post.get("body_points") or [])]])
    mkt = [w for w in MARKETING_WORDS if w in body]
    if mkt:
        warns.append(f"文案含营销腔词：{'、'.join(mkt)}")
    return warns


def is_blocked(image: str) -> bool:
    """首图是否命中 AI 人像黑名单。"""
    hit = load_manifest().get(str(Path(image)).lower())
    return bool(hit and hit.get("ai_human"))


def clamp_title(t: str) -> str:
    t = (t or "").strip()
    return t if len(t) <= MAX_TITLE else t[:MAX_TITLE]


def build_body(post: dict, facts: dict) -> str:
    parts: list[str] = []

    hook = (post.get("hook") or "").strip()
    if hook:
        parts.append(hook)

    for p in post.get("body_points") or []:
        if p and p.strip():
            parts.append(p.strip())

    info = (
        f"📍 {facts.get('place', '')}\n"
        f"👥 {facts.get('age', '')}｜{facts.get('capacity', '')}｜{facts.get('price', '')}\n"
        f"🕐 {facts.get('time_note', '')}"
    )
    parts.append(info)

    cta = (post.get("cta") or "").strip()
    if cta:
        parts.append(cta)

    topics = " ".join(f"#{t}" for t in (post.get("topics") or []) if t)
    if topics:
        parts.append(topics)

    return "\n\n".join(parts)


def poster_config(post: dict, preset: str = "young") -> dict:
    """把投放表的字段映射到海报模板。"""
    c = dict(PRESETS[preset])
    hook = (post.get("hook") or "").strip()
    if hook:
        c["big"] = hook[:9]
    sub = (post.get("sub") or post.get("lead") or "").strip()
    if sub:
        c["sub"] = sub
    # 两栏分开配，避免"你能获得"和"谁适合来"被对半切重复
    if post.get("col1"):
        c["col1"] = [("•", x) for x in post["col1"]]
    if post.get("col2"):
        c["col2"] = [("•", x) for x in post["col2"]]
    # 海报上的"往期话题"用 up_topics；topics 是笔记话题标签，不上海报
    if post.get("up_topic_label"):
        c["topics_label"] = post["up_topic_label"]
    if post.get("up_topics"):
        c["topics"] = list(post["up_topics"])
    return c


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--week", required=True, help="投放表路径")
    ap.add_argument("--publish", action="store_true")
    ap.add_argument("--allow-poster-only", action="store_true",
                    help="允许含 AI 人像的图（有下架风险）")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--config", default="config.yaml")
    args = ap.parse_args()

    wk = yaml.safe_load(Path(args.week).read_text("utf-8")) or {}
    week = wk.get("week", "undated")
    facts = wk.get("facts", {}) or {}
    posts = wk.get("posts", []) or []
    if not posts:
        print("投放表里没有 posts")
        return 1

    outdir = Path("content/out") / week
    outdir.mkdir(parents=True, exist_ok=True)

    manifest = []
    for i, post in enumerate(posts, 1):
        title = clamp_title(post.get("title") or post.get("hook") or f"笔记{i}")
        body = build_body(post, facts)

        img = (post.get("image") or "").strip()
        if not img or post.get("type") == "poster":
            img_path = outdir / f"poster-{i}.png"
            await render(build_html(poster_config(post)), img_path)
            img = str(img_path)
        else:
            if not Path(img).exists():
                print(f"  ⚠ 图片不存在，改用生成海报：{img}")
                img_path = outdir / f"poster-{i}.png"
                await render(build_html(poster_config(post)), img_path)
                img = str(img_path)

        warns = compliance_check(post, img)
        if warns:
            print("  \n".join(f"  ⚠ {w}" for w in warns))

        manifest.append({"index": i, "title": title, "body": body, "image": img,
                         "topics": post.get("topics", []), "type": post.get("type", "poster")})

        print(f"\n=== 第 {i} 条 ===")
        print(f"标题（{len(title)}/{MAX_TITLE}）：{title}")
        print(f"配图：{img}")
        print(f"正文（{len(body)} 字）：")
        print("  " + body.replace("\n", "\n  "))

    (outdir / "manifest.json").write_text(
        json.dumps({"week": week, "posts": manifest}, ensure_ascii=False, indent=2), "utf-8"
    )
    print(f"\n清单已写入 {outdir/'manifest.json'}")

    if not args.publish:
        print("\n（未发布。确认无误后加 --publish 执行）")
        return 0

    from xhs.notify import Notifier  # noqa: E402
    from xhs.publisher import Note, RpaPublisher  # noqa: E402
    from xhs.publish_echo import append_receipt  # noqa: E402

    blocked = [m for m in manifest if is_blocked(m["image"])]
    if blocked and not args.allow_poster_only:
        print("\n✗ 以下配图含 AI 生成人像，2026-12-02 因此被下架过：")
        for b in blocked:
            print(f"  第 {b['index']} 条：{b['image']}")
        print("  换掉这些图，或加 --allow-poster-only 明知风险强发。")
        return 2

    async with Ctx(args.config) as ctx:
        pub = RpaPublisher(ctx.browser, ctx.store, ctx.cfg)
        for m in manifest:
            print(f"\n>>> 发布：{m['title']}")
            res = await pub.publish(Note(title=m["title"], desc=m["body"], images=[m["image"]]))
            print("   结果:", res)
            ok = bool(res.get("ok"))
            status = "已发布/待审核" if ok else "失败"
            url = res.get("url", "") if ok else ""
            reason = "" if ok else str(res.get("reason") or res.get("error") or "未知")
            # 回执落盘：以后补发物料时能带出「已发/链接/失败原因」，失败也有记录
            append_receipt("小红书", m["title"], status, url=url, error=reason)
            Notifier(ctx.cfg).event(
                "publish",
                title="已发布" if ok else "发布失败",
                **{"标题": m["title"], "状态": "审核中" if ok else reason},
            )
            # 同一份回执也回到当前线程：平台 / 标题 / 状态 / 链接，失败同样报
            Notifier(ctx.cfg).echo_event(
                "publish",
                title="已发布" if ok else "发布失败",
                **{"平台": "小红书", "标题": m["title"], "状态": status,
                   "链接": url, "原因": reason},
            )
            await asyncio.sleep(900)     # 间隔 15 分钟，防限流
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
