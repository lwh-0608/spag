"""进程入口。

    python -m coordinator.bot --config config.yaml          # 长连接常驻
    python -m coordinator.bot --config config.yaml --selfcheck
    python -m coordinator.bot --config config.yaml --demo   # 本地演练，不发任何消息

`--selfcheck` 是给「刚在开放平台建完应用」的那一刻用的：只读校验
App ID / Secret / 权限 / 机器人是否可用，不往任何群里发东西。
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import signal
import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict, Optional

from .config import Config, ConfigError, load_config
from .engine import Coordinator
from .planner import build_planner
from .scheduler import Scheduler
from .store import Store
from .transport import DryRunTransport

log = logging.getLogger("coordinator")

API = "https://open.feishu.cn/open-apis"


def _ensure_ca_bundle() -> None:
    """macOS 上 framework Python 自带的 cert.pem 常常缺根证书（企业代理/自签根）。

    表现是 `[SSL: CERTIFICATE_VERIFY_FAILED] self-signed certificate in chain`，
    而 curl 一切正常。系统 bundled 的 /etc/ssl/cert.pem 包含这些根，把它指给
    OpenSSL（urllib、requests、websockets 都认这个变量）即可。
    """

    if os.environ.get("SSL_CERT_FILE"):
        return
    for candidate in ("/etc/ssl/cert.pem", "/opt/homebrew/etc/openssl@3/cert.pem"):
        if Path(candidate).is_file():
            os.environ["SSL_CERT_FILE"] = candidate
            log.info("使用系统 CA 包：%s", candidate)
            return


def _post_json(url: str, payload: Dict[str, Any], token: str = "") -> Dict[str, Any]:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST"
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _get_json(url: str, token: str) -> Dict[str, Any]:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def selfcheck(cfg: Config) -> int:
    """只读自检：token → 机器人信息 → 每个配置群是否可见。"""

    print(f"应用：{cfg.app_id or '[APP_ID]'}")
    try:
        token_resp = _post_json(
            f"{API}/auth/v3/tenant_access_token/internal",
            {"app_id": cfg.app_id, "app_secret": cfg.app_secret},
        )
    except Exception as exc:  # noqa: BLE001 - 自检要把原因打给人看
        print(f"✗ 取 tenant_access_token 失败：{exc}")
        return 2
    if token_resp.get("code") != 0:
        print(f"✗ 取 token 失败：code={token_resp.get('code')} msg={token_resp.get('msg')}")
        print("  常见原因：App ID/Secret 填错、应用未创建成功、密钥被重置。")
        return 2
    token = token_resp["tenant_access_token"]
    print("✓ tenant_access_token 正常")

    try:
        info = _get_json(f"{API}/bot/v3/info", token)
        if info.get("code") == 0:
            bot = info.get("bot", {})
            print(f"✓ 机器人：{bot.get('app_name')}（{bot.get('open_id')}）")
            print(f"  启用状态：{'已启用' if bot.get('activate_status') == 2 else bot.get('activate_status')}")
        else:
            print(f"✗ 读机器人信息失败：{info.get('code')} {info.get('msg')}（缺 im:chat 类权限？）")
    except Exception as exc:  # noqa: BLE001
        print(f"✗ 读机器人信息失败：{exc}")

    for chat_id in cfg.chats:
        try:
            data = _get_json(f"{API}/im/v1/chats/{chat_id}", token)
        except Exception as exc:  # noqa: BLE001
            print(f"✗ 群 {chat_id}：请求失败 {exc}")
            continue
        if data.get("code") == 0:
            print(f"✓ 群 {chat_id}：{data.get('data', {}).get('name', '')}")
        else:
            print(
                f"✗ 群 {chat_id}：code={data.get('code')} msg={data.get('msg')}"
                "（多半是机器人还没被拉进这个群，或缺 im:chat:readonly）"
            )
    print("自检完成。下一步：确认权限与事件订阅后启动 `python -m coordinator.bot`。")
    return 0


def build(cfg: Config, transport=None):
    store = Store(cfg.database)
    planner = build_planner(cfg)
    transport = transport or DryRunTransport()
    coordinator = Coordinator(cfg, store, transport, planner)
    return store, coordinator, transport


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="飞书协调机器人")
    parser.add_argument(
        "--config", default=os.environ.get("COORDINATOR_CONFIG", "config.yaml")
    )
    parser.add_argument("--selfcheck", action="store_true", help="只读检查凭证与权限")
    parser.add_argument("--demo", action="store_true", help="本地演练：不发真实消息")
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args(argv)

    _ensure_ca_bundle()
    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    try:
        cfg = load_config(args.config)
        cfg.validate()
    except ConfigError as exc:
        print(exc, file=sys.stderr)
        return 2

    if args.selfcheck:
        return selfcheck(cfg)

    store = Store(cfg.database)
    planner = build_planner(cfg)

    if args.demo:
        from .demo import demo_config, run_demo

        demo_cfg = demo_config()
        demo_cfg.llm = cfg.llm  # 演练可以用真实 LLM 配置，名册仍用演示名册
        planner = build_planner(demo_cfg)
        print("演练模式：使用演示名册与内存数据库，不连飞书、不发任何真实消息。")
        run_demo(demo_cfg, Store(":memory:"), planner)
        return 0

    from .transport_lark import LarkRuntime, LarkTransport

    transport = LarkTransport(cfg)
    coordinator = Coordinator(cfg, store, transport, planner)
    runtime = LarkRuntime(cfg, coordinator, transport)
    ws = runtime.build_ws_client()

    scheduler = Scheduler(cfg, coordinator)
    scheduler.start()

    def _shutdown(signum, _frame):
        log.info("收到信号 %s，退出", signum)
        scheduler.stop()
        store.close()
        sys.exit(0)

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    log.info("协调机器人启动：应用 %s，监听 %d 个群，planner=%s", cfg.app_id, len(cfg.chats), planner.name)
    ws.start()  # 阻塞：内部自动重连
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
