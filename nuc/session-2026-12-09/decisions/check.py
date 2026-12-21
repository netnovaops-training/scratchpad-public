import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(); pg = ctx.new_page()
    if not sign_in(pg): print("sign-in failed"); sys.exit(1)
    r = ctx.request.get("https://example.com/mom/guide.pdf")
    print("/mom/guide.pdf", r.status, r.headers.get("content-type"), len(r.body()))
    b.close()
