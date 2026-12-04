#!/usr/bin/env python3
"""把某天的发布物料回传到指定线程（补发 / 日常回传都走这条）。

    # 今天的物料 → 指定线程，并把该线程记为后续回传目标
    python scripts/echo_publish.py --thread om_xxx

    # 补发某一天，已发过的条目仍重发
    python scripts/echo_publish.py --date 2026-12-04 --thread om_xxx --force

    # 只预览，不发
    python scripts/echo_publish.py --thread om_xxx --dry-run

默认行为：
  · ``content/daily/<date>/manifest.json`` 不存在时先生成（--no-generate 关闭）
  · 传入 --thread 会把线程写进 data/thread_target.json，后续发布回执自动回到这里
  · 已回传过的条目跳过（--force 重发），避免线程里刷两遍
  · 任一条失败退出码 2，并把失败写进 data/echo_publish.log
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ROOT = Path(__file__).resolve().parents[1]
STATE_LOG = ROOT / "data" / "echo_publish.log"


def log(rec: dict) -> None:
    STATE_LOG.parent.mkdir(parents=True, exist_ok=True)
    rec = {"ts": time.time(), "at": time.strftime("%Y-%m-%d %H:%M:%S"), **rec}
    with STATE_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def load_manifest(date: str, path: str = "") -> dict | None:
    p = Path(path) if path else (ROOT / "content" / "daily" / date / "manifest.json")
    if not p.is_absolute():
        p = ROOT / p
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text("utf-8"))
    except ValueError:
        return None


def ensure_manifest(date: str, count: int = 1) -> dict:
    """当天物料缺失时补生成（海报 + 文案 + manifest）。"""
    today = time.strftime("%Y-%m-%d")
    if date != today:
        raise SystemExit(f"{date} 没有物料，且只能补生成当天（今天 {today}）")
    from scripts.daily_content import produce  # 延迟导入：会拉起 Playwright
    items = asyncio.run(produce(count))
    return {"date": date, "items": items}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=time.strftime("%Y-%m-%d"))
    ap.add_argument("--thread", default="", help="线程根消息 id（om_ 开头）")
    ap.add_argument("--no-remember", action="store_true",
                    help="只发这一次，不把线程记为后续回传目标")
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--manifest", default="",
                    help="指定物料清单（默认 content/daily/<date>/manifest.json）")
    ap.add_argument("--label", default="",
                    help="开篇标题，如「🆕 12-04 重做物料」")
    ap.add_argument("--count", type=int, default=1, help="缺物料时生成几条")
    ap.add_argument("--no-generate", action="store_true", help="缺少物料就报错")
    ap.add_argument("--force", action="store_true", help="已回传过的条目也重发")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--platforms", default="",
                    help="逗号分隔，默认 小红书,抖音,百度贴吧")
    args = ap.parse_args()

    from xhs import config as cfgmod
    from xhs.notify import Notifier
    from xhs.publish_echo import load_receipts, push_pack
    from xhs.thread_target import is_message_id, remember

    if args.thread and not is_message_id(args.thread):
        print(f"✗ --thread 需要 om_ 开头的消息 id，收到：{args.thread}")
        return 1

    cfg = cfgmod.load(args.config)
    notifier = Notifier(cfg)
    thread_id = args.thread
    if thread_id and not args.no_remember:
        st = remember(thread_id, note="echo_publish", root=ROOT)
        print(f"[echo] 回传目标已绑定：{st['message_id']}（后续发布回执默认回这里）")
    else:
        mid, source = notifier.thread_target()
        if mid:
            print(f"[echo] 回传目标：{mid}（来源 {source}）")

    manifest = load_manifest(args.date, args.manifest)
    if manifest is None:
        if args.no_generate:
            print(f"✗ {args.date} 没有物料：content/daily/{args.date}/manifest.json")
            return 1
        print(f"[echo] {args.date} 没有物料，先补生成 {args.count} 条")
        manifest = ensure_manifest(args.date, args.count)

    platforms = (tuple(x.strip() for x in args.platforms.split(",") if x.strip())
                 or ("小红书", "抖音", "百度贴吧"))
    receipts = load_receipts(args.date, ROOT)
    res = push_pack(notifier, manifest, receipts, args.date,
                    thread_id=thread_id, force=args.force,
                    platforms=platforms, root=ROOT, dry_run=args.dry_run,
                    label=args.label)

    print(json.dumps(res, ensure_ascii=False, indent=2))
    log({"date": args.date, "thread": res.get("thread"),
         "source": res.get("thread_source"), "ok": res.get("ok"),
         "sent": res.get("sent"), "skipped": res.get("skipped"),
         "failed": res.get("failed"), "dry_run": args.dry_run})

    if args.dry_run:
        return 0
    if not res.get("thread"):
        print("✗ 没有目标线程：加 --thread om_xxx（就是用户发消息的那条线程根消息）")
        return 1
    return 0 if res.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
