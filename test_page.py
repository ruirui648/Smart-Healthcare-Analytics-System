"""
前端页面自动化测试脚本
=====================
使用 Playwright 无头浏览器加载 Web 仪表盘页面，收集控制台日志、
截取全页截图，用于快速验证前端页面是否正常渲染。

使用方法:
    python test_page.py
    需要先启动后端服务: python app.py

输出:
    - 控制台日志输出到 stdout
    - 全页截图保存至 outputs/figures/screenshot_test.png
"""
from playwright.sync_api import sync_playwright
import sys

with sync_playwright() as p:
    # 启动 Chromium 无头浏览器
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()

    # 收集浏览器控制台日志和页面异常
    logs = []
    page.on("console", lambda msg: logs.append(f"[{msg.type}] {msg.text}"))
    page.on("pageerror", lambda err: logs.append(f"[PAGE_ERROR] {err.message}"))

    try:
        # 等待页面完全加载（包括所有网络请求完成）
        page.goto("http://localhost:8765/", wait_until="networkidle", timeout=15000)
        page.wait_for_timeout(2000)  # 额外等待 2 秒确保图表渲染完成
    except Exception as e:
        logs.append(f"[GOTO_ERROR] {e}")

    # 打印收集到的控制台日志
    for log in logs:
        print(log)

    # 截取全页截图作为测试证据
    page.screenshot(path="d:/shixun/healthcare_analysis_v3/outputs/figures/screenshot_test.png", full_page=True)
    print("Screenshot saved.")

    browser.close()
