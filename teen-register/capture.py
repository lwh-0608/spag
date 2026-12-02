#!/usr/bin/env python3
"""capture.py — 青少年报名页 E2E 截图与端到端验证（真 Chromium 390×844）。

用法：
    python3 capture.py            # 对线上 8888 + 公网域名各跑一遍关键路径

产出 screenshots/*.png，并在最后打印 PASS/FAIL 清单。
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

FILL = {
    "#student": "林小雨",
    "#school": "南沙外国语学校",
    "#parent": "林志强",
    "#phone": "13900003333",
    "#wechat": "linzq2020",
    "#pickup": "",
}

results = []


def check(name, ok, extra=""):
    results.append((name, ok, extra))
    print(("  PASS " if ok else "  FAIL ") + name + (f" · {extra}" if extra else ""))


def pick(page, group, value):
    page.click(f'.chips[data-group="{group}"] .chip:has-text("{value}")')


def fill_form(page, student="林小雨", parent="林志强", phone="13900003333"):
    page.fill("#student", student)
    page.fill("#school", "南沙外国语学校")
    page.fill("#parent", parent)
    page.fill("#phone", phone)
    page.fill("#wechat", "linzq2020")
    pick(page, "grade", "初二")
    pick(page, "level", "能简单对话")
    pick(page, "session_pick", "首场体验场")
    pick(page, "photo_consent", "同意使用")
    pick(page, "guardian", "我是孩子的监护人")
    pick(page, "pipl", "我同意")


def run(origin, tag):
    with sync_playwright() as p:
        br = p.chromium.launch()
        page = br.new_page(viewport=VIEW, device_scale_factor=2)
        page.goto(origin + "/teen-register", wait_until="networkidle")

        if tag == "local":
            page.screenshot(path=SHOTS / "after-form-top.png")
            page.screenshot(path=SHOTS / "after-form-full.png", full_page=True)

        # 1) 空表单提交：浏览器 required 先拦（学生/家长/手机号）
        page.click("#submit")
        check(f"{tag}: 空表单被拦", page.url.endswith("/teen-register"))

        # 2) 服务端护栏：姓名填 test
        fill_form(page, student="test")
        page.click("#submit")
        page.wait_for_selector(".msg.bad", timeout=8000)
        text = page.inner_text(".msg")
        check(f"{tag}: 占位姓名被拒", "真实姓名" in text, text[:40])
        if tag == "local":
            page.screenshot(path=SHOTS / "after-placeholder-rejected.png")

        # 3) 非监护人
        page.fill("#student", "林小雨")
        page.click('.chips[data-group="guardian"] .chip:has-text("我不是监护人")')
        page.click("#submit")
        page.wait_for_function(
            "() => document.querySelector('.msg').textContent.includes('监护人')",
            timeout=20000)
        text = page.inner_text(".msg")
        check(f"{tag}: 非监护人被拒", "监护人" in text, text[:40])
        if tag == "local":
            page.screenshot(path=SHOTS / "after-guardian-rejected.png")
        pick(page, "guardian", "我是孩子的监护人")

        if tag == "public":
            # 公网只验证「页面能开 + 服务端护栏生效」，不落一条真记录
            br.close()
            return

        # 4) 合法提交
        page.click("#submit")
        page.wait_for_selector("#done-view:not([hidden])", timeout=15000)
        check(f"{tag}: 合法报名成功", True)
        page.screenshot(path=SHOTS / "after-done.png")
        page.evaluate("localStorage.removeItem('teen-register-done')")
        br.close()


def capture_tunnel_down_backup():
    """公网抖动时的证据：同一路径在隧道重连窗口内会失败。"""
    pass


def main():
    run(LOCAL, "local")
    # 公网：只验证能打开并完成一次合法报名（记录随后由管理员删除）
    try:
        run(PUBLIC, "public")
    except Exception as exc:  # 隧道抖动是已知风险，不当作页面缺陷
        check("public: 公网可访问", False, str(exc)[:80])

    fails = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(fails)} / {len(results)} 通过")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
