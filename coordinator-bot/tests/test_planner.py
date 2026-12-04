"""planner：规则分配要靠谱，LLM 输出要当不可信数据校验。"""

from __future__ import annotations

import unittest

from support import FIXED_NOW, make_config

from coordinator.config import Bot, Config
from coordinator.planner import (
    LLMPlanner,
    PlanContext,
    RulePlanner,
    coerce_task,
    parse_json_loose,
)


def ctx(goal: str, max_tasks: int = 6) -> PlanContext:
    cfg = make_config()
    return PlanContext(
        goal=goal,
        now=FIXED_NOW,
        source="om_test",
        members=cfg.members,
        bots=cfg.bots,
        workload={},
        max_tasks=max_tasks,
    )


class RulePlannerTest(unittest.TestCase):
    def test_splits_on_semicolon(self):
        draft = RulePlanner().plan(ctx("整理报表；更新报价单；发公众号预告"))
        self.assertEqual(len(draft.tasks), 3)
        self.assertEqual({t["title"] for t in draft.tasks}, {"整理报表", "更新报价单", "发公众号预告"})

    def test_splits_on_then(self):
        draft = RulePlanner().plan(ctx("先整理名单然后做报表"))
        self.assertEqual(len(draft.tasks), 2)

    def test_bot_takes_report_work(self):
        draft = RulePlanner().plan(ctx("整理报表"))
        # 报表类目标按「口径 → 出第一版 → 复核」拆：动手的步骤交给报表机器人，
        # 定口径的步骤留给人（decision 本来就要授权）
        assignees = [t["assignee"] for t in draft.tasks]
        self.assertIn("report-bot", assignees)
        decision = [t for t in draft.tasks if t["kind"] == "decision"]
        self.assertTrue(decision)
        self.assertNotEqual(decision[0]["assignee"], "report-bot")

    def test_human_takes_design_work(self):
        draft = RulePlanner().plan(ctx("设计活动海报"))
        self.assertEqual(draft.tasks[0]["assignee"], "amy")

    def test_unknown_kind_stays_execute(self):
        draft = RulePlanner().plan(ctx("整理名单"))
        self.assertEqual(draft.tasks[0]["kind"], "execute")

    def test_kind_and_priority_guessed(self):
        draft = RulePlanner().plan(ctx("今天把客户报价发出去"))
        task = draft.tasks[0]
        self.assertEqual(task["kind"], "external")
        self.assertEqual(task["priority"], "P0")

    def test_respects_max_tasks(self):
        draft = RulePlanner().plan(ctx("一；二；三；四；五；六；七；八", max_tasks=3))
        self.assertEqual(len(draft.tasks), 3)

    def test_balances_load_when_no_skill_match(self):
        cfg = make_config()
        context = PlanContext(
            goal="写一段说明；写另一段说明",
            now=FIXED_NOW,
            members=cfg.members,
            bots=cfg.bots,
            workload={"levi": {"hours": 8.0}},
            max_tasks=6,
        )
        draft = RulePlanner().plan(context)
        self.assertEqual(len({t["assignee"] for t in draft.tasks}), 2)

    def test_project_goal_uses_domain_template(self):
        draft = RulePlanner().plan(ctx("本周计划是年轻英语角的项目开发"))
        titles = [t["title"] for t in draft.tasks]
        self.assertGreaterEqual(len(titles), 4)
        self.assertTrue(any("确认范围" in t for t in titles))
        self.assertTrue(any("联调" in t for t in titles))
        self.assertFalse(any("本周计划是" in t for t in titles))
        self.assertTrue(any(t["kind"] == "decision" for t in draft.tasks))

    def test_activity_goal_uses_activity_template(self):
        draft = RulePlanner().plan(ctx("下周办一场英语角活动"))
        self.assertTrue(any("场地" in t["title"] or "报名" in t["title"] for t in draft.tasks))


    def test_manual_bot_never_auto_assigned(self):
        cfg = make_config()
        cfg.bots.append(
            Bot(
                key="pojia",
                name="破甲机器人",
                open_id="ou_pojia",
                ack_mode="manual",
                capabilities=["海报", "社媒客服", "图片"],
            )
        )
        context = PlanContext(
            goal="设计活动海报", now=FIXED_NOW, members=cfg.members, bots=cfg.bots
        )
        draft = RulePlanner().plan(context)
        self.assertTrue(draft.tasks)
        self.assertNotIn("pojia", [t["assignee"] for t in draft.tasks])

    def test_short_chat_is_not_a_goal(self):
        from coordinator.planner import looks_like_goal
        self.assertFalse(looks_like_goal("我发了任务给他"))
        self.assertFalse(looks_like_goal("你好"))
        self.assertTrue(looks_like_goal("整理回访名单"))
        self.assertTrue(looks_like_goal("本周计划是年轻英语角的项目开发"))

    def test_due_is_future_iso(self):
        draft = RulePlanner().plan(ctx("整理报表"))
        due = draft.tasks[0]["due"]
        self.assertRegex(due, r"^\d{4}-\d{2}-\d{2}T")


class JSONParsingTest(unittest.TestCase):
    def test_plain_json(self):
        self.assertEqual(parse_json_loose('{"tasks": []}'), {"tasks": []})

    def test_fenced_json(self):
        self.assertEqual(parse_json_loose('```json\n{"tasks": []}\n```'), {"tasks": []})

    def test_text_around_json(self):
        self.assertEqual(parse_json_loose('好的：{"tasks": []} 以上'), {"tasks": []})

    def test_garbage_raises(self):
        with self.assertRaises(ValueError):
            parse_json_loose("我不能帮你")


class CoerceTaskTest(unittest.TestCase):
    def test_unknown_assignee_rejected(self):
        ok, _, why = coerce_task({"title": "做点事", "assignee": "ghost"}, ctx("x"))
        self.assertFalse(ok)
        self.assertIn("ghost", why)


    def test_manual_bot_assignee_rejected(self):
        cfg = make_config()
        cfg.bots.append(
            Bot(key="pojia", name="破甲机器人", open_id="ou_pojia", ack_mode="manual")
        )
        context = PlanContext(
            goal="x", now=FIXED_NOW, members=cfg.members, bots=cfg.bots
        )
        ok, _, why = coerce_task({"title": "做点事", "assignee": "pojia"}, context)
        self.assertFalse(ok)
        self.assertIn("人工转交", why)

    def test_bad_kind_rejected(self):
        ok, _, why = coerce_task({"title": "做点事", "assignee": "amy", "kind": "hack"}, ctx("x"))
        self.assertFalse(ok)
        self.assertIn("非法", why)

    def test_title_required(self):
        ok, _, _ = coerce_task({"assignee": "amy"}, ctx("x"))
        self.assertFalse(ok)

    def test_priority_and_hours_clamped(self):
        ok, value, _ = coerce_task(
            {"title": "整理名单", "assignee": "bob", "priority": "P9", "est_hours": 999}, ctx("x")
        )
        self.assertTrue(ok)
        self.assertEqual(value["priority"], "P2")
        self.assertLessEqual(value["est_hours"], 40.0)

    def test_bad_due_falls_back(self):
        ok, value, _ = coerce_task(
            {"title": "整理名单", "assignee": "bob", "due": "下周三"}, ctx("x")
        )
        self.assertTrue(ok)
        self.assertRegex(value["due"], r"^\d{4}-\d{2}-\d{2}T")


class FakeLLM(LLMPlanner):
    def __init__(self, reply: str):
        cfg = Config(llm=Config().llm)
        cfg.llm.enabled = True
        super().__init__(cfg, "k", fallback=RulePlanner())
        self.reply = reply

    def _chat(self, messages):
        return self.reply


class LLMPlannerTest(unittest.TestCase):
    def test_uses_llm_output_when_valid(self):
        reply = (
            '{"tasks":[{"title":"整理回访名单","assignee":"bob","kind":"execute",'
            '"priority":"P1","est_hours":2,"due":"2026-12-04T10:00:00+08:00",'
            '"acceptance":"名单贴群里"}],"notes":"先出名单"}'
        )
        draft = FakeLLM(reply).plan(ctx("整理名单"))
        self.assertEqual(draft.planner, "llm")
        self.assertEqual(draft.tasks[0]["assignee"], "bob")
        self.assertEqual(draft.notes, "先出名单")

    def test_invalid_assignees_trigger_fallback(self):
        reply = '{"tasks":[{"title":"整理名单","assignee":"ghost"},{"title":"做报表","assignee":"nobody"}]}'
        draft = FakeLLM(reply).plan(ctx("整理名单；做报表"))
        self.assertEqual(draft.planner, "rule")
        self.assertTrue(any("校验" in w for w in draft.warnings))

    def test_broken_json_falls_back(self):
        draft = FakeLLM("这不是 JSON").plan(ctx("整理名单"))
        self.assertEqual(draft.planner, "rule")
        self.assertTrue(draft.tasks)

    def test_partial_invalid_keeps_valid(self):
        reply = (
            '{"tasks":[{"title":"整理名单","assignee":"bob"},'
            '{"title":"乱来","assignee":"ghost"}]}'
        )
        draft = FakeLLM(reply).plan(ctx("整理名单"))
        self.assertEqual(draft.planner, "llm")
        self.assertEqual(len(draft.tasks), 1)
        self.assertTrue(draft.warnings)


if __name__ == "__main__":
    unittest.main()
