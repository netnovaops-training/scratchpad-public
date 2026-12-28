"""12-21 AFK (Jason: "put a copy of my information onto the Pi ... emails sent from her Pi ... in case my home network
is not available"): a backup mail sender on msdee. Idempotent; run in ~/print-dammit.
- who(): the local cron (127.0.0.1) with the right X-Mailer-Token acts as Jason, for the mail routes ONLY.
- POST /api/mailq/claim {id,to}: whoever sends first (NUC or Pi) claims the email for 5 minutes: no double sends.
- compose: ./mailer.token mounted read-only at /run/secrets/mailer.token."""
from pathlib import Path
def edit(fn, pairs):
    p = Path(fn); s = p.read_text()
    for a, b in pairs:
        if b in s: continue
        assert a in s, (fn, a[:60]); s = s.replace(a, b, 1)
    p.write_text(s)
edit("app.py", [
 ('''    def who(self):
        """The signed-in allowed email, or None (403 already sent)."""
        if self.client_address[0] != NUC:''', '''    def who(self):
        """The signed-in allowed email, or None (403 already sent)."""
        tok = self.headers.get("X-Mailer-Token") or ""
        if tok and self.client_address[0] == "127.0.0.1":   # 12-21: backup mail sender on this Pi (cron)
            p = urlparse(self.path).path
            if MAILER_TOKEN and hmac.compare_digest(tok, MAILER_TOKEN) and (
                    p.startswith("/api/mailq") or p.startswith("/api/file/") or re.fullmatch(r"/api/paper/\\d{1,7}\\.pdf", p)):
                return sorted(mailq.JASON)[0]   # acts as Jason, mail routes only
            self.send(403, {"error": "no"})
            return None
        if self.client_address[0] != NUC:'''),
 ("import hashlib\n", "import hashlib\nimport hmac\n"),
 ('STATIC = Path(__file__).with_name("static")', 'STATIC = Path(__file__).with_name("static")\n'
  "try:   # 12-21: backup mail sender's key (host ~/print-dammit/mailer.token, 600)\n"
  '    MAILER_TOKEN = Path("/run/secrets/mailer.token").read_text().strip()\nexcept OSError:\n    MAILER_TOKEN = ""'),
 ('''        if path == "/api/mailq/done":   # NUC mailer marks''', '''        if path in ("/api/mailq/done", "/api/mailq/claim"):   # NUC mailer marks'''),
])
edit("mailq.py", [('''    if path == "/api/mailq/done":
        if email not in JASON:''', '''    if path == "/api/mailq/claim":   # 12-21: two senders (NUC + this Pi); first one to claim sends it
        if email not in JASON:
            h.send(403, {"error": "Jason only"})
            return True
        with app.LOCK:
            q = _load(app)
            x = next((x for x in q if x["id"] == sid and x["to"] == str(body.get("to") or "") and not x["sent"]), None)
            if not x or x.get("claim", 0) > time.time() - 300:
                h.send(409, {"error": "taken"})
                return True
            x["claim"] = int(time.time())
            _save(app, q)
        h.send(200, {"ok": True})
        return True
    if path == "/api/mailq/done":
        if email not in JASON:''')])
c = Path("compose.yml"); t = c.read_text()
a = "      - ./bridge.token:/run/secrets/bridge.token:ro"
if "mailer.token" not in t:
    assert a in t; t = t.replace(a, "      - ./mailer.token:/run/secrets/mailer.token:ro   # backup mail sender key (12-21)\n" + a, 1); c.write_text(t)
print("patched")
