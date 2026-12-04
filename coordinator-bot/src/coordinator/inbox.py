"""总组长收件箱。

为什么需要它：飞书里「机器人 @ 机器人」的消息不会被另一个机器人会话收到，
派给总组长（飞书 CLI）的任务如果只发群消息，就等于扔进了黑洞。这里落成文件，
CLI 会话每次开工先读一遍，才谈得上「持续跟进」。

目录结构：
    <inbox>/<task_id>.json   任务本体（含验收口径、来源、截止）
    <inbox>/INDEX.md         人可读的待办索引
    <inbox>/done/            已处理归档
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from .models import Task


def inbox_dir(value: str) -> Path:
    path = Path(os.path.expanduser(value))
    (path / "done").mkdir(parents=True, exist_ok=True)
    return path


def deliver(value: str, task: Task, source: str = "") -> Path:
    """把任务写进收件箱，返回文件路径。同 id 覆盖，重复派发不会堆一堆。"""

    root = inbox_dir(value)
    payload: Dict[str, Any] = {
        "task_id": task.id,
        "title": task.title,
        "detail": task.detail,
        "acceptance": task.acceptance,
        "priority": task.priority,
        "est_hours": task.est_hours,
        "due": task.due,
        "assignee": task.assignee,
        "approval_id": task.approval_id,
        "source": source or task.source,
        "delivered_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "how_to_report": {
            "ack": f"在群里发 /ack {task.id}",
            "done": f"在群里发 /done {task.id}",
            "block": f"在群里发 /block {task.id} <原因>",
        },
    }
    path = root / f"{task.id}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_index(root)
    return path


def pending(value: str) -> List[Dict[str, Any]]:
    root = inbox_dir(value)
    items = []
    for path in sorted(root.glob("*.json")):
        try:
            items.append(json.loads(path.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            continue
    return items


def complete(value: str, task_id: str) -> bool:
    root = inbox_dir(value)
    path = root / f"{task_id}.json"
    if not path.exists():
        return False
    path.rename(root / "done" / path.name)
    _write_index(root)
    return True


def _write_index(root: Path) -> None:
    items = pending(str(root))
    lines = ["# 总组长收件箱", ""]
    if not items:
        lines.append("（空）")
    for item in items:
        lines.append(
            f"- [ ] **{item['task_id']}** {item['title']}　"
            f"（{item.get('priority', 'P2')}，截止 {item.get('due') or '未定'}）"
        )
        if item.get("acceptance"):
            lines.append(f"  - 验收：{item['acceptance']}")
    (root / "INDEX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
