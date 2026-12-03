#!/usr/bin/env python3
"""三平台回测：小红书 / 抖音 / 百度贴吧 的运行情况 + 回复质量。

    python3 scripts/backtest_all.py               # 全部平台
    python3 scripts/backtest_all.py --platform tieba
    python3 scripts/backtest_all.py --json data/backtest_all.json

口径：
  · 运行情况 —— 进程是否活着、每个平台库里今天收/发了多少条、最近一条是什么时候；
  · 回复质量 —— 把库里客户说过的话按会话顺序喂回引擎（关掉 LLM，只看规则+知识库），
    统计命中来源、兜底率、长度、重复提问（拿同一套 slots/stage 判）；
  · 只读：不发送、不写业务表、不改任何线上数据。

为什么关掉 LLM：回测要的是「话术覆盖」，LLM 兜底会把没覆盖的地方盖住，看不出缺口；
线上真实回复来源另用 alerts.log 的 [reply] 行统计。
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import sqlite3
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from xhs import config as cfgmod  # noqa: E402
from xhs import slots  # noqa: E402
from xhs.intent import IntentEngine, KnowledgeBase  # noqa: E402
from xhs.stage import Stage, detect  # noqa: E402

PLATFORMS = {
    "xiaohongshu": ("data/xhs.db", "小红书"),
    "douyin": ("data/douyin.db", "抖音"),
    "tieba": ("data/tieba.db", "百度贴吧"),
}


def _convs(db_path: Path) -> dict[str, list[dict]]:
    if not db_path.exists():
        return {}
    c = sqlite3.connect(str(db_path))
    c.row_factory = sqlite3.Row
    rows = [dict(r) for r in c.execute(
        "SELECT conv_id, direction, content, created_at, handled"
        " FROM messages ORDER BY conv_id, created_at")]
    c.close()
    out: dict[str, list[dict]] = {}
    for r in rows:
        out.setdefault(r["conv_id"], []).append(r)
    return out


def _today_prefix() -> str:
    return time.strftime("%Y-%m-%d")


async def _replay(platform: str, convs: dict, cfg: dict, kb: KnowledgeBase) -> dict:
    eng = IntentEngine(kb, cfg, platform, "dm")
    sources: Counter = Counter()
    lengths: list[int] = []
    dup_hits = 0
    fallback_samples: list[str] = []
    conv_count = 0
    msg_count = 0
    for cid, msgs in convs.items():
        if not any(m["direction"] == "in" for m in msgs):
            continue
        conv_count += 1
        ctx: list[dict] = []
        st = Stage("new")
        for m in msgs:
            if m["direction"] == "out":
                ctx.append({"direction": "out", "content": m["content"]})
                continue
            msg_count += 1
            known = slots.extract(ctx[-8:])
            st.advance_to(detect(known, st.name))
            try:
                reply = await eng.reply_for(
                    m["content"], ctx[-8:], "bot",
                    my_recent=[x["content"] for x in ctx if x["direction"] == "out"][-6:],
                    known=known, stage=st)
            except Exception as e:
                sources["error"] += 1
                continue
            sources[reply.source] += 1
            if reply.text:
                lengths.append(len(reply.text))
                if slots.duplicate_question(reply.text, known):
                    dup_hits += 1
            if reply.source == "fallback" and len(fallback_samples) < 5:
                fallback_samples.append(m["content"][:40])
            ctx.append({"direction": "in", "content": m["content"]})
    total = sum(sources.values()) or 1
    return {
        "convs": conv_count,
        "messages": msg_count,
        "sources": dict(sources),
        "fallback_rate": round(sources.get("fallback", 0) / total, 3),
        "dup_rate": round(dup_hits / max(len(lengths), 1), 3),
        "avg_len": round(sum(lengths) / max(len(lengths), 1), 1),
        "fallback_samples": fallback_samples,
    }


def _runtime(db_path: Path) -> dict:
    if not db_path.exists():
        return {"exists": False}
    c = sqlite3.connect(str(db_path))
    c.row_factory = sqlite3.Row
    today = _today_prefix()
    def one(q, *a):
        r = c.execute(q, a).fetchone()
        return (r[0] if r else 0) or 0
    stats = {
        "exists": True,
        "convs": one("SELECT COUNT(*) FROM conversations"),
        "in_total": one("SELECT COUNT(*) FROM messages WHERE direction='in'"),
        "out_total": one("SELECT COUNT(*) FROM messages WHERE direction='out'"),
        "in_today": one("SELECT COUNT(*) FROM messages WHERE direction='in' AND date(created_at,'unixepoch','+8 hours')=?", today),
        "out_today": one("SELECT COUNT(*) FROM messages WHERE direction='out' AND date(created_at,'unixepoch','+8 hours')=?", today),
        "last_in_ts": one("SELECT MAX(created_at) FROM messages WHERE direction='in'"),
        "last_out_ts": one("SELECT MAX(created_at) FROM messages WHERE direction='out'"),
    }
    c.close()
    for k in ("last_in_ts", "last_out_ts"):
        ts = stats.get(k) or 0
        stats[k.replace("_ts", "_at")] = (time.strftime("%m-%d %H:%M", time.localtime(ts))
                                          if ts else "-")
    return stats


def _alerts_sources() -> Counter:
    p = ROOT / "data" / "alerts.log"
    c: Counter = Counter()
    if not p.exists():
        return c
    for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
        m = re.search(r"\[reply\].*src=(\w+)", line)
        if m:
            c[m.group(1)] += 1
    return c


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--platform", default="", help="只回测一个平台")
    ap.add_argument("--json", default="data/backtest_all.json")
    ap.add_argument("--config", default="config.yaml")
    a = ap.parse_args()

    cfg = cfgmod.load(a.config)
    cfg["llm"]["enabled"] = False           # 只看话术覆盖，别让 LLM 盖住缺口
    kb = KnowledgeBase(str(ROOT / "data" / "kb.yaml"))

    names = [a.platform] if a.platform else list(PLATFORMS)
    report: dict = {"generated_at": time.strftime("%F %T"),
                    "alerts_sources": dict(_alerts_sources()), "platforms": {}}

    for name in names:
        rel, label = PLATFORMS[name]
        db = ROOT / rel
        convs = _convs(db)
        quality = asyncio.get_event_loop().run_until_complete(
            _replay(name, convs, cfg, kb)) if convs else {
                "convs": 0, "messages": 0, "sources": {}, "fallback_rate": 0,
                "dup_rate": 0, "avg_len": 0, "fallback_samples": []}
        report["platforms"][name] = {
            "label": label,
            "runtime": _runtime(db),
            "quality": quality,
        }
        q = quality
        rt = report["platforms"][name]["runtime"]
        print(f"\n=== {label} ({name}) ===")
        print(f"  会话 {q['convs']} · 回放消息 {q['messages']} 条 · 平均长度 {q['avg_len']} 字")
        print(f"  来源 {q['sources']} · 兜底率 {q['fallback_rate']:.1%} · 重复提问 {q['dup_rate']:.1%}")
        print(f"  今天 收 {rt.get('in_today', 0)} / 发 {rt.get('out_today', 0)} · 最近一条 {rt.get('last_out_at', '-')}")
        if q["fallback_samples"]:
            print(f"  兜底样例：{' | '.join(q['fallback_samples'][:3])}")

    out = ROOT / a.json
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n已写入 {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
