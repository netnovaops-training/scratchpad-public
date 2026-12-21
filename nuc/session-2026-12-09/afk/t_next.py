"""Test: a ticket with status Next shows in the In progress tab and counts. The API reply is changed in flight."""
import json
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); p = b.new_page(viewport={"width": 390, "height": 844})
    def fake(route):
        j = json.loads(route.fetch().text())
        r = next(x for x in j["rows"] if not x.get("closed") and x.get("status") == "Open"); r["status"] = "Next"
        route.fulfill(status=200, content_type="application/json", body=json.dumps(j)); fake.id = r["id"]
    p.route("**/api/progress", fake)
    p.goto("http://127.0.0.1:8770/"); p.wait_for_timeout(2500)
    p.click('[data-tab="In Progress"]'); p.wait_for_timeout(500)
    tab = p.inner_text('[data-tab="In Progress"]').split("\n")
    ids = p.evaluate("() => [...document.querySelectorAll('[data-id]')].map(e => +e.dataset.id)")
    ok = fake.id in ids and tab[-1].endswith("8")
    print("tab", tab, "Next ticket shown:", fake.id in ids, "PASS" if ok else "FAIL")
    b.close()
