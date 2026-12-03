"""飞书通知：把实质性操作和增长数据推到线程里。

两种通道：
  lark     —— 走本机 lark-cli（需要先 `lark-cli config init` 授权）
  webhook  —— 走群机器人 webhook，最省事，不需要授权

统一接口：notify.send(title, lines) 或 notify.event("publish", ...)
"""
from __future__ import annotations

import json
import shutil
import subprocess
import time
from pathlib import Path

import httpx

LARK_BIN = shutil.which("lark-cli") or "/opt/homebrew/lib/node_modules/@larksuite/cli/bin/lark-cli"


class Notifier:
    def __init__(self, cfg: dict, log_path: str = "data/notify.log"):
        n = (cfg or {}).get("notify", {}) or {}
        self.channel = n.get("channel", "none")
        # 多通道：CEO 2026-12-03 口径——破甲 webhook 只做通知（只能发不能收），
        # 任务入口走能收发的自建应用；两边同时推，任何一个挂了另一个还在。
        self.channels = [c for c in (n.get("channels") or [self.channel]) if c]
        self.last_results: dict[str, bool] = {}
        # 回送目标：飞书总群里这条任务的线程（om_ 根消息 id）。
        # 机器人每条回复都回送这条线程，群里能按平台看清谁回了什么。
        self.thread_message_id = n.get("thread_message_id", "")
        self.profile = n.get("lark_profile", "")
        self.webhook = n.get("webhook_url", "")
        self.target = n.get("target_chat_id", "") or n.get("target_user_id", "")
        # 自建应用通道：能收也能发。群机器人 webhook（破甲）只能发，收不到回复，
        # 2026-12-03 换人 → 用已在群里跑长连接的「社交媒体物料机器人」。
        fs = n.get("feishu_app") or {}
        self.app_id = fs.get("app_id", "")
        self.app_secret = fs.get("app_secret", "")
        self.app_chat = fs.get("chat_id", "") or self.target
        self._app = None
        self.enabled = any(c in ("lark", "webhook", "app") for c in self.channels)
        self.log = Path(log_path)
        self.log.parent.mkdir(parents=True, exist_ok=True)

    # ---------------- 对外 ----------------
    def send(self, title: str, lines: list[str] | str | None = None) -> bool:
        body = self._format(title, lines)
        ok = self._dispatch(body)
        self._write_log(title, body, ok)
        return ok

    def event(self, kind: str, **kw) -> bool:
        """结构化事件：publish / lead / error / daily。"""
        icon = {"publish": "📮", "lead": "⚡", "error": "🔴",
                "daily": "📊", "boot": "🟢"}.get(kind, "•")
        title = f"{icon} {kw.get('title', kind)}"
        lines = [f"{k}：{v}" for k, v in kw.items() if k != "title" and v not in (None, "")]
        return self.send(title, lines)

    # ---------------- 内部 ----------------
    @staticmethod
    def _format(title: str, lines) -> str:
        ts = time.strftime("%m-%d %H:%M")
        if isinstance(lines, str):
            lines = [lines]
        body = [f"**{title}**", f"_{ts}_"]
        if lines:
            body.append("")
            body.extend(f"- {ln}" for ln in lines)
        return "\n".join(body)

    def _dispatch(self, text: str) -> bool:
        if not self.enabled:
            return False
        results: dict[str, bool] = {}
        for ch in self.channels:
            if ch == "webhook":
                results[ch] = self._via_webhook(text)
            elif ch == "app":
                results[ch] = self._via_app(text)
            elif ch == "lark":
                results[ch] = self._via_lark(text)
        self.last_results = results
        # 只要有一条通道送到就算通知成功：另一条挂了不该把整条消息吞掉
        return any(results.values()) if results else False

    def send_thread(self, text: str) -> bool:
        """回到「总群线程」：走 lark-cli 的 reply-in-thread，不刷主群。"""
        if not text:
            return False
        mid = self.thread_message_id
        if not mid:
            return self.send(text)
        cmd = [LARK_BIN, "im", "+messages-reply", "--message-id", mid,
               "--reply-in-thread", "--text", text]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
            out = (r.stdout or "") + (r.stderr or "")
            ok = '"ok": true' in out or '"ok":true' in out
            if not ok:
                print(f"[notify] 线程回送失败: {out[:200]}")
            return ok
        except Exception as e:
            print(f"[notify] 线程回送异常 {e!r}")
            return False

    PLATFORM_LABEL = {"xiaohongshu": "小红书", "douyin": "抖音",
                      "tieba": "百度贴吧", "kuaishou": "快手"}

    def reply_echo(self, platform: str, conv_id: str, text: str,
                   intent: str = "", source: str = "") -> bool:
        """一条平台回复的流水：哪个平台、哪个会话、什么意图、回了什么。"""
        if not self.thread_message_id:
            return False
        label = self.PLATFORM_LABEL.get(platform, platform or "未知平台")
        short = (conv_id or "")[:12]
        line = f"[{label}] {short} · {intent or '-'}({source or '-'})：{text}"
        return self.send_thread(line)

    def _via_webhook(self, text: str) -> bool:
        if not self.webhook:
            return False
        try:
            r = httpx.post(
                self.webhook,
                json={"msg_type": "text", "content": {"text": text}},
                timeout=15,
            )
            return r.status_code == 200
        except Exception as e:
            print(f"[notify] webhook 失败 {e!r}")
            return False

    def _via_app(self, text: str) -> bool:
        """走自建应用发（同一条长连接还能收指令，双向往返才闭合）。"""
        if not (self.app_id and self.app_secret and self.app_chat):
            print("[notify] app 通道缺少 app_id/app_secret/chat_id")
            return False
        try:
            if self._app is None:
                from .feishu_bot import FeishuBot
                self._app = FeishuBot({"notify": {"feishu_app": {
                    "app_id": self.app_id, "app_secret": self.app_secret}}})
            return self._app.send(self.app_chat, text)
        except Exception as e:
            print(f"[notify] app 发送异常 {e!r}")
            return False

    def _via_lark(self, text: str) -> bool:
        if not self.target:
            print("[notify] 未配置 target_chat_id / target_user_id")
            return False
        cmd = [LARK_BIN]
        if self.profile:
            cmd += ["--profile", self.profile]
        # 目标既可能是 chat 也可能是 user
        key = "--chat-id" if self.target.startswith("oc_") else "--user-id"
        cmd += ["im", "+messages-send", key, self.target, "--text", text]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
            out = (r.stdout or "") + (r.stderr or "")
            if '"ok": true' in out or '"ok":true' in out:
                return True
            print(f"[notify] lark 失败: {out[:200]}")
            return False
        except Exception as e:
            print(f"[notify] lark 异常 {e!r}")
            return False

    def _write_log(self, title: str, body: str, ok: bool) -> None:
        with self.log.open("a", encoding="utf-8") as f:
            f.write(json.dumps(
                {"ts": time.time(), "title": title, "ok": ok,
                 "results": getattr(self, "last_results", {}), "body": body},
                ensure_ascii=False) + "\n")
