#!/usr/bin/env python3
"""test_secrets_smoke.py - read-only smoke check of the secrets page (T0915 step 2, baseline, 2026-11-24).

    python3 ~/learning-src/test_secrets_smoke.py            run all checks, print PASS/FAIL per check
    python3 ~/learning-src/test_secrets_smoke.py --json     same, one JSON line at the end (for audit/baseline/)

The page: container "secrets" on the Pi 5 (Tailscale 100.64.0.11:17743), reached from the NUC's Caddy
(/secrets/* -> forward_auth sign-in -> reverse_proxy adding X-Secrets-Key). Run this ON THE NUC.

What it checks (only GETs; it never sends the real X-Secrets-Key, never reads Pass, never sees a secret):
  1. health:        GET <pi>/healthz -> 200 "ok" (the only route without the gate)
  2. no key:        GET <pi>/ with no headers -> 403 "Not through the sign-in door"
  3. forged owner:  GET <pi>/api/secrets with the owner's X-Auth-Email but no key -> 403 (the key is checked first)
  4. wrong key:     GET <pi>/api/meta with a made-up X-Secrets-Key + owner address -> 403
  5. public:        https://example.org/secrets/ without a cookie -> 303 to /auth/ (never 200),
                    and a FORGED X-Auth-Email from outside -> 303 too (Caddy's forward_auth wins)
  6. redirect:      /secrets (no slash) -> 308 to /secrets/

Not covered on purpose: the signed-in owner path (would need the real proxy key in this process; the
pass-cli-safety rules keep it inside Caddy's env). The cargo tests (46 in src/tests.rs) cover that path
with a dev address; see the T0915 Review line.

Side effects on the Pi: checks 2-4 are refused, so the app writes 3 "denied-*" audit lines and uses 3 of
its 20-per-minute shared "fail" budget (auth.rs refuse(); main.rs Limiter::new(20, m)). Do not loop this.

Exit 0 = all pass, 1 = a check failed, 2 = setup problem (owner line not found in the Caddyfile).

OUTCOME 2026-11-24 (autopilot, first run against the live container, image built 2026-10-28):
see the T0915 Review line and audit/baseline/2026-11-21.md for the saved counts.
"""
from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

PI = "http://100.64.0.11:17743"
PUBLIC = "https://example.org/secrets/"
CADDYFILE = Path.home() / "nuc-homelab/web/Caddyfile.nuc"
# Obviously fake, 40 chars (the app wants >= 32); never a real key.
FAKE_KEY = "smoke-test-not-a-real-key-0000000000000000"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Return 3xx responses as they are, so the check can see the sign-in redirect itself."""

    def redirect_request(self, *args, **kwargs):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def get(url: str, headers: dict[str, str] | None = None) -> tuple[int, bytes, str]:
    """GET url with optional headers -> (status, body, Location). Never raises on 3xx/4xx; down = status 0."""
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with OPENER.open(req, timeout=15) as r:
            return r.status, r.read(), r.headers.get("Location", "")
    except urllib.error.HTTPError as e:
        return e.code, e.read() or b"", e.headers.get("Location", "")
    except (urllib.error.URLError, OSError):
        # refused / timeout -> 0, so every check that needs the service prints FAIL (same as test_todo_smoke.py)
        return 0, b"", ""


def owner_email() -> str:
    """The owner address from the Caddyfile's owner check (first 'not header X-Auth-Email' line)."""
    m = re.search(r"not header X-Auth-Email (\S+)", CADDYFILE.read_text(encoding="utf-8"))
    if not m:
        sys.exit(2)
    return m.group(1)


def main() -> int:
    """Run the checks, print one line each, return the exit code."""
    owner = owner_email()
    res: dict[str, bool] = {}

    st, body, _ = get(PI + "/healthz")
    res["pi healthz 200 ok"] = st == 200 and body.strip() == b"ok"

    st, body, _ = get(PI + "/")
    res["pi no key -> 403 door"] = st == 403 and b"sign-in door" in body

    res["pi forged owner, no key -> 403"] = get(PI + "/api/secrets", {"X-Auth-Email": owner})[0] == 403
    res["pi wrong key -> 403"] = get(PI + "/api/meta", {"X-Auth-Email": owner, "X-Secrets-Key": FAKE_KEY})[0] == 403

    st, _, loc = get(PUBLIC)
    res["public no cookie -> sign-in"] = st == 303 and "/auth/" in loc
    res["public forged header -> sign-in"] = get(PUBLIC + "api/secrets", {"X-Auth-Email": owner})[0] == 303

    st, _, loc = get(PUBLIC.rstrip("/"))
    res["/secrets -> 308 /secrets/"] = st == 308 and loc.endswith("/secrets/")

    for name, ok in res.items():
        print(("PASS " if ok else "FAIL ") + name)
    if "--json" in sys.argv:
        print(json.dumps({"passed": sum(res.values()), "total": len(res)}))
    return 0 if all(res.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
