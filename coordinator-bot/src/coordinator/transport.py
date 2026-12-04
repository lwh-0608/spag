"""传输层抽象。

核心逻辑（计划、授权、派发）只依赖这里定义的 `Transport` 协议，
不 import lark_oapi：

- 线上用 `transport_lark.LarkTransport`（长连接 + OpenAPI）；
- 测试与本地演练用 `DryRunTransport`，把要发的消息原样记下来，
  一条都不许真的发出去。
"""

from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Protocol


# 事件处理在线程池里跑；回复目标用 contextvar 传，避免把 message_id
# 一路穿进 dispatcher/engine 的每个函数签名。
_REPLY_TARGET: ContextVar[Optional[str]] = ContextVar("reply_target", default=None)


def set_reply_target(message_id: Optional[str]) -> None:
    _REPLY_TARGET.set(message_id)


def suppress_thread():
    """临时退出线程上下文（派给别的机器人时用：它们未必看得到话题里的消息）。"""

    from contextlib import contextmanager

    @contextmanager
    def _ctx():
        token = _REPLY_TARGET.set(None)
        try:
            yield
        finally:
            _REPLY_TARGET.reset(token)

    return _ctx()


def current_reply_target() -> Optional[str]:
    return _REPLY_TARGET.get()


@dataclass
class Mention:
    open_id: str
    name: str

    def render(self) -> str:
        return f'<at user_id="{self.open_id}">{self.name}</at>'


@dataclass
class Outbound:
    kind: str  # text | card | card_update | bot
    target: str
    text: str = ""
    card: Optional[Dict[str, Any]] = None
    payload: Optional[Dict[str, Any]] = None
    message_id: str = ""
    reply_to: str = ""
    at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))
    mentions: List[Mention] = field(default_factory=list)

    def render(self) -> str:
        if self.kind == "text":
            return self.text
        if self.kind == "card":
            title = ((self.card or {}).get("header") or {}).get("title", {}).get("content", "")
            return f"[卡片] {title}"
        if self.kind == "card_update":
            return f"[更新卡片 {self.message_id[:12]}]"
        if self.kind == "bot":
            return f"[机器人 {self.target}] {((self.payload or {}).get('content') or {}).get('text', '')}"
        return self.text


@dataclass
class CardActionReply:
    """卡片回调的回应：toast 文案 + 可选的新卡片（原地刷新）。"""

    toast_type: str = "info"
    toast_content: str = ""
    card: Optional[Dict[str, Any]] = None


class Transport(Protocol):
    def send_text(self, chat_id: str, text: str, mentions: Optional[List[Mention]] = None) -> str:
        ...

    def send_card(self, chat_id: str, card: Dict[str, Any]) -> str:
        ...

    def update_card(self, message_id: str, card: Dict[str, Any]) -> None:
        ...

    def send_to_bot(
        self, *, bot_key: str, payload: Dict[str, Any], webhook_url: str = "", dispatch_url: str = ""
    ) -> str:
        ...


class DryRunTransport:
    """只记录不发送。演练、单测、以及 CI 里用。"""

    def __init__(self) -> None:
        self.sent: List[Outbound] = []
        self._seq = 0

    def _next_id(self, prefix: str) -> str:
        self._seq += 1
        return f"{prefix}_dry{self._seq:03d}"

    def send_text(self, chat_id: str, text: str, mentions: Optional[List[Mention]] = None) -> str:
        mid = self._next_id("om")
        self.sent.append(
            Outbound(
                kind="text", target=chat_id, text=text, message_id=mid,
                mentions=mentions or [], reply_to=current_reply_target() or "",
            )
        )
        return mid

    def send_card(self, chat_id: str, card: Dict[str, Any]) -> str:
        mid = self._next_id("om")
        self.sent.append(
            Outbound(kind="card", target=chat_id, card=card, message_id=mid, reply_to=current_reply_target() or "")
        )
        return mid

    def update_card(self, message_id: str, card: Dict[str, Any]) -> None:
        self.sent.append(Outbound(kind="card_update", target=message_id, card=card, message_id=message_id))

    def send_to_bot(
        self, *, bot_key: str, payload: Dict[str, Any], webhook_url: str = "", dispatch_url: str = ""
    ) -> str:
        mid = self._next_id("bot")
        self.sent.append(Outbound(kind="bot", target=bot_key, payload=payload, message_id=mid))
        return mid

    # ---- 断言辅助 ----

    def texts(self) -> List[str]:
        return [o.render() for o in self.sent if o.kind == "text"]

    def cards(self) -> List[Dict[str, Any]]:
        return [o.card for o in self.sent if o.kind == "card" and o.card]

    def last(self) -> Optional[Outbound]:
        return self.sent[-1] if self.sent else None

    def transcript(self) -> str:
        return "\n".join(f"{i + 1:02d}. {o.kind:<10} → {o.target}\n    {o.render()}" for i, o in enumerate(self.sent))
