#!/usr/bin/env python3
"""飞书 → 本机任务通道：群里 @机器人 下指令，本机执行，结果回群。

    python3 scripts/feishu_taskd.py                 # 默认：任务走 dsh headless
    python3 scripts/feishu_taskd.py --shell         # 额外放开 ! 前缀的裸 shell
    python3 scripts/feishu_taskd.py --dry           # 只打印解析，不执行
    python3 scripts/feishu_taskd.py --concurrency 3 # 同时跑几个任务

指令（群里 @机器人 后面跟）：
    /t <任务>     交给 dsh headless 跑（会长任务，先回执，跑完再回）
    任务：<任务>  同上，中文前缀
    !<命令>      直接本机 shell（要 --shell 或 config allow_shell: true）
    /ping         看还活着没
    /help         指令表
    /ps           看在跑的任务
    /kill <id>    掐掉一个任务

谁有权限：config.yaml 的 notify.taskd.allow_open_ids，留空则只允许自己
（Levi = ou_76ff6886867fad7178a05ad779bd4c58）。群里别人 @ 会被记一笔然后无视。

为什么先回执再回结果：
  dsh headless 一次任务常要几十秒到几分钟，飞书长连接的事件回调超时会重投，
  同步跑就会重复执行。回执 + 后台线程 + 去重窗口是这个场景的正确形状。

落盘：data/tasks/<id>.json（指令、状态、耗时）、data/tasks/<id>.out（原始输出）
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from xhs import config as cfgmod  # noqa: E402
from xhs.feishu_bot import FeishuBot, Meta  # noqa: E402

TASK_DIR = ROOT / "data" / "tasks"
LOG = ROOT / "data" / "taskd.log"

LEVI = "ou_76ff6886867fad7178a05ad779bd4c58"
CHUNK = 3500          # 飞书单条文本别顶到上限，按 3500 字切

HELP = """指令表
/t <任务>     dsh headless 执行（长任务，先回执）
任务：<任务>  同上
!<命令>       本机 shell（需 --shell 开启）
/ping /ps /kill <id> /help"""


def log(line: str) -> None:
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(f"[{stamp}] {line}\n")
    print(f"[taskd] {line}", flush=True)


class Task:
    __slots__ = ("id", "kind", "body", "chat_id", "sender", "started", "proc",
                 "state", "thread_root")

    def __init__(self, tid: str, kind: str, body: str, chat_id: str, sender: str,
                 thread_root: str = ""):
        self.id, self.kind, self.body = tid, kind, body
        self.chat_id, self.sender = chat_id, sender
        # 任务是在话题线程里派下来的，回执与结果就回那条线程
        self.thread_root = thread_root
        self.started = time.time()
        self.proc: subprocess.Popen | None = None
        self.state = "running"


class TaskDaemon:
    def __init__(self, cfg: dict, allow_shell: bool, dry: bool, concurrency: int,
                 dsh_profile: str, timeout: int, dsh_home: str = ""):
        self.cfg = cfg
        self.allow_shell = allow_shell
        self.dry = dry
        self.timeout = timeout
        self.dsh_profile = dsh_profile
        # dsh 的 profile 目录默认在 ~/.dsh，沙箱里写不进去；
        # 指到工作区内部，任务就能在受限环境里跑起来
        self.dsh_home = dsh_home or str(ROOT / ".dsh-home")
        self.pool = ThreadPoolExecutor(max_workers=max(1, concurrency))
        self.tasks: dict[str, Task] = {}
        self._seq = itertools.count(1)
        self._lock = threading.Lock()

        td = ((cfg.get("notify") or {}).get("taskd") or {})
        allow = td.get("allow_open_ids") or [LEVI]
        if isinstance(allow, str):
            allow = [allow]
        self.allow = set(x.strip() for x in allow if x and x.strip())
        if td.get("allow_shell"):
            self.allow_shell = True
        self.max_reply_chunks = int(td.get("max_reply_chunks", 3))

    # ---------------- 分发 ----------------
    def handle(self, text: str, meta: Meta) -> str | None:
        raw = (text or "").strip()
        if not raw:
            return None
        if meta.sender_id not in self.allow:
            log(f"拒 {meta.sender_id[:12]}（不在白名单）「{raw[:40]}」")
            return f"没有派活权限。把 open_id 加进 config.yaml 的 notify.taskd.allow_open_ids：{meta.sender_id}"

        if raw in ("/help", "help", "/?"):
            return HELP
        if raw == "/ping":
            return f"pong · 在跑 {self._running()} 个 · 队列 {len(self.tasks)}"
        if raw == "/ps":
            return self._ps()
        if raw.startswith("/kill"):
            return self._kill(raw.split(maxsplit=1)[1] if len(raw.split(maxsplit=1)) > 1 else "")

        if raw.startswith("!"):
            if not self.allow_shell:
                log("shell 未开启，忽略")
                return "shell 没开：加 --shell 或 config.yaml 的 notify.taskd.allow_shell: true"
            return self._spawn("shell", raw[1:].strip(), meta)

        for p in ("/t ", "任务：", "任务:"):
            if raw.startswith(p):
                return self._spawn("dsh", raw[len(p):].strip(), meta)
        # 没前缀也当任务，群里 @ 一下说句话就是活
        return self._spawn("dsh", raw, meta)

    def _spawn(self, kind: str, body: str, meta: Meta) -> str:
        if not body:
            return "任务体是空的"
        tid = f"t{next(self._seq):04d}"
        root = getattr(meta, "root_id", "") or getattr(meta, "parent_id", "") or meta.msg_id
        thread_root = root if getattr(meta, "thread_id", "") else ""
        if thread_root:
            try:
                from xhs.thread_target import remember
                remember(thread_root, getattr(meta, "thread_id", ""), note=f"taskd:{tid}")
            except Exception as e:  # noqa: BLE001
                log(f"记录线程目标失败 {e!r}")
        t = Task(tid, kind, body, meta.chat_id, meta.sender_id, thread_root)
        with self._lock:
            self.tasks[tid] = t
        log(f"受理 {tid} {kind} <- {meta.sender_id[:12]} 「{body[:60]}」")
        if self.dry:
            log(f"{tid} dry-run 不执行")
            return f"[dry] {tid} {kind}：{body[:200]}"
        self.pool.submit(self._run, t)
        return f"已受理 {tid}（{kind}），跑完回这里"

    # ---------------- 执行 ----------------
    def _run(self, t: Task) -> None:
        TASK_DIR.mkdir(parents=True, exist_ok=True)
        cmd = self._cmd(t)
        out_path = TASK_DIR / f"{t.id}.out"
        t0 = time.time()
        try:
            with out_path.open("wb") as f:
                t.proc = subprocess.Popen(cmd, cwd=str(ROOT), stdout=f,
                                          stderr=subprocess.STDOUT,
                                          env=self._env(), start_new_session=True)
                rc = t.proc.wait(timeout=self.timeout)
            t.state = "done" if rc == 0 else f"exit{rc}"
        except subprocess.TimeoutExpired:
            self._kill_proc(t)
            t.state = "timeout"
        except Exception as e:  # noqa: BLE001
            t.state = f"error:{e!r}"
        dur = time.time() - t0

        text = out_path.read_text(encoding="utf-8", errors="replace") if out_path.exists() else ""
        meta = {"id": t.id, "kind": t.kind, "cmd": cmd, "state": t.state,
                "seconds": round(dur, 1), "body": t.body}
        (TASK_DIR / f"{t.id}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2),
                                               encoding="utf-8")
        log(f"{t.id} {t.state} {dur:.1f}s 输出 {len(text)} 字")
        self._reply(t, text, dur)

    def _cmd(self, t: Task) -> list[str]:
        if t.kind == "shell":
            return ["/bin/zsh", "-lc", t.body]
        return ["dsh", "--profile", self.dsh_profile, t.body]

    def _env(self) -> dict:
        env = dict(os.environ)
        env.setdefault("PYTHONUNBUFFERED", "1")
        env["DSH_HOME"] = self.dsh_home
        return env

    def _reply(self, t: Task, text: str, dur: float) -> None:
        head = f"[{t.id}] {t.state} · {dur:.0f}s"
        body = text.strip() or "(没有输出)"
        chunks = [body[i:i + CHUNK] for i in range(0, len(body), CHUNK)]
        keep = chunks[:self.max_reply_chunks]
        tail = ""
        if len(chunks) > len(keep):
            tail = f"\n…省略 {len(chunks) - len(keep)} 段，全文：data/tasks/{t.id}.out"
        self._send(t.chat_id, head + "\n" + "\n".join(keep) + tail,
                   thread_root=t.thread_root)

    def _send(self, chat_id: str, text: str, thread_root: str = "") -> None:
        # 由 bot 注入，避免多写一份发送逻辑
        if self.bot:
            self.bot.send(chat_id, text, thread_root=thread_root)

    # ---------------- 运维 ----------------
    def _running(self) -> int:
        return sum(1 for t in self.tasks.values() if t.state == "running")

    def _ps(self) -> str:
        rows = []
        for t in self.tasks.values():
            el = time.time() - t.started
            rows.append(f"{t.id} {t.state} {el:.0f}s {t.kind} {t.body[:40]}")
        return "\n".join(rows[-10:]) or "没有任务"

    def _kill(self, tid: str) -> str:
        t = self.tasks.get(tid.strip())
        if not t:
            return f"没有 {tid}"
        self._kill_proc(t)
        t.state = "killed"
        log(f"{tid} 手动终止")
        return f"{tid} 已终止"

    @staticmethod
    def _kill_proc(t: Task) -> None:
        if t.proc and t.proc.poll() is None:
            try:
                os.killpg(os.getpgid(t.proc.pid), 15)
            except Exception:  # noqa: BLE001
                t.proc.kill()

    bot: FeishuBot | None = None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", default="")
    ap.add_argument("--secret", default="")
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--respond", default="at", choices=["at", "all", "none"])
    ap.add_argument("--shell", action="store_true", help="放开 ! 前缀裸 shell")
    ap.add_argument("--dry", action="store_true", help="只解析不执行")
    ap.add_argument("--concurrency", type=int, default=2)
    ap.add_argument("--profile", default="headless", help="dsh profile")
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--dsh-home", default="", help="dsh 的 HOME，默认 <repo>/.dsh-home")
    ap.add_argument("--allow-bots", action="store_true")
    a = ap.parse_args()

    cfg = cfgmod.load(a.config)
    d = TaskDaemon(cfg, a.shell, a.dry, a.concurrency, a.profile, a.timeout, a.dsh_home)
    bot = FeishuBot(cfg, handler=d.handle, app_id=a.app, app_secret=a.secret,
                    respond_to=a.respond, ignore_bots=not a.allow_bots)
    d.bot = bot

    print("[taskd] 白名单：", ", ".join(sorted(d.allow)) or "(空)", flush=True)
    print(f"[taskd] 执行器：{'shell 已开' if d.allow_shell else 'dsh only'} · "
          f"并发 {a.concurrency} · 超时 {a.timeout}s · dry={a.dry}", flush=True)
    bot.start()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
