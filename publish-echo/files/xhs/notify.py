"""飞书通知：把实质性操作和增长数据推到线程里。

两种通道：
  lark     —— 走本机 lark-cli（需要先 `lark-cli config init` 授权）
  webhook  —— 走群机器人 webhook，最省事，不需要授权
  app      —— 自建应用，能收能发（客服 / 任务入口 / 发图都走这条）

回传目标线程不再写死：``thread_target.resolve`` 依次看显式参数、环境变量、
``data/thread_target.json``（用户在线程里提需求时写入）、最后才是
``notify.thread_message_id`` 兜底。线程回送失败会落日志并改发主群，绝不静默丢。

统一接口：``notify.send(title, lines)``、``notify.send_thread(text)``、
``notify.echo_event("publish", ...)``。
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import httpx

from .thread_target import is_message_id, resolve as resolve_thread_target

LARK_BIN = (shutil.which("lark-cli")
            or "/opt/homebrew/lib/node_modules/@larksuite/cli/bin/lark-cli")


class Notifier:
    def __init__(self, cfg: dict, log_path: str = "data/notify.log"):
        self._cfg = cfg or {}
        n = (cfg or {}).get("notify", {}) or {}
        self.channel = n.get("channel", "none")
        # 多通道：CEO 2026-12-03 口径——破甲 webhook 只做通知（只能发不能收），
        # 任务入口走能收发的自建应用；两边同时推，任何一个挂了另一个还在。
        self.channels = [c for c in (n.get("channels") or [self.channel]) if c]
        self.last_results: dict[str, bool] = {}
        # 回送目标兜底：只在没有显式/状态目标时使用（见 xhs/thread_target.py）。
        self.thread_message_id = n.get("thread_message_id", "")
        self.thread_ttl_hours = float(n.get("thread_ttl_hours", 24) or 0)
        self.echo_state_dir = Path(n.get("echo_state_dir", "data/echo"))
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
        self.cwd = Path.cwd()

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

    # ---------------- 线程回传 ----------------
    def thread_target(self, explicit: str = "") -> tuple[str, str]:
        return resolve_thread_target(
            self._cfg, explicit, ttl_hours=self.thread_ttl_hours)

    def send_thread(self, text: str, thread_id: str = "", image: str = "",
                    idempotency_key: str = "", fallback: bool = True) -> bool:
        """把一条消息回到目标线程（图片可单发）。

        - thread_id 显式给就用；否则按 thread_target 解析。
        - 失败重试一次，仍失败则落日志并（默认）改发主群，保证不静默丢消息。
        - 图片路径必须是工作目录内的相对路径：lark-cli 不接受绝对路径。
        """
        if not text and not image:
            return False
        if text and image:
            # 一条消息只能带一种内容：先发文字，再单独发图
            ok = self.send_thread(text, thread_id=thread_id, fallback=fallback)
            if not ok:
                return False
            img_key = (idempotency_key + "-img") if idempotency_key else ""
            return self.send_thread("", thread_id=thread_id, image=image,
                                    idempotency_key=img_key, fallback=fallback)
        mid, source = self.thread_target(thread_id)
        if not mid:
            print("[notify] 没有可用的线程目标，改发主群")
            ok = self._dispatch(text) if text else False
            self._write_log("thread:无目标", text or f"[图片] {image}", ok,
                            extra={"source": source})
            return ok

        cmd = [LARK_BIN, "im", "+messages-reply", "--message-id", mid,
               "--reply-in-thread"]
        if image:
            try:
                cmd += ["--image", self._rel(image)]
            except ValueError as e:
                print(f"[notify] 图片路径不可用：{e}")
                return self.send_thread(text, thread_id=mid, fallback=fallback)
        else:
            cmd += ["--text", text]
        if idempotency_key:
            cmd += ["--idempotency-key", idempotency_key[:50]]

        ok = self._run_lark(cmd, attempts=2)
        self._write_log(f"thread:{source}", text or f"[图片] {image}", ok,
                        extra={"thread": mid, "source": source})
        if not ok:
            print("[notify] 线程回送失败，改发主群")
            if fallback and text:
                fallback_ok = self._dispatch(text)
                self._write_log("thread:fallback", text, fallback_ok,
                                extra={"thread": mid})
                return fallback_ok
        return ok

    def echo_event(self, kind: str, thread_id: str = "", image: str = "",
                   **kw) -> bool:
        """发布回执/线索/异常：一条结构化消息回到线程，可附一张图。"""
        icon = {"publish": "📮", "lead": "⚡", "error": "🔴",
                "daily": "📊", "boot": "🟢"}.get(kind, "•")
        title = kw.pop("title", kind)
        lines = [f"{k}：{v}" for k, v in kw.items() if v not in (None, "")]
        text = self._format(f"{icon} {title}", lines)
        ok = self.send_thread(text, thread_id=thread_id)
        if ok and image:
            ok = self.send_thread("", thread_id=thread_id, image=image)
        return ok

    PLATFORM_LABEL = {"xiaohongshu": "小红书", "douyin": "抖音",
                      "tieba": "百度贴吧", "kuaishou": "快手"}

    def reply_echo(self, platform: str, conv_id: str, text: str,
                   intent: str = "", source: str = "",
                   thread_id: str = "") -> bool:
        """一条平台回复的流水：哪个平台、哪个会话、什么意图、回了什么。"""
        label = self.PLATFORM_LABEL.get(platform, platform or "未知平台")
        short = (conv_id or "")[:12]
        line = f"[{label}] {short} · {intent or '-'}({source or '-'})：{text}"
        if thread_id:
            return self.send_thread(line, thread_id=thread_id)
        return self.send_thread(line)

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

    def _rel(self, path: str | Path) -> str:
        p = Path(path)
        if p.is_absolute():
            try:
                p = p.resolve().relative_to(self.cwd.resolve())
            except ValueError as e:
                raise ValueError(f"{path} 不在工作目录 {self.cwd} 内") from e
        else:
            p = (self.cwd / p).resolve()
            p = p.relative_to(self.cwd.resolve())
        if str(p).startswith(".."):
            raise ValueError(f"{path} 指到工作目录外")
        return str(p)

    @staticmethod
    def _lark_ok(out: str) -> bool:
        try:
            return bool(json.loads(out).get("ok"))
        except (ValueError, AttributeError):
            return '"ok": true' in out or '"ok":true' in out

    def _run_lark(self, cmd: list[str], attempts: int = 1) -> bool:
        last = ""
        for i in range(max(1, attempts)):
            try:
                r = subprocess.run(cmd, capture_output=True, text=True,
                                   timeout=60, cwd=str(self.cwd))
                out = (r.stdout or "") + (r.stderr or "")
                if r.returncode == 0 and self._lark_ok(out):
                    return True
                last = out
            except Exception as e:  # noqa: BLE001 - 网络/CLI 异常都要落日志
                last = repr(e)
            if i + 1 < attempts:
                time.sleep(1.0)
        print(f"[notify] lark 调用失败: {last[:200]}")
        return False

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
        return self._run_lark(cmd)

    def _write_log(self, title: str, body: str, ok: bool,
                   extra: dict | None = None) -> None:
        rec = {"ts": time.time(), "title": title, "ok": ok,
               "results": getattr(self, "last_results", {}), "body": body}
        if extra:
            rec["extra"] = extra
        with self.log.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
