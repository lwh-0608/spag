"""配置解析与校验。配置错了要在启动时炸，而不是半夜悄悄发错消息。"""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from support import ROOT  # noqa: F401  （顺带把 src 挂上 sys.path）

from coordinator.config import ConfigError, load_config

BASE = {
    "app_id": "cli_x",
    "chats": ["oc_1", "oc_2"],
    "members": [{"key": "levi", "name": "Levi", "open_id": "ou_levi"}],
    "bots": [{"key": "bot1", "name": "Bot1", "webhook_url": "https://example.invalid/h"}],
    "policy": {"owner_open_id": "ou_levi"},
}


def load_from(data: dict, env: dict | None = None):
    tmp = Path(tempfile.mkdtemp()) / "config.json"
    tmp.write_text(json.dumps(data), encoding="utf-8")
    return load_config(str(tmp), env=env or {})


class DryRunFlagTest(unittest.TestCase):
    def test_zero_string_means_off(self):
        env = {"COORDINATOR_DRY_RUN": "0"}
        self.assertFalse(load_from(BASE, env=env).dry_run)

    def test_one_string_means_on(self):
        self.assertTrue(load_from(BASE, env={"COORDINATOR_DRY_RUN": "1"}).dry_run)

    def test_absent_means_off(self):
        self.assertFalse(load_from(BASE).dry_run)

    def test_yaml_true_wins(self):
        data = dict(BASE, dry_run=True)
        self.assertTrue(load_from(data, env={"COORDINATOR_DRY_RUN": "0"}).dry_run)

    def test_empty_string_means_off(self):
        self.assertFalse(load_from(BASE, env={"COORDINATOR_DRY_RUN": ""}).dry_run)


class EnvOverrideTest(unittest.TestCase):
    def test_chat_id_env_used_when_yaml_empty(self):
        data = dict(BASE, chats=[])
        cfg = load_from(data, env={"COORDINATOR_CHAT_ID": "oc_a, oc_b"})
        self.assertEqual(cfg.chats, ["oc_a", "oc_b"])

    def test_yaml_chats_win_over_env(self):
        cfg = load_from(BASE, env={"COORDINATOR_CHAT_ID": "oc_env"})
        self.assertEqual(cfg.chats, ["oc_1", "oc_2"])

    def test_llm_env_fallback(self):
        data = dict(BASE, llm={"enabled": True})
        cfg = load_from(
            data,
            env={"LLM_BASE_URL": "https://llm.example/v1", "LLM_MODEL": "m1"},
        )
        self.assertEqual(cfg.llm.base_url, "https://llm.example/v1")
        self.assertEqual(cfg.llm.model, "m1")

    def test_yaml_llm_wins_over_env(self):
        data = dict(BASE, llm={"base_url": "https://yaml.example/v1", "model": "y1"})
        cfg = load_from(data, env={"LLM_BASE_URL": "https://env.example/v1"})
        self.assertEqual(cfg.llm.base_url, "https://yaml.example/v1")

    def test_secret_only_from_env(self):
        data = dict(BASE, app_secret="should-not-be-read")
        cfg = load_from(data, env={"COORDINATOR_APP_SECRET": "real"})
        self.assertEqual(cfg.app_secret, "real")


class ValidateTest(unittest.TestCase):
    def test_missing_owner(self):
        data = dict(BASE, policy={})
        cfg = load_from(data, env={"COORDINATOR_APP_SECRET": "s"})
        with self.assertRaises(ConfigError) as ctx:
            cfg.validate()
        self.assertIn("owner_open_id", str(ctx.exception))

    def test_missing_secret(self):
        cfg = load_from(BASE)
        with self.assertRaises(ConfigError) as ctx:
            cfg.validate()
        self.assertIn("App Secret", str(ctx.exception))

    def test_bot_without_transport(self):
        data = dict(BASE, bots=[{"key": "dead", "name": "Dead"}])
        cfg = load_from(data, env={"COORDINATOR_APP_SECRET": "s"})
        with self.assertRaises(ConfigError) as ctx:
            cfg.validate()
        self.assertIn("dead", str(ctx.exception))

    def test_duplicate_keys(self):
        data = dict(
            BASE,
            members=[{"key": "same", "name": "A", "open_id": "ou_a"}],
            bots=[{"key": "same", "name": "B", "webhook_url": "https://x.invalid"}],
        )
        cfg = load_from(data, env={"COORDINATOR_APP_SECRET": "s"})
        with self.assertRaises(ConfigError) as ctx:
            cfg.validate()
        self.assertIn("重复", str(ctx.exception))

    def test_dry_run_skips_app_credentials(self):
        cfg = load_from(dict(BASE, dry_run=True))
        cfg.validate()  # 不抛：演练模式不需要 app_id/secret

    def test_valid_config_passes(self):
        cfg = load_from(BASE, env={"COORDINATOR_APP_SECRET": "s"})
        cfg.validate()




class BotRoleTest(unittest.TestCase):
    def test_role_and_ack_mode_parsed(self):
        data = dict(
            BASE,
            bots=[
                {
                    "key": "lead",
                    "name": "总组长",
                    "open_id": "ou_lead",
                    "role": "总组长",
                    "ack_mode": "ticket",
                    "capabilities": ["拆解"],
                }
            ],
        )
        cfg = load_from(data, env={"COORDINATOR_APP_SECRET": "s"})
        bot = cfg.bot("lead")
        self.assertEqual(bot.role, "总组长")
        self.assertEqual(bot.ack_mode, "ticket")
        self.assertTrue(bot.assignable())

    def test_manual_bot_needs_no_transport(self):
        data = dict(
            BASE,
            bots=[{"key": "pojia", "name": "破甲机器人", "ack_mode": "manual"}],
        )
        cfg = load_from(data, env={"COORDINATOR_APP_SECRET": "s"})
        cfg.validate()  # 人工转交位没有自动通道也能通过
        self.assertFalse(cfg.bot("pojia").assignable())


    def test_channel_bot_needs_no_transport(self):
        data = dict(
            BASE,
            bots=[{"key": "push", "name": "发信通道", "ack_mode": "channel"}],
        )
        cfg = load_from(data, env={"COORDINATOR_APP_SECRET": "s"})
        cfg.validate()
        self.assertFalse(cfg.bot("push").assignable())

    def test_invalid_ack_mode_rejected(self):
        data = dict(
            BASE,
            bots=[
                {
                    "key": "odd",
                    "name": "怪机器人",
                    "open_id": "ou_odd",
                    "ack_mode": "telepathy",
                }
            ],
        )
        cfg = load_from(data, env={"COORDINATOR_APP_SECRET": "s"})
        with self.assertRaises(ConfigError) as ctx:
            cfg.validate()
        self.assertIn("ack_mode", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
