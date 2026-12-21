#!/usr/bin/env python3
"""t1031_patch.py (T1031, 2026-11-26 autopilot): one shared Abyss alert writer that records failures, and a /healthz
that checks the alert path and the albums folder (503 while alerts fail; Jason's Answer (a), recommended default).

Usage: python3 t1031_patch.py <abyss folder>     (sandbox copy first, then the live folder)
Idempotent: each edit is skipped when its new text is already there; exits 1 if an anchor is missing.
OUTCOME: see the T1031 Review line in TODO-ALL.md for the test run that proved it.
"""
import os
import sys

D = sys.argv[1]

WRITER = '''# T1031 (2026-11-26 autopilot): ONE alert writer for app.py, album.py and ownerpin.py. Before, each had its own copy
# that only printed on OSError, so a read-only or full alert folder lost every "opened"/"burned" line in silence and
# /healthz still said ok. LAST_ALERT keeps the last good and last failed write; /healthz turns a failure into 503.
LAST_ALERT = {"ok_at": 0.0, "err_at": 0.0, "err": ""}
ALERT_STALE_S = 3600          # a failed write older than this (with the path writable again) stops failing /healthz


def write_alert(line: str, who: str = "") -> bool:
    """Append one alert line to ALERT_FILE and record the result in LAST_ALERT. Never raises; False when not written.
    `who` only names the caller in the log line ("album", "owner-pin"), as the three old copies did."""
    if not ALERT_FILE:
        return False
    try:
        fd = os.open(ALERT_FILE, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            os.write(fd, line.encode("utf-8", "replace"))
        finally:
            os.close(fd)
    except OSError as e:
        LAST_ALERT.update(err_at=time.time(), err=type(e).__name__)
        print("abyss %salert not written:" % (who + " " if who else ""), type(e).__name__, flush=True)
        return False
    LAST_ALERT["ok_at"] = time.time()
    return True


def alerts_health() -> dict:
    """Alert path state for /healthz. writable = the file (or its folder, before the first alert makes the file) is
    writable now; ok is False when it is not, or when the last write failed under ALERT_STALE_S ago with no good
    write after it (catches a full disk, which os.access cannot see). No ALERT_FILE set = alerts off = ok."""
    if not ALERT_FILE:
        return {"ok": True, "configured": False}
    if os.path.exists(ALERT_FILE):
        writable = os.access(ALERT_FILE, os.W_OK)
    else:
        writable = os.access(os.path.dirname(ALERT_FILE) or ".", os.W_OK)
    a = LAST_ALERT
    recent_fail = a["err_at"] > a["ok_at"] and time.time() - a["err_at"] < ALERT_STALE_S
    return {"ok": writable and not recent_fail, "configured": True, "writable": writable,
            "last_ok_at": int(a["ok_at"]) or None, "last_err_at": int(a["err_at"]) or None, "last_err": a["err"] or None}


def alert(m: dict, what: str) -> None:'''

APP_ALERT_OLD = '''    try:
        fd = os.open(ALERT_FILE, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            os.write(fd, line.encode("utf-8", "replace"))
        finally:
            os.close(fd)
    except OSError as e:
        print("abyss alert not written:", type(e).__name__, flush=True)


# ------------------------------------------------------------------ pages'''
APP_ALERT_NEW = '''    write_alert(line)


# ------------------------------------------------------------------ pages'''

HEALTH_OLD = '''@app.get("/healthz")
async def healthz():
    ok = os.path.isdir(DATA) and os.access(DATA, os.W_OK)
    return JSONResponse({"ok": ok}, status_code=200 if ok else 503)'''
HEALTH_NEW = '''@app.get("/healthz")
async def healthz(request: Request):
    """ok = data folder writable AND alerts writable (T1031) AND albums folder writable. Any peer gets only {ok}
    (the gate lets Novashare's gateway table read it); ALLOWED_PEERS also get the detail and Find's state (info only,
    never fails the check). T1031 (2026-11-26): before, only DATA was checked, so lost alerts never showed."""
    data_ok = os.path.isdir(DATA) and os.access(DATA, os.W_OK)
    al = alerts_health()
    albums = os.path.join(DATA, "albums")      # album.py makes it on first use: a missing folder is fine if DATA is
    albums_ok = os.access(albums, os.W_OK) if os.path.isdir(albums) else data_ok
    ok = data_ok and al["ok"] and albums_ok
    body = {"ok": ok}
    peer = request.client.host if request.client else ""
    if peer in ALLOWED_PEERS:
        st = dict(find._status)
        body.update(data=data_ok, albums=albums_ok, alerts=al,
                    find={"on": bool(find.SOURCES), "building": st.get("building"),
                          "built_at": int(st.get("built_at") or 0) or None, "error": st.get("error") or None})
    return JSONResponse(body, status_code=200 if ok else 503)'''

ALBUM_OLD = '''    try:
        fd = os.open(core.ALERT_FILE, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            os.write(fd, line.encode("utf-8", "replace"))
        finally:
            os.close(fd)
    except OSError as e:
        print("abyss album alert not written:", type(e).__name__, flush=True)'''
ALBUM_NEW = '''    core.write_alert(line, "album")            # T1031: shared writer, so a failed write reaches /healthz'''

PIN_OLD = '''    try:
        fd = os.open(core.ALERT_FILE, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            os.write(fd, line.encode())
        finally:
            os.close(fd)
    except OSError as e:
        print("abyss owner-pin alert not written:", type(e).__name__, flush=True)'''
PIN_NEW = '''    core.write_alert(line, "owner-pin")        # T1031: shared writer, so a failed write reaches /healthz'''

TEST_ANCHOR = '''fake.shutdown()
print("ALL PASS" if ok_all else "SOME FAILED", flush=True)'''
TEST_NEW = '''# ================= T1031 (2026-11-26): shared alert writer + /healthz detail =================
import album as _album                                    # noqa: E402
import ownerpin as _ownerpin                              # noqa: E402
_hc, _hs = TestClient(abyss.app), TestClient(abyss.app, client=("10.9.9.9", 5000))
r = _hc.get("/healthz")
j = r.json()
check("T1031: healthz 200 with detail for allowed peers", r.status_code == 200 and j.get("alerts", {}).get("ok") is True
      and j.get("data") is True and j.get("albums") is True and "find" in j, str(j))
check("T1031: other peers get only {ok}", _hs.get("/healthz").json() == {"ok": True})
_af = abyss.ALERT_FILE
if os.path.exists(_af):
    os.chmod(_af, 0o400)
os.chmod(ALERTS, 0o500)
r = _hc.get("/healthz")
check("T1031: alert path read-only -> 503, writable false", r.status_code == 503
      and r.json()["alerts"]["writable"] is False, str(r.json()))
check("T1031: stranger sees only {ok: false} while failing", _hs.get("/healthz").json() == {"ok": False})
check("T1031: a failed write returns False and is recorded",
      abyss.write_alert("x\\n") is False and abyss.LAST_ALERT["err"] == "PermissionError")
os.chmod(ALERTS, 0o700)
if os.path.exists(_af):
    os.chmod(_af, 0o600)
check("T1031: path writable but last write failed -> still 503 (catches disk full)",
      _hc.get("/healthz").status_code == 503)
check("T1031: next good write clears it -> 200", abyss.write_alert("t1031 test line\\n") is True
      and _hc.get("/healthz").status_code == 200)
abyss.LAST_ALERT.update(err_at=time.time() - 2 * abyss.ALERT_STALE_S, ok_at=0.0)
check("T1031: an old failure with the path writable again -> 200", _hc.get("/healthz").status_code == 200)
abyss.LAST_ALERT.update(err_at=0.0, err="")
_got = []
_real = abyss.write_alert
abyss.write_alert = lambda line, who="": _got.append((who, line)) or True
_ownerpin._alert("t1031 test")
_album._alert({"id": "a" * 22, "items": [{}]}, {"label": "x@example.test"}, "was tested")
abyss.write_alert = _real
check("T1031: album and owner-pin alerts go through the shared writer (email masked)",
      [w for w, _ in _got] == ["owner-pin", "album"] and "x@example.test" not in _got[1][1]
      and "[email]" in _got[1][1], str(_got))

fake.shutdown()
print("ALL PASS" if ok_all else "SOME FAILED", flush=True)'''


def edit(name, pairs):
    """Apply (old, new) pairs to one file; skip a pair already applied; fail loudly on a missing anchor."""
    p = os.path.join(D, name)
    s = open(p, encoding="utf-8").read()
    t = s
    for old, new, done in pairs:
        if done in t:
            print("skip (done):", name, done.splitlines()[0][:60])
            continue
        if t.count(old) != 1:
            sys.exit("anchor not found once in %s: %r" % (name, old.splitlines()[0][:60]))
        t = t.replace(old, new)
    if t != s:
        open(p, "w", encoding="utf-8").write(t)
        print("patched", name)


edit("app.py", [
    ("def alert(m: dict, what: str) -> None:", WRITER, "def write_alert("),
    (APP_ALERT_OLD, APP_ALERT_NEW, "    write_alert(line)\n\n\n# ----"),
    (HEALTH_OLD, HEALTH_NEW, "async def healthz(request: Request):"),
])
edit("album.py", [(ALBUM_OLD, ALBUM_NEW, 'core.write_alert(line, "album")')])
edit("ownerpin.py", [(PIN_OLD, PIN_NEW, 'core.write_alert(line, "owner-pin")')])
edit("test_abyss.py", [(TEST_ANCHOR, TEST_NEW, "# ================= T1031")])
