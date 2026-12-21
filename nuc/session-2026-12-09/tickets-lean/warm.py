"""warm.py URL - signed-in: load twice in one browser profile; wire KB + requests of the 2nd (repeat) visit,
and Cache-Control of one picture and one font."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
with sync_playwright() as pw:
    b = pw.chromium.launch(); c = b.new_context(); p = c.new_page(); sign_in(p)
    cc = {}
    p.on("response", lambda r: cc.setdefault(r.url.rsplit("/", 2)[-2], r.headers.get("cache-control")) if r.url.endswith((".webp", ".woff2", ".jpg")) else None)
    p.goto(sys.argv[1]); p.wait_for_function("() => window.DATA && window.DATA.live === true"); p.wait_for_timeout(1500)
    cdp = c.new_cdp_session(p); cdp.send("Network.enable"); tot = {"kb": 0, "n": 0, "cached": 0}
    cdp.on("Network.loadingFinished", lambda e: tot.__setitem__("kb", tot["kb"] + e["encodedDataLength"] / 1024))
    cdp.on("Network.requestServedFromCache", lambda e: tot.__setitem__("cached", tot["cached"] + 1))
    cdp.on("Network.requestWillBeSent", lambda e: tot.__setitem__("n", tot["n"] + 1))
    p.goto(sys.argv[1]); p.wait_for_function("() => window.DATA && window.DATA.live === true"); p.wait_for_timeout(1500)
    print("repeat visit:", round(tot["kb"], 1), "KB,", tot["n"], "requests,", tot["cached"], "from cache |", cc)
    b.close()
