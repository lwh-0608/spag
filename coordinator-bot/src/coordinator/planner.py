"""计划生成：LLM 优先，规则兜底。

两种 planner 输出同一个 `PlanDraft`，engine 不需要知道是谁算的。
LLM 的输出一律当**不可信数据**处理：形状、枚举、人数、时长、负责人
全部逐项校验，任何一项不合规就丢掉该项；全军覆没则回退规则 planner。
这样最坏情况是「计划朴素」，而不是「机器人把乱七八糟的任务派出去」。
"""

from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from .config import Bot, Config, Member
from .models import PRIORITIES, TASK_KINDS, PlanDraft, Task

log = logging.getLogger(__name__)

MAX_TITLE = 60
MAX_DETAIL = 400
MAX_EST_HOURS = 40.0
MIN_EST_HOURS = 0.25


@dataclass
class PlanContext:
    goal: str
    now: datetime
    source: str = ""
    members: List[Member] = field(default_factory=list)
    bots: List[Bot] = field(default_factory=list)
    workload: Dict[str, Dict[str, float]] = field(default_factory=dict)
    open_tasks: List[Task] = field(default_factory=list)
    max_tasks: int = 6

    def roster_keys(self) -> List[str]:
        return [m.key for m in self.members] + [b.key for b in self.bots]

    def name_of(self, key: str) -> str:
        m = next((x for x in self.members if x.key == key), None)
        if m:
            return m.name
        b = next((x for x in self.bots if x.key == key), None)
        return b.name if b else key

    def load_hours(self, key: str) -> float:
        return float(self.workload.get(key, {}).get("hours", 0.0))


class Planner:
    name = "base"

    def plan(self, ctx: PlanContext) -> PlanDraft:  # pragma: no cover - 接口
        raise NotImplementedError


# --------------------------------------------------------------------------
# 规则 planner
# --------------------------------------------------------------------------

SPLIT_RE = re.compile(r"[；;\n]+|(?:，|,)?(?:然后|接着|另外|同时|并且)\s*")

BOT_HINTS = {
    "自动": 3, "推送": 3, "抓取": 2, "爬": 2, "报表": 3, "汇总": 2,
    "提醒": 3, "定时": 3, "同步": 2, "监控": 2, "导出": 2, "生成": 1,
    "文档": 1, "表格": 2,
}

KIND_HINTS = {
    "review": ("审核", "复核", "校对", "检查"),
    "report": ("汇报", "总结", "报告", "复盘", "周报"),
    "decision": ("拍板", "决策", "定方案", "选型", "确认方案"),
    "external": ("客户", "对外", "甲方", "供应商", "发布", "公众号", "报价"),
    "plan": ("计划", "排期", "方案", "规划", "拆解"),
}

PRIORITY_HINTS = {
    "P0": ("今天", "立刻", "马上", "紧急", "上午之前", "deadline"),
    "P1": ("明天", "本周", "尽快", "优先"),
}


def _split_clauses(goal: str) -> List[str]:
    parts = [p.strip(" 。.") for p in SPLIT_RE.split(goal) if p and p.strip(" 。.")]
    return parts or [goal.strip()]


def _guess_kind(text: str) -> str:
    for kind, words in KIND_HINTS.items():
        if any(w in text for w in words):
            return kind
    return "execute"


def _guess_priority(text: str) -> str:
    for prio, words in PRIORITY_HINTS.items():
        if any(w in text for w in words):
            return prio
    return "P2"


def _score_member(text: str, member: Member) -> float:
    score = 0.0
    for skill in member.skills:
        if skill and skill in text:
            score += 3.0
    for role in member.roles:
        if role and role in text:
            score += 2.0
    return score


def _score_bot(text: str, bot: Bot) -> float:
    score = 0.0
    for cap in bot.capabilities:
        if cap and cap in text:
            score += 4.0
    for hint, weight in BOT_HINTS.items():
        if hint in text:
            score += weight * 0.5
    return score


def _next_due(now: datetime, hours: float) -> str:
    days = 1 if hours <= 6 else 2
    due = now.astimezone(timezone.utc) + timedelta(days=days)
    return due.replace(hour=10, minute=0, second=0, microsecond=0).isoformat(timespec="seconds")


class RulePlanner(Planner):
    """无 LLM 也能用：按技能命中 + 在手负载做分配。"""

    name = "rule"

    def plan(self, ctx: PlanContext) -> PlanDraft:
        clauses = _split_clauses(ctx.goal)[: ctx.max_tasks]
        draft = PlanDraft(goal=ctx.goal, planner=self.name)
        load: Dict[str, float] = {k: ctx.load_hours(k) for k in ctx.roster_keys()}

        for clause in clauses:
            text = clause[:120]
            kind = _guess_kind(text)
            priority = _guess_priority(text)
            est = 0.5 if len(text) <= 12 else 1.0 if len(text) <= 30 else 2.0

            best_bot = max(
                ((_score_bot(text, b), b) for b in ctx.bots), default=(0.0, None), key=lambda x: x[0]
            )
            best_member = max(
                ((_score_member(text, m), m) for m in ctx.members),
                default=(0.0, None),
                key=lambda x: x[0],
            )

            target: Optional[str] = None
            if best_bot[1] is not None and best_bot[0] >= 2.0 and best_bot[0] >= best_member[0]:
                target = best_bot[1].key
            elif best_member[1] is not None:
                # 技能命中优先；都不命中时挑负载最轻的人
                if best_member[0] > 0:
                    target = best_member[1].key
                else:
                    target = min(
                        (m.key for m in ctx.members),
                        key=lambda k: load.get(k, 0.0),
                        default=None,
                    )
            else:
                target = next(iter(ctx.roster_keys()), None)

            if not target:
                draft.warnings.append(f"没有可分配对象，跳过：{text}")
                continue

            load[target] = load.get(target, 0.0) + est
            draft.tasks.append(
                {
                    "title": text[:MAX_TITLE],
                    "detail": f"由 {ctx.source or '群消息'} 拆解出的子任务：{text}",
                    "assignee": target,
                    "kind": kind,
                    "priority": priority,
                    "est_hours": est,
                    "due": _next_due(ctx.now, est),
                    "acceptance": "完成并把结果贴回群里（或给出可点开的链接）",
                }
            )

        if not draft.tasks:
            draft.warnings.append("计划为空：没解析出可执行子任务")
        return draft


# --------------------------------------------------------------------------
# LLM planner
# --------------------------------------------------------------------------

SYSTEM_PROMPT = """你是企业协作群的计划调度助手。根据目标、成员名册和在手负载，
把目标拆成可独立执行、可验收的任务，并指派到具体的人或机器人。

硬性要求：
1. 只输出 JSON，不要解释、不要 markdown 代码块。
2. 结构：{"tasks":[{"title":..,"detail":..,"assignee":..,"kind":..,"priority":..,
   "est_hours":..,"due":"ISO8601","acceptance":..}],"notes":".."}
3. assignee 必须是给定 roster 里的 key，不许编造。
4. kind ∈ %KINDS%；priority ∈ %PRIOS%。
5. 任务数 ≤ %MAX_TASKS%，每条 title ≤ 40 字，est_hours 0.25–40。
6. 分配时兼顾：技能匹配 > 在手负载轻；机器人适合抓取/推送/汇总/定时类工作。
7. 涉及对外、花钱、权限、上线这类事项照常写出来，但不要自己决定要不要做——
   授权由系统判断。
"""


class LLMPlanner(Planner):
    name = "llm"

    def __init__(self, cfg: Config, api_key: str, fallback: Optional[Planner] = None):
        self.cfg = cfg
        self.api_key = api_key
        self.fallback = fallback or RulePlanner()

    # ---- 调用 ----

    def _chat(self, messages: List[Dict[str, str]]) -> str:
        url = self.cfg.llm.base_url.rstrip("/") + "/chat/completions"
        body = json.dumps(
            {
                "model": self.cfg.llm.model,
                "temperature": self.cfg.llm.temperature,
                "messages": messages,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.cfg.llm.timeout_seconds) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        return payload["choices"][0]["message"]["content"]

    def _prompt(self, ctx: PlanContext) -> List[Dict[str, str]]:
        roster_lines = []
        for m in ctx.members:
            roster_lines.append(
                f"- {m.key}（人）技能:{'/'.join(m.skills) or '-'} 角色:{'/'.join(m.roles) or '-'} "
                f"在手:{ctx.load_hours(m.key):g}h 每日上限:{m.capacity_hours:g}h"
            )
        for b in ctx.bots:
            roster_lines.append(
                f"- {b.key}（机器人）能力:{'/'.join(b.capabilities) or '-'} 在手:{ctx.load_hours(b.key):g}h"
            )
        open_lines = [f"- {t.id} {t.title} → {t.assignee}（{t.priority}）" for t in ctx.open_tasks[:20]]
        user = (
            f"目标：{ctx.goal}\n"
            f"当前时间：{ctx.now.isoformat(timespec='minutes')}\n\n"
            "名册：\n" + ("\n".join(roster_lines) or "（空）") + "\n\n"
            "在手任务：\n" + ("\n".join(open_lines) or "（无）") + "\n\n"
            f"最多 {ctx.max_tasks} 条任务。"
        )
        system = (
            SYSTEM_PROMPT.replace("%KINDS%", ",".join(TASK_KINDS))
            .replace("%PRIOS%", ",".join(PRIORITIES))
            .replace("%MAX_TASKS%", str(ctx.max_tasks))
        )
        return [{"role": "system", "content": system}, {"role": "user", "content": user}]

    def plan(self, ctx: PlanContext) -> PlanDraft:
        try:
            content = self._chat(self._prompt(ctx))
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, KeyError) as exc:
            log.warning("LLM 调用失败，回退规则 planner：%s", exc)
            draft = self.fallback.plan(ctx)
            draft.warnings.append(f"LLM 不可用（{type(exc).__name__}），已用规则 planner")
            return draft

        try:
            raw = parse_json_loose(content)
        except ValueError as exc:
            log.warning("LLM 输出不是 JSON：%s", exc)
            draft = self.fallback.plan(ctx)
            draft.warnings.append("LLM 输出不是合法 JSON，已用规则 planner")
            return draft

        draft = PlanDraft(goal=ctx.goal, planner=self.name)
        draft.notes = str(raw.get("notes") or "")[:300]
        for item in (raw.get("tasks") or [])[: ctx.max_tasks]:
            ok, value, why = coerce_task(item, ctx)
            if ok:
                draft.tasks.append(value)
            else:
                draft.warnings.append(why)

        if not draft.tasks:
            log.warning("LLM 输出没有任何可用任务，回退规则 planner")
            fallback = self.fallback.plan(ctx)
            fallback.warnings.extend(draft.warnings)
            fallback.warnings.append("LLM 产出的任务全部校验不过，已用规则 planner")
            return fallback
        return draft


# --------------------------------------------------------------------------
# 解析与校验
# --------------------------------------------------------------------------

FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.S)


def parse_json_loose(content: str) -> Dict[str, Any]:
    text = content.strip()
    m = FENCE_RE.search(text)
    if m:
        text = m.group(1).strip()
    if not text.startswith("{"):
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end <= start:
            raise ValueError("没有 JSON 对象")
        text = text[start : end + 1]
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("顶层不是对象")
    return data


def coerce_task(item: Any, ctx: PlanContext) -> tuple[bool, Dict[str, Any], str]:
    if not isinstance(item, dict):
        return False, {}, "任务不是对象，已丢弃"

    def text(key: str, limit: int) -> str:
        value = item.get(key)
        return str(value).strip()[:limit] if value is not None else ""

    title = text("title", MAX_TITLE)
    if len(title) < 2:
        return False, {}, "任务标题为空，已丢弃"

    assignee = text("assignee", 40)
    if assignee not in ctx.roster_keys():
        return False, {}, f"assignee「{assignee}」不在名册，已丢弃任务：{title}"

    kind = text("kind", 20) or "execute"
    if kind not in TASK_KINDS:
        return False, {}, f"任务类型「{kind}」非法，已丢弃任务：{title}"

    priority = text("priority", 4) or "P2"
    if priority not in PRIORITIES:
        priority = "P2"

    try:
        est = float(item.get("est_hours") or 1.0)
    except (TypeError, ValueError):
        est = 1.0
    est = max(MIN_EST_HOURS, min(MAX_EST_HOURS, est))

    due = text("due", 40)
    if due:
        try:
            due = _normalize_due(due)
        except ValueError:
            due = ""
    if not due:
        due = _next_due(ctx.now, est)

    return (
        True,
        {
            "title": title,
            "detail": text("detail", MAX_DETAIL),
            "assignee": assignee,
            "kind": kind,
            "priority": priority,
            "est_hours": round(est, 2),
            "due": due,
            "acceptance": text("acceptance", 200) or "完成并回报结果",
        },
        "",
    )


def _normalize_due(due: str) -> str:
    raw = due.replace("Z", "+00:00")
    dt = datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def build_planner(cfg: Config) -> Planner:
    rule = RulePlanner()
    if not cfg.llm.enabled:
        return rule
    import os

    key = os.environ.get(cfg.llm.api_key_env, "")
    if not key:
        log.warning("llm.enabled=true 但环境变量 %s 为空，使用规则 planner", cfg.llm.api_key_env)
        return rule
    return LLMPlanner(cfg, key, fallback=rule)
