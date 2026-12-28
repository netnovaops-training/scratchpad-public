"""ui_bulk_test.py (2026-12-22): read-only browser check of Phototag's bulk buttons. Key/email from env, never printed."""
import os
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = b.new_context(extra_http_headers={"x-phototag-key": os.environ["K"], "x-auth-email": os.environ["E"]}).new_page()
    errs = []; p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto("http://100.64.0.13:8560/"); p.wait_for_timeout(1500)
    p.click('button.view[data-view="unsure"]'); p.wait_for_timeout(2500)
    n = p.locator(".crop").count(); p.click("#b-all")
    print("unsure faces", n, "yes visible", p.is_visible("#b-yes"), p.text_content("#selcount"))
    p.screenshot(path="D:/scratchpad/nuc/session-2026-12-22/phototag/shots/unsure-bulk.png")
    p.click('button.view[data-view="names"]'); p.wait_for_timeout(1500)
    p.locator(".card", has_text="Casey").first.click(); p.wait_for_timeout(3000)
    p.locator(".crop").first.click()
    print("name page:", p.text_content("#b-accept"), "| yes hidden", not p.is_visible("#b-yes"))
    p.fill("#nameinput", "Mom"); print("typed:", p.text_content("#b-accept"))
    print("errors", errs or 0); b.close()
