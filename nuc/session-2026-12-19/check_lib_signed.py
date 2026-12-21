"""12-19 global sprite library after the general batch: signed-in status of library.json, one tree, one rock."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    pg = p.chromium.launch().new_page(); sign_in(pg)
    for u in ("library.json", "approved-any.json", "tree-sugar-maple-whole-autumn-s11.webp", "rock-a-flat-limestone-slab-rock-s11.webp"):
        r = pg.request.get("https://example.com/ai-art/scene-library/" + u); print(r.status, len(r.body()), u)
