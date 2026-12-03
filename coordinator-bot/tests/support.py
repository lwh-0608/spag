"""单测公共夹具：把 src 挂上 sys.path，并提供最小配置/存储。

不依赖 pytest、不依赖 lark_oapi、不联网、不写真实 sqlite 文件。
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from coordinator.config import Bot, Config, Member, PolicyConfig  # noqa: E402
from coordinator.engine import Coordinator  # noqa: E402
from coordinator.planner import RulePlanner  # noqa: E402
from coordinator.store import Store  # noqa: E402
from coordinator.transport import DryRunTransport  # noqa: E402

TZ = timezone(timedelta(hours=8))
FIXED_NOW = datetime(2026, 12, 3, 10, 0, tzinfo=TZ)


def make_config(**overrides) -> Config:
    cfg = Config(
        app_id="cli_test",
        app_secret="secret-not-used",
        chats=["oc_test"],
        database=":memory:",
        dry_run=True,
        members=[
            Member(key="levi", name="Levi", open_id="ou_levi", roles=["owner"], skills=["决策"]),
            Member(key="amy", name="Amy", open_id="ou_amy", roles=["设计"], skills=["设计", "公众号"]),
            Member(key="bob", name="Bob", open_id="ou_bob", roles=["开发"], skills=["数据", "报表"]),
        ],
        bots=[
            Bot(key="report-bot", name="报表机器人", webhook_url="https://example.invalid/hook/report",
                capabilities=["报表", "汇总", "定时"]),
            Bot(key="notify-bot", name="通知机器人", dispatch_url="https://example.invalid/hook/notify",
                capabilities=["推送", "提醒"]),
        ],
        policy=PolicyConfig(owner_open_id="ou_levi"),
    )
    for key, value in overrides.items():
        setattr(cfg, key, value)
    return cfg


class Harness:
    def __init__(self, cfg: Config | None = None, now: datetime = FIXED_NOW):
        self.cfg = cfg or make_config()
        self.store = Store(":memory:")
        self.transport = DryRunTransport()
        self.now = now
        self.coordinator = Coordinator(
            self.cfg, self.store, self.transport, RulePlanner(), clock=lambda: self.now
        )

    def advance(self, **kwargs) -> None:
        self.now = self.now + timedelta(**kwargs)

    def close(self) -> None:
        self.store.close()
