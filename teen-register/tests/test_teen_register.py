#!/usr/bin/env python3
"""青少年报名模块的回归用例（不落真实数据：RECORDS_FILE 指向临时文件）。

    /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 tests/test_teen_register.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import teen_register as tr  # noqa: E402

BASE = {
    "student": "林小雨", "grade": "初二", "school": "南沙外国语学校",
    "level": "能简单对话", "parent": "林志强", "phone": "13900001111",
    "wechat": "linzq2020", "session_pick": tr.SESSIONS[0], "pickup": "",
    "photo_consent": tr.PHOTO_CONSENT[0], "guardian": tr.GUARDIAN[0],
    "pipl": tr.PIPL[0], "note": "",
}

CASES = [
    ("合法报名", BASE, True),
    ("学生姓名为占位词", dict(BASE, student="test"), False),
    ("学生姓名为纯数字", dict(BASE, student="123"), False),
    ("学生姓名零宽字符", dict(BASE, student="\u200b\u200b"), False),
    ("家长姓名为「无」", dict(BASE, parent="无"), False),
    ("手机号非 11 位", dict(BASE, phone="12345"), False),
    ("手机号是经典测试号", dict(BASE, phone="13800138000"), False),
    ("手机号后十位全同", dict(BASE, phone="13333333333"), False),
    ("微信格式非法", dict(BASE, wechat="abc def"), False),
    ("场次不在白名单", dict(BASE, session_pick="EC-01"), False),
    ("年级不在白名单", dict(BASE, grade="大一"), False),
    ("选「我不是监护人」", dict(BASE, guardian=tr.GUARDIAN[1]), False),
    ("不同意 PIPL", dict(BASE, pipl="我不同意"), False),
    ("学校留空", dict(BASE, school="", phone="13900003333"), True),
    ("备注超长被截断", dict(BASE, note="a" * 500, phone="13900002222"), True),
]


def run() -> int:
    fails = 0
    with tempfile.TemporaryDirectory() as td:
        tr.RECORDS_FILE = Path(td) / "t.json"
        for name, payload, should_pass in CASES:
            rec, err = tr.add_record(payload)
            ok = bool(rec) == should_pass
            print(("  ok   " if ok else "  FAIL ") + name + (f" · {err}" if err else ""))
            fails += 0 if ok else 1

        # 备注截断到 300
        last = tr.load_records()[-1]
        if len(last.get("note", "")) != 300:
            print("  FAIL 备注未截断"); fails += 1
        else:
            print("  ok   备注截断到 300")

        # 重复提交
        _, err = tr.add_record(BASE)
        if "已经提交" in (err or ""):
            print("  ok   重复提交被拦")
        else:
            print(f"  FAIL 重复提交：{err}"); fails += 1

        # 非 dict body
        if tr.validate(["x"])[1]:
            print("  ok   非法 body 被拦")
        else:
            print("  FAIL 非法 body"); fails += 1

        # 汇总与 CSV
        stats = tr.summarize(tr.load_records())
        if stats["total"] == len(tr.load_records()):
            print("  ok   统计总数一致")
        else:
            print("  FAIL 统计总数"); fails += 1
        if tr.to_csv(tr.load_records()).startswith("\ufeff"):
            print("  ok   CSV 带 BOM")
        else:
            print("  FAIL CSV 无 BOM"); fails += 1

    total = len(CASES) + 5
    print(f"\n{total - fails} / {total} 通过")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(run())
