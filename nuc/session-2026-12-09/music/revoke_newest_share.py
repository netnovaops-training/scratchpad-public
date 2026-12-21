"""revoke_newest_share.py - revoke every link of the newest Abyss share made in the last hour (test cleanup, 2026-12-09).
Signs in as Jason (CRAWL_* via pass-cli run), reads /api/share/list, prints only ids/labels/times, revokes."""
import json
import sys
import time

sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright  # noqa: E402

from ticket_shot import sign_in  # noqa: E402

with sync_playwright() as p:
    pg = p.chromium.launch().new_context().new_page()
    if not sign_in(pg):
        sys.exit("sign-in failed")
    pg.goto("https://abyss.example.com/new", wait_until="load")
    j = pg.evaluate("async () => (await fetch('/api/share/list', {cache: 'no-store'})).json()")
    items = j.get("items") or j.get("shares") or []
    print("list keys:", list(j.keys()), "| item keys:", sorted(items[0].keys()) if items else None)
    now = time.time()
    for s in items:
        made = s.get("created_at") or 0
        if now - float(made or 0) > 3600:
            continue
        grants = s.get("grants") or s.get("links") or []
        print("share", s.get("id"), "made", time.strftime("%H:%M", time.localtime(float(made))), "links", len(grants))
        for g in grants:
            gid = g.get("id")
            if g.get("revoked"):
                continue
            code = pg.evaluate(f"async () => (await fetch('/api/share/{s['id']}/grants/{gid}/revoke', {{method: 'POST'}})).status")
            print("  revoke", gid, "->", code)
    print(json.dumps(items[0], default=str)[:400] if items else "no shares")
