"""协调机器人的配置加载。

配置来源两层，后者覆盖前者：

1. `config.yaml`（可提交，**不含任何 secret**）；
2. 环境变量（secret 只走这里；也方便 launchd 注入）。

设计约束：
- App Secret 永不出现在配置文件里；配置里只写 `app_secret_env` 指向的环境变量名。
- 名册（members / bots）是「谁能被派活」的唯一事实来源：planner 产出的 assignee
  必须能在这里解析成 mention 目标，否则派发阶段直接拒绝。
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

try:  # PyYAML 是可选依赖：只有读 .yaml 时才需要
    import yaml
except ImportError:  # pragma: no cover - 由 requirements.txt 保证存在
    yaml = None


class ConfigError(ValueError):
    """配置不合法。启动即失败，不带病运行。"""


@dataclass
class Member:
    key: str
    name: str
    open_id: str = ""
    roles: List[str] = field(default_factory=list)
    skills: List[str] = field(default_factory=list)
    capacity_hours: float = 8.0

    def label(self) -> str:
        return f"{self.name}({self.key})"


@dataclass
class Bot:
    """被协调机器人。

    三种驱动方式，按优先级取第一个可用的：
    - `open_id`：自建应用机器人，用 @ 提及下发任务；
    - `dispatch_url`：我们自己的机器人，POST 任务 JSON（HMAC 签名）；
    - `webhook_url`：群自定义机器人，直接以它自己的身份发消息。

    `role` 是岗位名（写进 /岗位 与任务消息）；`ack_mode` 决定怎么确认接单：
    - `ack`：要求回 `/ack T-xxx`，超时重发两次后转阻塞；
    - `ticket`：工单制机器人，回「已接单 <工单号>」即可，不做 15 分钟催办；
    - `manual`：人工/系统转交位（没有 /ack 或工单回执协议），不进入自动派发，
      也不计入「未接单」；
    - `channel`：只发不收的发信/通知通道（webhook、告警推送），不接任务，
      不进入自动派发，也不计入「未接单」。
    """

    key: str
    name: str
    open_id: str = ""
    app_id: str = ""
    dispatch_url: str = ""
    webhook_url: str = ""
    capabilities: List[str] = field(default_factory=list)
    role: str = ""
    ack_mode: str = "ack"

    def transport_kind(self) -> str:
        if self.open_id:
            return "mention"
        if self.dispatch_url:
            return "dispatch_url"
        if self.webhook_url:
            return "webhook"
        return "none"

    def assignable(self) -> bool:
        """能不能被自动派活：人工转交位与只发通道只登记、不派发。"""

        return self.ack_mode in ("ack", "ticket")


@dataclass
class PolicyConfig:
    owner_open_id: str = ""
    require_approval_kinds: List[str] = field(
        default_factory=lambda: ["decision", "external"]
    )
    max_auto_hours: float = 4.0
    risky_keywords: List[str] = field(
        default_factory=lambda: [
            "对外", "客户", "报价", "合同", "付款", "工资", "权限",
            "上线", "发布", "删除", "法务", "解约",
        ]
    )
    approval_timeout_minutes: int = 240
    max_tasks_per_cycle: int = 6
    # 派给机器人后多久没 /ack 就算没接单（分钟），以及重发几次才升级
    ack_timeout_minutes: int = 15
    ack_retries: int = 2


@dataclass
class LLMConfig:
    enabled: bool = False
    base_url: str = "https://api.deepseek.com/v1"
    model: str = "deepseek-chat"
    api_key_env: str = "LLM_API_KEY"
    temperature: float = 0.2
    timeout_seconds: int = 60


@dataclass
class ScheduleConfig:
    daily_plan_at: str = "09:30"
    # 巡检间隔要明显小于接单窗口（默认 15 分钟），否则催办会迟一轮
    sweep_minutes: int = 5
    weekly_summary_at: str = "fri 18:00"
    workdays: List[int] = field(default_factory=lambda: [1, 2, 3, 4, 5])


@dataclass
class Config:
    app_id: str = ""
    app_secret: str = ""
    app_secret_env: str = "COORDINATOR_APP_SECRET"
    chats: List[str] = field(default_factory=list)
    owner_name: str = "Levi"
    database: str = "coordinator.sqlite3"
    members: List[Member] = field(default_factory=list)
    bots: List[Bot] = field(default_factory=list)
    policy: PolicyConfig = field(default_factory=PolicyConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    schedule: ScheduleConfig = field(default_factory=ScheduleConfig)
    dry_run: bool = False
    history_limit: int = 40
    # 本机器人的岗位：operator=自己拆任务派活；desk=值班秘书，只记录/巡检/转交
    role_mode: str = "operator"
    # desk 模式下把需求转交给谁（config.bots 里的 key）
    lead_key: str = ""
    # 本机器人自己的 open_id（可能有多个命名空间）。只有 @ 到这些之一才算叫我，
    # 否则群里 @ 别的机器人时我也会插嘴。
    self_open_ids: List[str] = field(default_factory=list)
    # 把其他机器人在话题里的回复转贴到主群
    relay_thread_replies: bool = True
    # 总组长是「人机混合」会话，收不到机器人之间的 @ 消息：
    # 派给它的任务改写入这个收件箱目录，由 CLI 会话在每次开工时读取。
    lead_inbox_dir: str = "~/.coordinator-bot/inbox"

    # ---- 查询辅助 ----

    def member(self, key: str) -> Optional[Member]:
        for m in self.members:
            if m.key == key or m.name == key:
                return m
        return None

    def bot_by_open_id(self, open_id: str) -> Optional[Bot]:
        for b in self.bots:
            if b.open_id and b.open_id == open_id:
                return b
        return None

    def bot_by_app_id(self, app_id: str) -> Optional[Bot]:
        for b in self.bots:
            if b.app_id and b.app_id == app_id:
                return b
        return None

    def bot(self, key: str) -> Optional[Bot]:
        for b in self.bots:
            if b.key == key or b.name == key:
                return b
        return None

    def roster(self) -> List[str]:
        return [m.key for m in self.members] + [b.key for b in self.bots]

    def validate(self) -> None:
        problems: List[str] = []
        if not self.dry_run:
            if not self.app_id:
                problems.append("缺 app_id（开放平台应用的 App ID）")
            if not self.app_secret:
                problems.append(
                    f"缺 App Secret：请设置环境变量 {self.app_secret_env}"
                )
        if not self.policy.owner_open_id:
            problems.append("缺 policy.owner_open_id（重要决策要发给谁授权）")
        if not self.members and not self.bots:
            problems.append("members 与 bots 都为空：没有可分配的对象")
        dup = {m.key for m in self.members} & {b.key for b in self.bots}
        if dup:
            problems.append(f"members 与 bots 的 key 重复：{sorted(dup)}")
        for m in self.members:
            if not m.open_id and not self.dry_run:
                problems.append(f"member {m.key} 缺 open_id，无法 @ 提及")
        for b in self.bots:
            if b.ack_mode not in ACK_MODES:
                problems.append(
                    f"bot {b.key} 的 ack_mode「{b.ack_mode}」不合法，只能是 {sorted(ACK_MODES)}"
                )
            if b.ack_mode in ("manual", "channel"):
                continue  # 人工转交位 / 只发通道不需要自动接单能力
            if b.transport_kind() == "none":
                problems.append(
                    f"bot {b.key} 没有 open_id / dispatch_url / webhook_url，无法被驱动"
                )
        if problems:
            raise ConfigError("配置校验失败：\n- " + "\n- ".join(problems))


TRUE_WORDS = {"1", "true", "yes", "y", "on"}
ACK_MODES = {"ack", "ticket", "manual", "channel"}


def _as_bool(value: Any) -> bool:
    """显式解析开关。

    不能用 bool()：`COORDINATOR_DRY_RUN=0` 是字符串 "0"，bool("0") 为 True，
    会把线上进程悄悄切成演练模式——消息一条都不发，而且没人看得出来。
    """

    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in TRUE_WORDS


def _env_chats(raw_chats: Any, env: Dict[str, str]) -> List[str]:
    """群列表：yaml 优先，其次 COORDINATOR_CHAT_ID / CHAT_ID（逗号分隔）。"""

    if raw_chats:
        return [str(c) for c in raw_chats]
    for name in ("COORDINATOR_CHAT_ID", "CHAT_ID"):
        value = env.get(name, "").strip()
        if value:
            return [part for part in value.replace(" ", "").split(",") if part]
    return []


def load_config(path: Optional[str] = None, env: Optional[Dict[str, str]] = None) -> Config:
    """读配置；文件可缺省（纯环境变量也能跑起来）。"""

    env = dict(os.environ if env is None else env)
    raw: Dict[str, Any] = {}
    if path:
        p = Path(path)
        if p.exists():
            text = p.read_text(encoding="utf-8")
            if p.suffix in (".yaml", ".yml"):
                if yaml is None:
                    raise ConfigError("读取 YAML 需要 PyYAML：pip install pyyaml")
                raw = yaml.safe_load(text) or {}
            else:
                import json

                raw = json.loads(text)
        elif not env.get("COORDINATOR_ALLOW_MISSING_CONFIG"):
            raise ConfigError(f"配置文件不存在：{p}")

    cfg = Config(
        # 与应用名同行：env 优先（部署时换应用不用改可提交的 yaml）
        app_id=str(env.get("COORDINATOR_APP_ID") or raw.get("app_id") or ""),
        app_secret_env=str(raw.get("app_secret_env") or "COORDINATOR_APP_SECRET"),
        chats=_env_chats(raw.get("chats"), env),
        owner_name=str(raw.get("owner_name") or "Levi"),
        database=str(raw.get("database") or env.get("COORDINATOR_DB") or "coordinator.sqlite3"),
        # 演练开关是「安全方向」的：yaml 或 env 任一为真就开，env 关不掉 yaml 的真值
        dry_run=_as_bool(raw.get("dry_run")) or _as_bool(env.get("COORDINATOR_DRY_RUN")),
        history_limit=int(raw.get("history_limit") or 40),
        role_mode=str(raw.get("role_mode") or "operator"),
        lead_key=str(raw.get("lead_key") or ""),
        self_open_ids=[str(x) for x in (raw.get("self_open_ids") or [])],
        relay_thread_replies=bool(raw.get("relay_thread_replies", True)),
        lead_inbox_dir=str(raw.get("lead_inbox_dir") or "~/.coordinator-bot/inbox"),
        members=[
            Member(
                key=str(m["key"]),
                name=str(m.get("name") or m["key"]),
                open_id=str(m.get("open_id") or ""),
                roles=[str(r) for r in (m.get("roles") or [])],
                skills=[str(s) for s in (m.get("skills") or [])],
                capacity_hours=float(m.get("capacity_hours") or 8.0),
            )
            for m in (raw.get("members") or [])
        ],
        bots=[
            Bot(
                key=str(b["key"]),
                name=str(b.get("name") or b["key"]),
                open_id=str(b.get("open_id") or ""),
                app_id=str(b.get("app_id") or ""),
                dispatch_url=str(b.get("dispatch_url") or ""),
                webhook_url=str(b.get("webhook_url") or ""),
                capabilities=[str(c) for c in (b.get("capabilities") or [])],
                role=str(b.get("role") or ""),
                ack_mode=str(b.get("ack_mode") or "ack"),
            )
            for b in (raw.get("bots") or [])
        ],
    )

    pol = raw.get("policy") or {}
    cfg.policy = PolicyConfig(
        owner_open_id=str(pol.get("owner_open_id") or env.get("COORDINATOR_OWNER_OPEN_ID", "")),
        require_approval_kinds=[str(k) for k in (pol.get("require_approval_kinds") or ["decision", "external"])],
        max_auto_hours=float(pol.get("max_auto_hours") or 4.0),
        risky_keywords=[str(k) for k in (pol.get("risky_keywords") or PolicyConfig().risky_keywords)],
        approval_timeout_minutes=int(pol.get("approval_timeout_minutes") or 240),
        max_tasks_per_cycle=int(pol.get("max_tasks_per_cycle") or 6),
        ack_timeout_minutes=int(pol.get("ack_timeout_minutes") or 15),
        ack_retries=int(pol.get("ack_retries") or 2),
    )

    llm = raw.get("llm") or {}
    cfg.llm = LLMConfig(
        enabled=_as_bool(llm.get("enabled", env.get("COORDINATOR_LLM_ENABLED"))),
        base_url=str(llm.get("base_url") or env.get("LLM_BASE_URL") or "https://api.deepseek.com/v1"),
        model=str(llm.get("model") or env.get("LLM_MODEL") or "deepseek-chat"),
        api_key_env=str(
            llm.get("api_key_env") or ("OPENAI_API_KEY" if env.get("OPENAI_API_KEY") else "LLM_API_KEY")
        ),
        temperature=float(llm.get("temperature") or 0.2),
        timeout_seconds=int(llm.get("timeout_seconds") or 60),
    )

    sch = raw.get("schedule") or {}
    cfg.schedule = ScheduleConfig(
        daily_plan_at=str(sch.get("daily_plan_at") or "09:30"),
        sweep_minutes=int(sch.get("sweep_minutes") or 30),
        weekly_summary_at=str(sch.get("weekly_summary_at") or "fri 18:00"),
        workdays=[int(d) for d in (sch.get("workdays") or [1, 2, 3, 4, 5])],
    )

    # App Secret 只从环境取，配置里的任何 app_secret 字段都不读。
    cfg.app_secret = env.get(cfg.app_secret_env, "")
    return cfg
