"""把计划变成群里的消息：@ 人、驱动别的机器人、给 Levi 发授权卡片。

文案原则：
- 每条任务自带 ID 与回报指令，群里任何人能直接在消息上跟进；
- 授权卡片写清「为什么需要你批」，不写「系统认为敏感」这种黑箱话；
- 机器人被驱动时用结构化 payload，不靠解析自然语言。
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .config import Bot, Config, Member
from .models import PlanResult, Task
from .transport import Mention, Transport, suppress_thread

MAX_LINES = 12


def resolve_target(cfg: Config, key: str) -> Optional[Member | Bot]:
    return cfg.member(key) or cfg.bot(key)


def mention_for(cfg: Config, key: str) -> Optional[Mention]:
    target = resolve_target(cfg, key)
    if target is None:
        return None
    if isinstance(target, (Member, Bot)) and target.open_id:
        return Mention(open_id=target.open_id, name=target.name)
    return None


def display_name(cfg: Config, key: str) -> str:
    target = resolve_target(cfg, key)
    return target.name if target else key


def fmt_due(due: Optional[str]) -> str:
    if not due:
        return "未定"
    try:
        dt = datetime.fromisoformat(due.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        return due
    local = dt.astimezone()
    return local.strftime("%m-%d %H:%M")


def render_assignment(cfg: Config, task: Task) -> str:
    who = display_name(cfg, task.assignee)
    mention = mention_for(cfg, task.assignee)
    target = resolve_target(cfg, task.assignee)
    role = ""
    if isinstance(target, Bot):
        role = target.role
    elif isinstance(target, Member):
        role = "、".join(target.roles)
    head = f"【任务 {task.id}】{task.priority} · 约 {task.est_hours:g}h · 截止 {fmt_due(task.due)}"
    lines = [
        head,
        (mention.render() if mention else f"@{who}")
        + (f"（{role}）" if role else "")
        + " 请查收："
        + task.title,
    ]
    if task.detail:
        lines.append("详情：" + task.detail)
    if task.acceptance:
        lines.append("验收：" + task.acceptance)
    if task.approval_id:
        lines.append("授权已通过（" + task.approval_id + "）")
    if isinstance(target, Bot) and target.ack_mode == "ticket":
        lines.append(
            f"回执：回复「已接单 <工单号>」；完成回 /done {task.id}，卡住回 /block {task.id} 原因"
        )
    elif isinstance(target, Bot) and target.ack_mode == "manual":
        lines.append("派发方式：人工转交（无自动通道，不计「未接单」）")
    elif isinstance(target, Bot) and target.ack_mode == "channel":
        lines.append("派发方式：只发不收的通知通道，不接任务")
    else:
        lines.append(
            f"回报：/ack {task.id} 领取 · /done {task.id} 完成 · /block {task.id} 原因"
        )
    return "\n".join(lines)


def render_plan_summary(cfg: Config, result: PlanResult) -> str:
    """回执，不是工作报告。

    用户要的是「知道你收到了、接下来谁盯」，所以第一行永远是「收到」，
    后面只给任务号、派了几条、要他拍几条，以及跟进承诺。
    """

    ids = "、".join(t.id for t in result.tasks[:6])
    if len(result.tasks) > 6:
        ids += f" 等 {len(result.tasks)} 条"
    lines = [
        f"📥 收到：{result.goal[:40]}",
        f"已建 {len(result.tasks)} 条任务：{ids}",
    ]
    if result.needs_owner:
        lines.append(
            f"其中 {len(result.needs_owner)} 条等你拍板（卡片在上），"
            f"{len(result.auto)} 条已直接派下去。"
        )
    else:
        lines.append(f"{len(result.auto)} 条已派下去，没有需要你拍板的。")
    lines.append("我会持续跟进：没动静催执行人，逾期才找你；做完我自动验收关闭。")
    if result.warnings:
        lines.append("⚠️ " + "；".join(result.warnings[:2]))
    return "\n".join(lines)


STATUS_PER_PERSON = 4
STATUS_LIMIT = 12


def render_status(cfg: Config, tasks: List[Task], limit: Optional[int] = STATUS_LIMIT) -> str:
    """在手任务概览。

    人多任务多时会长到看不清，所以每人只列前几条、总量封顶，
    其余折叠成「+N 项」——需要细节就发 `/状态 全部`。
    """

    if not tasks:
        return "当前没有未完成任务。"
    by_assignee: Dict[str, List[Task]] = {}
    for t in tasks:
        by_assignee.setdefault(t.assignee, []).append(t)

    lines = [f"在手任务 {len(tasks)} 项："]
    shown = 0
    per_person = STATUS_PER_PERSON if limit else len(tasks)
    for key, items in by_assignee.items():
        hours = sum(t.est_hours for t in items)
        target = resolve_target(cfg, key)
        role = ""
        if isinstance(target, Bot):
            role = target.role
        elif isinstance(target, Member):
            role = "、".join(target.roles)
        lines.append(
            f"【{display_name(cfg, key)}{(' · ' + role) if role else ''}】{len(items)} 项 / {hours:g}h"
        )
        for t in items[:per_person]:
            if limit and shown >= limit:
                lines.append(f"…还有 {len(tasks) - shown} 项（发 `/状态 全部` 看完整）")
                return "\n".join(lines)
            lines.append(f"· {t.id} {t.title}（{t.priority}，{fmt_due(t.due)}，{t.status}）")
            shown += 1
        if limit and len(items) > STATUS_PER_PERSON:
            lines.append(f"　…另有 {len(items) - STATUS_PER_PERSON} 项")
    return "\n".join(lines)


STATUS_PER_PERSON = 4
STATUS_LIMIT = 12


STATUS_PER_PERSON = 4
STATUS_LIMIT = 12


def render_status(cfg: Config, tasks: List[Task], limit: Optional[int] = STATUS_LIMIT) -> str:
    """在手任务概览。

    人多任务多时会长到看不清，所以每人只列前几条、总量封顶，
    其余折叠成「+N 项」——需要细节就发 `/状态 全部`。
    """

    if not tasks:
        return "当前没有未完成任务。"
    by_assignee: Dict[str, List[Task]] = {}
    for t in tasks:
        by_assignee.setdefault(t.assignee, []).append(t)

    lines = [f"在手任务 {len(tasks)} 项："]
    shown = 0
    per_person = STATUS_PER_PERSON if limit else len(tasks)
    for key, items in by_assignee.items():
        hours = sum(t.est_hours for t in items)
        target = resolve_target(cfg, key)
        role = ""
        if isinstance(target, Bot):
            role = target.role
        elif isinstance(target, Member):
            role = "、".join(target.roles)
        lines.append(
            f"【{display_name(cfg, key)}{(' · ' + role) if role else ''}】{len(items)} 项 / {hours:g}h"
        )
        for t in items[:per_person]:
            if limit and shown >= limit:
                lines.append(f"…还有 {len(tasks) - shown} 项（发 `/状态 全部` 看完整）")
                return "\n".join(lines)
            lines.append(f"· {t.id} {t.title}（{t.priority}，{fmt_due(t.due)}，{t.status}）")
            shown += 1
        if limit and len(items) > STATUS_PER_PERSON:
            lines.append(f"　…另有 {len(items) - STATUS_PER_PERSON} 项")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# 岗位名册
# --------------------------------------------------------------------------

ACK_MODE_LABEL = {
    "ack": "自动派发 · 需 /ack",
    "ticket": "自动派发 · 工单回执",
    "manual": "人工/系统转交 · 不自动派发",
    "channel": "只发不收 · 不接任务",
}


def render_roster(cfg: Config) -> str:
    """把配置里的名册渲染成群内可读的岗位表。

    名册是派发的唯一事实来源；岗位、接单方式与能力都从这里读，
    避免「群里说的岗位」和「实际派发规则」两套。
    """

    lines = ["群岗位名册（拍板 / 执行 / 记录）", ""]
    lines.append("· 协调机器人（值班秘书 · 任务台账）：记录、派发、巡检、催办、授权卡、话题回复转贴；不拆解、不拍板")
    for m in cfg.members:
        roles = "、".join(m.roles) or "成员"
        skills = "、".join(m.skills) or "-"
        lines.append(f"· {m.name}（{roles}）：技能 {skills}；拍板与授权")
    for b in cfg.bots:
        mode = ACK_MODE_LABEL.get(b.ack_mode, b.ack_mode)
        caps = "、".join(b.capabilities) or "-"
        lines.append(f"· {b.name}（{b.role or '未定岗'}）：{mode}；能力 {caps}")
    lines.append("")
    lines.append(
        "规则：拍板只归 CEO；拆解与定岗归总组长；台账只记录与催办；"
        "人工/系统转交位与只发通道不计「未接单」。"
    )
    return "\n".join(lines)


# --------------------------------------------------------------------------
# 授权卡片
# --------------------------------------------------------------------------


def build_approval_card(cfg: Config, approval_id: str, cycle_id: str, goal: str, tasks: List[Task]) -> Dict[str, Any]:
    elements: List[Dict[str, Any]] = [
        {
            "tag": "div",
            "text": {
                "tag": "lark_md",
                "content": f"**目标**：{goal}\n**计划**：{cycle_id} · 共 {len(tasks)} 项需要你拍板",
            },
        },
        {"tag": "hr"},
    ]
    for t in tasks:
        reason = "；".join(t.approval_reasons) or "默认需授权"
        elements.append(
            {
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": (
                        f"**{t.id}** {t.title}\n"
                        f"负责人：{display_name(cfg, t.assignee)}　优先级：{t.priority}　"
                        f"预估：{t.est_hours:g}h　截止：{fmt_due(t.due)}\n"
                        f"需授权原因：{reason}"
                    ),
                },
            }
        )
        elements.append(
            {
                "tag": "action",
                "actions": [
                    {
                        "tag": "button",
                        "text": {"tag": "plain_text", "content": f"批准 {t.id}"},
                        "type": "primary",
                        "value": {"action": "approve", "approval_id": approval_id, "task_id": t.id},
                    },
                    {
                        "tag": "button",
                        "text": {"tag": "plain_text", "content": f"驳回 {t.id}"},
                        "type": "danger",
                        "value": {"action": "reject", "approval_id": approval_id, "task_id": t.id},
                    },
                ],
            }
        )
    elements.append(
        {
            "tag": "action",
            "actions": [
                {
                    "tag": "button",
                    "text": {"tag": "plain_text", "content": "全部批准"},
                    "type": "primary",
                    "value": {"action": "approve_all", "approval_id": approval_id},
                },
                {
                    "tag": "button",
                    "text": {"tag": "plain_text", "content": "全部驳回"},
                    "type": "default",
                    "value": {"action": "reject_all", "approval_id": approval_id},
                },
            ],
        }
    )
    elements.append(
        {
            "tag": "note",
            "elements": [
                {"tag": "plain_text", "content": f"只有 {cfg.owner_name} 的操作会被采纳；超时未批会提醒一次。"}
            ],
        }
    )
    return {
        "config": {"wide_screen_mode": True},
        "header": {
            "template": "orange",
            "title": {"tag": "plain_text", "content": f"需要授权：{len(tasks)} 项任务（{cycle_id}）"},
        },
        "elements": elements,
    }


def build_decided_card(cfg: Config, cycle_id: str, goal: str, tasks: List[Task], decided_by: str) -> Dict[str, Any]:
    lines = [f"**目标**：{goal}", f"**计划**：{cycle_id}", f"**处理人**：{decided_by}", ""]
    for t in tasks:
        flag = {"dispatched": "✅ 已派发", "rejected": "⛔ 已驳回", "expired": "⌛ 已过期"}.get(t.status, t.status)
        lines.append(f"{flag}　{t.id} {t.title} → {display_name(cfg, t.assignee)}")
    return {
        "config": {"wide_screen_mode": True},
        "header": {"template": "blue", "title": {"tag": "plain_text", "content": f"授权结果（{cycle_id}）"}},
        "elements": [{"tag": "div", "text": {"tag": "lark_md", "content": "\n".join(lines)}}],
    }


# --------------------------------------------------------------------------
# 派发
# --------------------------------------------------------------------------


def _bot_payload(cfg: Config, bot: Bot, task: Task) -> Dict[str, Any]:
    text = (
        f"【协调机器人下发】{task.id} {task.title}\n"
        f"负责人：{bot.name}　优先级：{task.priority}　截止：{fmt_due(task.due)}\n"
        f"详情：{task.detail or '-'}\n验收：{task.acceptance or '-'}\n"
        f"完成请回调 POST {os.environ.get('COORDINATOR_CALLBACK_URL', '[CALLBACK_URL]')} "
        f'{{"task_id":"{task.id}","status":"done"}}'
    )
    if bot.transport_kind() == "dispatch_url":
        body = {
            "task_id": task.id,
            "title": task.title,
            "detail": task.detail,
            "priority": task.priority,
            "est_hours": task.est_hours,
            "due": task.due,
            "acceptance": task.acceptance,
            "approval_id": task.approval_id,
            "reply": {"ack": f"/ack {task.id}", "done": f"/done {task.id}"},
        }
        secret = os.environ.get("COORDINATOR_DISPATCH_SECRET", "")
        if secret:
            raw = json.dumps(body, ensure_ascii=False, sort_keys=True).encode("utf-8")
            body["signature"] = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
            body["ts"] = int(time.time())
        return {"kind": "dispatch_url", "payload": body, "text": text}
    return {"kind": "webhook", "payload": {"msg_type": "text", "content": {"text": text}}, "text": text}


def dispatch_task(transport: Transport, cfg: Config, task: Task, chat_id: str) -> bool:
    """派发单条任务。返回是否发出去。

    派给总组长（飞书 CLI）时不能只发群消息：那个会话收不到机器人之间的 @，
    必须落进它的收件箱，工作项才算真的送达。
    """

    target = resolve_target(cfg, task.assignee)
    if target is None:
        return False

    if isinstance(target, Bot) and cfg.lead_key and target.key == cfg.lead_key:
        from . import inbox

        path = inbox.deliver(cfg.lead_inbox_dir, task, source="coordinator")
        transport.send_text(
            chat_id,
            f"📬 {task.id} 已投递总组长收件箱（{path.name}）；"
            f"他开工时会先读收件箱，不需要在群里再 @ 一次。",
        )
        return True

    if isinstance(target, Bot):
        if not target.assignable():
            # 人工转交位没有自动通道：派出去只会制造「已派未确认」的假象
            return False
        kind = target.transport_kind()
        if kind == "mention":
            # 别的机器人未必看得到话题里的消息，所以下发走群平铺
            with suppress_thread():
                transport.send_text(chat_id, render_assignment(cfg, task))
            return True
        if kind in ("dispatch_url", "webhook"):
            built = _bot_payload(cfg, target, task)
            transport.send_to_bot(
                bot_key=target.key,
                payload=built["payload"],
                webhook_url=target.webhook_url,
                dispatch_url=target.dispatch_url,
            )
            transport.send_text(chat_id, f"🤖 已下发给 {target.name}：{task.id} {task.title}")
            return True
        return False

    transport.send_text(chat_id, render_assignment(cfg, task))
    return True


def dispatch_tasks(transport: Transport, cfg: Config, tasks: List[Task], chat_id: str) -> List[str]:
    sent: List[str] = []
    for task in tasks:
        if dispatch_task(transport, cfg, task, chat_id):
            sent.append(task.id)
    return sent
