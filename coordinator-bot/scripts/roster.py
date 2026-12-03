#!/usr/bin/env python3
"""列群里可驱动的机器人，并打印可直接粘进 config.yaml 的片段。

用途：往名册里加机器人时，open_id 要用**本应用**命名空间里的 bot_id
（同一个机器人在不同应用下的 id 不同），手工查很容易填错。

    python3 scripts/roster.py --chat oc_xxx
    python3 scripts/roster.py --chat oc_xxx --json

凭证读 deploy/coordinator-bot.env（COORDINATOR_APP_ID / COORDINATOR_APP_SECRET）。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = "https://open.feishu.cn/open-apis"


def _load_env() -> None:
    env_file = ROOT / "deploy" / "coordinator-bot.env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def _call(path: str, token: str = "", data: dict | None = None, method: str = "GET") -> dict:
    headers = {}
    body = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if data is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(data).encode()
    req = urllib.request.Request(API + path, body, headers, method=method)
    try:
        return json.loads(urllib.request.urlopen(req, timeout=15).read())
    except urllib.error.HTTPError as exc:
        return json.loads(exc.read().decode())


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--chat", required=True, help="群 chat_id（oc_ 开头）")
    parser.add_argument("--json", action="store_true", help="输出 JSON 而不是 YAML 片段")
    args = parser.parse_args()

    _load_env()
    app_id = os.environ.get("COORDINATOR_APP_ID", "")
    app_secret = os.environ.get("COORDINATOR_APP_SECRET", "")
    if not app_id or not app_secret:
        print("缺 COORDINATOR_APP_ID / COORDINATOR_APP_SECRET（见 deploy/coordinator-bot.env）", file=sys.stderr)
        return 2

    token_resp = _call(
        "/auth/v3/tenant_access_token/internal",
        data={"app_id": app_id, "app_secret": app_secret},
        method="POST",
    )
    if token_resp.get("code") != 0:
        print(f"取 token 失败：{token_resp.get('code')} {token_resp.get('msg')}", file=sys.stderr)
        return 2
    token = token_resp["tenant_access_token"]

    bots = _call(f"/im/v1/chats/{args.chat}/members/bots", token)
    users = _call(f"/im/v1/chats/{args.chat}/members?member_id_type=open_id&page_size=100", token)

    bot_rows = [
        {"key": "", "name": b.get("bot_name", ""), "open_id": b.get("bot_id", "")}
        for b in (bots.get("data") or {}).get("items") or []
    ]
    user_rows = [
        {"name": u.get("name", ""), "open_id": u.get("member_id", "")}
        for u in (users.get("data") or {}).get("items") or []
    ]

    if args.json:
        print(json.dumps({"bots": bot_rows, "users": user_rows}, ensure_ascii=False, indent=2))
        return 0

    print("# 群内机器人（可直接填进 config.yaml 的 bots:；key 用引号包住中文）")
    for b in bot_rows:
        print(f'  - key: "{b["name"] or "BOT_KEY"}"')
        print(f'    name: "{b["name"]}"')
        print(f"    open_id: {b['open_id']}")
        print('    role: "岗位名"   # 会出现在 /岗位 与任务消息里')
        print("    ack_mode: ack   # ack=要 /ack；ticket=工单回执；manual=只能人工转交")
        print("    capabilities: []   # 按它真正会做的事填，planner 靠这个分活")
    print("\n# 群内用户（members:）")
    for u in user_rows:
        print(f'  - key: "{u["name"]}"')
        print(f'    name: "{u["name"]}"')
        print(f"    open_id: {u['open_id']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
