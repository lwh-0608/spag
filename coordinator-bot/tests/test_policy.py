"""重要决策判定：宁可多问一句，也不许自动把敏感活派出去。"""

from __future__ import annotations

import unittest

from support import make_config

from coordinator import policy
from coordinator.config import PolicyConfig

POL = PolicyConfig(owner_open_id="ou_levi")


class PolicyTest(unittest.TestCase):
    def test_plain_execute_auto(self):
        d = policy.evaluate(title="整理 Q4 回访名单", kind="execute", priority="P2", est_hours=1, policy=POL)
        self.assertFalse(d.needs_approval)
        self.assertEqual(d.reasons, [])

    def test_external_kind_requires_approval(self):
        d = policy.evaluate(title="发公众号预告", kind="external", policy=POL)
        self.assertTrue(d.needs_approval)
        self.assertIn("external", " ".join(d.reasons))

    def test_decision_kind_requires_approval(self):
        d = policy.evaluate(title="选型拍板", kind="decision", policy=POL)
        self.assertTrue(d.needs_approval)

    def test_p0_requires_approval(self):
        d = policy.evaluate(title="修线上故障", priority="P0", policy=POL)
        self.assertTrue(d.needs_approval)
        self.assertIn("P0", " ".join(d.reasons))

    def test_long_task_requires_approval(self):
        d = policy.evaluate(title="重构报表", est_hours=6, policy=POL)
        self.assertTrue(d.needs_approval)
        self.assertIn("上限", " ".join(d.reasons))

    def test_risky_keyword_requires_approval(self):
        d = policy.evaluate(title="给客户报价，报 5000 元", policy=POL)
        self.assertTrue(d.needs_approval)
        self.assertIn("报价", " ".join(d.reasons))

    def test_money_amount_requires_approval(self):
        d = policy.evaluate(title="采购设备", detail="预算 8000 元", policy=POL)
        self.assertTrue(d.needs_approval)
        self.assertIn("金额", " ".join(d.reasons))

    def test_unknown_kind_requires_approval(self):
        d = policy.evaluate(title="随便", kind="whatever", policy=POL)
        self.assertTrue(d.needs_approval)

    def test_custom_policy_overrides(self):
        pol = PolicyConfig(owner_open_id="ou_levi", max_auto_hours=1, risky_keywords=["婚礼"])
        d = policy.evaluate(title="整理名单", est_hours=2, policy=pol)
        self.assertTrue(d.needs_approval)
        ok = policy.evaluate(title="整理名单", est_hours=0.5, policy=pol)
        self.assertFalse(ok.needs_approval)

    def test_describe(self):
        d = policy.evaluate(title="对外发布方案", kind="external", priority="P0", policy=POL)
        text = policy.describe(d)
        self.assertIn("；", text)
        self.assertEqual(policy.describe(policy.Decision()), "无")


if __name__ == "__main__":
    unittest.main()
