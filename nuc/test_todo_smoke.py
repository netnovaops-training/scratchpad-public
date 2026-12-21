#!/usr/bin/env python3
"""test_todo_smoke.py - read-only smoke check of the /todo page (T0915 step 1, baseline, 2026-11-24).

    python3 ~/learning-src/test_todo_smoke.py            run all checks, print PASS/FAIL per check
    python3 ~/learning-src/test_todo_smoke.py --json     same, one JSON line at the end (for audit/baseline/)

What it checks (nothing is written; only GETs):
  1. page:      GET http://127.0.0.1:8788/ as the owner -> 200 and the HTML has the "To Do" heading
  2. list:      GET /api/list as the owner -> JSON {computers, intro, updated} with at least 1 item
  3. step:      the "5-minute step" filter has something to show (an open item whose current step is open),
                using the same rule as the page's match(): it.step && !it.step.done
  4. outsider:  GET /api/list with another X-Auth-Email -> 403; with no header -> 403
  5. public:    https://example.org/todo/ without a cookie -> 303 to /auth/ (never 200),
                and a FORGED X-Auth-Email from outside -> 303 too (Caddy's forward_auth wins)

The owner email is read from the Caddyfile's "not header X-Auth-Email <owner>" line, so no address is
written in this file. Exit 0 = all pass, 1 = a check failed, 2 = setup problem (Caddyfile line not found).

OUTCOME 2026-11-24 (autopilot, first run on the live service, todo_api.py pid on 127.0.0.1:8788):
probes by hand before writing this: page 200, other email 403, public no-cookie 303 -> /auth/, public
forged header 303. See the T0915 Review line for the saved baseline counts.
"""
from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

LOCAL = "http://127.0.0.1:8788"
PUBLIC = "https://example.org/todo/"
CADDYFILE = Path.home() / "nuc-homelab/web/Caddyfile.nuc"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Return 3xx responses as they are, so the check can see the sign-in redirect itself."""

    def redirect_request(self, *args, **kwargs):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def get(url: str, email: str | None = None) -> tuple[int, bytes, str]:
    """GET url (optionally with X-Auth-Email) -> (status, body, Location header). Never raises on 4xx/3xx."""
    req = urllib.request.Request(url, headers={"X-Auth-Email": email} if email else {})
    try:
        with OPENER.open(req, timeout=15) as r:
            return r.status, r.read(), r.headers.get("Location", "")
    except urllib.error.HTTPError as e:
        return e.code, e.read() or b"", e.headers.get("Location", "")
    except (urllib.error.URLError, OSError):
        # service down / refused / timeout -> status 0, so every check that needs it prints FAIL
        # (negative test 2026-11-24: LOCAL pointed at a closed port -> FAIL lines, exit 1, no traceback)
        return 0, b"", ""


def owner_email() -> str:
    """The owner address from the Caddyfile's /todo owner check (first 'not header X-Auth-Email' line)."""
    m = re.search(r"not header X-Auth-Email (\S+)", CADDYFILE.read_text(encoding="utf-8"))
    if not m:
        sys.exit(2)
    return m.group(1)


def items(node) -> list:
    """Every item in the /api/list tree (computers -> projects -> sections -> items), like the page's all()."""
    if isinstance(node, dict) and "items" in node:
        return node["items"]
    out = []
    for key in ("computers", "projects", "sections"):
        for child in (node.get(key) or []) if isinstance(node, dict) else []:
            out += items(child)
    return out


def main() -> int:
    """Run the five checks, print one line each, return the exit code."""
    owner = owner_email()
    res: dict[str, bool] = {}
    counts: dict[str, int] = {}

    st, body, _ = get(LOCAL + "/", owner)
    res["page 200 + heading"] = st == 200 and b"<h1>To Do</h1>" in body

    st, body, _ = get(LOCAL + "/api/list", owner)
    try:
        data = json.loads(body) if st == 200 else {}
    except ValueError:
        data = {}
    all_items = items(data)
    counts["items"] = len(all_items)
    counts["open"] = sum(1 for i in all_items if not i.get("done"))
    res["list loads"] = st == 200 and {"computers", "intro", "updated"} <= set(data) and len(all_items) > 0

    step_open = [i for i in all_items if not i.get("done") and i.get("step") and not i["step"].get("done")]
    counts["step_filter"] = len(step_open)
    res["step filter has items"] = len(step_open) > 0

    res["outsider 403"] = get(LOCAL + "/api/list", "someone@example.com")[0] == 403
    res["no header 403"] = get(LOCAL + "/api/list")[0] == 403

    st, _, loc = get(PUBLIC)
    res["public no cookie -> sign-in"] = st == 303 and "/auth/" in loc
    res["public forged header -> sign-in"] = get(PUBLIC + "api/list", owner)[0] == 303

    for name, ok in res.items():
        print(("PASS " if ok else "FAIL ") + name)
    print("counts: " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    if "--json" in sys.argv:
        print(json.dumps({"passed": sum(res.values()), "total": len(res), "counts": counts}))
    return 0 if all(res.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
