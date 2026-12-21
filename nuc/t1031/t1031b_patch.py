#!/usr/bin/env python3
"""t1031b_patch.py (T1031 fix, 2026-11-26 autopilot): /healthz detail only for 127.0.0.1 or a signed-in admin.

Why: t1031_patch.py gave the detail to ALLOWED_PEERS, but Caddy itself is an allowed peer, so the PUBLIC
https://abyss.../healthz showed Find state and alert error names (seen live 2026-11-26 18:50, curl from the NUC).
Usage: python3 t1031b_patch.py <abyss folder>   (after t1031_patch.py; idempotent)
"""
import os
import sys

D = sys.argv[1]
PAIRS = {
    "app.py": [
        ('''    """ok = data folder writable AND alerts writable (T1031) AND albums folder writable. Any peer gets only {ok}
    (the gate lets Novashare's gateway table read it); ALLOWED_PEERS also get the detail and Find's state (info only,
    never fails the check). T1031 (2026-11-26): before, only DATA was checked, so lost alerts never showed."""''',
         '''    """ok = data folder writable AND alerts writable (T1031) AND albums folder writable. Everyone gets {ok} (the gate
    lets Novashare's gateway table read it); only 127.0.0.1 (Docker healthcheck, docker exec) and a signed-in admin
    also get the detail and Find's state (info only, never fails the check). T1031 (2026-11-26): before, only DATA
    was checked, so lost alerts never showed. First try gave the detail to ALLOWED_PEERS: WRONG, Caddy is one, so
    the public URL showed it (seen live); fixed by t1031b_patch.py."""'''),
        ('''    if peer in ALLOWED_PEERS:
        st = dict(find._status)''',
         '''    if peer == "127.0.0.1" or admin(request):
        st = dict(find._status)'''),
    ],
    "test_abyss.py": [
        ('''_hc, _hs = TestClient(abyss.app), TestClient(abyss.app, client=("10.9.9.9", 5000))
r = _hc.get("/healthz")
j = r.json()
check("T1031: healthz 200 with detail for allowed peers",''',
         '''_hs = TestClient(abyss.app, client=("10.9.9.9", 5000))
_hc = PC(abyss.app, headers={"X-Auth-Email": ADMIN})          # signed-in admin (proxy secret added by PC)
check("T1031: an allowed peer (Caddy) without sign-in gets only {ok}", TestClient(abyss.app).get("/healthz").json()
      == {"ok": True})
check("T1031: 127.0.0.1 (Docker healthcheck) gets the detail",
      "alerts" in TestClient(abyss.app, client=("127.0.0.1", 5000)).get("/healthz").json())
r = _hc.get("/healthz")
j = r.json()
check("T1031: healthz 200 with detail for the signed-in admin",'''),
        # PC adds the proxy secret only for per-request X-Auth-Email headers, so a client-level header was not
        # signed in (first sandbox run: FAIL, got {'ok': True}); this subclass adds it on every request.
        ('''_hc = PC(abyss.app, headers={"X-Auth-Email": ADMIN})          # signed-in admin (proxy secret added by PC)''',
         '''class _AdminPC(PC):
    """PC that sends the admin's X-Auth-Email on every request (PC then adds the proxy secret)."""
    def request(self, method, url, **kw):
        kw["headers"] = dict(kw.get("headers") or {}, **{"X-Auth-Email": ADMIN})
        return super().request(method, url, **kw)


_hc = _AdminPC(abyss.app)                                 # signed-in admin'''),
    ],
}
for name, pairs in PAIRS.items():
    p = os.path.join(D, name)
    s = t = open(p, encoding="utf-8").read()
    for old, new in pairs:
        if new in t:
            print("skip (done):", name, new.splitlines()[0][:60])
            continue
        if t.count(old) != 1:
            sys.exit("anchor not found once in %s: %r" % (name, old.splitlines()[0][:60]))
        t = t.replace(old, new)
    if t != s:
        open(p, "w", encoding="utf-8").write(t)
        print("patched", name)
