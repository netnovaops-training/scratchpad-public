"""12-20 afk2: relax installable? branch index.html + manifest + icons via route; CSP as live, or with manifest-src 'self'
added (the Caddy line the change needs). Prints Chrome's installability errors and console errors. Usage: pwa_test.py"""
import re
from playwright.sync_api import sync_playwright
B = "D:/scratchpad/nuc/session-2026-12-20/afk2/branch/"
FILES = {"/screen-sleep.js": ("screen-sleep.js", "application/javascript"), "/screen.js": ("screen.js", "application/javascript"), "/screen.css": ("screen.css", "text/css"), "/": ("index.html", "text/html"), "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
         "/icons/icon-192.webp": ("icons/icon-192.webp", "image/webp"), "/icons/icon-512.webp": ("icons/icon-512.webp", "image/webp")}
with sync_playwright() as p:
    b = p.chromium.launch()
    for mode in ("live-csp", "with-manifest-src"):
        ctx = b.new_context(viewport={"width": 412, "height": 900}); pg = ctx.new_page(); errs = []
        pg.on("console", lambda m: errs.append(m.text[:140]) if m.type == "error" and "cloudflareinsights" not in m.text and "inline script" not in m.text else None)
        def serve(route, mode=mode):
            path = re.sub(r"^https://relax\.example\.com", "", route.request.url).split("?")[0]
            f, t = FILES[path]; r = route.fetch(); csp = r.headers.get("content-security-policy", "")
            if path == "/" and mode != "live-csp": csp = csp.replace("font-src 'self'", "font-src 'self'; manifest-src 'self'")
            body = open(B + f, "rb").read()
            route.fulfill(status=200, body=body, headers={"content-type": t, **({"content-security-policy": csp} if path == "/" else {})})
        pg.route(lambda u: "relax.example.com" in u and re.sub(r"^https://relax\.example\.com", "", u).split("?")[0] in FILES, serve)
        pg.goto("https://relax.example.com/", wait_until="load"); pg.wait_for_timeout(4000)
        cdp = ctx.new_cdp_session(pg)
        print(mode, "installability errors", cdp.send("Page.getInstallabilityErrors")["installabilityErrors"])
        m = cdp.send("Page.getAppManifest"); print(mode, "manifest errors", m.get("errors"), "url", m.get("url", "")[-30:])
        print(mode, "csp probe", pg.evaluate("() => new Promise(ok => { const v = []; document.addEventListener('securitypolicyviolation', e => v.push(e.violatedDirective + ' ' + e.blockedURI.slice(-30))); const i = new Image(); i.src = 'https://example.com/x.png'; setTimeout(() => ok(v), 1500); })"))
        print(mode, "console errors", errs); ctx.close()
