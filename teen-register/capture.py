#!/usr/bin/env python3
"""capture.py — 青年英语角报名页 E2E 截图与验证（真 Chromium 390×844）。

    python3 capture.py            # 本地 8888 全流程 + 公网页面与护栏

产出 screenshots/*.png，打印 PASS/FAIL。
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parent
SHOTS = BASE / "screenshots"
SHOTS.mkdir(exist_ok=True)

LOCAL = "http://127.0.0.1:8888"
PUBLIC = "https://datafusion.a.pinggy.link"
VIEW = {"width": 390, "height": 844}

results = []


def check(name, ok, extra=""):
    results.append((name, ok, extra))
    print(("  PASS " if ok else "  FAIL ") + name + (f" · {extra}" if extra else ""))


def pick(page, group, value):
    page.click(f'.chips[data-group="{group}"] .chip:has-text("{value}")')


def fill_form(page, name="林小雨", phone="13900003333"):
    page.fill("#name", name)
    page.fill("#org", "广东外语外贸大学")
    page.fill("#phone", phone)
    page.fill("#wechat", "linxy2020")
    page.fill("#emergency", "林志强 13900001112")
    pick(page, "age", "20 岁")
    pick(page, "identity", "大学生")
    pick(page, "level", "能简单对话")
    pick(page, "session_pick", "首场体验场")
    pick(page, "photo_consent", "同意使用")
    pick(page, "pipl", "我同意")


def run(origin, tag):
    with sync_playwright() as p:
        br = p.chromium.launch()
        page = br.new_page(viewport=VIEW, device_scale_factor=2)
        page.goto(origin + "/teen-register", wait_until="networkidle")

        if tag == "local":
            page.screenshot(path=SHOTS / "after-form-top.png")
            page.screenshot(path=SHOTS / "after-form-full.png", full_page=True)

        page.click("#submit")
        check(f"{tag}: 空表单被拦", page.url.endswith("/teen-register"))

        fill_form(page, name="test")
        page.click("#submit")
        page.wait_for_selector(".msg.bad", timeout=8000)
        check(f"{tag}: 占位姓名被拒", "真实姓名" in page.inner_text(".msg"))
        if tag == "local":
            page.screenshot(path=SHOTS / "after-placeholder-rejected.png")

        page.fill("#name", "林小雨")
        pick(page, "pipl", "我不同意")
        page.click("#submit")
        page.wait_for_function(
            "() => document.querySelector('.msg').textContent.includes('个人信息')",
            timeout=20000)
        check(f"{tag}: 拒绝 PIPL 被拒", True)
        if tag == "local":
            page.screenshot(path=SHOTS / "after-pipl-rejected.png")
        pick(page, "pipl", "我同意")

        if tag == "public":
            br.close()
            return

        page.click("#submit")
        page.wait_for_selector("#done-view:not([hidden])", timeout=15000)
        check(f"{tag}: 合法报名成功", True)
        page.screenshot(path=SHOTS / "after-done.png")
        br.close()


def main():
    run(LOCAL, "local")
    try:
        run(PUBLIC, "public")
    except Exception as exc:
        check("public: 公网可访问", False, str(exc)[:80])

    fails = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(fails)} / {len(results)} 通过")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
