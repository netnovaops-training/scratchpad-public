"""bytes.py URL - one signed-in load, wire bytes per request (CDP), plus response headers of the page."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
with sync_playwright() as pw:
    b = pw.chromium.launch(); c = b.new_context(); p = c.new_page(); sign_in(p)
    cdp = c.new_cdp_session(p); cdp.send("Network.enable"); urls = {}; size = {}; enc = {}
    cdp.on("Network.responseReceived", lambda e: (urls.__setitem__(e["requestId"], e["response"]["url"]), enc.__setitem__(e["requestId"], e["response"]["headers"].get("content-encoding", "-"))))
    cdp.on("Network.loadingFinished", lambda e: size.__setitem__(e["requestId"], e["encodedDataLength"]))
    r = p.goto(sys.argv[1]); p.wait_for_function("() => window.DATA && window.DATA.live === true"); p.wait_for_timeout(1500)
    for k, v in sorted(size.items(), key=lambda x: -x[1]):
        print(f"{v/1024:8.1f} KB  {enc.get(k,'?'):5} {urls.get(k,'?')[:110]}")
    print("HEADERS", {k: v for k, v in r.headers.items() if k.lower() in ("content-security-policy","x-frame-options","x-content-type-options","referrer-policy","strict-transport-security","permissions-policy","cache-control","cross-origin-opener-policy")})
    b.close()
