"""端到端：一条群消息 → 计划 → 授权 → 派发 → 回报 → 巡检。

全部跑在 DryRunTransport + 内存 SQLite 上，不发一条真实消息。
"""

from __future__ import annotations

import unittest

from support import FIXED_NOW, Harness, make_config

from coordinator.config import Bot
from coordinator.engine import IncomingMessage
from coordinator.models import (
    STATUS_ACKED,
    STATUS_AWAITING,
    STATUS_BLOCKED,
    STATUS_DISPATCHED,
    STATUS_DONE,
    STATUS_EXPIRED,
    STATUS_REJECTED,
    Task,
    iso,
)


def msg(text: str, *, event_id: str = "evt-1", sender: str = "ou_levi", chat_type: str = "group",
        mentions: list[str] | None = None) -> IncomingMessage:
    return IncomingMessage(
        event_id=event_id,
        message_id=event_id,
        chat_id="oc_test",
        chat_type=chat_type,
        sender_open_id=sender,
        text=text,
        mentions=["ou_bot"] if mentions is None else mentions,
    )


class CycleTest(unittest.TestCase):
    def setUp(self):
        self.h = Harness()

    def tearDown(self):
        self.h.close()

    def test_mixed_plan_dispatches_safe_and_holds_risky(self):
        result = self.h.coordinator.run_cycle("整理报表；更新报价单", "oc_test", source="om_1")
        self.assertEqual(len(result.tasks), 2)
        self.assertEqual(len(result.auto), 1)
        self.assertEqual(len(result.needs_owner), 1)
        self.assertEqual(result.auto[0].status, STATUS_DISPATCHED)
        self.assertEqual(result.needs_owner[0].status, STATUS_AWAITING)
        self.assertTrue(any(o.kind == "card" for o in self.h.transport.sent))
        summary = [o for o in self.h.transport.sent if o.kind == "text"][-1].text
        self.assertIn("收到", summary)
        self.assertIn("1 条等你拍板", summary)
        self.assertIn("自动验收关闭", summary)

    def test_approval_card_only_for_owner_flow(self):
        self.h.coordinator.run_cycle("更新报价单", "oc_test")
        card = [o for o in self.h.transport.sent if o.kind == "card"][0].card
        self.assertIn("需要授权", card["header"]["title"]["content"])

    def test_duplicate_event_ignored(self):
        self.h.coordinator.handle_message(msg("/计划 整理报表"))
        first = len(self.h.transport.sent)
        self.h.coordinator.handle_message(msg("/计划 整理报表"))  # 同一 event_id
        self.assertEqual(len(self.h.transport.sent), first)

    def test_group_chatter_without_mention_ignored(self):
        self.h.coordinator.handle_message(msg("中午吃什么", mentions=[]))
        self.assertEqual(self.h.transport.sent, [])

    def test_chat_with_mention_is_not_turned_into_task(self):
        self.h.coordinator.handle_message(msg("我发了任务给他", event_id="evt-chat"))
        self.assertEqual(self.h.store.list_tasks(), [])
        self.assertIn("按聊天处理", self.h.transport.texts()[-1])

    def test_direct_message_without_mention_is_planned(self):
        self.h.coordinator.handle_message(msg("整理报表", chat_type="p2p", mentions=[]))
        self.assertTrue(self.h.store.list_tasks())

    def test_command_after_server_mention_placeholder(self):
        # 事件里 @ 是占位符 @_user_1，不是 <at> 标签：命令必须照样识别
        self.h.coordinator.handle_message(msg("@_user_1 /状态", event_id="evt-m1"))
        self.assertIn("当前没有未完成", self.h.transport.texts()[-1])

    def test_command_after_at_tag(self):
        self.h.coordinator.handle_message(
            msg('<at user_id="ou_bot">Bot</at> /状态', event_id="evt-m2")
        )
        self.assertIn("当前没有未完成", self.h.transport.texts()[-1])

    def test_plan_command_without_goal_asks_for_goal(self):
        self.h.coordinator.handle_message(msg("/计划"))
        self.assertIn("给我一句话目标", self.h.transport.texts()[-1])

    def test_same_goal_twice_within_minute_runs_once(self):
        self.h.coordinator.handle_message(msg("/计划 整理报表", event_id="evt-d1"))
        before = len(self.h.store.list_tasks())
        self.h.coordinator.handle_message(msg("/计划 整理报表", event_id="evt-d2"))
        self.assertEqual(len(self.h.store.list_tasks()), before)
        # 换个人、或者过一分钟，仍然可以再排
        self.h.coordinator.handle_message(msg("/计划 整理报表", event_id="evt-d3", sender="ou_amy"))
        self.assertGreater(len(self.h.store.list_tasks()), before)

    def test_mentioning_another_bot_is_not_for_us(self):
        # 群里 @ 别人（不是我们）的消息不该被处理
        self.h.cfg.self_open_ids = ["ou_self"]
        self.h.coordinator.handle_message(
            msg("@_user_1 /计划 整理报表", event_id="evt-other", mentions=["ou_someone_else"])
        )
        self.assertEqual(self.h.store.list_tasks(), [])
        self.assertEqual(self.h.transport.sent, [])

    def test_name_command_without_at_works(self):
        # 打名字 + 命令：照样执行
        self.h.coordinator.handle_message(
            msg("协调机器人 /状态", event_id="evt-name", mentions=[])
        )
        self.assertIn("当前没有未完成", self.h.transport.texts()[-1])

    def test_plain_text_mentioning_name_is_not_a_goal(self):
        # 别人复述机器人的消息时也会带名字：不能当派活
        self.h.coordinator.handle_message(
            msg("协调机器人 刚说它修好了话题回复，还列了 17 条任务", event_id="evt-recite", mentions=[])
        )
        self.assertEqual(self.h.store.list_tasks(), [])
        self.assertEqual(self.h.transport.sent, [])

    def test_clear_archives_open_tasks(self):
        self.h.coordinator.run_cycle("整理报表", "oc_test")
        self.h.coordinator.handle_message(msg("/清空", event_id="evt-clear"))
        self.assertIn("已清空", self.h.transport.texts()[-1])
        self.assertEqual(self.h.store.list_tasks(statuses=[STATUS_DISPATCHED, STATUS_AWAITING]), [])

    def test_paused_ignores_work(self):
        self.h.coordinator.handle_message(msg("/暂停"))
        before = len(self.h.transport.sent)
        self.h.coordinator.handle_message(msg("/计划 整理报表", event_id="evt-2"))
        self.assertEqual(len(self.h.transport.sent), before)
        self.h.coordinator.handle_message(msg("/恢复", event_id="evt-3"))
        self.h.coordinator.handle_message(msg("/计划 整理报表", event_id="evt-4"))
        self.assertTrue(self.h.store.list_tasks())


class ApprovalFlowTest(unittest.TestCase):
    def setUp(self):
        self.h = Harness()
        self.result = self.h.coordinator.run_cycle("更新报价单；发公众号预告", "oc_test")
        self.approval_id = self.h.store.pending_approvals()[0].id
        self.tasks = self.h.store.list_tasks(statuses=[STATUS_AWAITING])

    def tearDown(self):
        self.h.close()

    def test_non_owner_cannot_approve(self):
        reply = self.h.coordinator.handle_card_action(
            {"action": "approve_all", "approval_id": self.approval_id}, "ou_amy"
        )
        self.assertEqual(reply.toast_type, "error")
        self.assertIn("Levi", reply.toast_content)
        still = self.h.store.list_tasks(statuses=[STATUS_AWAITING])
        self.assertEqual(len(still), len(self.tasks))

    def test_owner_approve_all_dispatches(self):
        reply = self.h.coordinator.handle_card_action(
            {"action": "approve_all", "approval_id": self.approval_id}, "ou_levi"
        )
        self.assertEqual(reply.toast_type, "success")
        self.assertIn("已批准", reply.toast_content)
        approval = self.h.store.get_approval(self.approval_id)
        self.assertEqual(approval.status, "approved")
        self.assertTrue(all(t.status != STATUS_AWAITING for t in self.h.store.list_tasks()))
        self.assertIsNotNone(reply.card)

    def test_owner_approve_single_keeps_other_pending(self):
        first = self.tasks[0]
        self.h.coordinator.handle_card_action(
            {"action": "approve", "approval_id": self.approval_id, "task_id": first.id}, "ou_levi"
        )
        self.assertEqual(self.h.store.get_task(first.id).status, STATUS_DISPATCHED)
        remaining = [t for t in self.h.store.list_tasks() if t.status == STATUS_AWAITING]
        self.assertEqual(len(remaining), len(self.tasks) - 1)
        self.assertEqual(self.h.store.get_approval(self.approval_id).status, "pending")

    def test_reject_marks_rejected(self):
        first = self.tasks[0]
        self.h.coordinator.handle_card_action(
            {"action": "reject", "approval_id": self.approval_id, "task_id": first.id}, "ou_levi"
        )
        self.assertEqual(self.h.store.get_task(first.id).status, STATUS_REJECTED)
        self.assertIn("已驳回", self.h.transport.texts()[-1])
        # 被驳回的任务不能再被派发
        bodies = [o.text for o in self.h.transport.sent if o.kind == "text" and first.id in o.text]
        self.assertFalse(any("请查收" in b for b in bodies))

    def test_unknown_approval_returns_error(self):
        reply = self.h.coordinator.handle_card_action({"action": "approve_all", "approval_id": "AP-x"}, "ou_levi")
        self.assertEqual(reply.toast_type, "error")

    def test_approve_via_chat_command(self):
        target = self.tasks[0]
        self.h.coordinator.handle_message(msg(f"/批准 {target.id}", event_id="evt-cmd"))
        self.assertEqual(self.h.store.get_task(target.id).status, STATUS_DISPATCHED)

    def test_reject_via_chat_command_by_non_owner_ignored(self):
        target = self.tasks[0]
        self.h.coordinator.handle_message(msg(f"/驳回 {target.id}", event_id="evt-cmd", sender="ou_bob"))
        self.assertEqual(self.h.store.get_task(target.id).status, STATUS_AWAITING)
        self.assertIn("本人确认", self.h.transport.texts()[-1])

    def test_list_pending(self):
        self.h.coordinator.handle_message(msg("/授权", event_id="evt-pending"))
        self.assertIn(self.approval_id, self.h.transport.texts()[-1])


class DeskModeTest(unittest.TestCase):
    """值班秘书岗位：不自己拆任务，转交给总组长。"""

    def setUp(self):
        cfg = make_config(role_mode="desk", lead_key="report-bot")
        self.h = Harness(cfg)

    def tearDown(self):
        self.h.close()

    def test_goal_is_forwarded_not_planned(self):
        self.h.coordinator.handle_message(msg("/计划 把英语角推进到报名上线", event_id="evt-desk"))
        self.assertEqual(self.h.store.list_tasks(), [])
        texts = " ".join(self.h.transport.texts())
        self.assertIn("新需求", texts)
        self.assertIn("转给总组长", texts)

    def test_question_is_forwarded_to_lead(self):
        self.h.coordinator.handle_message(
            msg("破甲机器人都回不了我，怎么办", event_id="evt-desk-q", chat_type="p2p")
        )
        texts = " ".join(self.h.transport.texts())
        self.assertIn("CEO 提问", texts)
        self.assertIn("转给总组长", texts)

    def test_chat_reply_explains_desk_role(self):
        self.h.coordinator.handle_message(
            msg("随便聊聊今天的天气", event_id="evt-desk2", mentions=[], chat_type="p2p")
        )
        self.assertIn("值班秘书", self.h.transport.texts()[-1])

    def test_bot_lookup_by_open_id(self):
        bot = self.h.cfg.bot_by_open_id("ou_amy")  # 人不在 bots 里
        self.assertIsNone(bot)
        self.h.cfg.bots[0].open_id = "ou_bot_x"
        self.assertEqual(self.h.cfg.bot_by_open_id("ou_bot_x").key, "report-bot")

    def test_relay_thread_reply_posts_to_chat(self):
        self.h.cfg.bots[0].app_id = "cli_bot"
        ok = self.h.coordinator.relay_thread_reply("report-bot", "①收到 ②能做事 ③能 /ack", "oc_test")
        self.assertTrue(ok)
        self.assertIn("话题内回复", self.h.transport.texts()[-1])
        # 同一句 10 分钟内只转一次
        self.assertFalse(self.h.coordinator.relay_thread_reply("report-bot", "①收到 ②能做事 ③能 /ack", "oc_test"))

    def test_tracking_still_works(self):
        # 记录/巡检能力保留：手工塞一条任务后 /状态 能列出来
        from coordinator.models import Task

        task = Task(id="T-1203-99", title="别人派的任务", assignee="report-bot")
        self.h.store.save_task(task)
        self.h.coordinator.handle_message(msg("/状态", event_id="evt-desk3"))
        self.assertIn("T-1203-99", self.h.transport.texts()[-1])


class ReportFlowTest(unittest.TestCase):
    def setUp(self):
        self.h = Harness()
        self.result = self.h.coordinator.run_cycle("整理报表", "oc_test")
        self.task = self.result.auto[0]

    def tearDown(self):
        self.h.close()

    def test_done(self):
        self.h.coordinator.handle_message(msg(f"/done {self.task.id}", event_id="evt-d"))
        self.assertEqual(self.h.store.get_task(self.task.id).status, STATUS_DONE)
        text = self.h.transport.texts()[-1]
        self.assertIn("已关闭", text)
        self.assertIn("reopen", text)

    def test_ack(self):
        self.h.coordinator.handle_message(msg(f"/ack {self.task.id}", event_id="evt-a"))
        self.assertEqual(self.h.store.get_task(self.task.id).status, STATUS_ACKED)

    def test_block_records_reason(self):
        self.h.coordinator.handle_message(msg(f"/block {self.task.id} 等客户确认", event_id="evt-b"))
        stored = self.h.store.get_task(self.task.id)
        self.assertEqual(stored.status, STATUS_BLOCKED)
        self.assertIn("等客户确认", stored.detail)

    def test_unknown_task_is_reported(self):
        self.h.coordinator.handle_message(msg("/done T-9999-99", event_id="evt-x"))
        self.assertIn("找不到", self.h.transport.texts()[-1])

    def test_status_command(self):
        self.h.coordinator.handle_message(msg("/状态", event_id="evt-s"))
        self.assertIn(self.task.id, self.h.transport.texts()[-1])


class SweepTest(unittest.TestCase):
    def setUp(self):
        self.h = Harness()
        self.result = self.h.coordinator.run_cycle("整理报表", "oc_test")
        self.task = self.result.auto[0]

    def tearDown(self):
        self.h.close()

    def test_overdue_reminder_once_per_window(self):
        self.h.advance(days=3)
        actions = self.h.coordinator.sweep()
        self.assertTrue(any(self.task.id in a for a in actions))
        again = self.h.coordinator.sweep()
        self.assertFalse(any(self.task.id in a for a in again))
        self.h.advance(hours=5)
        third = self.h.coordinator.sweep()
        self.assertTrue(any(self.task.id in a for a in third))

    def test_stale_task_nudges_assignee_then_escalates(self):
        # 截止还早、但 8 小时没动静：先催执行人，催两次才升级 owner
        task = next(t for t in self.h.store.list_tasks() if t.status == STATUS_DISPATCHED)
        self.h.coordinator.handle_message(msg(f"/ack {task.id}", event_id="evt-ack-stale"))
        self.h.advance(hours=9)
        self.assertTrue(any("跟进提醒" in a for a in self.h.coordinator.sweep()))
        self.assertEqual(self.h.store.get_task(task.id).status, STATUS_ACKED)
        self.h.advance(hours=9)
        self.h.coordinator.sweep()
        self.h.advance(hours=9)
        self.assertTrue(any("升级" in a for a in self.h.coordinator.sweep()))

    def test_unacked_bot_task_is_resent_then_escalated(self):
        # 派给机器人后没人 /ack：15 分钟重发，两次不接转 blocked 并升级 owner
        self.h.coordinator.run_cycle("整理报表", "oc_test")  # 报表 → report-bot（webhook）
        task = next(t for t in self.h.store.list_tasks() if t.assignee == "report-bot")
        self.h.advance(minutes=16)
        actions = self.h.coordinator.sweep()
        self.assertTrue(any("重发未接单" in a for a in actions))
        self.h.advance(minutes=16)
        self.h.coordinator.sweep()
        self.h.advance(minutes=16)
        actions = self.h.coordinator.sweep()
        self.assertTrue(any("未接单升级" in a for a in actions))
        self.assertEqual(self.h.store.get_task(task.id).status, STATUS_BLOCKED)

    def test_approval_reminder_then_expire(self):
        approval = self.h.coordinator.run_cycle("更新报价单", "oc_test")
        ap = self.h.store.pending_approvals()[0]
        self.h.advance(minutes=241)
        actions = self.h.coordinator.sweep()
        self.assertTrue(any("授权提醒" in a for a in actions))
        self.assertEqual(self.h.store.get_approval(ap.id).status, "pending")
        self.h.advance(minutes=500)
        actions = self.h.coordinator.sweep()
        self.assertTrue(any("授权过期" in a for a in actions))
        self.assertEqual(self.h.store.get_approval(ap.id).status, "expired")
        for tid in ap.task_ids:
            self.assertEqual(self.h.store.get_task(tid).status, STATUS_EXPIRED)

    def test_sweep_skipped_when_paused(self):
        self.h.store.set_meta("paused", "1")
        self.h.advance(days=3)
        self.assertEqual(self.h.coordinator.sweep(), [])


class ScheduledTest(unittest.TestCase):
    def setUp(self):
        self.h = Harness()

    def tearDown(self):
        self.h.close()

    def test_daily_plan_is_digest_not_new_tasks(self):
        self.h.coordinator.run_cycle("整理报表", "oc_test")
        before = len(self.h.store.list_tasks())
        result = self.h.coordinator.daily_plan("oc_test")
        self.assertEqual(result.cycle_id, "digest")
        self.assertEqual(len(self.h.store.list_tasks()), before)  # 不再重复造任务
        self.assertIn("今日安排", self.h.transport.texts()[-1])

    def test_daily_plan_when_idle_is_silent(self):
        result = self.h.coordinator.daily_plan("oc_test")
        self.assertEqual(result.cycle_id, "-")
        self.assertEqual(self.h.transport.sent, [])  # 空手不刷屏

    def test_weekly_summary_counts(self):
        self.h.coordinator.run_cycle("整理报表", "oc_test")
        task = self.h.store.list_tasks()[0]
        self.h.coordinator.handle_message(msg(f"/done {task.id}", event_id="evt-w"))
        self.h.coordinator.weekly_summary("oc_test")
        text = self.h.transport.texts()[-1]
        self.assertIn("新建", text)
        self.assertIn("完成", text)


class RoleDispatchTest(unittest.TestCase):
    """岗位与派发规则：工单机器人不按分钟催、人工转交位不自动派、改派只认 CEO/总组长。"""

    def setUp(self):
        cfg = make_config()
        cfg.lead_key = "lead"
        cfg.bots.append(
            Bot(
                key="lead",
                name="总组长",
                open_id="ou_lead",
                role="总组长",
                ack_mode="ticket",
                capabilities=["拆解", "方案"],
            )
        )
        cfg.bots.append(
            Bot(
                key="pojia",
                name="破甲机器人",
                open_id="ou_pojia",
                role="社媒客服",
                ack_mode="manual",
                capabilities=["社媒客服"],
            )
        )
        self.h = Harness(cfg)

    def tearDown(self):
        self.h.close()

    def _task(self, **kw):
        base = dict(
            id="T-1203-99",
            title="生成社媒素材",
            assignee="report-bot",
            status=STATUS_BLOCKED,
            created_at=iso(FIXED_NOW),
            updated_at=iso(FIXED_NOW),
        )
        base.update(kw)
        task = Task(**base)
        self.h.store.save_task(task)
        return task

    def test_ticket_bot_is_not_ack_nudged(self):
        task = self._task(assignee="lead", status=STATUS_DISPATCHED)
        self.h.advance(minutes=16)
        actions = self.h.coordinator.sweep()
        self.assertFalse(any("重发未接单" in a for a in actions))
        self.assertEqual(self.h.store.get_task(task.id).status, STATUS_DISPATCHED)

    def test_owner_can_reassign_blocked_task(self):
        task = self._task()
        self.h.coordinator.handle_message(msg("/改派 T-1203-99 amy", event_id="evt-rs"))
        updated = self.h.store.get_task(task.id)
        self.assertEqual(updated.assignee, "amy")
        self.assertEqual(updated.status, STATUS_DISPATCHED)
        self.assertIn("已改派", self.h.transport.texts()[-1])


    def test_reassign_clears_unacked_marker(self):
        task = self._task(detail="做素材\n[未接单] 重发两次仍无 /ack。")
        self.h.coordinator.handle_message(msg("/改派 T-1203-99 amy", event_id="evt-rs-clean"))
        self.assertNotIn("[未接单]", self.h.store.get_task(task.id).detail)

    def test_only_owner_or_lead_can_reassign(self):
        task = self._task()
        self.h.coordinator.handle_message(
            msg("/改派 T-1203-99 amy", event_id="evt-rs-no", sender="ou_amy")
        )
        self.assertEqual(self.h.store.get_task(task.id).assignee, "report-bot")
        self.assertIn("CEO 或总组长", self.h.transport.texts()[-1])

    def test_reassign_to_manual_bot_is_refused(self):
        task = self._task()
        self.h.coordinator.handle_message(msg("/改派 T-1203-99 pojia", event_id="evt-rs-manual"))
        self.assertEqual(self.h.store.get_task(task.id).assignee, "report-bot")
        self.assertIn("不接自动派发", self.h.transport.texts()[-1])

    def test_roster_command_renders_roles(self):
        self.h.coordinator.handle_message(msg("/岗位", event_id="evt-roster"))
        text = self.h.transport.texts()[-1]
        self.assertIn("值班秘书", text)
        self.assertIn("总组长", text)
        self.assertIn("人工/系统转交", text)
        self.assertIn("拍板只归 CEO", text)


if __name__ == "__main__":
    unittest.main()
