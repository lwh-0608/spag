#!/usr/bin/env python3
"""青年英语角报名（18–22 岁）— DataFusion 的一个独立板块。

2026-12-02 口径更新：最低年龄 18 岁，范围 18–22 岁；取消监护人确认（参与者为成年人），
保留个人信息处理同意与照片授权。

职责：JFC Teen Voices 报名表的记录持久化与统计聚合。与成人英语角报名（ec_register.py）、
签到（checkin.py）、反馈（feedback.py）分开存储，互不影响。

  存储结构（teen_register_records.json）：
    {"records": [{"id": "...", "name": "...", "age": "20", "identity": "大学生",
                  "org": "...", "level": "...", "phone": "...", "wechat": "...",
                  "session_pick": "...", "emergency": "...", "photo_consent": "...",
                  "pipl": "...", "note": "...", "ts": "ISO"}]}

红线：
  · 不收集身份证、住址、成绩；学校/单位选填。
  · 不承诺提分、升学、录取。
  · 手机号是唯一联系与去重键；微信选填。
"""
import csv
import io
import json
import os
import re
import threading
import uuid
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).parent
RECORDS_FILE = ROOT / "teen_register_records.json"

FIELD_LIMITS = {
    "name": 40,
    "age": 10,
    "identity": 20,
    "org": 60,
    "level": 20,
    "phone": 20,
    "wechat": 60,
    "session_pick": 40,
    "emergency": 60,
    "photo_consent": 20,
    "pipl": 20,
    "note": 300,
}

FIELD_LABELS = {
    "name": "姓名", "age": "年龄", "identity": "身份", "org": "学校或单位",
    "level": "英语基础", "phone": "手机号", "wechat": "微信号",
    "session_pick": "参加场次", "emergency": "紧急联系人",
    "photo_consent": "照片授权", "pipl": "个人信息处理同意", "note": "备注",
}

AGES = ["18", "19", "20", "21", "22"]
IDENTITIES = ["大学生", "研究生", "已工作", "其他"]
LEVELS = ["刚开始学", "能简单对话", "能讨论话题", "不确定，现场评估"]
SESSIONS = ["首场体验场（周六 15:00，日期待定）", "常规周六场（每周）", "先占位，等通知"]
PHOTO_CONSENT = ["同意使用", "仅可拍摄不用于宣传", "不同意拍摄"]
PIPL = ["我同意", "我不同意"]

REQUIRED = ("name", "age", "identity", "level", "phone",
            "session_pick", "photo_consent", "pipl")

REQUIRED_MSG = {
    "name": "请填写姓名",
    "age": "请选择年龄（18–22 岁）",
    "identity": "请选择目前的身份",
    "level": "请选择英语基础",
    "phone": "请填写手机号",
    "session_pick": "请选择想参加的场次",
    "photo_consent": "请选择照片使用授权",
    "pipl": "请选择是否同意个人信息处理",
}

RE_PHONE = re.compile(r"^1[3-9]\d{9}$")
RE_WECHAT = re.compile(r"^[A-Za-z][-_A-Za-z0-9]{5,19}$")
RE_INVISIBLE = re.compile("[\u00ad\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff]")

JUNK_VALUES = {
    "无", "没有", "暂无", "未知", "不知道", "不清楚", "保密", "其他", "略",
    "匿名", "无名", "佚名", "同上", "待定", "测试", "本人", "同学", "学生",
    "na", "none", "null", "nil", "test", "testing", "abc", "aaa", "aaaa",
    "asdf", "qwer", "123", "1234", "1", "x", "xx", "xxx",
}
FAKE_CONTACTS = {
    "abcdef", "abcdefg", "qwerty", "asdfgh", "zxcvbn", "qazwsx",
    "abc123", "13800138000", "12345678901",
}

MAX_RECORDS = 2000

_lock = threading.Lock()


def _clean(value, limit: int) -> str:
    if value is None:
        return ""
    if not isinstance(value, (str, int, float)):
        return ""
    return RE_INVISIBLE.sub("", str(value).strip())[:limit]


def _junk_key(value: str) -> str:
    return re.sub(r"[\s\-_/·.,，。、;；:：!！?？'\"“”‘’()（）\[\]【】]+", "", value).lower()


def _looks_fake_text(value: str, min_len: int = 2) -> bool:
    visible = (value or "").strip()
    if len(visible) < min_len:
        return True
    if len(set(visible)) == 1:
        return True
    if not any(ch.isalpha() for ch in visible):
        return True
    key = _junk_key(visible)
    return not key or key in JUNK_VALUES


def _norm_phone(raw: str) -> str:
    digits = re.sub(r"[\s-]", "", raw or "")
    return digits if RE_PHONE.match(digits) else ""


def _contact_is_fake(contact: str) -> bool:
    low = (contact or "").lower()
    if not low:
        return True
    if len(set(low)) == 1:
        return True
    if low in FAKE_CONTACTS or _junk_key(low) in JUNK_VALUES:
        return True
    if any(word in low for word in ("test", "fake", "dummy", "example")):
        return True
    if RE_PHONE.match(contact) and len(set(contact[1:])) == 1:
        return True
    return False


def _choice(raw, options, label: str) -> tuple:
    value = _clean(raw, 40)
    if value not in options:
        return "", f"请从选项中选择{label}"
    return value, ""


def validate(payload) -> tuple:
    """校验并清洗报名 payload。返回 (cleaned, error)。"""
    if not isinstance(payload, dict):
        return None, "提交格式有误，请刷新页面重试"

    for field in ("name", "org", "wechat", "emergency", "note"):
        raw = payload.get(field)
        if raw is not None and not isinstance(raw, str):
            return None, "请用文字填写：" + FIELD_LABELS[field]

    cleaned = {k: _clean(payload.get(k), FIELD_LIMITS[k]) for k in FIELD_LIMITS}

    for field in REQUIRED:
        if not cleaned.get(field):
            return None, REQUIRED_MSG[field]

    if _looks_fake_text(cleaned["name"], min_len=2):
        return None, "请填写真实姓名（不能是「无」「test」或数字）"

    age, err = _choice(cleaned["age"], AGES, "年龄")
    if err:
        return None, "年龄需在 18–22 岁之间"
    cleaned["age"] = age

    identity, err = _choice(cleaned["identity"], IDENTITIES, "身份")
    if err:
        return None, err
    cleaned["identity"] = identity

    level, err = _choice(cleaned["level"], LEVELS, "英语基础")
    if err:
        return None, err
    cleaned["level"] = level

    session_pick, err = _choice(cleaned["session_pick"], SESSIONS, "场次")
    if err:
        return None, err
    cleaned["session_pick"] = session_pick

    photo, err = _choice(cleaned["photo_consent"], PHOTO_CONSENT, "照片授权")
    if err:
        return None, err
    cleaned["photo_consent"] = photo

    pipl, err = _choice(cleaned["pipl"], PIPL, "个人信息处理")
    if err:
        return None, err
    if pipl != PIPL[0]:
        return None, "未同意个人信息处理，无法完成报名"

    phone = _norm_phone(cleaned["phone"])
    if not phone:
        return None, "请填写 11 位手机号"
    if _contact_is_fake(phone):
        return None, "这个手机号看起来不是真实号码，请重新填写"
    cleaned["phone"] = phone

    wechat = cleaned.get("wechat", "")
    if wechat:
        if not RE_WECHAT.match(wechat) or _contact_is_fake(wechat):
            return None, "微信号格式不对（6–20 位，字母开头，可含 - _），请检查"
    else:
        cleaned["wechat"] = ""

    if cleaned.get("org") and _looks_fake_text(cleaned["org"]):
        return None, "请填写学校或单位全称，或留空"

    return cleaned, ""


def load_records() -> list:
    if not RECORDS_FILE.exists():
        return []
    try:
        with open(RECORDS_FILE, encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        return []
    records = data.get("records") if isinstance(data, dict) else None
    if not isinstance(records, list):
        return []
    return [r for r in records if isinstance(r, dict)]


def _write(records: list) -> None:
    payload = json.dumps({"records": records}, ensure_ascii=False, indent=2)
    tmp = str(RECORDS_FILE) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(payload)
    os.replace(tmp, str(RECORDS_FILE))


def add_record(payload) -> tuple:
    cleaned, error = validate(payload)
    if error:
        return None, error

    with _lock:
        records = load_records()
        for r in records:
            if (r.get("name") == cleaned["name"]
                    and r.get("phone") == cleaned["phone"]
                    and r.get("session_pick") == cleaned["session_pick"]):
                return None, "这条报名已经提交过了，不用重复提交"
        if len(records) >= MAX_RECORDS:
            return None, "报名人数已达上限，请联系 JFC 工作人员"
        record = dict(cleaned, id=uuid.uuid4().hex,
                      ts=datetime.now().strftime("%Y-%m-%dT%H:%M:%S"))
        records.append(record)
        _write(records)
    return record, ""


def delete_record(record_id: str) -> bool:
    with _lock:
        records = load_records()
        kept = [r for r in records if r.get("id") != record_id]
        if len(kept) == len(records):
            return False
        _write(kept)
    return True


def summarize(records: list) -> dict:
    def bucket(field: str, options: list) -> dict:
        out = {k: 0 for k in options}
        for r in records:
            v = r.get(field)
            if v in out:
                out[v] += 1
            elif v:
                out.setdefault(v, 0)
                out[v] += 1
        return out

    return {
        "total": len(records),
        "students": sum(1 for r in records if r.get("identity") in ("大学生", "研究生")),
        "workers": sum(1 for r in records if r.get("identity") == "已工作"),
        "by_age": bucket("age", AGES),
        "by_identity": bucket("identity", IDENTITIES),
        "by_level": bucket("level", LEVELS),
        "by_session": bucket("session_pick", SESSIONS),
        "photo_ok": sum(1 for r in records if r.get("photo_consent") == PHOTO_CONSENT[0]),
        "wechat_filled": sum(1 for r in records if r.get("wechat")),
    }


def to_csv(records: list) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["提交时间", "姓名", "年龄", "身份", "学校或单位", "英语基础",
                     "手机", "微信", "场次", "紧急联系人", "照片授权", "备注"])
    for r in records:
        writer.writerow([
            r.get("ts", ""), r.get("name", ""), r.get("age", ""),
            r.get("identity", ""), r.get("org", ""), r.get("level", ""),
            r.get("phone", ""), r.get("wechat", ""), r.get("session_pick", ""),
            r.get("emergency", ""), r.get("photo_consent", ""),
            (r.get("note") or "").replace("\n", " "),
        ])
    return "\ufeff" + buf.getvalue()


def _selftest() -> int:
    import tempfile
    global RECORDS_FILE
    base = {
        "name": "林小雨", "age": "20", "identity": "大学生", "org": "广东外语外贸大学",
        "level": "能简单对话", "phone": "13900001111", "wechat": "linxy2020",
        "session_pick": SESSIONS[0], "emergency": "林志强 13900001112",
        "photo_consent": PHOTO_CONSENT[0], "pipl": PIPL[0], "note": "",
    }
    cases = [
        ("合法报名", base, ""),
        ("姓名为占位", dict(base, name="test"), "真实姓名"),
        ("姓名纯数字", dict(base, name="123"), "真实姓名"),
        ("年龄 17 岁", dict(base, age="17"), "18–22"),
        ("年龄 23 岁", dict(base, age="23"), "18–22"),
        ("年龄非数字", dict(base, age="二十"), "18–22"),
        ("身份不在白名单", dict(base, identity="高中生"), "身份"),
        ("手机号非法", dict(base, phone="12345"), "手机号"),
        ("假手机号", dict(base, phone="13800138000"), "真实号码"),
        ("微信非法", dict(base, wechat="abc def"), "微信"),
        ("场次不在白名单", dict(base, session_pick="EC-01"), "场次"),
        ("不同意 PIPL", dict(base, pipl="我不同意"), "个人信息"),
        ("学校留空", dict(base, org="", phone="13900002222"), ""),
        ("备注超长", dict(base, note="a" * 500, phone="13900003333"), ""),
        ("零宽姓名", dict(base, name="\u200b\u200b"), "姓名"),
    ]
    fails = 0
    with tempfile.TemporaryDirectory() as td:
        RECORDS_FILE = Path(td) / "t.json"
        for name, payload, expect in cases:
            rec, err = add_record(payload)
            ok = (expect == "") if expect == "" else (expect in (err or ""))
            print(("  ok   " if ok else "  FAIL ") + name + (f" · {err}" if err and not ok else ""))
            fails += 0 if ok else 1
        _, err = add_record(base)
        if "已经提交" in (err or ""):
            print("  ok   重复提交")
        else:
            print("  FAIL 重复提交"); fails += 1
        print(f"\n{len(cases) + 1 - fails} / {len(cases) + 1} 通过")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(_selftest())
