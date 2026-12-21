"""home_headers_check.py (2026-12-19): signed in as Jason, print Cache-Control + Content-Encoding for /home files.
Checks the Caddy /home change (no-transform dropped, media private 1 day, me.json/ivy-beta no-store). Prints headers only.
Run: pass-cli run --env-file D:/scratchpad/nuc/session-2026-12-09/loops/crawl.refs -- C:/Users/USER/.venvs/cardart/Scripts/python.exe <this>
"""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from snap_signed_in import sign_in

PATHS = ["/home/", "/home/home.js", "/home/me.json", "/home/garden/backdrop/001.webp", "/home/fonts/atkinson-400.woff2",
         "/home/data.json", "/home/ivy-beta/", "/home/cards.json"]
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context()
    pg = ctx.new_page()
    sign_in(pg)
    for path in PATHS:
        r = ctx.request.get("https://example.com" + path, headers={"Accept-Encoding": "gzip, zstd"}, max_redirects=0)
        if path.endswith(".js"): print("   cf-cache-status:", h.get("cf-cache-status"), "age:", h.get("age"))
        h = r.headers
        print(f"{r.status} {path:38} cc={h.get('cache-control')!r:40} enc={h.get('content-encoding')}")
    b.close()
