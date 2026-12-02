#!/usr/bin/env python3
"""青少年英语角报名 — DataFusion 的一个独立板块。

职责：JFC Teen Voices（青少年英语角）**报名表**的记录持久化与统计聚合。
与成人英语角的报名（ec_register.py）、签到（checkin.py）、反馈（feedback.py）
分开存储、互不影响；沿用同一套「原子写 + 容错读 + 白名单清洗 + 占位值拦截」。

  存储结构（teen_register_records.json）：
    {
      "records": [
        {"id": "<uuid4 hex>", "student": "...", "grade": "初二", "school": "...",
         "level": "能简单对话", "parent": "...", "phone": "138...",
         "wechat": "...", "session_pick": "...", "pickup": "...",
         "photo_consent": "...", "guardian": "...", "pipl": "...", "note": "...",
         "ts": "ISO"}
      ]
    }

设计红线（青少年专属）：
  · 未成年人报名必须有**监护人明示同意**，不同意直接拒收，不落库。
  · 学生信息最小化：不收集身份证、家庭住址、成绩；学校选填。
  · 不出现价格 /「免费」/ 优惠字样（未经 CEO 书面确认）。
  · 不承诺提分、升学、录取等结果（对外文案与表单同一口径）。
  · 手机号是唯一联系与去重键；微信选填（家长常只用手机）。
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
    "student": 40,
    "grade": 20,
    "school": 60,
    "level": 20,
    "parent": 40,
    "phone": 20,
    "wechat": 60,
    "session_pick": 40,
    "pickup": 60,
    "photo_consent": 20,
    "guardian": 40,
    "pipl": 20,
    "note": 300,
}

FIELD_LABELS = {
    "student": "学生姓名",
    "grade": "年级",
    "school": "学校",
    "level": "英语基础",
    "parent": "家长姓名",
    "phone": "家长手机号",
    "wechat": "微信号",
    "session_pick": "参加场次",
    "pickup": "接送人",
    "photo_consent": "照片授权",
    "guardian": "监护人确认",
    "pipl": "个人信息处理同意",
}

# 前端选项即服务端白名单。顺序即展示顺序。
GRADES = ["六年级及以下", "初一", "初二", "初三", "高一", "高二", "高三", "其他"]
LEVELS = ["刚开始学", "能简单对话", "能讨论话题", "不确定，现场评估"]
SESSIONS = ["首场体验场（周六 15:00，日期待定）", "常规周六场（每周）", "先占位，等通知"]
PHOTO_CONSENT = ["同意使用", "仅可拍摄不用于宣传", "不同意拍摄"]
GUARDIAN = ["我是孩子的监护人，同意参加", "我不是监护人"]
PIPL = ["我同意", "我不同意"]

REQUIRED = ("student", "grade", "level", "parent", "phone",
            "session_pick", "photo_consent", "guardian", "pipl")

REQUIRED_MSG = {
    "student": "请填写学生姓名",
    "grade": "请选择年级",
    "level": "请选择英语基础",
    "parent": "请填写家长姓名",
    "phone": "请填写家长手机号",
    "session_pick": "请选择想参加的场次",
    "photo_consent": "请选择照片使用授权",
    "guardian": "请确认监护人身份",
    "pipl": "请选择是否同意个人信息处理",
}

RE_PHONE = re.compile(r"^1[3-9]\d{9}$")
RE_WECHAT = re.compile(r"^[A-Za-z][-_A-Za-z0-9]{5,19}$")
RE_INVISIBLE = re.compile("[\u00ad\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff]")

# 明显不是真实信息的占位值（归一化后比较）
JUNK_VALUES = {
    "无", "没有", "暂无", "未知", "不知道", "不清楚", "保密", "其他", "略",
    "匿名", "无名", "佚名", "同上", "待定", "测试", "孩子", "学生", "小朋友",
    "na", "none", "null", "nil", "test", "testing", "abc", "aaa", "aaaa",
    "asdf", "qwer", "123", "1234", "1", "x", "xx", "xxx",
}
FAKE_CONTACTS = {
    "abcdef", "abcdefg", "qwerty", "asdfgh", "zxcvbn", "qazwsx",
    "abc123", "13800138000", "12345678901",
}

MAX_RECORDS = 2000

_lock = threading.Lock()


# ── 清洗与校验 ────────────────────────────────────────────────────────────

def _clean(value, limit: int) -> str:
    """转字符串 + 去首尾空白 + 去不可见字符 + 截断。非标量返回空串。"""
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
    """白名单单选：必须原样命中选项。"""
    value = _clean(raw, 40)
    if value not in options:
        return "", f"请从选项中选择{label}"
    return value, ""


def validate(payload) -> tuple:
    """校验并清洗报名 payload。返回 (cleaned, error)。"""
    if not isinstance(payload, dict):
        return None, "提交格式有误，请刷新页面重试"

    for field in ("student", "school", "parent", "wechat", "pickup", "note"):
        raw = payload.get(field)
        if raw is not None and not isinstance(raw, str):
            return None, "请用文字填写：" + FIELD_LABELS[field]

    cleaned = {k: _clean(payload.get(k), FIELD_LIMITS[k]) for k in FIELD_LIMITS}

    for field in REQUIRED:
        if not cleaned.get(field):
            return None, REQUIRED_MSG[field]

    if _looks_fake_text(cleaned["student"]):
        return None, "请填写学生真实姓名（不能是「无」「test」或数字）"
    if _looks_fake_text(cleaned["parent"]):
        return None, "请填写家长真实姓名（不能是「无」「test」或数字）"

    grade, err = _choice(cleaned["grade"], GRADES, "年级")
    if err:
        return None, err
    cleaned["grade"] = grade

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

    guardian, err = _choice(cleaned["guardian"], GUARDIAN, "监护人身份")
    if err:
        return None, err
    if guardian != GUARDIAN[0]:
        return None, "未成年人参加需由监护人确认；请让家长本人填写"

    pipl, err = _choice(cleaned["pipl"], PIPL, "个人信息处理")
    if err:
        return None, err
    if pipl != PIPL[0]:
        return None, "未同意个人信息处理，无法完成报名"

    phone = _norm_phone(cleaned["phone"])
    if not phone:
        return None, "请填写 11 位家长手机号"
    if _contact_is_fake(phone):
        return None, "这个手机号看起来不是真实号码，请重新填写"
    cleaned["phone"] = phone

    wechat = cleaned.get("wechat", "")
    if wechat:
        if not RE_WECHAT.match(wechat) or _contact_is_fake(wechat):
            return None, "微信号格式不对（6–20 位，字母开头，可含 - _），请检查"
    else:
        cleaned["wechat"] = ""

    if cleaned.get("school") and _looks_fake_text(cleaned["school"]):
        return None, "请填写学校全称，或留空"
    if cleaned.get("pickup") and _looks_fake_text(cleaned["pickup"]):
        return None, "接送人请填真实姓名，或留空"

    return cleaned, ""


# ── 存储 ─────────────────────────────────────────────────────────────────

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
    """校验 → 去重 → 落库。返回 (record, error)。"""
    cleaned, error = validate(payload)
    if error:
        return None, error

    with _lock:
        records = load_records()
        for r in records:
            if (r.get("student") == cleaned["student"]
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
    """管理端统计：按年级层 / 基础 / 场次聚合，不评学生、不排名。"""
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

    middle = sum(1 for r in records if r.get("grade") in ("初一", "初二", "初三", "六年级及以下"))
    high = sum(1 for r in records if r.get("grade") in ("高一", "高二", "高三"))
    return {
        "total": len(records),
        "middle_school": middle,
        "high_school": high,
        "by_grade": bucket("grade", GRADES),
        "by_level": bucket("level", LEVELS),
        "by_session": bucket("session_pick", SESSIONS),
        "photo_ok": sum(1 for r in records if r.get("photo_consent") == PHOTO_CONSENT[0]),
        "wechat_filled": sum(1 for r in records if r.get("wechat")),
    }


def to_csv(records: list) -> str:
    """导出 CSV（UTF-8 BOM，Excel/WPS 直接打开不乱码）。"""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["提交时间", "学生姓名", "年级", "学校", "英语基础", "家长姓名",
                     "家长手机", "微信", "场次", "接送人", "照片授权", "监护人确认", "备注"])
    for r in records:
        writer.writerow([
            r.get("ts", ""), r.get("student", ""), r.get("grade", ""),
            r.get("school", ""), r.get("level", ""), r.get("parent", ""),
            r.get("phone", ""), r.get("wechat", ""), r.get("session_pick", ""),
            r.get("pickup", ""), r.get("photo_consent", ""),
            r.get("guardian", ""), (r.get("note") or "").replace("\n", " "),
        ])
    return "\ufeff" + buf.getvalue()


# ── 自检 ─────────────────────────────────────────────────────────────────

def _selftest() -> int:
    """不落盘的自检：把 RECORDS_FILE 临时指到临时文件。"""
    import tempfile
    global RECORDS_FILE
    base = {
        "student": "林小雨", "grade": "初二", "school": "南沙外国语学校",
        "level": "能简单对话", "parent": "林志强", "phone": "13900001111",
        "wechat": "linzq2020", "session_pick": SESSIONS[0], "pickup": "",
        "photo_consent": PHOTO_CONSENT[0], "guardian": GUARDIAN[0],
        "pipl": PIPL[0], "note": "",
    }
    cases = [
        ("合法报名", base, ""),
        ("学生姓名占位", dict(base, student="test"), "真实姓名"),
        ("学生姓名纯数字", dict(base, student="123"), "真实姓名"),
        ("家长姓名占位", dict(base, parent="无"), "真实姓名"),
        ("非监护人", dict(base, guardian=GUARDIAN[1]), "监护人"),
        ("不同意 PIPL", dict(base, pipl="我不同意"), "个人信息"),
        ("手机号非法", dict(base, phone="12345"), "手机号"),
        ("假手机号", dict(base, phone="13800138000"), "真实号码"),
        ("手机号数字形态（放行）", dict(base, phone=13900001111), ""),
        ("微信非法", dict(base, wechat="abc def"), "微信"),
        ("场次不在白名单", dict(base, session_pick="EC-01"), "场次"),
        ("年级不在白名单", dict(base, grade="大一"), "年级"),
        ("备注超长", dict(base, note="a" * 500), ""),
        ("零宽姓名", dict(base, student="\u200b\u200b"), "学生姓名"),
    ]
    fails = 0
    with tempfile.TemporaryDirectory() as td:
        RECORDS_FILE = Path(td) / "t.json"
        for name, payload, expect in cases:
            rec, err = add_record(payload)
            ok = (expect == "") if expect == "" else (expect in (err or ""))
            if not ok:
                fails += 1
                print(f"  FAIL {name}: err={err!r}")
            else:
                print(f"  ok   {name}")
        # 重复提交
        rec, err = add_record(base)
        if "已经提交" not in (err or ""):
            fails += 1
            print(f"  FAIL 重复提交: err={err!r}")
        else:
            print("  ok   重复提交")
        # 非法 body
        _, err = add_record(["x"])
        if err:
            print("  ok   非法 body")
        else:
            fails += 1
            print("  FAIL 非法 body")
        print(f"\n{len(cases) + 2 - fails} / {len(cases) + 2} 通过")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(_selftest())
