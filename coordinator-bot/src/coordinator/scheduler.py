"""定时任务：每日计划、巡检、周报。

不引入 APScheduler 这类依赖：一个按分钟对齐的线程足够，而且行为可预测
（重启后靠 store 里的 `last_run:` 标记去重，不会一天发两遍）。
"""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime
from typing import Optional

from .config import Config
from .engine import Coordinator

log = logging.getLogger(__name__)

WEEKDAY_NAMES = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}


def parse_hhmm(value: str) -> tuple[int, int]:
    hh, mm = value.strip().split(":")
    return int(hh), int(mm)


def parse_weekly(value: str) -> tuple[int, int, int]:
    parts = value.strip().lower().split()
    if len(parts) != 2 or parts[0] not in WEEKDAY_NAMES:
        raise ValueError(f"weekly_summary_at 格式应为 'fri 18:00'，收到 {value!r}")
    hh, mm = parse_hhmm(parts[1])
    return WEEKDAY_NAMES[parts[0]], hh, mm


class Scheduler:
    def __init__(self, cfg: Config, coordinator: Coordinator, now=datetime.now):
        self.cfg = cfg
        self.coordinator = coordinator
        self.now = now
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="coordinator-scheduler", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    # ---- 单步执行（单测直接调 tick） ----

    def tick(self) -> list[str]:
        actions: list[str] = []
        now = self.now()
        today = now.strftime("%Y-%m-%d")
        chat_id = self.cfg.chats[0] if self.cfg.chats else ""

        if now.weekday() in self.cfg.schedule.workdays:
            hh, mm = parse_hhmm(self.cfg.schedule.daily_plan_at)
            if (now.hour, now.minute) >= (hh, mm) and self.cfg.chats:
                key = f"last_run:daily:{today}"
                if not self.coordinator.store.get_meta(key):
                    self.coordinator.store.set_meta(key, "1")
                    result = self.coordinator.daily_plan(chat_id, source="scheduler")
                    actions.append(f"daily_plan {result.cycle_id}")

            wd, whh, wmm = parse_weekly(self.cfg.schedule.weekly_summary_at)
            if now.weekday() == wd and (now.hour, now.minute) >= (whh, wmm) and chat_id:
                key = f"last_run:weekly:{today}"
                if not self.coordinator.store.get_meta(key):
                    self.coordinator.store.set_meta(key, "1")
                    self.coordinator.weekly_summary(chat_id)
                    actions.append("weekly_summary")

        minutes = max(5, self.cfg.schedule.sweep_minutes)
        slot = now.replace(second=0, microsecond=0)
        if slot.minute % minutes == 0:
            key = f"last_run:sweep:{slot.strftime('%Y%m%d%H%M')}"
            if not self.coordinator.store.get_meta(key):
                self.coordinator.store.set_meta(key, "1")
                actions.extend(self.coordinator.sweep())
        return actions

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                actions = self.tick()
                if actions:
                    log.info("定时动作：%s", "；".join(actions))
            except Exception:
                log.exception("定时任务执行失败，下一轮重试")
            # 对齐到下一分钟
            time.sleep(60 - time.time() % 60)
