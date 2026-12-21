#!/usr/bin/env python3
"""Sandbox for the LIVE space layout (2026-11-24): serves home-space/live/ exactly as Caddy lays out wall/
(/<who>/ = the list page, /<who>/scenes/space/ = the space scene, /<who>/me.json, net.json, wx, cal/events) on
127.0.0.1 only, with the strict CSP. Reuses home-v2/sandbox/serve.py (fixtures, fake wx/net/calendar) and adds
what the generator now writes: "layout" and "seed".
  python tools/serve_live.py [--port 8797]
jason, demo  layout "space", a fixed made-up seed (demo: DJ live, a failing fan)
family       layout "classic" (stays on the list page)
noseed       layout "space" but no seed (the server key is missing): the space page must fall back to the list view"""
import hashlib
import hmac
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIVE = HERE.parent / "live"
if "--port" not in sys.argv:
    sys.argv += ["--port", "8797"]
spec = importlib.util.spec_from_file_location("v2serve", HERE.parent.parent / "home-v2" / "sandbox" / "serve.py")
v2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v2)

v2.ROOT = LIVE
v2.WHO = v2.WHO + ("noseed",)
v2.STATIC = v2.STATIC | {f"scenes/space/{n}" for n in ("index.html", "space.css", "home.js", "system.js")}
KEY = b"sandbox-only-key-not-a-secret"
_me = v2.me_doc


def me_doc(who):
    d = _me("jason" if who == "noseed" else who)
    if d is None:
        return None
    d["layout"] = "space" if who in ("jason", "demo", "noseed") else "classic"
    if who in ("jason", "demo", "family"):
        d["seed"] = hmac.new(KEY, f"made-up-id-{who}".encode(), hashlib.sha256).hexdigest()
    return d


v2.me_doc = me_doc


class H(v2.H):
    def do_GET(self):
        path, _, q = self.path.partition("?")
        if path in ("/noseed/net.json", "/noseed/wx"):   # same person as jason, so the same answers
            self.path = path.replace("/noseed/", "/jason/")
        if path.rstrip("/").endswith("/scenes/space"):
            self.path = path.rstrip("/") + "/index.html" + ("?" + q if q else "")
        return super().do_GET()


if __name__ == "__main__":
    from functools import partial  # noqa: F401
    print(f"http://127.0.0.1:{v2.PORT}/jason/  (space)   /family/ (classic)   /noseed/scenes/space/ (fallback)")
    v2.ThreadingHTTPServer(("127.0.0.1", v2.PORT), H).serve_forever()
