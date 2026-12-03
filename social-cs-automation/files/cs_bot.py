"""客服机器人主循环。

设计要点
--------
* 消息源/发送端抽象成 Source / Sink，接口改版就换实现，业务逻辑不动。
* 一切落库，重启幂等：同一条消息永远只回一次。
* 三道闸：静默时段、单会话限速、人工接管状态。
* 拟人：随机延迟 + 分段发送 + 打字速度抖动。
"""
from __future__ import annotations

import asyncio
import json
import time
import time
from pathlib import Path
from typing import Protocol

from .api import ENDPOINTS, ApiClient
from .browser import Browser
from .humanize import (finish_sentence, human_delay, in_quiet_hours, jitter,
                       limit_questions, split_message)
from .intent import IntentEngine, lead_from_intent, too_many_confirm
from . import facts as factsmod
from . import slots
from .stage import Stage, after_send_stage, detect as stage_detect, regressed
from .compliance import sanitize_outbound
from .safety import SafetyGate
from .store import Store


# ============================ 抽象 ============================
class MessageSource(Protocol):
    async def fetch(self) -> list[dict]: ...


class Sink(Protocol):
    async def send(self, conv_id: str, text: str) -> bool: ...


# ============================ 消息源 ============================
class ApiSource:
    """客服工作台接口轮询。游标存 sqlite，重启接着拉。"""

    def __init__(self, api: ApiClient, store: Store):
        self.api = api
        self.store = store

    async def fetch(self) -> list[dict]:
        cursor = self.store.get_kv("cs_cursor", 0)
        resp = await self.api.get(ENDPOINTS["cs_msg_list"], params={"cursor": cursor, "size": 20})
        data = resp.get("data") or {}
        raw_list = data.get("messages") or data.get("list") or data.get("conversations") or []
        out = []
        for it in raw_list:
            conv_id = str(it.get("conversation_id") or it.get("conv_id") or it.get("session_id") or "")
            msg_id = str(it.get("message_id") or it.get("msg_id") or it.get("id") or "")
            if not conv_id or not msg_id:
                continue
            # 只关心对方发来的
            sender = str(it.get("sender_type") or it.get("from") or it.get("direction") or "").lower()
            if sender in ("self", "out", "seller", "shop", "2"):
                continue
            out.append(
                {
                    "id": msg_id,
                    "conv_id": conv_id,
                    "user_id": str(it.get("user_id") or it.get("sender_id") or ""),
                    "nickname": it.get("nickname") or it.get("user_name") or "",
                    "content": it.get("content") or it.get("text") or "",
                    "created_at": float(it.get("created_at") or it.get("timestamp") or time.time()),
                    "raw": it,
                }
            )
        new_cursor = data.get("cursor") or data.get("next_cursor")
        if new_cursor:
            self.store.set_kv("cs_cursor", new_cursor)
        return out


RPA_POLL_JS = r"""
(sel) => {
  const rows = Array.from(document.querySelectorAll(sel.row || '[class*="conversation-item"]'));
  return rows.slice(0, 20).map((el, i) => {
    const t = el.innerText || '';
    return {
      conv_id: el.getAttribute('data-id') || el.getAttribute('data-conv-id') || ('rpa-' + i),
      text: t.replace(/\s+/g, ' ').trim().slice(0, 300),
      unread: /[1-9]\d*/.test(t) && (el.querySelector('[class*="badge"],[class*="unread"]') ? true : false)
    };
  });
}
"""


class RpaSource:
    """接口全改版时的兜底：直接读页面 DOM 的会话列表。"""

    def __init__(self, browser: Browser, cfg: dict, origin: str):
        self.browser = browser
        self.cfg = cfg
        self.origin = origin
        self.seen: set[str] = set()

    async def fetch(self) -> list[dict]:
        page = await self.browser.page_for(self.origin)
        sel = self.cfg["bot"].get("rpa_selectors", {}) or {}
        rows = await page.evaluate(RPA_POLL_JS, sel)
        out = []
        for r in rows or []:
            if not r.get("unread"):
                continue
            key = f"{r['conv_id']}|{hash(r['text'])}"
            if key in self.seen:
                continue
            self.seen.add(key)
            out.append(
                {
                    "id": key,
                    "conv_id": r["conv_id"],
                    "content": r["text"].split(" ")[-1] if r["text"] else "",
                    "created_at": time.time(),
                    "raw": r,
                }
            )
        return out


# ============================ 发送端 ============================
class ApiSink:
    def __init__(self, api: ApiClient):
        self.api = api

    async def send(self, conv_id: str, text: str) -> bool:
        try:
            resp = await self.api.post(
                ENDPOINTS["cs_msg_send"],
                json_body={"conversation_id": conv_id, "msg_type": "text", "content": text},
            )
            ok = resp.get("success", True) and resp.get("code", 0) in (0, 200, "0")
            return bool(ok)
        except Exception as e:
            print(f"[send] 失败 conv={conv_id} err={e!r}")
            return False


RPA_SEND_JS = r"""
async ({convId, text, sel}) => {
  const input = document.querySelector(sel.input || 'textarea, [contenteditable="true"]');
  if (!input) return {ok: false, reason: 'no_input'};
  input.focus();
  if (input.tagName === 'TEXTAREA') {
    const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set;
    setter.call(input, text);
  } else {
    input.innerText = text;
  }
  input.dispatchEvent(new Event('input', {bubbles: true}));
  await new Promise(r => setTimeout(r, 200));
  const btn = document.querySelector(sel.sendBtn || '[class*="send"]');
  if (btn) { btn.click(); return {ok: true, via: 'button'}; }
  input.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', keyCode: 13, bubbles: true}));
  return {ok: true, via: 'enter'};
}
"""


class RpaSink:
    def __init__(self, browser: Browser, cfg: dict, origin: str):
        self.browser = browser
        self.cfg = cfg
        self.origin = origin

    async def send(self, conv_id: str, text: str) -> bool:
        page = await self.browser.page_for(self.origin)
        sel = self.cfg["bot"].get("rpa_selectors", {}) or {}
        # 先点进会话
        if sel.get("row"):
            try:
                await page.click(f'{sel["row"]}[data-id="{conv_id}"]', timeout=3000)
                await asyncio.sleep(0.8)
            except Exception:
                pass
        r = await page.evaluate(RPA_SEND_JS, {"convId": conv_id, "text": text, "sel": sel})
        return bool(r.get("ok"))


# ============================ 机器人 ============================
# 被质疑是机器人时的三级反应。真人被问三次也会从解释变成坦白。
DOUBT_REPLIES = [
    "哈哈不是，我在翻这周的排期表，回得可能机械了点",
    "真不是。你要不把想了解的一次说完，我一条条给你回清楚",
    "行吧，我是助手，同事忙不过来让我分担点问答。你的事我确实能安排",
]


class CsBot:
    def __init__(
        self,
        cfg: dict,
        store: Store,
        engine: IntentEngine,
        source: MessageSource,
        sink: Sink,
        dry_run: bool = False,
    ):
        self.cfg = cfg
        self.bcfg = cfg["bot"]
        self.store = store
        self.engine = engine
        self.source = source
        self.sink = sink
        self.dry_run = dry_run
        self.gate = SafetyGate(cfg, store)
        self.alert_path = Path("data/alerts.log")

    # -------- 告警 --------
    def alert(self, level: str, msg: str) -> None:
        line = f"[{time.strftime('%F %T')}][{level}] {msg}"
        print(line)
        self.alert_path.parent.mkdir(parents=True, exist_ok=True)
        with self.alert_path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")

    # -------- 单条处理 --------
    # 超过这个时长的消息不回。给几天前的人发消息只会显得莫名其妙。
    MAX_MSG_AGE = 24 * 3600

    def _ensure_contact(self, text: str, stage) -> str:
        """要引导加联系方式时，号必须真的在，而且格式得对。

        实战踩过两次坑：
          · "好，我直接给你，加了跟我说一声。"        —— 给什么没写
          · "给你青年场的信息。你大几了？：JFC-..."   —— 号粘在问句后面
        所以不拼接，整条换成固定模板。宁可少一句寒暄，不能说了不给。
        """
        import re as _re
        if not text or stage is None:
            return text
        if stage.name not in ("schedule", "contact"):
            return text
        if _re.search(r"[A-Za-z]{2,}[\-_][A-Za-z]{2,}[\-_]\d{2,}|@[\w-]+\.[\w.]+", text):
            return text
        if not _re.search(r"给你|发你|加我|加一下|就是这个|私信我|思我", text):
            return text
        try:
            wx = str(self.engine.kb.vars.get("wechat") or "").strip()
            platform = getattr(self.engine, "platform", "") or ""
            label = {"xiaohongshu": "小红书", "douyin": "抖音",
                     "kuaishou": "快手", "tieba": "贴吧"}.get(platform, platform)
        except Exception:
            return text
        if not wx:
            return text
        self.alert("contact", f"引导加微信但没带号，整条换成模板（{stage.name}）")
        # 小红书对站内导流是硬风控：私信里也不直发号，
        # 用平台 profile 里的引流话术（把号放在主页简介，让客户自己去拿）
        if platform == "xiaohongshu":
            from .compliance import lead_phrase
            return f"想加的话{lead_phrase(platform)}，备注一下{label or '平台名'}，我拉你进群"
        if label:
            return f"我直接给你：{wx}，加的时候备注一下{label}，我拉你进群"
        return f"我直接给你：{wx}，加的时候备注一下，我拉你进群"

    def _fresh(self, msgs: list[dict]) -> list[dict]:
        """只留下没处理过的消息。

        线上实测（2026-12-03 18:24–18:47）：接口每次轮询都返回同一批 10 条历史消息，
        run_once 每轮重新合并一次，再被 handle 里的幂等检查丢掉 ——
        日志每 11 分钟刷一条「合并 10 条一次回复」。更糟的是真来了新消息，
        它会被并进这批旧话里一起回，等于拿十几分钟前的问题当上下文。
        所以在进合并逻辑之前，先把库里有记录的消息滤掉。
        """
        out = []
        for m in msgs:
            mid = str(m.get("id") or "")
            if not mid:
                continue
            if self.store.seen(mid) or self.store.is_processed(mid):
                continue
            out.append(m)
        return out

    def _final_guard(self, conv_id: str, text: str, known, stage) -> str:
        """发送前最后一道：任何改写之后都不许重复提问、不许退回上一阶段。

        2026-12-03 18:26 线上仍发出一条「自己来还是带人？」—— 客户上一轮已经答过
        「我自己……」。前面的拦截挂在 answer.text 上，之后合规改写 / 联系方式模板
        还会再动文本；出口这层对最终文本再查一遍，漏网的整句删掉。
        """
        if not text:
            return text
        bad = regressed(text, stage)
        if bad:
            self.alert("stage", f"conv={conv_id} 发送前拦截：退回「{bad}」阶段")
            return ""
        if known:
            dup = slots.duplicate_question(text, known)
            if dup:
                kept = slots.strip_duplicate(text, known)
                self.alert("dupq", f"conv={conv_id} 发送前拦截重复问「{dup}」")
                return kept
        return text

    def _mark(self, msg: dict) -> None:
        """标记这条（以及它合并进来的同一批）为已处理。

        合并批次里除最后一条外都没有入库记录，所以两个台账都要写：
        messages.handled 管「积压待处理」，processed 管「别再从接口捞回来」。
        """
        ids = msg.get("_batch") or [msg["id"]]
        for mid in ids:
            self.store.mark_handled(mid)
        self.store.mark_processed(ids)

    async def handle(self, msg: dict, from_pending: bool = False) -> None:
        conv_id = msg["conv_id"]

        ts = float(msg.get("created_at") or 0)
        # 时间未知也按老的算，宁可不回
        if (not ts) or (time.time() - ts) > self.MAX_MSG_AGE:
            self._mark(msg)
            self.alert("stale", f"conv={conv_id} 消息超过 {self.MAX_MSG_AGE//3600}h，跳过")
            return

        exists = self.store.seen(msg["id"])
        if exists and not from_pending:
            return
        if not exists:
            if not self.store.add_message(msg):
                return

        # 重试上限：发不出去的消息不能无限循环
        rk = f"retry_{msg['id']}"
        retries = int(self.store.get_kv(rk, 0) or 0)
        if retries >= 3:
            self._mark(msg)
            self.alert("drop", f"重试 {retries} 次仍失败，放弃 conv={conv_id}")
            return

        conv = self.store.get_conv(conv_id)
        if conv.get("state") == "human":
            self._mark(msg)
            return
        if conv.get("state") == "muted":
            self._mark(msg)
            return

        # 闸一：静默时段
        if in_quiet_hours(self.bcfg.get("quiet_hours")):
            self.alert("quiet", f"静默时段，暂不回复 conv={conv_id}，已排队")
            return

        # 闸二：单会话小时限速
        if self.store.replies_last_hour(conv_id) >= self.bcfg["max_replies_per_conversation_hour"]:
            self.alert("ratelimit", f"conv={conv_id} 触达每小时上限，转人工")
            self.store.set_conv_state(conv_id, "human")
            return

        context = self.store.recent_context(conv_id, 8)

        # 客户识别：这个账号是客户入口，每条消息都要沉淀成线索
        ctx_text = " ".join(m.get("content", "") for m in context[-4:])
        lead_type, lead_score, high = self.engine.classify_lead(msg["content"], ctx_text)
        if lead_type != "unknown" or high:
            self.store.upsert_lead(
                conv_id, lead_type, lead_score, high,
                msg.get("nickname", ""), msg["content"],
            )
            if high:
                self.alert(
                    "lead",
                    f"⚡高意向 [{lead_type}] conv={conv_id} "
                    f"昵称={msg.get('nickname') or '未知'} 原话「{msg['content'][:60]}」",
                )
                if getattr(self, "notifier", None):
                    self.notifier.event(
                        "lead",
                        title="高意向客户",
                        **{"类型": lead_type, "昵称": msg.get("nickname") or "未知",
                           "原话": msg["content"][:60]},
                    )

        # 把「自己刚说过什么」传下去，避免重复提问和重复承诺
        my_recent = [m["content"] for m in context if m.get("direction") == "out"][-6:]
        # 把「客户已经答过什么」也传下去 —— 这是重复提问的根因
        known = slots.extract(context, my_recent)
        # 阶段只前进不后退：存的是上次的，这一轮最多往前推一格
        st_key = f"stage_{conv_id}"
        st = Stage(self.store.get_kv(st_key, "new") or "new")
        st.advance_to(stage_detect(known, st.name))
        answer = await self.engine.reply_for(
            msg["content"], context, conv.get("state", "bot"),
            my_recent=my_recent, known=known, stage=st,
        )
        # 出口：不许退回前面阶段问已经问过的事
        bad = regressed(answer.text, st)
        if bad and answer.action == "reply":
            self.alert("stage", f"conv={conv_id} 回复退回「{bad}」阶段，丢弃")
            answer.text = ""
            answer.action = "ignore"
        # 出口再拦一道：生成的回复里又在问已知的事，把那一句删掉
        if known and answer.action == "reply":
            dup = slots.duplicate_question(answer.text, known)
            if dup:
                kept = slots.strip_duplicate(answer.text, known)
                self.alert("dupq", f"conv={conv_id} 重复问「{dup}」，已删该句")
                if kept.strip():
                    answer.text = kept
                else:
                    answer.text = ""
                    answer.action = "ignore"
        # 出口第三道：客户没答、但上一轮刚问过同一件事，别再追一句
        if known and answer.text and answer.action == "reply":
            rep = slots.repeat_ask(answer.text, my_recent, known)
            if rep:
                kept = slots.strip_slot(answer.text, rep)
                if not kept.strip():
                    kept = slots.forward_line(known, st.name)
                self.alert("repeatq", f"conv={conv_id} 「{rep}」连问两轮，改成往前推")
                answer.text = kept
        # 被质疑是不是机器人：按次数换反应，别一直用同一句
        if answer.intent == "is_human":
            k = f"doubt_{conv_id}"
            n = int(self.store.get_kv(k, 0) or 0)
            answer.text = DOUBT_REPLIES[min(n, len(DOUBT_REPLIES) - 1)]
            self.store.set_kv(k, n + 1)
            self.alert("doubt", f"conv={conv_id} 第 {n+1} 次被质疑身份")

        # 「确认」说过一次就够了，第二次换掉
        if too_many_confirm(answer.text, my_recent):
            answer.text = "这事我这边还没准信 有了第一时间告诉你"
            self.alert("confirm", f"conv={conv_id} 重复承诺已改写")

        if answer.text == "__SKIP__":
            # 确实没新东西可说，这条就别发了
            self._mark(msg)
            self.alert("skip", f"conv={conv_id} 重复度过高，跳过发送")
            return

        # 关键词没认出来时，靠"他问了什么"反推
        if lead_type == "unknown":
            guess = lead_from_intent(answer.intent)
            if guess:
                lead_type = guess
                self.store.upsert_lead(
                    conv_id, lead_type, 1, high, msg.get("nickname", ""), msg["content"],
                )
        answer.lead_type = lead_type
        answer.high_intent = high

        if answer.action == "ignore":
            self._mark(msg)
            return

        if answer.action == "handoff":
            self.store.set_conv_state(conv_id, "human")
            self.alert("handoff", f"conv={conv_id} 转人工，触发意图={answer.intent} 原文={msg['content'][:80]}")

        if not answer.text:
            self._mark(msg)
            return

        # 合规清洗：站外联系方式一律换成谐音，私信里放宽邮箱
        clean_text, hits = sanitize_outbound(
            answer.text, allow_email=True,
            platform=getattr(self.engine, "platform", ""), channel="dm")
        if hits:
            self.alert("compliance", f"conv={conv_id} 命中 {hits}，已改写成：{clean_text[:50]}")
        answer.text = clean_text
        # 到了该给联系方式的阶段，说了给就必须真的给
        answer.text = self._ensure_contact(answer.text, st)
        # 注入模板之后再过一遍合规：模板里以前放的是裸微信号，
        # 等于绕过前面那道清洗，实际发出去的文本里带着微信/邮箱
        again, hits2 = sanitize_outbound(
            answer.text, allow_email=False,
            platform=getattr(self.engine, "platform", ""), channel="dm")
        if hits2:
            self.alert("compliance", f"conv={conv_id} 注入后二次清洗 {hits2}：{again[:50]}")
        answer.text = again

        # 事实基线对账：模型自由发挥出来的内容最容易在这里翻车
        # （"家长在旁边等""签个到发个护照"都是这么来的）
        issues = factsmod.check_text(answer.text)
        if issues:
            if answer.source == "llm":
                self.alert("facts", f"conv={conv_id} LLM 输出与事实冲突，已丢弃：{issues[:2]}")
                self._mark(msg)
                return
            self.alert("facts", f"conv={conv_id} 话术与事实冲突（规则来源，请修 kb）：{issues[:2]}")
        if not answer.text:
            self._mark(msg)
            return

        answer.text = self._final_guard(conv_id, answer.text, known, st)
        # 一条回复最多一个问号：连着问两三句像审讯
        if answer.text:
            trimmed, nq = limit_questions(answer.text, 1)
            if nq:
                self.alert("ask", f"conv={conv_id} 砍掉 {nq} 个多余问句")
                answer.text = trimmed
        # 模型偶尔断在逗号上，残句不能发
        if answer.text:
            fixed = finish_sentence(answer.text)
            if fixed != answer.text:
                self.alert("trunc", f"conv={conv_id} 半句已收尾：{answer.text[-20:]!r}")
                answer.text = fixed
        if not answer.text:
            self._mark(msg)
            return

        # 安全闸：每日主动操作配额
        ok, why = self.gate.can_send()
        if not ok:
            self.alert("budget", f"conv={conv_id} {why}")
            self._mark(msg)
            return

        # 拟人延迟
        await human_delay(
            self.bcfg["reply_min_delay_ms"], self.bcfg["reply_max_delay_ms"]
        )

        parts = (
            split_message(answer.text, self.bcfg["split_max_len"])
            if self.bcfg["split_reply"]
            else [answer.text]
        )
        if self.dry_run:
            # dry-run 不能标记已处理，否则正式启动时这条真实消息会被漏掉
            self.alert("dryrun", f"conv={conv_id} intent={answer.intent} "
                        f"src={answer.source} 拟回复：{answer.text[:120]}")
            return

        sent_any = False
        for i, part in enumerate(parts):
            ok = await self.sink.send(conv_id, part)
            if not ok:
                rk = f"retry_{msg['id']}"
                n = int(self.store.get_kv(rk, 0) or 0) + 1
                self.store.set_kv(rk, n)
                self.alert("sendfail", f"conv={conv_id} 发送失败 part={i}（第 {n} 次）")
                break
            sent_any = True
            self.store.add_message(
                {
                    "id": f"{msg['id']}-out-{i}",
                    "conv_id": conv_id,
                    "direction": "out",
                    "content": part,
                    "created_at": time.time(),
                    "handled": 1,
                }
            )
            if i < len(parts) - 1:
                await human_delay(700, 1800)

        if sent_any:
            # 把微信号发出去就算进入 contact；客户说已加则进入 done
            try:
                new_st = after_send_stage(st, answer.text)
                self.store.set_kv(st_key, new_st.name)
            except Exception:
                pass
            self.store.bump_turn(conv_id)
            self._mark(msg)
            self.alert(
                "reply",
                f"conv={conv_id} intent={answer.intent} src={answer.source} "
                f"conf={answer.confidence} len={len(answer.text)}",
            )
            # 回送飞书总群线程：每个平台回了谁、回了什么，群里能直接看到
            if getattr(self, "notifier", None):
                try:
                    self.notifier.reply_echo(
                        getattr(self.engine, "platform", "") or "",
                        conv_id, answer.text,
                        intent=answer.intent, source=answer.source)
                except Exception as e:
                    self.alert("echo", f"回送飞书失败 {e!r}")

    async def drain_pending(self, limit: int = 50) -> int:
        """先把积压的待处理消息消化掉。

        为什么需要：拉取增量时会推进游标，但如果当时没消费（比如 dry-run、
        或处理中途异常），游标已经前进，这些消息就再也不会被 fetch 到。
        每次循环先扫一遍积压，避免漏掉真实客户。
        """
        rows = self.store.pending(limit)
        done = 0
        for r in rows:
            try:
                await self.handle({
                    "id": r["id"], "conv_id": r["conv_id"], "user_id": r.get("user_id") or "",
                    "nickname": "", "content": r["content"],
                    "created_at": r["created_at"], "raw": {},
                }, from_pending=True)
                done += 1
            except Exception as e:
                self.alert("error", f"积压处理失败 {r['id'][:20]} {e!r}")
        return done

    # -------- 主循环 --------
    async def run_forever(self) -> None:
        self.alert("boot", f"客服机器人启动，轮询间隔={self.bcfg['poll_interval_sec']}s，{self.gate.status()}")
        backoff = 0
        while True:
            try:
                n = await self.drain_pending()
                if n:
                    self.alert("drain", f"消化积压 {n} 条")
                msgs = self._fresh(await self.source.fetch())
                for m in msgs:
                    await self.handle(m)
                backoff = 0
                await asyncio.sleep(jitter(self.bcfg["poll_interval_sec"], 0.3))
            except asyncio.CancelledError:
                raise
            except Exception as e:
                backoff = min(backoff + 1, 4)
                wait = self.cfg["guard"]["error_backoff_sec"][min(backoff, 3)]
                self.alert("error", f"轮询异常 {e!r}，{wait}s 后重试")
                await asyncio.sleep(wait)

    async def run_once(self, limit: int = 20) -> int:
        """跑一个批次就退出，用于测试/定时任务。

        客户连发几句是常态（"我加你了" "你通过吧" 其实是连着打的同一段话）。
        逐条回等于连环追问 —— 实测同一个问题会被问 6 次。
        所以按会话合并，一个会话只回一次。
        """
        msgs = self._fresh(await self.source.fetch())
        grouped: dict[str, list[dict]] = {}
        for m in msgs[:limit]:
            grouped.setdefault(m["conv_id"], []).append(m)

        n = 0
        for batch in grouped.values():
            if len(batch) == 1:
                await self.handle(batch[0])
            else:
                merged = dict(batch[-1])
                merged["content"] = "；".join(
                    str(m.get("content") or "") for m in batch)
                merged["_batch"] = [m["id"] for m in batch]
                self.alert("merge", f"conv={merged['conv_id'][:10]} "
                           f"合并 {len(batch)} 条一次回复")
                await self.handle(merged)
            n += len(batch)
        return n

    # -------- 人工操作 --------
    def takeover(self, conv_id: str) -> None:
        self.store.set_conv_state(conv_id, "human")
        self.alert("manual", f"人工接管 conv={conv_id}")

    def release(self, conv_id: str) -> None:
        self.store.set_conv_state(conv_id, "bot")
        self.alert("manual", f"交还机器人 conv={conv_id}")

    def replay(self, conv_id: str, n: int = 10) -> str:
        ctx = self.store.recent_context(conv_id, n)
        return json.dumps(ctx, ensure_ascii=False, indent=2)
