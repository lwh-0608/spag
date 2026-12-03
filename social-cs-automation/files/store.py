"""sqlite 状态层：消息去重、会话上下文、回复记录、发布台账。

客服机器人必须幂等 —— 重启后不能把同一句话回两遍。
"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    id          TEXT PRIMARY KEY,          -- 平台消息 id
    conv_id     TEXT NOT NULL,
    user_id     TEXT,
    direction   TEXT NOT NULL,             -- in | out
    content     TEXT,
    raw         TEXT,
    created_at  REAL NOT NULL,
    handled     INTEGER DEFAULT 0,
    UNIQUE(id)
);
CREATE INDEX IF NOT EXISTS idx_msg_conv ON messages(conv_id, created_at);
CREATE INDEX IF NOT EXISTS idx_msg_handled ON messages(handled, created_at);

CREATE TABLE IF NOT EXISTS conversations (
    conv_id      TEXT PRIMARY KEY,
    user_id      TEXT,
    nickname     TEXT,
    state        TEXT DEFAULT 'bot',       -- bot | human | muted
    turns        INTEGER DEFAULT 0,
    last_reply_at REAL,
    updated_at   REAL
);

CREATE TABLE IF NOT EXISTS notes (
    note_id     TEXT PRIMARY KEY,
    title       TEXT,
    publish_at  REAL,
    status      TEXT,
    payload     TEXT
);

CREATE TABLE IF NOT EXISTS leads (
    conv_id     TEXT PRIMARY KEY,
    lead_type   TEXT,
    score       INTEGER DEFAULT 0,
    high_intent INTEGER DEFAULT 0,
    nickname    TEXT,
    last_snippet TEXT,
    first_seen  REAL,
    last_seen   REAL
);

CREATE TABLE IF NOT EXISTS processed (
    id  TEXT PRIMARY KEY,                  -- 处理过的消息 id（合并回复时被合并掉的那几条）
    ts  REAL
);

CREATE TABLE IF NOT EXISTS kv (
    k TEXT PRIMARY KEY,
    v TEXT
);
"""


class Store:
    def __init__(self, db_path: str | Path):
        self.path = Path(db_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(self.path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()

    # ---------------- 消息 ----------------
    def seen(self, msg_id: str) -> bool:
        cur = self.db.execute("SELECT 1 FROM messages WHERE id=?", (msg_id,))
        return cur.fetchone() is not None

    def add_message(self, msg: dict) -> bool:
        """插入一条消息；已存在返回 False。"""
        try:
            self.db.execute(
                "INSERT INTO messages(id,conv_id,user_id,direction,content,raw,created_at,handled)"
                " VALUES(?,?,?,?,?,?,?,?)",
                (
                    msg["id"],
                    msg["conv_id"],
                    msg.get("user_id"),
                    msg.get("direction", "in"),
                    msg.get("content", ""),
                    json.dumps(msg.get("raw", {}), ensure_ascii=False),
                    msg.get("created_at") or time.time(),
                    int(msg.get("handled", 0)),
                ),
            )
            self.db.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def mark_processed(self, msg_ids) -> None:
        """记住「这条已经处理过」。

        为什么 messages 表不够：连发合并回复时，库里只写了合并后那一条，
        被合并掉的几条没有行 —— 下一轮接口又把它们返回，seen() 全是 False，
        于是每 11 分钟重新合并一次同一批旧话，真新消息还会被并进去一起回。
        这里用独立台账按 id 记，不往 messages 里塞重复内容（会污染对话上下文）。
        """
        now = time.time()
        for mid in msg_ids:
            if not mid:
                continue
            try:
                self.db.execute(
                    "INSERT OR IGNORE INTO processed(id, ts) VALUES(?,?)", (str(mid), now))
            except sqlite3.Error:
                pass
        self.db.commit()

    def is_processed(self, msg_id: str) -> bool:
        cur = self.db.execute("SELECT 1 FROM processed WHERE id=?", (str(msg_id),))
        return cur.fetchone() is not None

    def mark_handled(self, msg_id: str) -> None:
        self.db.execute("UPDATE messages SET handled=1 WHERE id=?", (msg_id,))
        self.db.commit()

    def recent_context(self, conv_id: str, n: int = 8) -> list[dict]:
        cur = self.db.execute(
            "SELECT direction,content,created_at FROM messages WHERE conv_id=?"
            " ORDER BY created_at DESC LIMIT ?",
            (conv_id, n),
        )
        return [dict(r) for r in cur.fetchall()][::-1]

    def pending(self, limit: int = 50) -> list[dict]:
        cur = self.db.execute(
            "SELECT * FROM messages WHERE direction='in' AND handled=0"
            " ORDER BY created_at ASC LIMIT ?",
            (limit,),
        )
        return [dict(r) for r in cur.fetchall()]

    # ------------- 会话状态 -------------
    def get_conv(self, conv_id: str) -> dict:
        cur = self.db.execute("SELECT * FROM conversations WHERE conv_id=?", (conv_id,))
        row = cur.fetchone()
        if row:
            return dict(row)
        self.db.execute(
            "INSERT INTO conversations(conv_id,updated_at) VALUES(?,?)", (conv_id, time.time())
        )
        self.db.commit()
        return {"conv_id": conv_id, "state": "bot", "turns": 0, "last_reply_at": None}

    def set_conv_state(self, conv_id: str, state: str) -> None:
        # upsert：会话可能还没落库（人工先接管、或首次静音）
        self.db.execute(
            "INSERT INTO conversations(conv_id,state,updated_at) VALUES(?,?,?)"
            " ON CONFLICT(conv_id) DO UPDATE SET state=excluded.state, updated_at=excluded.updated_at",
            (conv_id, state, time.time()),
        )
        self.db.commit()

    def bump_turn(self, conv_id: str) -> None:
        self.db.execute(
            "INSERT INTO conversations(conv_id,turns,last_reply_at,updated_at) VALUES(?,1,?,?)"
            " ON CONFLICT(conv_id) DO UPDATE SET turns=turns+1,"
            " last_reply_at=excluded.last_reply_at, updated_at=excluded.updated_at",
            (conv_id, time.time(), time.time()),
        )
        self.db.commit()

    def replies_last_hour(self, conv_id: str) -> int:
        cur = self.db.execute(
            "SELECT COUNT(*) c FROM messages WHERE conv_id=? AND direction='out' AND created_at>?",
            (conv_id, time.time() - 3600),
        )
        return int(cur.fetchone()["c"])

    # --------------- 线索 --------------
    def upsert_lead(
        self, conv_id: str, lead_type: str, score: int = 0,
        high_intent: bool = False, nickname: str = "", snippet: str = "",
    ) -> None:
        now = time.time()
        self.db.execute(
            "INSERT INTO leads(conv_id,lead_type,score,high_intent,nickname,last_snippet,first_seen,last_seen)"
            " VALUES(?,?,?,?,?,?,?,?)"
            " ON CONFLICT(conv_id) DO UPDATE SET"
            " lead_type=CASE WHEN excluded.lead_type!='unknown' THEN excluded.lead_type ELSE leads.lead_type END,"
            " score=MAX(leads.score, excluded.score),"
            " high_intent=MAX(leads.high_intent, excluded.high_intent),"
            " nickname=CASE WHEN excluded.nickname!='' THEN excluded.nickname ELSE leads.nickname END,"
            " last_snippet=CASE WHEN excluded.last_snippet!='' THEN excluded.last_snippet ELSE leads.last_snippet END,"
            " last_seen=excluded.last_seen",
            (conv_id, lead_type, score, int(high_intent), nickname, snippet[:120], now, now),
        )
        self.db.commit()

    def list_leads(self, lead_type: str | None = None, only_hot: bool = False) -> list[dict]:
        sql = "SELECT * FROM leads WHERE 1=1"
        args: list = []
        if lead_type:
            sql += " AND lead_type=?"
            args.append(lead_type)
        if only_hot:
            sql += " AND high_intent=1"
        sql += " ORDER BY high_intent DESC, last_seen DESC"
        return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def lead_stats(self) -> dict:
        rows = self.db.execute(
            "SELECT lead_type, COUNT(*) c, SUM(high_intent) hot FROM leads GROUP BY lead_type"
        ).fetchall()
        return {r["lead_type"]: {"count": r["c"], "hot": r["hot"] or 0} for r in rows}

    # --------------- 发布 --------------
    def add_note(self, note_id: str, title: str, status: str, payload: dict | None = None) -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO notes(note_id,title,publish_at,status,payload) VALUES(?,?,?,?,?)",
            (note_id, title, time.time(), status, json.dumps(payload or {}, ensure_ascii=False)),
        )
        self.db.commit()

    def notes_since(self, ts: float) -> list[dict]:
        cur = self.db.execute("SELECT * FROM notes WHERE publish_at>? ORDER BY publish_at", (ts,))
        return [dict(r) for r in cur.fetchall()]

    def get_kv(self, k: str, default: Any = None) -> Any:
        cur = self.db.execute("SELECT v FROM kv WHERE k=?", (k,))
        row = cur.fetchone()
        return json.loads(row["v"]) if row else default

    def set_kv(self, k: str, v: Any) -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO kv(k,v) VALUES(?,?)", (k, json.dumps(v, ensure_ascii=False))
        )
        self.db.commit()

    def close(self) -> None:
        self.db.close()
