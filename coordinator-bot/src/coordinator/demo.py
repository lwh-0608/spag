"""本地演练：不连飞书、不装 SDK，也能看到完整一轮「计划→授权→派发→跟进」。

`python -m coordinator.bot --config config.yaml --demo`
`scripts/simulate.py` 是同一套逻辑的可执行封装（把 transcript 打出来）。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .config import Bot, Config, Member, PolicyConfig
from .engine import Coordinator, IncomingMessage
from .planner import RulePlanner
from .store import Store
from .transport import DryRunTransport

TZ = timezone(timedelta(hours=8))


def demo_config() -> Config:
    return Config(
        app_id="cli_demo",
        chats=["oc_demo_chat"],
        database=":memory:",
        dry_run=True,
        members=[
            Member(key="levi", name="Levi", open_id="ou_levi", roles=["运营协调"], skills=["计划", "客户", "协调"]),
            Member(key="amy", name="Amy", open_id="ou_amy", roles=["设计"], skills=["设计", "公众号", "海报"]),
            Member(key="bob", name="Bob", open_id="ou_bob", roles=["开发"], skills=["数据", "脚本", "报表"]),
        ],
        bots=[
            Bot(key="report-bot", name="报表机器人", webhook_url="https://example.invalid/hook/report",
                capabilities=["报表", "汇总", "定时"]),
            Bot(key="notify-bot", name="通知机器人", dispatch_url="https://example.invalid/hook/notify",
                capabilities=["推送", "提醒"]),
        ],
        policy=PolicyConfig(owner_open_id="ou_levi"),
    )


def run_demo(cfg: Config | None = None, store: Store | None = None, planner=None, verbose: bool = True) -> DryRunTransport:
    if cfg is None or (not cfg.members and not cfg.bots):
        cfg = demo_config()
    store = store or Store(":memory:")
    transport = DryRunTransport()
    clock_time = [datetime(2026, 12, 3, 10, 0, tzinfo=TZ)]
    coord = Coordinator(cfg, store, transport, planner or RulePlanner(), clock=lambda: clock_time[0])

    def say(title: str) -> None:
        if verbose:
            print(f"\n=== {title} ===")

    say("1. 群里 @ 机器人，给一句话目标")
    coord.handle_message(
        IncomingMessage(
            event_id="evt-1",
            chat_id="oc_demo_chat",
            chat_type="group",
            sender_open_id="ou_levi",
            text="<at user_id=\"ou_bot\">协调机器人</at> 帮 本周把 Q4 客户回访做完；"
                 "整理回访名单和报表；更新报价单；发公众号预告",
            mentions=["ou_bot"],
        )
    )

    if verbose:
        print(f"  已生成任务 {len(store.list_tasks())} 条，其中待授权 {len(store.pending_approvals())} 组")

    say("2. 其它人乱点授权卡片，必须被拦")
    print(coord.handle_card_action({"action": "approve_all", "approval_id": "AP-1203-01"}, "ou_amy").toast_content)

    say("3. Levi 点「全部批准」")
    reply = coord.handle_card_action({"action": "approve_all", "approval_id": "AP-1203-01"}, "ou_levi")
    print(reply.toast_content)

    say("4. 有人在群里回报完成 / 卡住")
    coord.handle_message(
        IncomingMessage(
            event_id="evt-2", chat_id="oc_demo_chat", chat_type="group",
            sender_open_id="ou_bob", text="/done T-1203-02",
        )
    )
    coord.handle_message(
        IncomingMessage(
            event_id="evt-3", chat_id="oc_demo_chat", chat_type="group",
            sender_open_id="ou_amy", text="/block T-1203-04 等客户确认档期",
        )
    )

    if verbose:
        for line in transport.texts()[-2:]:
            print("  →", line.replace("\n", " ")[:80])

    say("5. 三天后巡检：逾期任务自动提醒")
    clock_time[0] = clock_time[0] + timedelta(days=3)
    for action in coord.sweep():
        print("·", action)

    say("6. 周报")
    coord.weekly_summary("oc_demo_chat")

    if verbose:
        print("\n=== 机器实际发出的消息 ===")
        print(transport.transcript())
    return transport
