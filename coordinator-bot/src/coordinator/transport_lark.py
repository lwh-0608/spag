"""飞书侧实现：长连接收事件 + OpenAPI 发消息 + 卡片回调。

只有这个文件 import lark_oapi。核心逻辑不依赖它，
所以单测可以在没装 SDK、没有网络的环境下跑完整流程。
"""

from __future__ import annotations

import json
import logging
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, List, Optional

from .config import Config
from .transport import (
    CardActionReply,
    Mention,
    Transport,
    current_reply_target,
    set_reply_target,
)

log = logging.getLogger(__name__)


class LarkTransport(Transport):
    def __init__(self, cfg: Config):
        import lark_oapi as lark

        self.cfg = cfg
        self._lark = lark
        self.client = (
            lark.Client.builder()
            .app_id(cfg.app_id)
            .app_secret(cfg.app_secret)
            .log_level(lark.LogLevel.WARNING)
            .build()
        )

    # ---- 发送 ----

    def _reply(  # noqa: D401
        self, message_id: str, msg_type: str, content: str
    ) -> Optional[str]:
        """在话题线程里回复；失败返回 None，由调用方退回平铺发送。"""

        from lark_oapi.api.im.v1 import ReplyMessageRequest, ReplyMessageRequestBody

        req = (
            ReplyMessageRequest.builder()
            .message_id(message_id)
            .request_body(
                ReplyMessageRequestBody.builder()
                .msg_type(msg_type)
                .content(content)
                .reply_in_thread(True)
                .build()
            )
            .build()
        )
        resp = self.client.im.v1.message.reply(req)
        if not resp.success():
            log.warning("线程回复失败，退回平铺：code=%s msg=%s", resp.code, resp.msg)
            return None
        return resp.data.message_id

    def send_text(self, chat_id: str, text: str, mentions: Optional[List[Mention]] = None) -> str:
        from lark_oapi.api.im.v1 import CreateMessageRequest, CreateMessageRequestBody

        content = json.dumps({"text": text}, ensure_ascii=False)
        target = current_reply_target()
        if target:
            mid = self._reply(target, "text", content)
            if mid:
                return mid

        body = (
            CreateMessageRequestBody.builder()
            .receive_id(chat_id)
            .msg_type("text")
            .content(content)
            .build()
        )
        req = (
            CreateMessageRequest.builder()
            .receive_id_type("chat_id")
            .request_body(body)
            .build()
        )
        resp = self.client.im.v1.message.create(req)
        if not resp.success():
            raise RuntimeError(f"发消息失败：code={resp.code} msg={resp.msg}")
        return resp.data.message_id

    def send_card(self, chat_id: str, card: Dict[str, Any]) -> str:
        from lark_oapi.api.im.v1 import CreateMessageRequest, CreateMessageRequestBody

        content = json.dumps(card, ensure_ascii=False)
        target = current_reply_target()
        if target:
            mid = self._reply(target, "interactive", content)
            if mid:
                return mid

        body = (
            CreateMessageRequestBody.builder()
            .receive_id(chat_id)
            .msg_type("interactive")
            .content(content)
            .build()
        )
        req = (
            CreateMessageRequest.builder()
            .receive_id_type("chat_id")
            .request_body(body)
            .build()
        )
        resp = self.client.im.v1.message.create(req)
        if not resp.success():
            raise RuntimeError(f"发卡片失败：code={resp.code} msg={resp.msg}")
        return resp.data.message_id

    def update_card(self, message_id: str, card: Dict[str, Any]) -> None:
        from lark_oapi.api.im.v1 import PatchMessageRequest, PatchMessageRequestBody

        req = (
            PatchMessageRequest.builder()
            .message_id(message_id)
            .request_body(
                PatchMessageRequestBody.builder()
                .content(json.dumps(card, ensure_ascii=False))
                .build()
            )
            .build()
        )
        resp = self.client.im.v1.message.patch(req)
        if not resp.success():
            log.warning("更新卡片失败：code=%s msg=%s", resp.code, resp.msg)

    # ---- 驱动其他机器人 ----

    def send_to_bot(
        self, *, bot_key: str, payload: Dict[str, Any], webhook_url: str = "", dispatch_url: str = ""
    ) -> str:
        if webhook_url:
            return self._post(webhook_url, payload)
        if dispatch_url:
            return self._post(dispatch_url, payload)
        raise RuntimeError(f"{bot_key} 没有可用的下发地址")

    @staticmethod
    def _post(url: str, payload: Dict[str, Any]) -> str:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.read().decode("utf-8", "ignore")[:200]


# --------------------------------------------------------------------------
# 事件接线
# --------------------------------------------------------------------------


class LarkRuntime:
    """把 SDK 事件翻译成 Coordinator 的入参。"""

    def __init__(self, cfg: Config, coordinator, transport: LarkTransport):
        self.cfg = cfg
        self.coordinator = coordinator
        self.transport = transport
        # 事件回调里同步跑计划/发消息会拖慢 ack，飞书会重投同一条消息；
        # 放到线程池，回调立刻返回。
        self._pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="coordinator-msg")

    def on_message(self, data: Any) -> None:
        from .engine import IncomingMessage

        event = data.event
        message = event.message
        sender_open_id = ""
        try:
            sender_open_id = event.sender.sender_id.open_id or ""
        except AttributeError:
            pass
        app_sender = bool(event.sender and getattr(event.sender, "sender_type", "") == "app")
        # 先记录再过滤：事件订阅是否真的通了，靠这一行日志判断
        log.info(
            "收到消息 chat=%s sender=%s app=%s thread=%s parent=%s type=%s text=%r",
            message.chat_id, sender_open_id, app_sender,
            getattr(message, "thread_id", "") or "-",
            getattr(message, "parent_id", "") or "-",
            message.message_type, (message.content or "")[:60],
        )
        # 飞书事件里机器人发的消息常常 sender_type 不是 app，只给 open_id；
        # 所以两种身份都要认。
        known_bot = self.cfg.bot_by_open_id(sender_open_id) or (
            self.cfg.bot_by_app_id(sender_open_id) if app_sender else None
        )
        if app_sender or known_bot:
            # 别的机器人在话题里回的话，转贴到主群（CEO 选的 B 方案）
            bot = known_bot
            in_thread = bool(
                getattr(message, "thread_id", "") or getattr(message, "parent_id", "")
            )
            body = message.content or ""
            try:
                payload = json.loads(body)
                text = payload.get("text") or _flatten_post(body)
            except json.JSONDecodeError:
                text = body
            if bot and in_thread and text:
                self.coordinator.relay_thread_reply(bot.key, text, message.chat_id or "")
            # 总组长可以给台账下命令（/岗位 /状态 /改派），但只认斜杠命令，
            # 不把它的自然语言当目标——避免两个机器人互相派活形成回环。
            # 事件里的文本是 "@_user_1 /岗位"：先剥掉 @ 占位符再判断命令
            command = re.sub(r"<at[^>]*>.*?</at>|@_user_\d+|@_all", "", text).strip()
            if command.startswith("协调机器人"):
                command = command[len("协调机器人"):].strip()
            if bot and bot.key == self.cfg.lead_key and command.startswith("/"):
                mentions = [
                    m.id.open_id for m in (message.mentions or []) if m and m.id and m.id.open_id
                ]
                self._pool.submit(
                    self._safe_handle,
                    IncomingMessage(
                        event_id=getattr(data, "event_id", "") or message.message_id,
                        message_id=message.message_id or "",
                        chat_id=message.chat_id or "",
                        chat_type=message.chat_type or "group",
                        sender_open_id=sender_open_id,
                        text=text,
                        mentions=mentions,
                        thread_id=getattr(message, "thread_id", "") or "",
                        root_id=getattr(message, "root_id", "") or "",
                    ),
                )
            return  # 机器人之间不互相触发，避免 @ 回环
        text = ""
        if message.message_type == "text":
            try:
                text = json.loads(message.content or "{}").get("text", "")
            except json.JSONDecodeError:
                text = message.content or ""
        elif message.message_type == "post":
            text = _flatten_post(message.content or "")
        else:
            return

        mentions = [m.id.open_id for m in (message.mentions or []) if m and m.id and m.id.open_id]
        incoming = IncomingMessage(
            event_id=getattr(data, "event_id", "") or message.message_id,
            message_id=message.message_id or "",
            chat_id=message.chat_id or "",
            chat_type=message.chat_type or "group",
            sender_open_id=sender_open_id,
            text=text,
            mentions=mentions,
            thread_id=getattr(message, "thread_id", "") or "",
            root_id=getattr(message, "root_id", "") or "",
        )
        self._pool.submit(self._safe_handle, incoming)

    def _safe_handle(self, incoming) -> None:
        # 话题消息就回到话题里：飞书的话题视图不会显示平铺消息，
        # 用户会以为机器人「没有任何回复」。
        in_thread = bool(incoming.thread_id)
        set_reply_target(incoming.message_id if in_thread else None)
        try:
            self.coordinator.handle_message(incoming)
        except Exception:
            log.exception("处理消息失败：%s", incoming.message_id)
        finally:
            set_reply_target(None)

    def on_card_action(self, data: Any) -> Any:
        from lark_oapi.event.callback.model.p2_card_action_trigger import (
            CallBackCard,
            CallBackToast,
            P2CardActionTriggerResponse,
        )

        event = data.event
        operator = ""
        try:
            operator = event.operator.open_id or ""
        except AttributeError:
            pass
        value = (event.action.value if event.action and event.action.value else {}) or {}
        reply: CardActionReply = self.coordinator.handle_card_action(value, operator)
        resp = P2CardActionTriggerResponse()
        resp.toast = CallBackToast({"type": reply.toast_type, "content": reply.toast_content})
        if reply.card:
            resp.card = CallBackCard({"type": "raw", "data": reply.card})
        return resp

    def build_ws_client(self):
        import lark_oapi as lark

        handler = (
            lark.EventDispatcherHandler.builder("", "")
            .register_p2_im_message_receive_v1(self.on_message)
            .register_p2_card_action_trigger(self.on_card_action)
            .build()
        )
        return lark.ws.Client(
            self.cfg.app_id,
            self.cfg.app_secret,
            event_handler=handler,
            log_level=lark.LogLevel.INFO,
        )


def _flatten_post(content: str) -> str:
    """富文本消息取纯文本：{title, content:[[{tag,text}]]}。"""

    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        return content
    parts: List[str] = []
    if isinstance(data, dict):
        if data.get("title"):
            parts.append(str(data["title"]))
        for line in data.get("content") or []:
            for node in line if isinstance(line, list) else []:
                if isinstance(node, dict) and node.get("tag") in ("text", "a", "at"):
                    parts.append(str(node.get("text") or node.get("user_id") or ""))
            parts.append("\n")
    return "".join(parts).strip()
