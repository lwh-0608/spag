"""发布物料回传：把一天的物料（内容 + 配图 + 回执）按条推到线程。

2026-12-04 之前：物料只走 ``Notifier.send`` 发主群，回执事件也只发主群，
用户在新开的线程里说「把今天的发布物料传回来」时，线程里什么都没有。
现在统一走这里，顺序是：开篇（日期/条数/平台/状态）→ 每条（标题+正文+
配图+回执）→ 收尾（后续回执怎么回）。

状态文件 ``content/daily/<date>/echo-state.json`` 记录已回传的条目标识，
重复执行不会把同一份物料刷两遍；``--force`` 可以重发。
"""
from __future__ import annotations

import json
import time
from pathlib import Path

DEFAULT_PLATFORMS = ("小红书", "抖音", "百度贴吧")


def receipts_path(root: str | Path = ".") -> Path:
    return Path(root) / "data" / "publish_receipts.jsonl"


def append_receipt(platform: str, title: str, status: str, *,
                   url: str = "", error: str = "", date: str = "",
                   root: str | Path = ".") -> dict:
    """发布回执落盘：成功记链接，失败记原因。"""
    rec = {
        "ts": time.time(),
        "at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "date": date or time.strftime("%Y-%m-%d"),
        "platform": platform,
        "title": title,
        "status": status,
        "url": url,
        "error": error,
    }
    p = receipts_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def load_receipts(date: str, root: str | Path = ".") -> list[dict]:
    p = receipts_path(root)
    if not p.exists():
        return []
    out = []
    for line in p.read_text("utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if not date or rec.get("date") == date:
            out.append(rec)
    return out


def latest_by_title(receipts: list[dict]) -> dict[str, dict]:
    """同一标题以最后一条回执为准（重发成功会覆盖早先的失败）。"""
    out: dict[str, dict] = {}
    for rec in receipts:
        key = (rec.get("title") or "").strip()
        if key:
            out[key] = rec
    return out


def _status_line(rec: dict | None) -> str:
    if not rec:
        return "待发布（还没有回执）"
    status = rec.get("status") or "未知"
    if rec.get("url"):
        return f"{status} · {rec['url']}"
    if rec.get("error"):
        return f"{status} · 原因：{rec['error']}"
    return status


def build_messages(manifest: dict, receipts: list[dict], date: str,
                   platforms=DEFAULT_PLATFORMS, label: str = "") -> list[dict]:
    """生成要回传的消息序列：[{kind,index,text,image}]。"""
    items = (manifest or {}).get("items") or []
    by_title = latest_by_title(receipts or [])

    done = sum(1 for it in items
               if (by_title.get(it.get("title", "")) or {}).get("status") in
               ("已发布", "审核中", "成功"))
    msgs: list[dict] = [{
        "kind": "header",
        "text": "\n".join([
            f"**{label or f'📦 {date} 发布物料（{len(items)} 条）'}**",
            f"时间：{time.strftime('%m-%d %H:%M')}",
            f"平台：{' / '.join(platforms)}",
            f"状态：已回执 {done} 条 · 待发布 {max(0, len(items) - done)} 条",
            "",
            "内容 + 配图逐条在下面；发布后的回执（平台/标题/状态/链接）会接着回到本线程，失败同样回报。",
        ]),
    }]

    for i, it in enumerate(items, 1):
        title = (it.get("title") or f"物料 {i}").strip()
        rec = by_title.get(title)
        body = (it.get("body") or "").strip()
        topics = it.get("topics") or []
        image = it.get("image") or ""
        lines = [f"**【{i}】{title}**", ""]
        if body:
            lines += [body, ""]
        if topics and "#" not in body:
            lines.append("话题：" + " ".join(f"#{t}" for t in topics))
        lines += [
            f"配图：{image or '（无）'}",
            f"平台：{' / '.join(platforms)}",
            f"状态：{_status_line(rec)}",
        ]
        msgs.append({"kind": "item", "index": i, "text": "\n".join(lines),
                     "image": image})

    msgs.append({
        "kind": "footer",
        "text": ("以上为 %s 全部物料。发布完成后回执（链接或截图）继续回本线程；"
                 "发布失败也会在这里报原因，不用再问一遍。" % date),
    })
    return msgs


def state_file(date: str, thread_id: str, root: str | Path = ".") -> Path:
    tag = (thread_id or "auto").replace("om_", "")[:24] or "auto"
    return Path(root) / "content" / "daily" / date / f"echo-state-{tag}.json"


def _load_state(p: Path) -> dict:
    try:
        return json.loads(p.read_text("utf-8"))
    except (OSError, ValueError):
        return {"sent": {}}


def _save_state(p: Path, state: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), "utf-8")
    tmp.replace(p)


def push_pack(notifier, manifest: dict, receipts: list[dict], date: str, *,
              thread_id: str = "", force: bool = False,
              platforms=DEFAULT_PLATFORMS, root: str | Path = ".",
              dry_run: bool = False, label: str = "") -> dict:
    """把物料推进线程；返回 {ok, sent, skipped, failed, thread, messages}。"""
    mid, source = notifier.thread_target(thread_id)
    msgs = build_messages(manifest, receipts, date, platforms, label=label)
    result = {"ok": False, "sent": 0, "skipped": 0, "failed": 0,
              "thread": mid, "thread_source": source, "messages": []}
    if not mid:
        result["error"] = "没有可用的目标线程：用 --thread om_xxx 指定"
        return result

    sp = state_file(date, mid, root)
    state = _load_state(sp)
    sent: dict = state.setdefault("sent", {})

    for m in msgs:
        key = f"{m['kind']}:{m.get('index', '')}"
        if key in sent and not force and not dry_run:
            result["skipped"] += 1
            continue
        if dry_run:
            result["messages"].append({"key": key, "text": m["text"],
                                       "image": m.get("image", "")})
            continue
        ok = notifier.send_thread(m["text"], thread_id=mid,
                                  image=m.get("image", ""))
        result["messages"].append({"key": key, "ok": ok})
        if ok:
            result["sent"] += 1
            sent[key] = {"at": time.strftime("%Y-%m-%d %H:%M:%S")}
        else:
            result["failed"] += 1
        _save_state(sp, state)

    if dry_run:
        result["ok"] = result["failed"] == 0 and bool(result["messages"])
    else:
        result["ok"] = result["failed"] == 0 and (result["sent"] > 0 or
                                                 result["skipped"] > 0)
    return result
