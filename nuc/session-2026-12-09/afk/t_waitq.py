"""Test: the "need your answer" link opens Blocked with the has-questions filter; screenshots before/after the tap."""
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); p = b.new_page(viewport={"width": 390, "height": 600})
    p.goto("http://127.0.0.1:8770/"); p.evaluate("localStorage.clear()"); p.reload(); p.wait_for_timeout(2500)
    p.screenshot(path="waitq-before.png", clip={"x": 0, "y": 0, "width": 390, "height": 330})
    link = p.query_selector("[data-waitq]"); print("link:", link and link.inner_text())
    link.click(); p.wait_for_timeout(600)
    tab = p.get_attribute("#tabs [aria-pressed=true]", "data-tab"); shown = p.inner_text("#count")
    filt = p.inner_text("#filterb"); focus = p.evaluate("document.activeElement.dataset.tab")
    print("tab", tab, "| count", shown, "| filter btn", filt, "| focus", focus)
    print("PASS" if tab == "Blocked" and shown.startswith("380") and focus == "Blocked" else "FAIL")
    p.screenshot(path="waitq-after.png", clip={"x": 0, "y": 0, "width": 390, "height": 420})
    p.reload(); p.wait_for_timeout(2500); print("after reload tab", p.get_attribute("#tabs [aria-pressed=true]", "data-tab"), p.inner_text("#count"))
    b.close()
