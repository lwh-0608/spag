#!/usr/bin/env python3
"""总组长收件箱：列待办 / 看单条 / 归档。

派给总组长的任务不会靠在群里 @ 他送达（机器人之间收不到），
而是落成文件；CLI 会话每次开工先跑这个。

    python3 scripts/inbox.py list
    python3 scripts/inbox.py show T-1203-57
    python3 scripts/inbox.py done T-1203-57
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from coordinator import inbox  # noqa: E402


def default_dir() -> str:
    return os.environ.get("COORDINATOR_INBOX", "~/.coordinator-bot/inbox")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["list", "show", "done"])
    parser.add_argument("task_id", nargs="?")
    parser.add_argument("--dir", default=default_dir())
    args = parser.parse_args()

    if args.action == "list":
        items = inbox.pending(args.dir)
        if not items:
            print("收件箱为空。")
            return 0
        for item in items:
            print(
                f"{item['task_id']}  {item.get('priority', 'P2')}  "
                f"截止 {item.get('due') or '未定'}  {item['title']}"
            )
        return 0

    if not args.task_id:
        print("需要任务号", file=sys.stderr)
        return 2

    if args.action == "show":
        path = Path(os.path.expanduser(args.dir)) / f"{args.task_id}.json"
        if not path.exists():
            print(f"收件箱里没有 {args.task_id}", file=sys.stderr)
            return 1
        print(path.read_text(encoding="utf-8"))
        return 0

    ok = inbox.complete(args.dir, args.task_id)
    print("已归档" if ok else "没找到该任务")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
