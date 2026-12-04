"""消息渲染与派发：@ 要真 @ 到人，机器人要拿到结构化 payload。"""

from __future__ import annotations

import os
import unittest

from support import make_config

from coordinator import dispatcher
from coordinator.config import Bot
from coordinator.models import Task
from coordinator.transport import DryRunTransport


def task(**overrides) -> Task:
    base = dict(
        id="T-1203-01",
        title="整理回访名单",
        assignee="amy",
        detail="从 CRM 导出近 30 天",
        acceptance="名单贴群里",
        priority="P1",
        est_hours=1.5,
        due="2026-12-04T10:00:00+00:00",
    )
    base.update(overrides)
    return Task(**base)


class RenderTest(unittest.TestCase):
    def setUp(self):
        self.cfg = make_config()

    def test_assignment_mentions_assignee(self):
        text = dispatcher.render_assignment(self.cfg, task())
        self.assertIn('<at user_id="ou_amy">Amy</at>', text)
        self.assertIn("T-1203-01", text)
        self.assertIn("/done T-1203-01", text)
        self.assertIn("验收：名单贴群里", text)

    def test_assignment_to_bot_uses_bot_name(self):
        text = dispatcher.render_assignment(self.cfg, task(assignee="report-bot"))
        self.assertIn("报表机器人", text)

    def test_status_groups_by_assignee(self):
        text = dispatcher.render_status(
            self.cfg, [task(), task(id="T-1203-02", title="做报表", assignee="bob")]
        )
        self.assertIn("Amy", text)
        self.assertIn("Bob", text)
        self.assertIn("2 项", text)


    def test_ticket_bot_assignment_uses_ticket_receipt(self):
        self.cfg.bots.append(
            Bot(
                key="lead",
                name="总组长",
                open_id="ou_lead",
                role="总组长 / 参谋长",
                ack_mode="ticket",
            )
        )
        text = dispatcher.render_assignment(self.cfg, task(assignee="lead"))
        self.assertIn("总组长 / 参谋长", text)
        self.assertIn("已接单", text)
        self.assertNotIn("/ack", text)

    def test_roster_lists_roles_and_manual_mode(self):
        self.cfg.bots.append(
            Bot(
                key="pojia",
                name="破甲机器人",
                open_id="ou_pojia",
                role="社媒客服",
                ack_mode="manual",
                capabilities=["社媒客服"],
            )
        )
        text = dispatcher.render_roster(self.cfg)
        self.assertIn("值班秘书", text)
        self.assertIn("设计", text)
        self.assertIn("人工/系统转交", text)
        self.assertIn("拍板只归 CEO", text)

    def test_status_is_capped(self):
        many = [task(id=f"T-1203-{i:02d}", title=f"第{i}件事") for i in range(1, 13)]
        text = dispatcher.render_status(self.cfg, many)
        self.assertIn("另有", text)
        self.assertLessEqual(text.count("· "), dispatcher.STATUS_LIMIT)

    def test_status_all_mode_shows_everything(self):
        many = [task(id=f"T-1203-{i:02d}", title=f"第{i}件事") for i in range(1, 13)]
        text = dispatcher.render_status(self.cfg, many, limit=None)
        self.assertNotIn("另有", text)

    def test_status_empty(self):
        self.assertEqual(dispatcher.render_status(self.cfg, []), "当前没有未完成任务。")


class ApprovalCardTest(unittest.TestCase):
    def setUp(self):
        self.cfg = make_config()

    def test_card_has_reason_and_buttons(self):
        t = task(requires_approval=True, approval_reasons=["P0 优先级"], approval_id="AP-1203-01")
        card = dispatcher.build_approval_card(self.cfg, "AP-1203-01", "CY-1203-01", "本周目标", [t])
        self.assertIn("需要授权", card["header"]["title"]["content"])
        values = [
            btn["value"]
            for el in card["elements"]
            if el["tag"] == "action"
            for btn in el["actions"]
        ]
        actions = {v["action"] for v in values}
        self.assertEqual(actions, {"approve", "reject", "approve_all", "reject_all"})
        per_task = [v for v in values if v.get("task_id")]
        self.assertEqual({v["approval_id"] for v in per_task}, {"AP-1203-01"})
        self.assertTrue(all(v["task_id"] == "T-1203-01" for v in per_task))
        self.assertTrue(
            any("P0 优先级" in (el.get("text", {}).get("content") or "") for el in card["elements"])
        )

    def test_card_text_is_mention_free(self):
        card = dispatcher.build_approval_card(self.cfg, "AP-1", "CY-1", "目标", [task()])
        self.assertNotIn("<at", str(card))


class DispatchTest(unittest.TestCase):
    def setUp(self):
        self.cfg = make_config()
        self.transport = DryRunTransport()

    def test_human_gets_text_message(self):
        ok = dispatcher.dispatch_task(self.transport, self.cfg, task(), "oc_test")
        self.assertTrue(ok)
        self.assertEqual(self.transport.sent[0].kind, "text")

    def test_webhook_bot_gets_wrapped_payload(self):
        ok = dispatcher.dispatch_task(
            self.transport, self.cfg, task(assignee="report-bot"), "oc_test"
        )
        self.assertTrue(ok)
        bot_msgs = [o for o in self.transport.sent if o.kind == "bot"]
        self.assertEqual(len(bot_msgs), 1)
        payload = bot_msgs[0].payload
        self.assertEqual(payload["msg_type"], "text")
        self.assertIn("T-1203-01", payload["content"]["text"])

    def test_dispatch_url_bot_gets_structured_task(self):
        dispatcher.dispatch_task(
            self.transport, self.cfg, task(assignee="notify-bot"), "oc_test"
        )
        payload = [o for o in self.transport.sent if o.kind == "bot"][0].payload
        self.assertEqual(payload["task_id"], "T-1203-01")
        self.assertEqual(payload["priority"], "P1")
        self.assertIn("done", payload["reply"])

    def test_dispatch_url_signed_when_secret_present(self):
        os.environ["COORDINATOR_DISPATCH_SECRET"] = "s3cret"
        try:
            dispatcher.dispatch_task(
                self.transport, self.cfg, task(assignee="notify-bot"), "oc_test"
            )
        finally:
            os.environ.pop("COORDINATOR_DISPATCH_SECRET", None)
        payload = [o for o in self.transport.sent if o.kind == "bot"][0].payload
        self.assertIn("signature", payload)
        self.assertEqual(len(payload["signature"]), 64)

    def test_unknown_assignee_is_not_sent(self):
        ok = dispatcher.dispatch_task(self.transport, self.cfg, task(assignee="ghost"), "oc_test")
        self.assertFalse(ok)
        self.assertEqual(self.transport.sent, [])

    def test_dispatch_tasks_returns_sent_ids(self):
        sent = dispatcher.dispatch_tasks(
            self.transport, self.cfg, [task(), task(id="T-1203-02", assignee="bob")], "oc_test"
        )
        self.assertEqual(sent, ["T-1203-01", "T-1203-02"])


class LeadInboxTest(unittest.TestCase):
    """派给总组长不能只发群消息：必须落进它的收件箱。"""

    def test_dispatch_to_lead_writes_inbox_file(self):
        import tempfile
        from pathlib import Path

        cfg = make_config()
        cfg.lead_key = "notify-bot"
        cfg.lead_inbox_dir = tempfile.mkdtemp()
        transport = DryRunTransport()
        ok = dispatcher.dispatch_task(
            transport, cfg, task(assignee="notify-bot"), "oc_test"
        )
        self.assertTrue(ok)
        path = Path(cfg.lead_inbox_dir) / f"T-1203-01.json"
        self.assertTrue(path.exists())
        payload = __import__("json").loads(path.read_text())
        self.assertEqual(payload["task_id"], "T-1203-01")
        self.assertIn("how_to_report", payload)
        self.assertIn("收件箱", transport.texts()[-1])


class ThreadReplyTest(unittest.TestCase):
    def test_reply_target_is_recorded(self):
        from coordinator.transport import current_reply_target, set_reply_target

        transport = DryRunTransport()
        set_reply_target("om_thread_root")
        try:
            mid = transport.send_text("oc_test", "hi")
        finally:
            set_reply_target(None)
        self.assertEqual(transport.sent[-1].reply_to, "om_thread_root")
        self.assertTrue(mid)
        self.assertIsNone(current_reply_target())

    def test_without_target_plain_message(self):
        transport = DryRunTransport()
        transport.send_text("oc_test", "hi")
        self.assertEqual(transport.sent[-1].reply_to, "")


if __name__ == "__main__":
    unittest.main()
