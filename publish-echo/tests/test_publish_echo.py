#!/usr/bin/env python3
"""离线自测：发布回传链路（线程目标 / 线程回送 / 物料回传 / 回执）。

python tests/test_publish_echo.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# 线上项目目录直接跑；归档目录（publish-echo/）里跑则用 files/ 下的源码
for cand in (ROOT, ROOT / "files"):
    if (cand / "xhs").exists():
        sys.path.insert(0, str(cand))

import xhs.notify as notify_mod  # noqa: E402
import xhs.thread_target as tt  # noqa: E402
from xhs.notify import Notifier  # noqa: E402
from xhs.publish_echo import (append_receipt, build_messages,  # noqa: E402
                              load_receipts, push_pack)

PASS, FAIL = [], []


def check(name: str, cond: bool, extra: str = "") -> None:
    (PASS if cond else FAIL).append(name)
    print(f"  {'✓' if cond else '×'} {name} {extra}")


def sec(title: str) -> None:
    print(f"\n== {title}")


CFG = {"notify": {"channels": [], "thread_message_id": "om_config_root",
                  "thread_ttl_hours": 24}}
OLD = "om_x100b7e2175aa7d34c1c05571b003265"   # 12-03 旧线程根
NEW = "om_x100b7e10f64fb0acc348779aec29aef"   # 12-04 新线程根


def test_thread_target(tmp: Path) -> None:
    sec("1. 线程目标解析：显式 > 环境 > 状态 > 配置")
    name = str(tmp / "thread_target.json")
    os.environ.pop(tt.ENV_VAR, None)

    got, src = tt.resolve(CFG, name=name)
    check("没有状态时回落到配置", (got, src) == ("om_config_root", "config"), f"{got}/{src}")

    tt.remember(NEW, "omt_test", note="unit", name=name)
    got, src = tt.resolve(CFG, name=name)
    check("状态文件优先于配置", (got, src) == (NEW, "state"), f"{got}/{src}")

    os.environ[tt.ENV_VAR] = "om_env_root"
    got, src = tt.resolve(CFG, name=name)
    check("环境变量优先于状态", (got, src) == ("om_env_root", "env"), f"{got}/{src}")
    os.environ.pop(tt.ENV_VAR, None)

    got, src = tt.resolve(CFG, explicit=NEW, name=name)
    check("显式参数最优先", (got, src) == (NEW, "cli"), f"{got}/{src}")

    # 过期状态不粘住旧线程
    st = json.loads(Path(name).read_text("utf-8"))
    st["ts"] = time.time() - 25 * 3600
    Path(name).write_text(json.dumps(st), "utf-8")
    got, src = tt.resolve(CFG, name=name)
    check("状态过期回落配置（不往死线程发）", (got, src) == ("om_config_root", "config"),
          f"{got}/{src}")

    tt.remember(OLD, name=name)
    got, _ = tt.resolve({"notify": {"thread_message_id": NEW}}, name=name)
    check("新状态覆盖旧线程", got == OLD, got)

    try:
        tt.remember("omt_not_a_message", name=name)
        ok = False
    except ValueError:
        ok = True
    check("omt_ 线程 id 不能当回复目标", ok)


def test_send_thread(tmp: Path) -> None:
    sec("2. 线程回送：reply_in_thread + 失败回落主群")
    calls: list[list[str]] = []
    fallback: list[str] = []

    class R:
        returncode = 0
        stdout = '{"ok": true, "data": {"message_id": "om_sent"}}'
        stderr = ""

    real_run = notify_mod.subprocess.run
    notify_mod.subprocess.run = lambda cmd, **kw: (calls.append(cmd), R())[1]
    n = Notifier(CFG, log_path=str(tmp / "notify.log"))
    n._dispatch = lambda text: (fallback.append(text), True)[1]  # type: ignore
    ok = n.send_thread("物料正文", thread_id=NEW)
    notify_mod.subprocess.run = real_run

    check("回送成功", ok is True)
    cmd = calls[0]
    check("用 reply-in-thread", "--reply-in-thread" in cmd, " ".join(cmd[:5]))
    check("回复到指定线程根消息", NEW in cmd)
    check("本轮没有走主群回落", fallback == [])

    # 失败两次 → 回落主群，消息不丢
    class Bad:
        returncode = 1
        stdout = '{"ok": false, "msg": "boom"}'
        stderr = ""
    notify_mod.subprocess.run = lambda cmd, **kw: Bad()
    n2 = Notifier(CFG, log_path=str(tmp / "notify2.log"))
    n2._dispatch = lambda text: (fallback.append(text), True)[1]  # type: ignore
    ok = n2.send_thread("发不出去的回执", thread_id=NEW)
    notify_mod.subprocess.run = real_run
    check("线程失败后回落主群成功", ok is True and fallback, f"fallback={fallback}")
    log = (tmp / "notify2.log").read_text("utf-8")
    check("失败也落日志", "thread:" in log and '"ok": false' in log)

    # 图片走相对路径（lark-cli 不接受绝对路径）
    calls.clear()
    notify_mod.subprocess.run = lambda cmd, **kw: (calls.append(cmd), R())[1]
    img = tmp / "poster.png"
    img.write_bytes(b"png")
    n3 = Notifier(CFG, log_path=str(tmp / "notify3.log"))
    n3.cwd = tmp
    n3.send_thread("", thread_id=NEW, image=str(img))
    notify_mod.subprocess.run = real_run
    check("图片用工作目录相对路径", "--image" in calls[0]
          and calls[0][calls[0].index("--image") + 1] == "poster.png",
          str(calls[0][-2:]))

    # 文字 + 图片：必须分两条发，不能把文字吞掉
    calls.clear()
    notify_mod.subprocess.run = lambda cmd, **kw: (calls.append(cmd), R())[1]
    n4 = Notifier(CFG, log_path=str(tmp / "notify4.log"))
    n4.cwd = tmp
    ok = n4.send_thread("先发文字", thread_id=NEW, image=str(img))
    notify_mod.subprocess.run = real_run
    check("文图分两条发送", ok and len(calls) == 2
          and "--text" in calls[0] and "--image" in calls[1], str(len(calls)))


def test_pack(tmp: Path) -> None:
    sec("3. 物料回传：内容 + 配图 + 回执 + 幂等")
    manifest = {"date": "2026-12-04", "items": [{
        "title": "大学生和刚毕业的，这场适合你",
        "body": "青少场现在是首期，还在招。\n📍 广州南沙",
        "image": "content/daily/2026-12-04/poster-1.png",
        "topics": ["大学生", "英语角"],
    }]}
    append_receipt("小红书", manifest["items"][0]["title"], "失败",
                   error="登录态过期", date="2026-12-04", root=tmp)
    receipts = load_receipts("2026-12-04", root=tmp)
    check("回执落盘可读", len(receipts) == 1 and receipts[0]["error"] == "登录态过期")

    msgs = build_messages(manifest, receipts, "2026-12-04")
    kinds = [m["kind"] for m in msgs]
    check("消息序列：开篇→条目→收尾", kinds == ["header", "item", "footer"], str(kinds))
    item = msgs[1]
    check("条目带标题/正文/配图/平台/状态",
          "【1】" in item["text"] and "青少场" in item["text"]
          and "poster-1.png" in item["text"] and "小红书" in item["text"]
          and "失败" in item["text"], item["text"][:80])
    check("条目附图片路径", item["image"].endswith("poster-1.png"))

    class Fake:
        def __init__(self):
            self.sent = []
        def thread_target(self, explicit=""):
            return NEW, "cli"
        def send_thread(self, text, thread_id="", image="", **kw):
            self.sent.append((text, image))
            return True

    f = Fake()
    r1 = push_pack(f, manifest, receipts, "2026-12-04", thread_id=NEW, root=tmp)
    check("首次回传全部送达", r1["ok"] and r1["sent"] == 3 and r1["failed"] == 0,
          str(r1))
    n1 = len(f.sent)

    r2 = push_pack(f, manifest, receipts, "2026-12-04", thread_id=NEW, root=tmp)
    check("重复执行不刷屏（幂等）", r2["ok"] and r2["sent"] == 0 and r2["skipped"] == 3,
          str(r2))
    check("第二次没有新增消息", len(f.sent) == n1)

    r3 = push_pack(f, manifest, receipts, "2026-12-04", thread_id=NEW,
                   root=tmp, force=True)
    check("--force 可重发", r3["sent"] == 3)

    r4 = push_pack(f, manifest, receipts, "2026-12-04", thread_id="om_missing",
                   root=tmp, dry_run=True)
    check("dry-run 只预览", r4["messages"] and r4["sent"] == 0)


def main() -> int:
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        test_thread_target(tmp)
        test_send_thread(tmp)
        test_pack(tmp)
    print(f"\n通过 {len(PASS)} 项")
    if FAIL:
        print("失败项：")
        for f in FAIL:
            print("  -", f)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
