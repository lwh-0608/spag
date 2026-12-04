#!/usr/bin/env python3
"""演练脚本：不连飞书、不发任何真实消息，把一轮协调流程跑给你看。

    python3 scripts/simulate.py            # 规则 planner（离线）
    LLM_API_KEY=... python3 scripts/simulate.py --llm   # 用 config.yaml 里的 LLM

输出分两段：流程说明（机器人做了哪些判断）+ 它实际会发出的消息。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from coordinator.config import load_config  # noqa: E402
from coordinator.demo import demo_config, run_demo  # noqa: E402
from coordinator.planner import build_planner  # noqa: E402
from coordinator.store import Store  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(ROOT / "config.yaml"))
    parser.add_argument("--llm", action="store_true", help="使用 config.yaml 的 LLM 配置")
    args = parser.parse_args()

    cfg = demo_config()
    if args.llm:
        cfg = load_config(args.config)
        if not cfg.members and not cfg.bots:
            cfg = demo_config()

    planner = build_planner(cfg)
    print(f"planner = {planner.name}（{'规则' if planner.name == 'rule' else 'LLM'}）")
    transport = run_demo(cfg, Store(":memory:"), planner)
    print(f"\n共 {len(transport.sent)} 条出站消息；本次演练没有连飞书，也没有写入任何真实群。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
