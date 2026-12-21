#!/usr/bin/env python3
"""test_notes_baseline.py - baseline of the notes service, notes_api.py (T0915 step 3, 2026-11-24).

    python3 ~/learning-src/test_notes_baseline.py            run all checks, print PASS/FAIL per check
    python3 ~/learning-src/test_notes_baseline.py --json     same, one JSON line at the end (for audit/baseline/)

Two halves, both safe to run any time (no real note, key or Pass item is read or written):

A. SANDBOX (the full note life cycle on the CURRENT code, not the running process):
   A fresh empty folder ~/sandbox/t0915-notes-<time> becomes HOME, with a made-up .notes-key and an empty
   pages.json. HOME is set BEFORE importing ~/learning-src/notes_api.py, so every path it builds
   (Path.home() -> documents/<person>/inbox, pages.json, the key) points into the sandbox. The server runs
   in a thread on a free 127.0.0.1 port. Checks: no key 403, wrong address 403, empty list, create, read,
   save, read back, list shows 1, done moves the file to inbox/done and the list is empty again.
   Only /api/notes routes are called. The Proton Pass code in notes_api.py (save_to_pass / trash_in_pass)
   sits on the agent-key routes, which this never calls; and the sandbox HOME has no Pass session anyway.
   The fresh folder per run is on purpose: the 11-21 intake baseline failed once on a reused folder.

B. LIVE (refusals only, GETs only):
   127.0.0.1:8781 without X-Notes-Key -> 403; https://example.org/jason/notes/ without a cookie
   -> 303 to /auth/; the same with a forged X-Auth-Email -> 303 (Caddy's forward_auth wins).
   And: the live ~/documents/jason/inbox listing is the same before and after (the sandbox never touched it).

The owner address comes from pages.ADMIN (the code's own constant), so none is written here.
Exit 0 = all pass, 1 = a check failed. The sandbox folder is left for inspection (small; trash it later).

OUTCOME 2026-11-24 (autopilot, first run): see the T0915 Review line and audit/baseline/2026-11-21.md.
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

REAL_HOME = Path.home()
SRC = REAL_HOME / "learning-src"
LIVE = "http://127.0.0.1:8781"
PUBLIC = "https://example.org/jason/notes/"
FAKE_KEY = "sandbox-notes-key-not-real-0000000000"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Return 3xx responses as they are, so the check can see the sign-in redirect itself."""

    def redirect_request(self, *args, **kwargs):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def call(method: str, url: str, headers: dict | None = None, body: dict | None = None) -> tuple[int, object, str]:
    """One request -> (status, parsed JSON or raw bytes, Location). Never raises; down = status 0."""
    data = json.dumps(body).encode() if body is not None else None
    h = dict(headers or {})
    if data is not None:
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with OPENER.open(req, timeout=15) as r:
            raw, st, loc = r.read(), r.status, r.headers.get("Location", "")
    except urllib.error.HTTPError as e:
        raw, st, loc = e.read() or b"", e.code, e.headers.get("Location", "")
    except (urllib.error.URLError, OSError):
        return 0, b"", ""
    try:
        return st, json.loads(raw), loc
    except ValueError:
        return st, raw, loc


def live_inbox() -> list[str]:
    """Names (not contents) under the live ~/documents/jason/inbox, to prove the sandbox left it alone."""
    d = REAL_HOME / "documents/jason/inbox"
    return sorted(str(p.relative_to(d)) for p in d.rglob("*")) if d.exists() else []


def sandbox_checks(res: dict[str, bool]) -> Path:
    """Half A: run notes_api.py from a fake HOME and walk one note through its whole life."""
    box = REAL_HOME / "sandbox" / time.strftime("t0915-notes-%Y%m%d-%H%M%S")
    (box / "learning-src").mkdir(parents=True)
    (box / "learning-src/.notes-key").write_text(FAKE_KEY)
    (box / "learning-src/pages.json").write_text("{}")
    os.environ["HOME"] = str(box)          # must be set before the import: notes_api reads HOME at import
    sys.path.insert(0, str(SRC))
    from http.server import ThreadingHTTPServer

    import notes_api  # deliberately late: HOME must point at the sandbox first (see above)

    assert Path(notes_api.HOME) == box, "notes_api did not pick up the sandbox HOME"
    srv = ThreadingHTTPServer(("127.0.0.1", 0), notes_api.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/api/notes"
    me = {"X-Notes-Key": FAKE_KEY, "X-Notes-Person": "jason", "X-Auth-Email": notes_api.pages.ADMIN}

    res["sandbox no key -> 403"] = call("GET", base, {"X-Notes-Person": "jason"})[0] == 403
    res["sandbox wrong address -> 403"] = call("GET", base, {**me, "X-Auth-Email": "someone@example.com"})[0] == 403
    st, lst, _ = call("GET", base, me)
    res["sandbox list starts empty"] = st == 200 and lst == []

    st, made, _ = call("POST", base, me, {"title": "baseline note"})
    nid = made.get("id", "") if isinstance(made, dict) else ""
    res["sandbox create"] = st in (200, 201) and len(nid) == 16
    st, got, _ = call("GET", f"{base}/{nid}", me)
    res["sandbox read"] = st == 200 and isinstance(got, dict) and got.get("title") == "baseline note"
    st, _, _ = call("PUT", f"{base}/{nid}", me, {"title": "baseline note", "body": "line one\nline two"})
    res["sandbox save"] = st == 200
    st, got, _ = call("GET", f"{base}/{nid}", me)
    res["sandbox read back body"] = st == 200 and isinstance(got, dict) and got.get("body") == "line one\nline two"
    st, lst, _ = call("GET", base, me)
    res["sandbox list shows 1"] = st == 200 and isinstance(lst, list) and len(lst) == 1
    st, _, _ = call("POST", f"{base}/{nid}/done", me, {})
    done_file = box / "documents/jason/inbox/done" / f"{nid}.md"
    st2, lst, _ = call("GET", base, me)
    res["sandbox done -> moved, list empty"] = st == 200 and done_file.exists() and st2 == 200 and lst == []
    srv.shutdown()
    os.environ["HOME"] = str(REAL_HOME)
    return box


def main() -> int:
    """Run both halves, print one line per check, return the exit code."""
    res: dict[str, bool] = {}
    before = live_inbox()
    box = sandbox_checks(res)

    res["live no key -> 403"] = call("GET", LIVE + "/api/notes", {"X-Notes-Person": "jason"})[0] == 403
    st, _, loc = call("GET", PUBLIC)
    res["public no cookie -> sign-in"] = st == 303 and "/auth/" in loc
    res["public forged header -> sign-in"] = call("GET", PUBLIC + "api/notes", {"X-Auth-Email": "x@example.com"})[0] == 303
    res["live inbox untouched"] = live_inbox() == before

    for name, ok in res.items():
        print(("PASS " if ok else "FAIL ") + name)
    print(f"sandbox: {box}")
    if "--json" in sys.argv:
        print(json.dumps({"passed": sum(res.values()), "total": len(res)}))
    return 0 if all(res.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
