#!/usr/bin/env python3
"""patch_code.py (12-22, security review of patch_chrome.py): the phone's Chrome buttons no longer hold the permanent device link. A tap asks for a code that works once,
for 2 minutes; Chrome trades it for its OWN device row, which Jason can switch off by itself. Run after patch_chrome.py in ~/print-dammit; safe to run twice."""
import sys
from pathlib import Path
E = {"devices.py": [
 ("def cookie_of(h):", '''CODES = {}   # sha256(code) -> (ends at, device id, email). Memory only: a restart just means tapping again.


def once(h):
    """POST /api/devices/chrome: a one-time code for the browser on this same phone. CSRF is checked by app.py first."""
    row = lookup(cookie_of(h), touch=False)
    if not row:
        h.send(403, {"error": "Open Print Dammit from your home screen first."})
        return
    code, now = "once-" + secrets.token_urlsafe(32), time.time()
    with LOCK:
        for k in [k for k, v in CODES.items() if v[0] < now or v[1] == row["id"]]:   # one live code per device
            del CODES[k]
        CODES[_h(code)] = (now + 120, row["id"], row["who"])
    h.send(200, {"path": f"/d/{code}"})


def trade(h, code):
    """A code -> the browser's own token, or "". A browser already linked to the same person keeps the link it has."""
    with LOCK:
        c = CODES.pop(_h(code), None)
        maker = next((r for r in _load() if c and r["id"] == c[1] and not r.get("off")), None)
    if not c or c[0] < time.time() or not maker:
        return ""
    mine = cookie_of(h)
    if (lookup(mine, touch=False) or {}).get("who") == c[2]:
        return mine
    who = next(k for k, v in WHO.items() if v == c[2])
    return new(maker["name"][:28] + ", Chrome", who).rsplit("/", 1)[1]


def cookie_of(h):'''),
 ('''    if m:
        if not lookup(m[1]):''', '''    if m:
        tok = trade(h, m[1]) if m[1].startswith("once-") else m[1]
        if not lookup(tok) and m[1].startswith("once-"):
            page(h, 403, "That code was already used or is too old. Open Print Dammit from your home screen and tap the button again.")
            return True
        if not lookup(tok):'''),
 ("        set_cookie(h, m[1])\n", "        set_cookie(h, tok)\n"), ('home.get(lookup(m[1], touch=False)', 'home.get(lookup(tok, touch=False)')],
 "app.py": [('''            devices.api(self, path, email, body if isinstance(body, dict) else {})
            return
''', '''            devices.api(self, path, email, body if isinstance(body, dict) else {})
            return
        if path == "/api/devices/chrome":   # one-time code for Chrome on the same phone (12-22): CSRF first
            if not self.writable():
                self.send(403, {"error": "no"})
                return
            devices.once(self)
            return
''')],
 "static/jobs.js": [("""    fetch("/manifest.webmanifest", {cache: "no-store"}).then(r => r.json()).then(m => { if (!/^\\/d\\/[\\w-]{40,60}$/.test(m.start_url)) return; opener.href = toChrome(m.start_url + "?view=jobs"); link.href = toChrome(m.start_url); link.hidden = false; }).catch(() => {});
""", """    link.href = toChrome(location.pathname); link.hidden = false;
    for (const [a, q] of [[opener, "?view=jobs"], [link, ""]]) a.addEventListener("click", async e => {   // the code is made on the tap, works once and for 2 minutes; the button itself holds nothing private
      e.preventDefault(); const r = await fetch("/api/devices/chrome", {method: "POST", headers: {"X-Requested-With": "printdammit"}}).then(r => r.ok ? r.json() : null).catch(() => null);
      if (r) location.href = toChrome(r.path + q); else a.textContent = "That did not work. Tap it again.";
    });
""")], "static/index.html": [("/jobs.js?v=ch1222", "/jobs.js?v=co1222")]}
for f, edits in E.items():
    s = Path(f).read_text(encoding="utf-8")
    for a, b in edits:
        if b in s: continue
        if s.count(a) != 1: sys.exit(f"{f}: found {s.count(a)} times: {a[:60]!r}")
        s = s.replace(a, b)
    Path(f).write_text(s, encoding="utf-8")
print("patched")
