"""核心数据结构：任务、计划、授权。

所有落库对象的 `to_row()` / `from_row()` 都在这里，store 只负责 SQL，
不掺业务字段名，避免两边漂移。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

TASK_KINDS = ("plan", "execute", "review", "report", "decision", "external")
PRIORITIES = ("P0", "P1", "P2", "P3")

STATUS_QUEUED = "queued"
STATUS_AWAITING = "awaiting_owner"
STATUS_DISPATCHED = "dispatched"
STATUS_ACKED = "acked"
STATUS_DONE = "done"
STATUS_REJECTED = "rejected"
STATUS_EXPIRED = "expired"
STATUS_BLOCKED = "blocked"
STATUS_ARCHIVED = "archived"

OPEN_STATUSES = (STATUS_QUEUED, STATUS_AWAITING, STATUS_DISPATCHED, STATUS_ACKED, STATUS_BLOCKED)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds") if dt else None


def parse_iso(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    dt = datetime.fromisoformat(value)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


@dataclass
class Task:
    id: str
    title: str
    assignee: str
    kind: str = "execute"
    detail: str = ""
    priority: str = "P2"
    est_hours: float = 1.0
    due: Optional[str] = None
    status: str = STATUS_QUEUED
    acceptance: str = ""
    requires_approval: bool = False
    approval_reasons: List[str] = field(default_factory=list)
    approval_id: Optional[str] = None
    source: str = ""
    cycle_id: str = ""
    created_at: str = field(default_factory=lambda: iso(now_utc()) or "")
    updated_at: str = field(default_factory=lambda: iso(now_utc()) or "")

    # ---- 序列化 ----

    def to_row(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "detail": self.detail,
            "assignee": self.assignee,
            "kind": self.kind,
            "priority": self.priority,
            "est_hours": self.est_hours,
            "due": self.due,
            "status": self.status,
            "acceptance": self.acceptance,
            "requires_approval": 1 if self.requires_approval else 0,
            "approval_reasons": json.dumps(self.approval_reasons, ensure_ascii=False),
            "approval_id": self.approval_id,
            "source": self.source,
            "cycle_id": self.cycle_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "Task":
        data = dict(row)
        data["requires_approval"] = bool(data.get("requires_approval"))
        data["approval_reasons"] = json.loads(data.get("approval_reasons") or "[]")
        return cls(**data)

    def touch(self, at: Optional[datetime] = None) -> None:
        self.updated_at = iso(at or now_utc()) or self.updated_at

    def brief(self) -> str:
        return f"{self.id} {self.title} → {self.assignee}（{self.priority}/{self.est_hours}h）"


@dataclass
class PlanDraft:
    """planner 的原始产出，尚未落库。"""

    goal: str
    tasks: List[Dict[str, Any]] = field(default_factory=list)
    notes: str = ""
    planner: str = "rule"
    warnings: List[str] = field(default_factory=list)


@dataclass
class PlanResult:
    cycle_id: str
    goal: str
    tasks: List[Task]
    needs_owner: List[Task]
    auto: List[Task]
    planner: str
    notes: str = ""
    warnings: List[str] = field(default_factory=list)

    def summary_line(self) -> str:
        return (
            f"计划 {self.cycle_id}：{len(self.tasks)} 项任务，"
            f"自动派发 {len(self.auto)} 项，待你授权 {len(self.needs_owner)} 项"
        )


@dataclass
class Approval:
    id: str
    cycle_id: str
    task_ids: List[str]
    status: str = "pending"  # pending | approved | rejected | expired
    card_message_id: str = ""
    chat_id: str = ""
    created_at: str = field(default_factory=lambda: iso(now_utc()) or "")
    decided_at: Optional[str] = None
    decided_by: str = ""
    note: str = ""

    def to_row(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "cycle_id": self.cycle_id,
            "task_ids": json.dumps(self.task_ids),
            "status": self.status,
            "card_message_id": self.card_message_id,
            "chat_id": self.chat_id,
            "created_at": self.created_at,
            "decided_at": self.decided_at,
            "decided_by": self.decided_by,
            "note": self.note,
        }

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "Approval":
        data = dict(row)
        data["task_ids"] = json.loads(data.get("task_ids") or "[]")
        return cls(**data)
