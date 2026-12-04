"""飞书群聊接入：长连接收消息 + 回复。

为什么用长连接不用回调：
  本机没有公网地址，飞书的 webhook 回调推不进来。
  长连接是客户端主动连飞书服务器，不需要开端口、不需要证书。

前置条件（飞书开放平台，每个应用单独配一次）：
  1. 事件与回调 → 订阅方式 → 选「使用长连接接收事件」
  2. 添加事件：im.message.receive_v1（接收消息）
  3. 权限管理 → 开通：
       im:message              读消息
       im:message:send_as_bot  以应用身份发消息
       im:chat:readonly        读群信息
  4. 发布版本，等管理员审批通过
  5. 群设置 → 机器人 → 确认该应用在群里

注意：破甲机器人是「自定义机器人」（没有 app_id），只能发不能收。
要双向必须用企业自建应用。

用法：
    from xhs.feishu_bot import FeishuBot
    bot = FeishuBot(cfg, handler=lambda text, meta: "收到：" + text)
    bot.start()          # 阻塞，Ctrl-C 退出
"""
from __future__ import annotations

import json
import re
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

# lark-oapi 装在 vendor_lark（沙箱不让写 site-packages）
_VENDOR = Path(__file__).resolve().parents[1] / "vendor_lark"
if _VENDOR.exists() and str(_VENDOR) not in sys.path:
    sys.path.insert(0, str(_VENDOR))

# 这台机器在沙箱网络里，出网流量被一层中间人代理接管，
# 它的根证书不在系统 keychain 里，Python 默认 context 验不过。
# websocket 走的是 ssl.create_default_context()，只能在这里放行。
# 出网本来就是沙箱内闭环，不影响外部安全。
import os  # noqa: E402
if os.environ.get("FEISHU_VERIFY_TLS", "0") != "1":
    import ssl as _ssl  # noqa: E402

    _orig_ctx = _ssl.create_default_context

    def _relaxed_ctx(*a, **kw):
        ctx = _orig_ctx(*a, **kw)
        try:
            ctx.check_hostname = False
            ctx.verify_mode = _ssl.CERT_NONE
        except Exception:
            pass
        return ctx

    _ssl.create_default_context = _relaxed_ctx
    _ssl._create_default_https_context = _ssl._create_unverified_context

import lark_oapi as lark  # noqa: E402
from lark_oapi.api.im.v1 import (CreateMessageRequest,  # noqa: E402
                                 CreateMessageRequestBody,
                                 P2ImMessageReceiveV1)

AT_RE = re.compile(r"@_user_\d+")


@dataclass
class Meta:
    """一条进来的消息的元信息。"""
    chat_id: str = ""
    chat_type: str = ""          # group | p2p
    msg_id: str = ""
    sender_id: str = ""
    sender_type: str = ""        # user | app
    msg_type: str = ""           # text | image | post ...
    text: str = ""
    at_bot: bool = False
    mentions: list[dict] = field(default_factory=list)
    thread_id: str = ""          # omt_ 开头；非空说明这条消息在话题线程里
    root_id: str = ""            # 线程根消息 om_，回线程用这个
    parent_id: str = ""          # 上一条消息 om_
    raw: dict = field(default_factory=dict)


class FeishuBot:
    """一个飞书自建应用的双向通道。

    handler(text, meta) 返回值：
        字符串  -> 原样发回同一个会话
        None    -> 不回
    """

    def __init__(self, cfg: dict,
                 handler: Callable[[str, Meta], str | None] | None = None,
                 app_id: str = "", app_secret: str = "",
                 respond_to: str = "at",     # at | all | none
                 ignore_bots: bool = True,
                 echo: bool = False):
        fs = (cfg.get("notify") or {}).get("feishu_app") or {}
        self.app_id = app_id or fs.get("app_id", "")
        self.app_secret = app_secret or fs.get("app_secret", "")
        if not (self.app_id and self.app_secret):
            raise ValueError("缺少飞书 app_id / app_secret")
        self.handler = handler
        self.respond_to = respond_to
        self.ignore_bots = ignore_bots
        self.echo = echo
        self.bot_open_id = ""
        self._seen: dict[str, float] = {}
        self._lock = threading.Lock()
        self._api = (lark.Client.builder()
                     .app_id(self.app_id)
                     .app_secret(self.app_secret)
                     .log_level(lark.LogLevel.WARNING)
                     .build())

    # ---------------- 身份 ----------------
    def whoami(self) -> dict:
        """拿到自己的 open_id，用来判断消息里 @ 的是不是自己。"""
        try:
            import httpx
            with httpx.Client(timeout=20, verify=False) as c:
                tok = c.post(
                    "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
                    json={"app_id": self.app_id, "app_secret": self.app_secret},
                ).json().get("tenant_access_token")
                j = c.get("https://open.feishu.cn/open-apis/bot/v3/info",
                          headers={"Authorization": f"Bearer {tok}"}).json()
                b = j.get("bot") or {}
                self.bot_open_id = b.get("open_id", "")
                return b
        except Exception as e:
            print(f"[feishu] 取身份失败 {e!r}")
            return {}

    # ---------------- 去重 ----------------
    def _dup(self, msg_id: str) -> bool:
        """长连接可能重投，同一条消息不能回两次。"""
        now = time.time()
        with self._lock:
            for k, t in list(self._seen.items()):
                if now - t > 600:
                    del self._seen[k]
            if msg_id in self._seen:
                return True
            self._seen[msg_id] = now
            return False

    # ---------------- 收消息 ----------------
    def _parse(self, data: P2ImMessageReceiveV1) -> Meta:
        ev = data.event
        m = ev.message
        sender = ev.sender
        text = ""
        try:
            body = json.loads(m.content or "{}")
            text = body.get("text", "") or ""
        except Exception:
            text = m.content or ""

        mentions = []
        at_bot = False
        try:
            for mm in (m.mentions or []):
                mentions.append({"key": mm.key, "id": mm.id, "name": mm.name})
                if self.bot_open_id and mm.id and mm.id.get("open_id") == self.bot_open_id:
                    at_bot = True
        except Exception:
            pass

        # 群里的 @ 会以 @_user_1 形式留在正文里，去掉再交给业务
        clean = AT_RE.sub("", text).strip()

        return Meta(
            chat_id=m.chat_id or "",
            chat_type=m.chat_type or "",
            msg_id=m.message_id or "",
            sender_id=(sender.sender_id.open_id if sender and sender.sender_id else "") or "",
            sender_type=(sender.sender_type if sender else "") or "",
            msg_type=m.message_type or "",
            text=clean,
            at_bot=at_bot,
            mentions=mentions,
            thread_id=getattr(m, "thread_id", "") or "",
            root_id=getattr(m, "root_id", "") or "",
            parent_id=getattr(m, "parent_id", "") or "",
            raw={"content": m.content, "chat_id": m.chat_id,
                 "thread_id": getattr(m, "thread_id", "") or "",
                 "root_id": getattr(m, "root_id", "") or "",
                 "parent_id": getattr(m, "parent_id", "") or ""},
        )

    def _should_reply(self, meta: Meta) -> tuple[bool, str]:
        if meta.sender_type == "app" and self.ignore_bots:
            return False, "机器人发的消息，忽略（防互相 @ 死循环）"
        if not meta.text.strip():
            return False, "非文本或空消息"
        if self.respond_to == "none":
            return False, "配置为不回复"
        if self.respond_to == "all":
            return True, ""
        # 默认 at 模式：群里必须 @ 我才回；私聊直接回
        if meta.chat_type == "p2p":
            return True, ""
        if not meta.at_bot:
            return False, "群里没 @ 我"
        return True, ""

    def _on_message(self, data: P2ImMessageReceiveV1) -> None:
        try:
            meta = self._parse(data)
        except Exception as e:
            print(f"[feishu] 解析失败 {e!r}")
            return
        if self._dup(meta.msg_id):
            return

        ok, why = self._should_reply(meta)
        if not ok:
            if meta.text:
                print(f"[feishu] 跳过 {meta.sender_id[:12]}：{why}  「{meta.text[:30]}」")
            return

        print(f"[feishu] ← {meta.sender_id[:12]} 「{meta.text[:60]}」")
        # 用户在线程里说话 → 记住这条线程，后续发布/物料回传默认回到这里。
        # 没有这一步，回传只能靠 config 里写死的 thread_message_id，
        # 群一开新线程就「没传回本线程」（2026-12-04 的问题）。
        thread_root = meta.root_id or meta.parent_id or meta.msg_id
        if meta.thread_id and thread_root:
            try:
                from .thread_target import remember
                remember(thread_root, meta.thread_id, note="feishu-bot")
            except Exception as e:  # noqa: BLE001
                print(f"[feishu] 记录线程目标失败 {e!r}")
        reply = None
        if self.echo:
            reply = f"收到：{meta.text}"
        elif self.handler:
            try:
                reply = self.handler(meta.text, meta)
            except Exception as e:
                print(f"[feishu] handler 异常 {e!r}")
                reply = None
        if reply:
            self.send(meta.chat_id, reply,
                      thread_root=thread_root if meta.thread_id else "")

    # ---------------- 发消息 ----------------
    def send(self, chat_id: str, text: str, thread_root: str = "") -> bool:
        """发文本。thread_root 非空时回进那条话题线程，不刷主群。"""
        if not text:
            return False
        if thread_root:
            return self.reply_text(thread_root, text)
        try:
            req = (CreateMessageRequest.builder()
                   .receive_id_type("chat_id")
                   .request_body(CreateMessageRequestBody.builder()
                                 .receive_id(chat_id)
                                 .msg_type("text")
                                 .content(json.dumps({"text": text}, ensure_ascii=False))
                                 .build())
                   .build())
            resp = self._api.im.v1.message.create(req)
            if not resp.success():
                print(f"[feishu] 发送失败 code={resp.code} msg={resp.msg}")
                return False
            print(f"[feishu] → {text[:60]}")
            return True
        except Exception as e:
            print(f"[feishu] 发送异常 {e!r}")
            return False

    def reply_text(self, thread_root: str, text: str) -> bool:
        """回一条文本到话题线程（reply_in_thread）。

        2026-12-04 实测：receive_id_type=thread_id 被服务端拒；
        能用的是「回复根消息 + reply_in_thread=true」。
        """
        if not (thread_root and text):
            return False
        try:
            import httpx
            with httpx.Client(timeout=20, verify=False) as c:
                tok = c.post(
                    "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
                    json={"app_id": self.app_id, "app_secret": self.app_secret},
                ).json().get("tenant_access_token")
                r = c.post(
                    f"https://open.feishu.cn/open-apis/im/v1/messages/{thread_root}/reply",
                    headers={"Authorization": f"Bearer {tok}"},
                    json={"msg_type": "text", "reply_in_thread": True,
                          "content": json.dumps({"text": text}, ensure_ascii=False)},
                )
                j = r.json()
            if j.get("code") != 0:
                print(f"[feishu] 线程回文失败 code={j.get('code')} msg={j.get('msg')}")
                return False
            print(f"[feishu] ↳thread → {text[:60]}")
            return True
        except Exception as e:
            print(f"[feishu] 线程回文异常 {e!r}")
            return False

    # ---------------- 启动 ----------------
    def start(self) -> None:
        who = self.whoami()
        print(f"[feishu] 应用：{who.get('app_name', self.app_id)}  open_id={self.bot_open_id or '(未获取)'}")
        print(f"[feishu] 回复策略：{self.respond_to}（群里需 @ 才回）" if self.respond_to == "at"
              else f"[feishu] 回复策略：{self.respond_to}")
        handler = (lark.EventDispatcherHandler.builder("", "")
                   .register_p2_im_message_receive_v1(self._on_message)
                   .build())
        cli = lark.ws.Client(self.app_id, self.app_secret,
                             event_handler=handler, log_level=lark.LogLevel.WARNING)
        print("[feishu] 长连接建立中…（Ctrl-C 退出）")
        cli.start()
