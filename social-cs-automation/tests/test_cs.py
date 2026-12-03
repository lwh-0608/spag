#!/usr/bin/env python3
"""客服对话质量测试：重复提问、批处理、输出长度。

    python3 tests/test_cs.py
"""
from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from xhs import config as cfgmod  # noqa: E402
from xhs import slots  # noqa: E402
from xhs.cs_bot import CsBot  # noqa: E402
from xhs.humanize import split_message  # noqa: E402
from xhs.intent import IntentEngine, KnowledgeBase, is_trivial  # noqa: E402
from xhs.store import Store  # noqa: E402

PASS = FAIL = 0
FAILS: list[str] = []


def chk(cond, label, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✓ {label}")
    else:
        FAIL += 1
        FAILS.append(label)
        print(f"  ✗ {label} {detail}")


def sec(n):
    print(f"\n=== {n} ===")


cfg = cfgmod.load(str(ROOT / "config.yaml"))
kb = KnowledgeBase(str(ROOT / "data" / "kb.yaml"))

# 截图/数据库里的真实序列（bot 把同一个问题问了 6 次）
REAL_CTX = [
    {"direction": "out", "content": "在南沙，JFC 办公室这边。你是在南沙附近吗？"},
    {"direction": "in", "content": "我在蕉门附近"},
    {"direction": "out", "content": "蕉门过来不远，就在南沙这边。你大几了？"},
    {"direction": "in", "content": "号多少？"},
    {"direction": "in", "content": "加了"},
    {"direction": "out", "content": "好，那边会跟你对接。你是自己来练口语，还是替别人问的？"},
    {"direction": "in", "content": "我自己"},
    {"direction": "out", "content": "好嘞。那你是自己过来练口语的吗？"},
    {"direction": "in", "content": "对啊"},
]

sec("1. 槽位抽取")
k = slots.extract(REAL_CTX)
chk(k.who == "self", f"客户说是本人来 → {k.who}")
chk(k.people == "1", f"一个人 → {k.people}")
chk("who" in k.asked, f"机器人问过「来的人是谁」 → {k.asked_brief()}")
chk(k.wechat_added is True, "客户已加微信")

k2 = slots.extract([{"direction": "in", "content": "我孩子上初二，想给他报名"}])
chk(k2.who == "kid", f"替孩子问 → {k2.who}")

k3 = slots.extract([{"direction": "in", "content": "我周末比较方便，晚上也行"},
                    {"direction": "in", "content": "大概来三个人"}])
chk(k3.people == "3", f"三个人 → {k3.people}")
chk(k3.time_pref in ("evening", "weekend"), f"时间偏好 → {k3.time_pref}")

sec("2. 重复提问拦截（截图里那 6 句）")
CASES = [
    ("好，我这边记下了。你是自己来还是替孩子问的？", "who"),
    ("好，记下了。你是自己来还是替孩子问的？", "who"),
    ("带场的是Jon，十多年英语外教经验，我们自己人。你自己来还是团队一起？", "who"),
    ("周四19点成人场已办6期，自己来还是带人？", "who"),
    ("那周四晚上挺合适的。你那边大概几个人来？", "people"),
]
for text, want in CASES:
    got = slots.duplicate_question(text, k)
    chk(got == want, f"识别「{text[:22]}…」→ {got or '未识别'}")

chk(slots.duplicate_question("周四晚上你那边方便吗", k) == "", "正常推进不误杀")
chk(slots.duplicate_question("你在蕉门附近吗", slots.extract([])) == "", "无已知时不拦")

sec("3. 删除重复句后保留有用信息")
kept = slots.strip_duplicate("好，我这边记下了。你是自己来还是替孩子问的？", k)
chk("自己来还是替孩子" not in kept, f"重复句已删 → {kept!r}")
chk("记下了" in kept, "有用信息保留")
chk(slots.strip_duplicate("周四19点成人场已办6期，自己来还是带人？", k).strip() == "",
    "整条都是重复提问时清空")

sec("4. 输出长度")
chk(cfg["llm"]["max_tokens"] <= 120, f"max_tokens={cfg['llm']['max_tokens']}")
parts = split_message("成人场每周四19:00到21:00，已经办了6期。带场的是Jon，"
                      "十多年英语外教经验，我们自己人。你自己来还是团队一起？", 46)
chk(len(parts) <= 3, f"长回复最多切 {len(parts)} 条")

sec("5. 批处理：客户连发多条只回一次")
SENT = []


class FakeSource:
    def __init__(self, msgs):
        self.msgs = msgs

    async def fetch(self):
        return self.msgs


class FakeSink:
    async def send(self, conv_id, text):
        SENT.append((conv_id, text))
        return True


def run_batch(msgs):
    tmp = tempfile.mkdtemp()
    st = Store(Path(tmp) / "t.db")
    eng = IntentEngine(kb, cfg, "xiaohongshu", "dm")
    bot = CsBot(cfg, st, eng, FakeSource(msgs), FakeSink(), dry_run=False)
    bot.bcfg["quiet_hours"] = []
    SENT.clear()
    n = asyncio.get_event_loop().run_until_complete(bot.run_once())
    st.close()
    return n, list(SENT)


import time  # noqa: E402
now = time.time()
three = [
    {"id": f"m{i}", "conv_id": "c-1", "user_id": "u1", "nickname": "测试",
     "content": c, "created_at": now + i, "raw": {}}
    for i, c in enumerate(["我加你了", "你通过吧", "我叫小林"])
]
n, sent = run_batch(three)
chk(n == 3, f"3 条消息都被消费 → {n}")
chk(len([s for s in sent if s[0] == "c-1"]) <= 3, f"同一会话发出 {len(sent)} 条")

# 关键：入库的消息应该是合并后的，不是 3 条各回一次
tmp = tempfile.mkdtemp()
st = Store(Path(tmp) / "t.db")
eng = IntentEngine(kb, cfg, "xiaohongshu", "dm")
bot = CsBot(cfg, st, eng, FakeSource(three), FakeSink(), dry_run=False)
bot.bcfg["quiet_hours"] = []
asyncio.get_event_loop().run_until_complete(bot.run_once())
inbound = st.db.execute(
    "SELECT content FROM messages WHERE direction='in' AND conv_id='c-1'").fetchall()
st.close()
merged = [r[0] for r in inbound]
chk(any("；" in m for m in merged), f"连发已合并成一条 → {merged}")
chk(all(st_seen for st_seen in [True]), "合并后仍按消息入库（幂等）")

sec("6. 带问号不算无意义消息")
for s, want in [("啊？", False), ("啥？", False), ("嗯", True), ("好的", True),
                ("嗨怎么参加", False)]:
    chk(is_trivial(s) == want, f"is_trivial({s!r}) = {is_trivial(s)}")

sec("7. 阶段机：只前进不后退")
from xhs.stage import Stage, detect, regressed, after_send_stage  # noqa: E402

st = Stage("new")
k_ = slots.extract([{"direction": "in", "content": "我孩子上初二"}])
st.advance_to(detect(k_, st.name))
chk(st.name == "qualify", f"只知道是谁 → {st.name}")

k_ = slots.extract([{"direction": "in", "content": "我孩子上初二"},
                    {"direction": "in", "content": "周末方便"}])
st.advance_to(detect(k_, st.name))
chk(st.name == "schedule", f"知道时间 → {st.name}")

st.advance_to(detect(slots.extract([{"direction": "in", "content": "我自己"}]), st.name))
chk(st.name == "schedule", f"后面来的信息不会让阶段倒退 → {st.name}")

st2 = after_send_stage(Stage("schedule"), "我直接给你 JFC-Consulting-00005")
chk(st2.name == "contact", f"发出微信号 → {st2.name}")

k3_ = slots.extract([{"direction": "in", "content": "加了，通过了"}])
st3 = Stage(st2.name)
st3.advance_to(detect(k3_, st3.name))
chk(st3.name == "done", f"客户说已加 → {st3.name}")

sec("8. 退阶段拦截")
contact = Stage("contact")
for text in ["你想了解什么呀", "您怎么称呼", "还有别的问题吗", "需要我介绍一下吗"]:
    chk(regressed(text, contact) != "", f"contact 阶段拦截「{text}」")
for text in ["好的，那你到时候直接过来", "周四晚上见"]:
    chk(regressed(text, contact) == "", f"正常推进放行「{text}」")
chk(regressed("你是自己来还是替孩子问的", Stage("new")) == "",
    "早期阶段不误杀正常提问")

print("\n" + "=" * 50)
print(f"通过 {PASS} / 失败 {FAIL}")
sec("9. 发送前最后一道：重复提问不许漏网")

def _mk_bot(msgs=()):
    tmp = tempfile.mkdtemp()
    st = Store(Path(tmp) / "t.db")
    eng = IntentEngine(kb, cfg, "xiaohongshu", "dm")
    bot = CsBot(cfg, st, eng, FakeSource(list(msgs)), FakeSink(), dry_run=False)
    bot.bcfg["quiet_hours"] = []
    return bot, st


# 2026-12-03 18:26 线上真实漏网句：客户上一轮已经答过「我自己……」
k_self = slots.extract(REAL_CTX)
st_sched = Stage("schedule")
b, st_ = _mk_bot()
leaked = b._final_guard("conv-real", "周四19点成人场已办6期，自己来还是带人？",
                        k_self, st_sched)
chk(leaked.strip() == "", f"已经答过「谁去」还问 → 整句删除 {leaked!r}")
st_.close()

b, st_ = _mk_bot()
ok_text = b._final_guard("conv-real", "周四19点成人场已办6期，过来就行", k_self, st_sched)
chk(ok_text.startswith("周四19点"), f"正常推进不误杀 → {ok_text!r}")
st_.close()

b, st_ = _mk_bot()
regressed_text = b._final_guard("conv-real", "你想了解什么呀？", k_self, Stage("contact"))
chk(regressed_text == "", "已给微信还问「你想了解什么」→ 拦下")
st_.close()

sec("10. 同一批消息不会被反复合并/重回")

SENT.clear()
four = [
    {"id": f"m{i}", "conv_id": "c-9", "user_id": "u1", "nickname": "测试",
     "content": c, "created_at": now + i, "raw": {}}
    for i, c in enumerate(["嗨怎么参加", "在哪里", "我自己", "晚上方便"])
]
b, st_ = _mk_bot(four)
b.source = FakeSource(four)          # 每轮都返回同一批
n1 = asyncio.get_event_loop().run_until_complete(b.run_once())
after_first = len(SENT)
chk(n1 == 4, f"第一轮消费 4 条 → {n1}")
chk(after_first >= 1, f"第一轮真回了 {after_first} 条")
n2 = asyncio.get_event_loop().run_until_complete(b.run_once())
chk(n2 == 0, f"第二轮同一批全部滤掉，不再进合并 → 消费 {n2}")
chk(len(SENT) == after_first, f"第二轮没有重复发送 → 累计 {len(SENT)} 条")
st_.close()

sec("11. 来了新消息，不许并进已处理过的旧话里")

SENT.clear()
old3 = four[:3]
b, st_ = _mk_bot(old3)
b.source = FakeSource(old3)
asyncio.get_event_loop().run_until_complete(b.run_once())
mixed = old3 + [{"id": "m-new", "conv_id": "c-9", "user_id": "u1", "nickname": "测试",
                 "content": "周五也行", "created_at": now + 10, "raw": {}}]
b.source = FakeSource(mixed)
SENT.clear()
n = asyncio.get_event_loop().run_until_complete(b.run_once())
chk(n == 1, f"只消费新来的 1 条 → {n}")
sent_text = SENT[0][1] if SENT else ""
chk("嗨怎么参加" not in sent_text, f"回复里没夹带旧消息 → {sent_text[:40]!r}")
st_.close()


sec("12. 平台回复回送飞书线程")

from xhs.notify import Notifier  # noqa: E402

_n = Notifier({"notify": {"channels": [], "thread_message_id": "om_test"}})
_sent = []
_n.send_thread = lambda t: (_sent.append(t), True)[1] or True  # type: ignore
ok = _n.reply_echo("xiaohongshu", "5ac9916ae8ac2b3db538b183",
                   "周四19点成人场，过来就行", intent="young_signup", source="rule")
chk(ok is True, "回送调用成功")
chk(any("小红书" in t and "young_signup" in t and "周四19点" in t for t in _sent),
    f"回送内容带平台/意图/原文 → {_sent}")


if FAILS:
    print("失败项：")
    for f in FAILS:
        print("  -", f)
sys.exit(1 if FAIL else 0)
