"""重要决策判定：哪些任务必须等 Levi 点「批准」。

这是整个机器人唯一的安全阀，所以规则写得又直又硬：
只要命中任意一条，就不许自动派发，必须走授权卡片。

判定只读任务字段，不读聊天上下文——同样的任务不管谁提的、怎么说，
结论一致，方便事后审计。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List

from .config import Config, PolicyConfig
from .models import TASK_KINDS

# 金额：¥ / 元 / RMB / 预算 / 报价数字。出现就说明这件事会花钱或收钱。
RE_MONEY = re.compile(r"(¥|￥|\d+\s*(元|块|万元|k\b|RMB|USD|美元))", re.IGNORECASE)


@dataclass
class Decision:
    needs_approval: bool = False
    reasons: List[str] = field(default_factory=list)

    def add(self, reason: str) -> None:
        self.needs_approval = True
        if reason not in self.reasons:
            self.reasons.append(reason)


def evaluate(
    *,
    title: str,
    detail: str = "",
    acceptance: str = "",
    kind: str = "execute",
    priority: str = "P2",
    est_hours: float = 1.0,
    risk_label: str = "",
    policy: PolicyConfig | None = None,
) -> Decision:
    pol = policy or PolicyConfig()
    d = Decision()

    if kind not in TASK_KINDS:
        d.add(f"未知任务类型 {kind}，按需授权处理")
    if kind in pol.require_approval_kinds:
        d.add(f"任务类型 {kind} 默认需授权")

    if priority == "P0":
        d.add("P0 优先级")

    if est_hours > pol.max_auto_hours:
        d.add(f"预估 {est_hours:g}h 超过自动派发上限 {pol.max_auto_hours:g}h")

    haystack = " ".join([title, detail, acceptance, risk_label])
    hits = [kw for kw in pol.risky_keywords if kw in haystack]
    if hits:
        d.add("涉及敏感事项：" + "、".join(hits[:4]))

    if RE_MONEY.search(haystack):
        d.add("涉及金额/预算")

    return d


def describe(decision: Decision) -> str:
    return "；".join(decision.reasons) if decision.reasons else "无"
