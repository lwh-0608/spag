"""协调机器人的核心：把一条群消息变成「计划 → 授权 → 派发 → 跟进」的闭环。

这里不碰飞书 SDK，也不碰网络：`Transport` 负责发，`Planner` 负责想，
`Store` 负责记。这样任何一步都能在单测和演练里跑。

对外入口四个：
- `handle_message`  群消息 / 私聊
- `run_cycle`       生成一次计划（手动或定时）
- `handle_card_action` 授权卡片按钮
- `sweep`           定时巡检：逾期、未批、阻塞
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from . import dispatcher, policy
from .config import Bot, Config
from .models import (
    OPEN_STATUSES,
    STATUS_ACKED,
    STATUS_AWAITING,
    STATUS_ARCHIVED,
    STATUS_BLOCKED,
    STATUS_DISPATCHED,
    STATUS_DONE,
    STATUS_EXPIRED,
    STATUS_QUEUED,
    STATUS_REJECTED,
    Approval,
    PlanDraft,
    PlanResult,
    Task,
    iso,
    now_utc,
)
from .planner import PlanContext, Planner, looks_like_goal, looks_like_question
from .store import Store
from .transport import CardActionReply, Transport

log = logging.getLogger(__name__)

# 飞书文本消息里的 @ 有两种形态：客户端 SDK 传入的 <at ...> 标签，
# 以及服务端事件里的占位符 @_user_1 / @_all（真名在 mentions 数组里）。
# 只剥前者会让「@机器人 /状态」被当成一句话目标去拆任务。
AT_RE = re.compile(r"<at[^>]*>.*?</at>|@_user_\d+|@_all", re.S)
HELP = (
    "我是值班秘书：记录、巡检、催办、授权卡；拆解与分工归总组长。\n"
    "我能做这些：\n"
    "· `@我 帮 <一句话目标>` 或 `/计划 <目标>`：转给总组长拆解与分工\n"
    "· `/岗位`：看群成员岗位名册与派发方式\n"
    "· `/状态`：看在手任务与会话负载\n"
    "· `/改派 T-xxx 岗位key`：把没做完的任务改派给别的岗位（仅 CEO / 总组长）\n"
    "· `/授权`：看等待你批准的决策\n"
    "· `/批准 T-xxx` `/驳回 T-xxx 原因`：处理决策\n"
    "· `/ack T-xxx` `/done T-xxx` `/block T-xxx 原因`：任务回报\n"
    "· `/暂停` `/恢复`：停/开自动巡检\n"
    "· `/今日计划`：按在手任务生成今天的安排"
)


@dataclass
class IncomingMessage:
    event_id: str
    chat_id: str
    chat_type: str  # p2p | group
    sender_open_id: str
    text: str
    mentions: List[str] = field(default_factory=list)  # 被 @ 的 open_id
    message_id: str = ""
    thread_id: str = ""
    root_id: str = ""

    def clean_text(self) -> str:
        return AT_RE.sub("", self.text).strip()


class Coordinator:
    def __init__(
        self,
        cfg: Config,
        store: Store,
        transport: Transport,
        planner: Planner,
        clock=now_utc,
    ) -> None:
        self.cfg = cfg
        self.store = store
        self.transport = transport
        self.planner = planner
        self.clock = clock

    # ------------------------------------------------------------------
    # 群消息
    # ------------------------------------------------------------------

    def handle_message(self, msg: IncomingMessage) -> None:
        event_key = msg.event_id or msg.message_id
        if event_key and not self.store.claim_event(event_key):
            log.info("重复事件，跳过：%s", event_key)
            return
        if self._is_self(msg):
            return

        text = msg.clean_text()
        if not text:
            return
        in_group = msg.chat_type == "group"
        if self.cfg.self_open_ids:
            mentioned = any(oid in self.cfg.self_open_ids for oid in msg.mentions)
            if msg.mentions and not mentioned:
                # @ 的是别人（或别的机器人）：这条不是给我的，连命令都不响应
                log.info("消息 @ 的是别人，跳过")
                return
        else:
            mentioned = bool(msg.mentions)
        by_name = False
        if not mentioned and "协调机器人" in text:
            # 有的人直接打名字不打 @：群里喊「协调机器人 …」也算点名，
            # 但只认命令——别人在群里复述机器人的消息时也会带上这个名字，
            # 那不是派活。要派活请 @ 它，或发 /计划。
            by_name = True
            mentioned = True
            text = text.replace("协调机器人", " ", 1).strip()

        if self._paused() and not text.startswith(("/恢复", "/resume")):
            return

        log.info("路由：mentioned=%s by_name=%s text=%r", mentioned, by_name, text[:40])
        try:
            self._route(text, msg, in_group, mentioned, by_name)
        except Exception:  # 单条消息出错不拖垮长连接
            log.exception("处理消息失败：%s", text[:80])
            self.transport.send_text(msg.chat_id, "这条我处理时出错了，已记日志。换个说法或拆小一点再发一次。")

    def _is_self(self, msg: IncomingMessage) -> bool:
        return False if not self.cfg.app_id else msg.sender_open_id == self.cfg.app_id

    def _duplicate_goal(self, msg: IncomingMessage, goal: str) -> bool:
        """同一人 60 秒内发同一句话，只当一次。

        飞书事件会重投（长连接 ack 慢了、客户端重试），而每次投递的 message_id
        未必相同；只靠事件去重会出现「一条命令两张计划卡」。
        """

        import hashlib

        key = "goal:" + hashlib.sha1(
            f"{msg.sender_open_id}|{goal}".encode("utf-8")
        ).hexdigest()[:16]
        last = _parse_dt(self.store.get_meta(key))
        now = self.clock()
        if last and (now - last) < timedelta(seconds=60):
            log.info("同一目标 60 秒内重复到达，跳过：%s", goal[:40])
            return True
        self.store.set_meta(key, iso(now) or "")
        return False

    def _route(
        self, text: str, msg: IncomingMessage, in_group: bool, mentioned: bool, by_name: bool = False
    ) -> None:
        if text.startswith(("/重开", "/reopen")):
            self._reopen(msg, text)
        elif text.startswith(("/完成", "/done")):
            self._finish(msg, text)
        elif text.startswith(("/领取", "/ack")):
            self._ack(msg, text)
        elif text.startswith(("/阻塞", "/block")):
            self._block(msg, text)
        elif text.startswith(("/批准", "/approve")):
            self._owner_decision(msg, text, approve=True)
        elif text.startswith(("/驳回", "/reject")):
            self._owner_decision(msg, text, approve=False)
        elif text.startswith(("/授权", "/pending")):
            self._list_pending(msg)
        elif text.startswith(("/岗位", "/roster")):
            self.transport.send_text(msg.chat_id, dispatcher.render_roster(self.cfg))
        elif text.startswith(("/改派", "/reassign")):
            self._reassign(msg, text)
        elif text.startswith(("/状态", "/status")):
            all_mode = "全部" in text or "all" in text.lower()
            tasks = self._open_tasks()
            if all_mode:
                self.transport.send_text(msg.chat_id, dispatcher.render_status(self.cfg, tasks, limit=None))
            else:
                self.transport.send_text(msg.chat_id, dispatcher.render_status(self.cfg, tasks))
        elif text.startswith(("/今日计划", "/today")):
            self.daily_plan(msg.chat_id, source=msg.message_id)
        elif text.startswith(("/清空", "/clear")):
            self._archive_all(msg)
        elif text.startswith(("/暂停", "/pause")):
            self.store.set_meta("paused", "1")
            self.transport.send_text(msg.chat_id, "已暂停自动巡检与定时计划；发 `/恢复` 继续。")
        elif text.startswith(("/恢复", "/resume")):
            self.store.set_meta("paused", "0")
            self.transport.send_text(msg.chat_id, "已恢复。")
        elif text.startswith(("/计划", "/plan")) or text.startswith(("帮", "/帮")):
            goal = re.sub(r"^/(计划|plan|帮)\s*", "", text).strip()
            goal = re.sub(r"^帮\s*", "", goal).strip()
            if len(goal) < 2:
                self.transport.send_text(msg.chat_id, "给我一句话目标，例如：`/计划 本周把 Q4 客户回访做完，顺带更新报价单`")
                return
            if self._duplicate_goal(msg, goal):
                return
            self.run_cycle(goal, msg.chat_id, source=msg.message_id)
        elif text.startswith(("/帮助", "/help")):
            self.transport.send_text(msg.chat_id, HELP)
        elif by_name and not msg.mentions:
            # 只在句子里提了名字（没 @）：可能是别人在复述机器人的消息，别当派活
            log.info("只被点名未 @，按聊天处理：%s", text[:40])
            return
        elif in_group and not mentioned:
            # 群里没 @ 我的闲聊不掺和
            return
        elif looks_like_goal(text):
            if not self._duplicate_goal(msg, text):
                self.run_cycle(text, msg.chat_id, source=msg.message_id)
        else:
            if self.cfg.role_mode == "desk" and looks_like_question(text):
                # 问句直接转总组长，乱回一句等于没回
                self._forward_to_lead(f"CEO 提问：{text}", msg.chat_id, msg.message_id)
            elif self.cfg.role_mode == "desk":
                self.transport.send_text(
                    msg.chat_id,
                    "收到。值班秘书只做记录与跟进；要排事发 `/计划 <目标>`。",
                )
            else:
                self.transport.send_text(
                    msg.chat_id,
                    f"收到「{text[:20]}」。这句我按聊天处理，没拆任务。\n"
                    "要我安排就发：`/计划 <一句话目标>`（例：/计划 本周把年轻英语角开发排出来）",
                )

    def relay_thread_reply(self, bot_key: str, text: str, chat_id: str) -> bool:
        """把别的机器人在话题里的回复转贴到主群。

        DSH 默认把回复放话题里，主界面看不到；CEO 选了 B：不碰别人实例，
        由值班秘书转贴。同一句话 10 分钟内只转一次，避免重复。
        """

        if not self.cfg.relay_thread_replies or not text.strip():
            return False
        import hashlib

        key = "relay:" + hashlib.sha1(f"{bot_key}|{text}".encode("utf-8")).hexdigest()[:16]
        last = _parse_dt(self.store.get_meta(key))
        now = self.clock()
        if last and (now - last) < timedelta(minutes=10):
            return False
        self.store.set_meta(key, iso(now) or "")
        bot = self.cfg.bot(bot_key)
        name = bot.name if bot else bot_key
        with _no_thread():
            self.transport.send_text(chat_id, f"🤖 {name}（话题内回复）：{text.strip()[:600]}")
        return True

    # ------------------------------------------------------------------
    # 计划
    # ------------------------------------------------------------------

    def run_cycle(self, goal: str, chat_id: str, source: str = "") -> PlanResult:
        if self.cfg.role_mode == "desk":
            return self._forward_to_lead(goal, chat_id, source)
        now = self.clock()
        ctx = PlanContext(
            goal=goal,
            now=now,
            source=source,
            members=list(self.cfg.members),
            bots=list(self.cfg.bots),
            workload=self.store.workload(),
            open_tasks=self._open_tasks(),
            max_tasks=self.cfg.policy.max_tasks_per_cycle,
        )
        draft = self.planner.plan(ctx)
        result = self._materialize(draft, goal, now, source)
        self._rebalance_owner_reviews(result.tasks)
        self.store.save_cycle(result.cycle_id, goal, result.planner, len(result.tasks))

        # 先落库，再决定谁能自动派发：任何一步失败，任务都还在，不会凭空消失
        for task in result.tasks:
            self.store.save_task(task)

        for task in result.needs_owner:
            task.status = STATUS_AWAITING
            task.touch(self.clock())
            self.store.save_task(task)

        if result.auto:
            sent = dispatcher.dispatch_tasks(self.transport, self.cfg, result.auto, chat_id)
            for task in result.auto:
                if task.id in sent:
                    task.status = STATUS_DISPATCHED
                    task.touch(self.clock())
                    self.store.save_task(task)

        if result.needs_owner:
            approval = self._open_approval(result, chat_id)
            card = dispatcher.build_approval_card(
                self.cfg, approval.id, result.cycle_id, goal, result.needs_owner
            )
            approval.card_message_id = self.transport.send_card(chat_id, card)
            self.store.save_approval(approval)

        self.transport.send_text(chat_id, dispatcher.render_plan_summary(self.cfg, result))
        return result

    def _forward_to_lead(self, goal: str, chat_id: str, source: str) -> PlanResult:
        """值班秘书模式：不自己拆任务，转给总组长（desk 岗位边界）。

        CEO 定的分工是：总组长负责岗位分配与任务闭环，值班台只记录与跟进。
        越权拆任务等于两个人抢同一件事。
        """

        lead = self.cfg.bot(self.cfg.lead_key) if self.cfg.lead_key else None
        if lead is None:
            self.transport.send_text(chat_id, "收到，但没配置总组长（lead_key），这条先记着。")
            return PlanResult(cycle_id="-", goal=goal, tasks=[], needs_owner=[], auto=[], planner="desk")

        mention = dispatcher.mention_for(self.cfg, lead.key)
        text = (
            (mention.render() if mention else lead.name)
            + f" 新需求（来自群，CEO 已知会）：{goal[:300]}\n"
            "请拆解、按岗位分配并持续跟进到闭环；我这边负责记录状态与巡检。"
        )
        with _no_thread():
            self.transport.send_text(chat_id, text)
        self.transport.send_text(
            chat_id,
            f"📨 已收到并转给总组长（{lead.name}）：{goal[:60]}\n"
            "我负责记录与巡检，拆解和分工由总组长定。",
        )
        self.store.save_cycle(f"REQ-{self.store.next_seq('req:' + self.clock().strftime('%Y%m%d')):02d}", goal, "desk", 0)
        return PlanResult(cycle_id="-", goal=goal, tasks=[], needs_owner=[], auto=[], planner="desk")

    def _materialize(self, draft: PlanDraft, goal: str, now: datetime, source: str) -> PlanResult:
        date_key = now.strftime("%Y%m%d")
        cycle_id = f"CY-{now.strftime('%m%d')}-{self.store.next_seq(date_key):02d}"
        tasks: List[Task] = []
        for item in draft.tasks:
            seq = self.store.next_seq(f"task:{date_key}")
            task = Task(
                id=f"T-{now.strftime('%m%d')}-{seq:02d}",
                title=item["title"],
                detail=item.get("detail", ""),
                assignee=item["assignee"],
                kind=item.get("kind", "execute"),
                priority=item.get("priority", "P2"),
                est_hours=float(item.get("est_hours") or 1.0),
                due=item.get("due"),
                acceptance=item.get("acceptance", ""),
                source=source,
                cycle_id=cycle_id,
                created_at=iso(now) or "",
                updated_at=iso(now) or "",
            )
            decision = policy.evaluate(
                title=task.title,
                detail=task.detail,
                acceptance=task.acceptance,
                kind=task.kind,
                priority=task.priority,
                est_hours=task.est_hours,
                policy=self.cfg.policy,
            )
            task.requires_approval = decision.needs_approval
            task.approval_reasons = decision.reasons
            tasks.append(task)

        return PlanResult(
            cycle_id=cycle_id,
            goal=goal,
            tasks=tasks,
            needs_owner=[t for t in tasks if t.requires_approval],
            auto=[t for t in tasks if not t.requires_approval],
            planner=draft.planner,
            notes=draft.notes,
            warnings=draft.warnings,
        )

    def _owner_key(self) -> str:
        for m in self.cfg.members:
            if m.open_id and m.open_id == self.cfg.policy.owner_open_id:
                return m.key
        return ""

    def _rebalance_owner_reviews(self, tasks: List[Task]) -> None:
        """验收/复核不压给 owner：改派给机器人，结论直接回群。

        用户的原话是「单次交付核验还是给我、审查还是给我」——那不是统筹，
        是把活又推回来。这里把 review/report 类从 owner 手里拿走。
        """

        owner = self._owner_key()
        if not owner:
            return
        bots = [b for b in self.cfg.bots if b.assignable()]
        if not bots:
            return
        for task in tasks:
            if task.assignee != owner or task.kind not in ("review", "report"):
                continue
            best = max(
                bots,
                key=lambda b: sum(1 for cap in b.capabilities if cap in task.title + task.detail),
            )
            task.assignee = best.key
            task.detail = (task.detail + f"\n（原指派给 owner 的复核，改由 {best.name} 执行，结论直接回群）").strip()

    def _open_approval(self, result: PlanResult, chat_id: str) -> Approval:
        date_key = self.clock().strftime("%Y%m%d")
        now = self.clock()
        approval = Approval(
            id=f"AP-{now.strftime('%m%d')}-{self.store.next_seq('approval:' + date_key):02d}",
            cycle_id=result.cycle_id,
            task_ids=[t.id for t in result.needs_owner],
            chat_id=chat_id,
            created_at=iso(now) or "",
        )
        for task in result.needs_owner:
            task.approval_id = approval.id
            self.store.save_task(task)
        self.store.save_approval(approval)
        return approval

    # ------------------------------------------------------------------
    # 授权
    # ------------------------------------------------------------------

    def handle_card_action(self, value: Dict[str, Any], operator_open_id: str) -> CardActionReply:
        approval_id = str((value or {}).get("approval_id") or "")
        action = str((value or {}).get("action") or "")
        task_id = str((value or {}).get("task_id") or "")
        approval = self.store.get_approval(approval_id)
        if not approval:
            return CardActionReply(toast_type="error", toast_content="这张卡片对应的授权记录已不存在")

        owner = self.cfg.policy.owner_open_id
        if operator_open_id != owner:
            log.warning("非授权人操作授权卡片：%s (%s)", operator_open_id, action)
            return CardActionReply(
                toast_type="error",
                toast_content=f"只有 {self.cfg.owner_name} 能处理这项授权，你的操作未被采纳",
            )

        targets = [task_id] if action in ("approve", "reject") and task_id else list(approval.task_ids)
        approve = action in ("approve", "approve_all")
        if action not in ("approve", "reject", "approve_all", "reject_all"):
            return CardActionReply(toast_type="error", toast_content="未知操作")

        handled: List[Task] = []
        for tid in targets:
            task = self.store.get_task(tid)
            if not task or task.approval_id != approval.id:
                continue
            if approve:
                task.status = STATUS_QUEUED
                task.touch(self.clock())
                self.store.save_task(task)
                if dispatcher.dispatch_task(self.transport, self.cfg, task, approval.chat_id):
                    task.status = STATUS_DISPATCHED
                else:
                    task.status = STATUS_BLOCKED
            else:
                task.status = STATUS_REJECTED
            task.touch(self.clock())
            self.store.save_task(task)
            handled.append(task)

        remaining = [t for t in self.store.list_tasks(cycle_id=approval.cycle_id) if t.status == STATUS_AWAITING]
        approval.decided_by = self.cfg.owner_name
        if not remaining:
            approval.status = "approved" if approve else "rejected"
            approval.decided_at = iso(self.clock())
        self.store.save_approval(approval)

        if handled:
            verb = "已批准并派发" if approve else "已驳回"
            self.transport.send_text(
                approval.chat_id,
                verb + "：" + "、".join(t.id for t in handled),
            )

        decided_tasks = self.store.list_tasks(cycle_id=approval.cycle_id)
        card = dispatcher.build_decided_card(
            self.cfg,
            approval.cycle_id,
            self.store.cycle_goal(approval.cycle_id),
            decided_tasks,
            self.cfg.owner_name,
        )
        return CardActionReply(
            toast_type="success",
            toast_content=("已批准" if approve else "已驳回") + f" {len(handled)} 项",
            card=card,
        )

    def _owner_decision(self, msg: IncomingMessage, text: str, approve: bool) -> None:
        m = re.search(r"(T-\d{4}-\d{2})", text)
        if not m:
            self.transport.send_text(msg.chat_id, "带上任务号，例如 `/批准 T-1203-01`")
            return
        if msg.sender_open_id and msg.sender_open_id != self.cfg.policy.owner_open_id:
            self.transport.send_text(msg.chat_id, f"这项决策要 {self.cfg.owner_name} 本人确认。")
            return
        task = self.store.get_task(m.group(1))
        if not task:
            self.transport.send_text(msg.chat_id, f"找不到 {m.group(1)}")
            return
        value = {
            "action": "approve" if approve else "reject",
            "approval_id": task.approval_id or "",
            "task_id": task.id,
        }
        if not task.approval_id:
            # 没有卡片流程的历史任务：直接改状态
            task.status = STATUS_DISPATCHED if approve else STATUS_REJECTED
            task.touch(self.clock())
            self.store.save_task(task)
            self.transport.send_text(msg.chat_id, f"{task.id} 已{'派发' if approve else '驳回'}。")
            return
        reply = self.handle_card_action(value, msg.sender_open_id)
        self.transport.send_text(msg.chat_id, reply.toast_content or "已处理")

    def _list_pending(self, msg: IncomingMessage) -> None:
        pending = self.store.pending_approvals()
        if not pending:
            self.transport.send_text(msg.chat_id, "没有待授权的决策。")
            return
        lines = [f"待授权 {len(pending)} 组："]
        for ap in pending:
            tasks = [self.store.get_task(t) for t in ap.task_ids]
            titles = "；".join(f"{t.id} {t.title}" for t in tasks if t)
            lines.append(f"· {ap.id}（{ap.cycle_id}）{titles}")
        self.transport.send_text(msg.chat_id, "\n".join(lines))

    # ------------------------------------------------------------------
    # 任务回报
    # ------------------------------------------------------------------

    def _reassign(self, msg: IncomingMessage, text: str) -> None:
        """把没做完的任务改派给别的岗位。

        岗位调整后，旧任务常留在原负责人名下挂着；这条命令让 CEO / 总组长
        一句话完成「换人」，并重新走派发与回执流程。
        """

        m = re.search(r"(T-\d{4}-\d{2})", text)
        if not m:
            self.transport.send_text(
                msg.chat_id, "带上任务号，例如：`/改派 T-1203-58 employee1`"
            )
            return
        task = self.store.get_task(m.group(1))
        if not task:
            self.transport.send_text(msg.chat_id, f"找不到 {m.group(1)}")
            return

        lead = self.cfg.bot(self.cfg.lead_key) if self.cfg.lead_key else None
        allowed = {self.cfg.policy.owner_open_id}
        if lead and lead.open_id:
            allowed.add(lead.open_id)
        if msg.sender_open_id and msg.sender_open_id not in allowed:
            self.transport.send_text(msg.chat_id, "改派只接受 CEO 或总组长操作。")
            return

        if task.status in (STATUS_DONE, STATUS_ARCHIVED, STATUS_EXPIRED):
            self.transport.send_text(msg.chat_id, f"{task.id} 已结束（{task.status}），不用改派。")
            return
        if task.status == STATUS_AWAITING:
            self.transport.send_text(msg.chat_id, f"{task.id} 还在等你授权，先批准或驳回再改派。")
            return

        key = text[m.end():].strip().split()[0] if text[m.end():].strip() else ""
        target = self.cfg.member(key) or self.cfg.bot(key)
        if target is None:
            keys = "、".join(self.cfg.roster())
            self.transport.send_text(msg.chat_id, f"名册里没有「{key}」。可选：{keys}")
            return
        if isinstance(target, Bot) and not target.assignable():
            if target.ack_mode == "channel":
                reason = f"{target.name} 是只发不收的通知通道，不接任务；请改派给执行位。"
            else:
                reason = (
                    f"{target.name} 不接自动派发（没有任务回执协议）：请人工/系统转交，"
                    "系统不计入「未接单」。"
                )
            self.transport.send_text(msg.chat_id, reason)
            return

        task.assignee = target.key
        task.status = STATUS_QUEUED
        task.detail = re.sub(r"\n?\[未接单\][^\n]*", "", task.detail).strip()
        task.touch(self.clock())
        for prefix in ("ack_nudge:", "ack_escalated:", "nudge:", "escalated:"):
            self.store.set_meta(prefix + task.id, "" if prefix.endswith("escalated:") else "0")
        self.store.save_task(task)

        sent = dispatcher.dispatch_task(self.transport, self.cfg, task, msg.chat_id)
        task.status = STATUS_DISPATCHED if sent else STATUS_BLOCKED
        task.touch(self.clock())
        self.store.save_task(task)

        role = target.role if isinstance(target, Bot) and target.role else "、".join(
            getattr(target, "roles", []) or []
        )
        self.transport.send_text(
            msg.chat_id,
            f"已改派 {task.id} → {target.name}"
            + (f"（{role}）" if role else "")
            + ("" if sent else "；派发失败，已标阻塞"),
        )

    def _task_arg(self, msg: IncomingMessage, text: str) -> Optional[Task]:
        m = re.search(r"(T-\d{4}-\d{2})", text)
        if not m:
            self.transport.send_text(
                msg.chat_id,
                "带上任务号，例如 `/ack T-1203-01`（领取）、`/done T-1203-01`（完成）、"
                "`/block T-1203-01 原因`（卡住）。任务号在上一条任务消息的开头。",
            )
            return None
        task = self.store.get_task(m.group(1))
        if not task:
            self.transport.send_text(msg.chat_id, f"找不到 {m.group(1)}")
        return task

    def _finish(self, msg: IncomingMessage, text: str) -> None:
        task = self._task_arg(msg, text)
        if not task:
            return
        task.status = STATUS_DONE
        task.touch(self.clock())
        self.store.save_task(task)
        who = dispatcher.display_name(self.cfg, task.assignee)
        # 验收由协调机器人自己收口，不再让 owner 再验一遍
        self.transport.send_text(
            msg.chat_id,
            f"✅ {task.id} 已关闭（{who}）：{task.title}\n"
            f"验收口径：{task.acceptance or '按回报关闭'}；不认可回 `/reopen {task.id}` 重开。",
        )

    def _reopen(self, msg: IncomingMessage, text: str) -> None:
        task = self._task_arg(msg, text)
        if not task:
            return
        task.status = STATUS_DISPATCHED
        task.touch(self.clock())
        self.store.save_task(task)
        # 重开要真的再通知一次执行人，否则只是台账改了个状态
        sent = dispatcher.dispatch_task(self.transport, self.cfg, task, msg.chat_id)
        self.transport.send_text(
            msg.chat_id,
            f"↩️ {task.id} 已重开" + ("，已重新通知执行人。" if sent else "，但执行人没配上，需人工跟进。"),
        )

    def _ack(self, msg: IncomingMessage, text: str) -> None:
        task = self._task_arg(msg, text)
        if not task:
            return
        task.status = STATUS_ACKED
        task.touch(self.clock())
        self.store.save_task(task)
        self.transport.send_text(msg.chat_id, f"👌 {task.id} 已认领，截止 {task.due or '未定'}")

    def _block(self, msg: IncomingMessage, text: str) -> None:
        task = self._task_arg(msg, text)
        if not task:
            return
        reason = re.sub(r"^/(阻塞|block)\s*T-\d{4}-\d{2}\s*", "", text).strip() or "未说明原因"
        task.status = STATUS_BLOCKED
        task.detail = (task.detail + f"\n[阻塞] {reason}").strip()
        task.touch(self.clock())
        self.store.save_task(task)
        mention = dispatcher.mention_for(self.cfg, task.assignee)
        self.transport.send_text(
            msg.chat_id,
            f"⚠️ {task.id} 卡住了：{reason}\n"
            + (f"{mention.render()} " if mention else "")
            + f"需要 {self.cfg.owner_name} 决定的话我会发授权卡片。",
        )

    def _archive_all(self, msg: IncomingMessage) -> None:
        """清空在手任务：全部转归档，不动历史记录。

        用户要「全清」时得有个他能自己按的按钮，而不是只能找我删库。
        """

        tasks = self._open_tasks()
        for task in tasks:
            task.status = STATUS_ARCHIVED
            task.touch(self.clock())
            self.store.save_task(task)
        self.transport.send_text(
            msg.chat_id,
            f"🧹 已清空 {len(tasks)} 条在手任务（转归档，历史可查）。发 `/计划 <目标>` 重新开始。",
        )

    # ------------------------------------------------------------------
    # 定时与巡检
    # ------------------------------------------------------------------

    def daily_plan(self, chat_id: str, source: str = "") -> PlanResult:
        """早间播报：只播在手任务与待授权，不重复造任务。

        以前这里会拿「在手任务标题」再喂给 planner，结果是每天早上把昨天的任务
        重新拆一遍：负责人被 @ 第二次、授权卡片再来一张。任务已经存在，
        早上要做的是提醒和排序，不是重新计划。
        """

        open_tasks = self._open_tasks()
        pending = self.store.pending_approvals()
        if not open_tasks and not pending:
            # 空手就闭嘴：启动瞬间、周末、忙碌日都会触发这里，
            # 没人想在群里每天收到一条「今天没事做」。
            log.info("每日播报跳过：没有在手任务也没有待授权")
            return PlanResult(cycle_id="-", goal="空闲", tasks=[], needs_owner=[], auto=[], planner="none")

        lines = ["☀️ 早上好，今日安排如下：", dispatcher.render_status(self.cfg, open_tasks)]
        if pending:
            lines.append(f"另有 {len(pending)} 组决策等你授权：")
            lines += [
                f"· {ap.id} " + "、".join(t for t in ap.task_ids)
                for ap in pending[:5]
            ]
        self.transport.send_text(chat_id, "\n".join(lines))
        return PlanResult(
            cycle_id="digest",
            goal="今日播报",
            tasks=open_tasks,
            needs_owner=[],
            auto=[],
            planner="digest",
        )

    def sweep(self) -> List[str]:
        if self._paused():
            return []
        now = self.clock()
        actions: List[str] = []
        chat_id = self.cfg.chats[0] if self.cfg.chats else ""

        for task in self._open_tasks():
            due = _parse_dt(task.due)
            if not due or due > now:
                continue
            key = f"remind:{task.id}"
            last = _parse_dt(self.store.get_meta(key))
            if last and (now - last) < timedelta(hours=4):
                continue
            self.store.set_meta(key, iso(now) or "")
            mention = dispatcher.mention_for(self.cfg, task.assignee)
            self.transport.send_text(
                chat_id,
                f"⏰ {task.id} 已逾期（截止 {dispatcher.fmt_due(task.due)}）：{task.title}\n"
                + (mention.render() if mention else task.assignee)
                + f" 请更新：/done {task.id} 或 /block {task.id} 原因",
            )
            actions.append(f"逾期提醒 {task.id}")

        # 派下去没人接单：重发并要求 /ack 确认，两次不接才升级给 owner
        ack_limit = timedelta(minutes=self.cfg.policy.ack_timeout_minutes)
        for task in self._open_tasks():
            if task.status != STATUS_DISPATCHED:
                continue
            target_bot = self.cfg.bot(task.assignee)
            if target_bot is None or target_bot.ack_mode != "ack":
                # 人不需要 15 分钟回执；工单机器人按「已接单」回执；人工转交位没有通道。
                continue
            sent_at = _parse_dt(task.updated_at)
            if not sent_at or (now - sent_at) < ack_limit:
                continue
            key = f"ack_nudge:{task.id}"
            count = int(self.store.get_meta(key, "0") or 0)
            if count < self.cfg.policy.ack_retries:
                self.store.set_meta(key, str(count + 1))
                self.transport.send_text(
                    chat_id,
                    f"⏳ {task.id} 下发了 {self.cfg.policy.ack_timeout_minutes} 分钟还没人接单，"
                    f"重发一次（第 {count + 1}/{self.cfg.policy.ack_retries} 次）。",
                )
                dispatcher.dispatch_task(self.transport, self.cfg, task, chat_id)
                task.touch(now)
                self.store.save_task(task)
                actions.append(f"重发未接单 {task.id}")
            elif not self.store.get_meta(f"ack_escalated:{task.id}"):
                self.store.set_meta(f"ack_escalated:{task.id}", "1")
                task.status = STATUS_BLOCKED
                task.detail = (task.detail + "\n[未接单] 重发两次仍无 /ack。").strip()
                task.touch(now)
                self.store.save_task(task)
                self.transport.send_text(
                    chat_id,
                    f"⚠️ {task.id} 重发两次仍没人接单（{dispatcher.display_name(self.cfg, task.assignee)}）："
                    f"{task.title}\n需要你定：换人、你自己做、还是砍掉。",
                )
                actions.append(f"未接单升级 {task.id}")

        # 卡住的活：催执行人，不催 owner；催两次仍无动静才升级一次
        stale_hours = 8
        for task in self._open_tasks():
            if task.status not in (STATUS_DISPATCHED, STATUS_ACKED):
                continue
            updated = _parse_dt(task.updated_at)
            if not updated or (now - updated) < timedelta(hours=stale_hours):
                continue
            due = _parse_dt(task.due)
            if due and due <= now:
                continue  # 逾期由下面的逾期提醒负责，别重复催
            key = f"nudge:{task.id}"
            count = int(self.store.get_meta(key, "0") or 0)
            if count < 2:
                self.store.set_meta(key, str(count + 1))
                self.store.set_meta(f"nudge_at:{task.id}", iso(now) or "")
                mention = dispatcher.mention_for(self.cfg, task.assignee)
                self.transport.send_text(
                    chat_id,
                    f"👀 {task.id} 还挂着（截止 {dispatcher.fmt_due(task.due)}）：{task.title}\n"
                    + (mention.render() if mention else task.assignee)
                    + f" 进展如何？做完 /done {task.id}，卡住 /block {task.id} 原因。",
                )
                task.touch(self.clock())  # 重置计时：下一轮 8 小时后再催
                self.store.save_task(task)
                actions.append(f"跟进提醒 {task.id}")
            elif not self.store.get_meta(f"escalated:{task.id}"):
                self.store.set_meta(f"escalated:{task.id}", "1")
                self.transport.send_text(
                    chat_id,
                    f"⚠️ {task.id} 催了两次仍没进展，需要你定：继续等、换人、还是砍掉？",
                )
                actions.append(f"升级 {task.id}")

        for ap in self.store.pending_approvals():
            created = _parse_dt(ap.created_at)
            if not created:
                continue
            waited = now - created
            limit = timedelta(minutes=self.cfg.policy.approval_timeout_minutes)
            if waited < limit:
                continue
            key = f"approval_remind:{ap.id}"
            if not self.store.get_meta(key):
                self.store.set_meta(key, iso(now) or "")
                tasks = [self.store.get_task(t) for t in ap.task_ids]
                lines = [f"· {t.id} {t.title}" for t in tasks if t]
                self.transport.send_text(
                    ap.chat_id,
                    f"⏳ 授权还等着你（{ap.id}）：\n" + "\n".join(lines) + "\n回复 `/批准 T-xxxx` 或 `/驳回 T-xxxx 原因`",
                )
                actions.append(f"授权提醒 {ap.id}")
            elif waited > limit * 2:
                ap.status = "expired"
                ap.decided_at = iso(now)
                ap.note = "超时未处理"
                self.store.save_approval(ap)
                for tid in ap.task_ids:
                    task = self.store.get_task(tid)
                    if task and task.status == STATUS_AWAITING:
                        task.status = STATUS_EXPIRED
                        task.touch(self.clock())
                        self.store.save_task(task)
                self.transport.send_text(ap.chat_id, f"⌛ {ap.id} 超时未批，相关任务已转「过期」，需要重新发起计划。")
                actions.append(f"授权过期 {ap.id}")
        return actions

    def weekly_summary(self, chat_id: str) -> None:
        since = iso(self.clock() - timedelta(days=7)) or ""
        tasks = self.store.list_tasks(limit=500)
        week = [t for t in tasks if t.created_at >= since]
        done = [t for t in week if t.status == STATUS_DONE]
        blocked = [t for t in week if t.status == STATUS_BLOCKED]
        rejected = [t for t in week if t.status == STATUS_REJECTED]
        lines = [
            f"📊 近 7 天：新建 {len(week)} 项，完成 {len(done)} 项，"
            f"阻塞 {len(blocked)} 项，被驳回 {len(rejected)} 项",
        ]
        per: Dict[str, int] = {}
        for t in done:
            per[t.assignee] = per.get(t.assignee, 0) + 1
        if per:
            lines.append("完成分布：" + "，".join(
                f"{dispatcher.display_name(self.cfg, k)} {v}" for k, v in sorted(per.items(), key=lambda kv: -kv[1])
            ))
        self.transport.send_text(chat_id, "\n".join(lines))

    # ------------------------------------------------------------------

    def _open_tasks(self) -> List[Task]:
        return self.store.list_tasks(statuses=OPEN_STATUSES)

    def _paused(self) -> bool:
        return self.store.get_meta("paused", "0") == "1"


def _no_thread():
    from .transport import suppress_thread

    return suppress_thread()


def _parse_dt(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
