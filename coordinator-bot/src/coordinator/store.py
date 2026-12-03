"""SQLite 持久化。

单文件库，WAL 开启：协调机器人是单进程长驻服务，但 launchd 重启、
本地手工调试会并发打开，WAL 让两者不互相卡死。

幂等：飞书事件可能重复投递（重连、超时重试），`claim_event` 用主键冲突
做去重，重复事件直接丢弃，避免同一条消息被规划两次。
"""

from __future__ import annotations

import sqlite3
import threading
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from . import models
from .models import Approval, Task

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    detail TEXT DEFAULT '',
    assignee TEXT NOT NULL,
    kind TEXT NOT NULL,
    priority TEXT NOT NULL,
    est_hours REAL NOT NULL,
    due TEXT,
    status TEXT NOT NULL,
    acceptance TEXT DEFAULT '',
    requires_approval INTEGER NOT NULL DEFAULT 0,
    approval_reasons TEXT DEFAULT '[]',
    approval_id TEXT,
    source TEXT DEFAULT '',
    cycle_id TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tasks_assignee_status ON tasks(assignee, status);
CREATE INDEX IF NOT EXISTS idx_tasks_cycle ON tasks(cycle_id);

CREATE TABLE IF NOT EXISTS approvals (
    id TEXT PRIMARY KEY,
    cycle_id TEXT NOT NULL,
    task_ids TEXT NOT NULL,
    status TEXT NOT NULL,
    card_message_id TEXT DEFAULT '',
    chat_id TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    decided_at TEXT,
    decided_by TEXT DEFAULT '',
    note TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS events (
    event_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cycles (
    id TEXT PRIMARY KEY,
    goal TEXT NOT NULL,
    planner TEXT NOT NULL,
    task_count INTEGER NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS meta (
    k TEXT PRIMARY KEY,
    v TEXT NOT NULL
);
"""


class Store:
    def __init__(self, path: str | Path):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA busy_timeout=5000")
            self._conn.executescript(SCHEMA)
            self._conn.commit()

    # ---- 生命周期 ----

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def __enter__(self) -> "Store":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # ---- 任务 ----

    def save_task(self, task: Task) -> None:
        row = task.to_row()
        cols = ", ".join(row)
        marks = ", ".join(f":{c}" for c in row)
        with self._lock:
            self._conn.execute(
                f"INSERT INTO tasks ({cols}) VALUES ({marks}) "
                f"ON CONFLICT(id) DO UPDATE SET "
                + ", ".join(f"{c}=excluded.{c}" for c in row if c != "id"),
                row,
            )
            self._conn.commit()

    def get_task(self, task_id: str) -> Optional[Task]:
        with self._lock:
            cur = self._conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
            row = cur.fetchone()
        return Task.from_row(dict(row)) if row else None

    def list_tasks(
        self,
        statuses: Optional[Iterable[str]] = None,
        assignee: Optional[str] = None,
        cycle_id: Optional[str] = None,
        limit: int = 200,
    ) -> List[Task]:
        sql = "SELECT * FROM tasks WHERE 1=1"
        args: List[object] = []
        if statuses:
            statuses = tuple(statuses)
            sql += f" AND status IN ({', '.join('?' for _ in statuses)})"
            args.extend(statuses)
        if assignee:
            sql += " AND assignee = ?"
            args.append(assignee)
        if cycle_id:
            sql += " AND cycle_id = ?"
            args.append(cycle_id)
        sql += " ORDER BY CASE priority WHEN 'P0' THEN 0 WHEN 'P1' THEN 1 " \
               "WHEN 'P2' THEN 2 ELSE 3 END, created_at LIMIT ?"
        args.append(limit)
        with self._lock:
            rows = self._conn.execute(sql, args).fetchall()
        return [Task.from_row(dict(r)) for r in rows]

    def set_status(self, task_id: str, status: str) -> Optional[Task]:
        task = self.get_task(task_id)
        if not task:
            return None
        task.status = status
        task.touch()
        self.save_task(task)
        return task

    def workload(self) -> Dict[str, Dict[str, float]]:
        """每个人的在手负载：任务数 + 预估小时，planner 用来做均衡。"""

        with self._lock:
            rows = self._conn.execute(
                "SELECT assignee, COUNT(*) AS n, COALESCE(SUM(est_hours),0) AS h "
                "FROM tasks WHERE status IN ({}) GROUP BY assignee".format(
                    ", ".join(f"'{s}'" for s in models.OPEN_STATUSES)
                )
            ).fetchall()
        return {r["assignee"]: {"count": float(r["n"]), "hours": float(r["h"])} for r in rows}

    # ---- 授权 ----

    def save_approval(self, approval: Approval) -> None:
        row = approval.to_row()
        cols = ", ".join(row)
        marks = ", ".join(f":{c}" for c in row)
        with self._lock:
            self._conn.execute(
                f"INSERT INTO approvals ({cols}) VALUES ({marks}) "
                f"ON CONFLICT(id) DO UPDATE SET "
                + ", ".join(f"{c}=excluded.{c}" for c in row if c != "id"),
                row,
            )
            self._conn.commit()

    def get_approval(self, approval_id: str) -> Optional[Approval]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM approvals WHERE id = ?", (approval_id,)
            ).fetchone()
        return Approval.from_row(dict(row)) if row else None

    def pending_approvals(self) -> List[Approval]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM approvals WHERE status = 'pending' ORDER BY created_at"
            ).fetchall()
        return [Approval.from_row(dict(r)) for r in rows]

    # ---- 事件幂等 ----

    def claim_event(self, event_id: str) -> bool:
        """首次见到返回 True；重复事件返回 False。"""

        with self._lock:
            try:
                self._conn.execute(
                    "INSERT INTO events (event_id, created_at) VALUES (?, ?)",
                    (event_id, models.iso(models.now_utc())),
                )
                self._conn.commit()
                return True
            except sqlite3.IntegrityError:
                return False

    # ---- 周期与计数器 ----

    def save_cycle(self, cycle_id: str, goal: str, planner: str, task_count: int) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO cycles (id, goal, planner, task_count, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (cycle_id, goal, planner, task_count, models.iso(models.now_utc())),
            )
            self._conn.commit()

    def cycle_goal(self, cycle_id: str) -> str:
        with self._lock:
            row = self._conn.execute(
                "SELECT goal FROM cycles WHERE id = ?", (cycle_id,)
            ).fetchone()
        return row["goal"] if row else ""

    def next_seq(self, date_key: str) -> int:
        with self._lock:
            row = self._conn.execute("SELECT v FROM meta WHERE k = ?", (f"seq:{date_key}",)).fetchone()
            nxt = int(row["v"]) + 1 if row else 1
            self._conn.execute(
                "INSERT OR REPLACE INTO meta (k, v) VALUES (?, ?)", (f"seq:{date_key}", str(nxt))
            )
            self._conn.commit()
        return nxt

    def set_meta(self, key: str, value: str) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO meta (k, v) VALUES (?, ?)", (key, value)
            )
            self._conn.commit()

    def get_meta(self, key: str, default: str = "") -> str:
        with self._lock:
            row = self._conn.execute("SELECT v FROM meta WHERE k = ?", (key,)).fetchone()
        return row["v"] if row else default
