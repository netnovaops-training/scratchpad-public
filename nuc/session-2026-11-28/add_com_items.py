"""Insert T1084-T1086 (example.com move) right after the T1083 block in TODO-ALL.md; refuses if any id exists."""
import re
P = "/home/user/nuc-homelab/TODO-ALL.md"
s = open(P, encoding="utf-8").read()
for t in ("T1084", "T1085", "T1086"):
    if f"**{t}**" in s:
        raise SystemExit(f"{t} already exists")
new = """- [ ] **T1084** [P1][2h][feature][necessary][medium][rec] example.com: Abyss + Novashare send big files in pieces under 100 MB (Cloudflare free plan cap)
  Where: nuc-homelab/abyss (app.py:906 upload stream, album.py:720, static/send.js), nuc-homelab/intake upload path, web/Caddyfile.nuc request_body 300MB blocks (:378, :675)
  Found: Jason 2026-11-28 chose "Tunnel + split uploads": every .com name goes through the Cloudflare Tunnel (works on military networks, no new ports). Cloudflare Free refuses any single request over 100 MB; Abyss/Novashare take up to 300 MB in one request today, so big uploads would fail on the .com.
  Do: 1) Resumable piece upload (e.g. 50 MB pieces: start -> put piece n -> finish, server checks size + hash, one temp file per upload, cleanup of stale pieces). 2) Old single-request path kept for the old names until they retire. 3) Tests: 250 MB file over the tunnel name in the sandbox. 4) Swap with :before-pieces tags.
- [ ] **T1085** [P2][1h][feature][necessary][easy] example.com: old-name sign-in alert: when someone opens a sign-in or invite on zapto/duckdns after the cut-over, push Jason a note (who, which page) so he can reach out
  Where: web/Caddyfile.nuc (old-name sites), ntfy on the NUC, auth logs
  Found: Jason 2026-11-28: nobody signs in right now; after the move, old invites may still be tapped. He wants to be told, not have them silently fail, and will contact the person himself.
  Do: 1) After cut-over the old names show a short "We moved to example.com, Jason has been told" page instead of the sign-in. 2) Each hit sends one ntfy push (invite name or email if known, page, time; rate-limited 1 per person per day; no IPs or tokens in the message). 3) Runs 30 days, then T1086.
- [ ] **T1086** [P3][1h][feature][optional][easy] example.com: 30 days after the cut-over, send everyone new invites as a celebration of the new domain and the changes
  Found: Jason 2026-11-28: after 30 days of the old-name alert (T1085), send fresh invites to the new .com with a short note about what changed.
  Do: 1) Date = cut-over + 30 days (fill in at cut-over). 2) Draft the note with Jason (what changed: one passkey on every app, new address, Abyss/Novashare updates). 3) Fresh invites from the .com sign-in; Jason approves the list before anything sends.
"""
anchor = re.search(r"^- \[ \] \*\*T1083\*\*.*?(?=^- \[|^#|\Z)", s, re.S | re.M)
s = s[:anchor.end()] + new + s[anchor.end():]
open(P, "w", encoding="utf-8").write(s)
print("added T1084-T1086")
