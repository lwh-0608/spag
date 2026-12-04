"""发布回传的线程目标。

2026-12-04 的问题：回传目标写死在 ``notify.thread_message_id``，指向 12-03
的一条旧线程根消息。群里每开一个新线程说「把物料发回来」，回传仍然落到
那条旧线程，用户侧看到的就是「今天的发布物料没有传回本线程」。

解析顺序（第一个有效即用）：

1. 调用方显式传入（``--thread om_xxx``）
2. 环境变量 ``XHS_THREAD_MESSAGE_ID``
3. 状态文件 ``data/thread_target.json``（机器人收到线程内消息、或
   ``echo_publish.py --thread`` 时写入）
4. ``config.yaml`` 的 ``notify.thread_message_id``（兜底）

状态文件带 TTL（默认 24 小时，``notify.thread_ttl_hours`` 可调），过期就回落
到配置，避免永远往一条已经结束的线程里发。
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

ENV_VAR = "XHS_THREAD_MESSAGE_ID"
DEFAULT_STATE = "data/thread_target.json"
DEFAULT_TTL_HOURS = 24.0


def is_message_id(value: str | None) -> bool:
    """飞书消息 id：om_ 开头，长度足够；omt_ 是 thread id，不能直接用来回复。"""
    v = (value or "").strip()
    return v.startswith("om_") and len(v) >= 10


def state_path(root: str | Path = ".", name: str = DEFAULT_STATE) -> Path:
    p = Path(name)
    if not p.is_absolute():
        p = Path(root) / p
    return p


def remember(message_id: str, thread_id: str = "", *,
             note: str = "", root: str | Path = ".",
             name: str = DEFAULT_STATE) -> dict:
    """记住「回传目标线程」：message_id 必须是线程里的 om_ 根消息。"""
    if not is_message_id(message_id):
        raise ValueError(f"不是有效的飞书消息 id：{message_id!r}")
    p = state_path(root, name)
    p.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "message_id": message_id.strip(),
        "thread_id": (thread_id or "").strip(),
        "note": note,
        "ts": time.time(),
        "at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
    os.replace(tmp, p)
    return data


def load(root: str | Path = ".", name: str = DEFAULT_STATE) -> dict:
    p = state_path(root, name)
    try:
        return json.loads(p.read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def age_hours(state: dict) -> float:
    try:
        return max(0.0, (time.time() - float(state.get("ts") or 0)) / 3600.0)
    except (TypeError, ValueError):
        return 1e9


def resolve(cfg=None, explicit: str = "", *,
            root: str | Path = ".", name: str = DEFAULT_STATE,
            ttl_hours: float | None = None) -> tuple[str, str]:
    """返回 (message_id, 来源)。来源：cli / env / state / config / none。"""
    cfg = cfg or {}
    notify = {}
    try:
        notify = cfg.get("notify") or {}
    except AttributeError:
        notify = {}
    if ttl_hours is None:
        try:
            ttl_hours = float(notify.get("thread_ttl_hours", DEFAULT_TTL_HOURS))
        except (TypeError, ValueError):
            ttl_hours = DEFAULT_TTL_HOURS

    if is_message_id(explicit):
        return explicit.strip(), "cli"

    env = os.environ.get(ENV_VAR, "")
    if is_message_id(env):
        return env.strip(), "env"

    st = load(root, name)
    if is_message_id(st.get("message_id", "")):
        if ttl_hours <= 0 or age_hours(st) <= ttl_hours:
            return st["message_id"].strip(), "state"

    fallback = notify.get("thread_message_id", "")
    if is_message_id(fallback):
        return fallback.strip(), "config"
    return "", "none"
