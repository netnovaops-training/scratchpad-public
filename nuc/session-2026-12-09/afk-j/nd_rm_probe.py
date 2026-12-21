"""Delete the Navidrome user that a header probe auto-created (afk run j, 2026-12-09).

Runs on the NUC (a trusted ExtAuth source). Sends Jason's header account on each API call (ExtAuth covers /api too),
deletes only the user named probe-nobody@example.invalid.
Outcome: written after `curl -H "X-Auth-Email: probe-nobody@..."` showed Navidrome 0.65 auto-creates header users.
"""
import json
import urllib.request

B = "http://100.64.0.11:4533"
PROBE = "probe-nobody@example.invalid"

h = {"X-Auth-Email": "user1@example.com"}
users = json.loads(urllib.request.urlopen(urllib.request.Request(B + "/api/user", headers=h), timeout=15).read())
print("users before:", [u["userName"] for u in users])
for u in users:
    if u["userName"] == PROBE:
        r = urllib.request.urlopen(
            urllib.request.Request(B + "/api/user/" + u["id"], headers=h, method="DELETE"), timeout=15
        )
        print("deleted", PROBE, r.status)
