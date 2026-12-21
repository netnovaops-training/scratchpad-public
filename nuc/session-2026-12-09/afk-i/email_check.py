import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
with sync_playwright() as pw:
    b = pw.chromium.launch(); c0 = b.new_context(); p0 = c0.new_page(); sign_in(p0); st = c0.storage_state(); c0.close()
    c = b.new_context(storage_state=st, viewport={"width": 390, "height": 844})
    for path in ["/credentials.html", "/code/rust__common__src__people_rs.html", "/documents/git-gitea-and-automation/gitea-api-usage-and-tokens/"]:
        p = c.new_page(); errs = []
        p.on("console", lambda m: m.type == "error" and errs.append(m.text[:120]))
        p.goto("https://example.com" + path, wait_until="load"); p.wait_for_timeout(1500)
        n = p.evaluate("document.body.innerText.split('[email').length - 1")
        el = p.query_selector("a[href*='email-protection'], .__cf_email__")
        if el: el.scroll_into_view_if_needed(); p.screenshot(path=f"C:/tmp/h8/email-{path.strip('/').split('/')[-1][:20]}.png")
        print(path, "shown as [email protected]:", n, "| csp errors:", sum('email-decode' in e or 'Content Security' in e for e in errs))
        p.close()
    b.close()
