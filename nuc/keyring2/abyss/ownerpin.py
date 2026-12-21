"""ownerpin.py - Abyss OWNER PIN (2026-11-24): an optional 6-8 digit PIN that opens Jason's albums and managed shares
on any of his devices, instead of the Novashare keyring (its popup had no window.opener on Android, and Jason: "Allow
PINs, I don't need to save every password" / "Passcodes are optional").

WITHOUT A PIN an album/share opens on the browser that made it (its key wrapped by a non-extractable AES key in that
browser's IndexedDB, static/ownerpin.js) and anywhere with its recovery code. Nothing here is needed.

WITH A PIN (set once, the same for every album/share, changeable)
  browser:  v  = PBKDF2-SHA256(PIN, salt_v, 600000)       sent to /unlock, never the PIN itself
            Pk = PBKDF2-SHA256(PIN, salt_k, 600000)       never leaves the page
            KEK(record) = HKDF-SHA256(ikm = Pk || S, salt = the wrap's own 16 random bytes,
                                      info = "abyss-owner-pin/kek/v1|abyss-album/<id>")
            pwrap = {salt, box = AES-GCM(KEK, K_record, aad "abyss-owner-pin/wrap/v1|abyss-album/<id>")}
  browser:  after a right PIN, that browser remembers S + Pk sealed by its non-extractable "abyss-local" key (like
            its own album keys), so albums it makes get PIN unlock without asking again; a new salt_k (PIN changed)
            or Remove drops that. Every other browser types the PIN once.
  server:   keeps salt_v, salt_k, sha256(v) (the verifier) and S (32 random bytes). S is released ONLY after
            compare_digest(sha256(v), verifier). So the PIN alone, or the disk alone, opens nothing.
  tries:    5 wrong in 15 minutes -> locked 15 minutes + an alert line (ABYSS_ALERT_FILE, mailed by the host);
            3 lockouts in 24 hours -> locked 24 hours. A right PIN clears the count.
  HONEST LIMIT: online guessing is stopped by the tries limit. Someone who stole the NUC's disk (S, salts, verifier,
            pwraps) AND knows this code can try every 6-8 digit PIN offline (600000 PBKDF2 rounds each slow that
            down, they don't stop it). That is the trade for Jason not storing a password.

ROUTES (admin only, like /album/; POSTs pass app's Origin check)
  GET  /api/owner-pin                 {set, iter, salt_v, salt_k, locked_until}
  POST /api/owner-pin/set             {salt_v, salt_k, verifier}  first time only (409 when a PIN exists)
  POST /api/owner-pin/unlock          {v} -> {s}   (403 wrong, 429 locked)
  POST /api/owner-pin/change          {v, salt_v, salt_k, verifier, pwraps: {<id>: pwrap}}  every PIN-wrapped record
                                      of Jason's must be in pwraps (re-wrapped under the new PIN by the browser)
  POST /api/owner-pin/forget          {v} -> drops the PIN and every pwrap (albums still open by browser key / code)
  POST /api/owner-pin/wrap/{id}       {pwrap[, v]}  add one album's or managed item's PIN wrap; REPLACING an
                                      existing wrap needs v too
  2026-11-26 (T1024, review B2): forget and wrap-replace used to need only the session, so a left-open browser
  could wipe or junk every wrap (data loss once the maker browser and recovery code are gone). Both now run
  _check, so wrong or missing v counts toward the lockout. Adding a FIRST wrap stays session-only: the pages
  wrap a new album silently after one unlock (album.js/shares.js keep() only wrap records with no pwrap).
OUTCOME: test_ownerpin.py (server) + test_ownerpin_pw.py (phone-size Chrome, both paths).
"""
from __future__ import annotations

import contextlib
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

import album
import app as core

router = APIRouter()
ITER = 600000
WINDOW, MAX_WRONG, LOCK_SHORT, LOCK_LONG, LONG_AFTER = 900, 5, 900, 86400, 3
HEX64 = re.compile(r"^[0-9a-f]{64}$")
_plock = threading.Lock()


def _path(me: str) -> str:
    return os.path.join(core.DATA, "owner-pin", hashlib.sha256(me.encode()).hexdigest()[:32] + ".json")


def _read(me: str) -> dict:
    try:
        with open(_path(me)) as f:
            j = json.load(f)
        return j if isinstance(j, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(me: str, rec: dict | None) -> None:
    p = _path(me)
    if rec is None:
        with contextlib.suppress(OSError):
            os.remove(p)
        return
    os.makedirs(os.path.dirname(p), mode=0o700, exist_ok=True)
    tmp = p + ".tmp-" + secrets.token_hex(6)
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        json.dump(rec, f)
    os.replace(tmp, p)


def _alert(what: str) -> None:
    """One line for Jason in ABYSS_ALERT_FILE (the host's abyss_alert.py mails it). Never raises."""
    if not core.ALERT_FILE:
        return
    line = "%s abyss: owner PIN %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()), what)
    try:
        fd = os.open(core.ALERT_FILE, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            os.write(fd, line.encode())
        finally:
            os.close(fd)
    except OSError as e:
        print("abyss owner-pin alert not written:", type(e).__name__, flush=True)


def _salt_ok(s) -> bool:
    return album._b64d(s, 16) is not None


def _check(me: str, rec: dict, v) -> JSONResponse | None:
    """Count a PIN try under _plock. None = right; else the 403/429 answer (rec is written either way)."""
    now = time.time()
    if rec.get("locked_until", 0) > now:
        return album._err(429, "Too many wrong PINs. Try again after %s UTC, or use the recovery code."
                          % time.strftime("%H:%M", time.gmtime(rec["locked_until"])), locked_until=int(rec["locked_until"]))
    ok = isinstance(v, str) and HEX64.match(v) and hmac.compare_digest(
        hashlib.sha256(bytes.fromhex(v)).hexdigest(), rec.get("verifier", ""))
    if ok:
        rec["wrong"] = []
        _write(me, rec)
        return None
    rec["wrong"] = [t for t in rec.get("wrong", []) if t > now - WINDOW] + [now]
    left = MAX_WRONG - len(rec["wrong"])
    if left <= 0:
        rec["lockouts"] = [t for t in rec.get("lockouts", []) if t > now - 86400] + [now]
        long_ = len(rec["lockouts"]) >= LONG_AFTER
        rec["locked_until"] = now + (LOCK_LONG if long_ else LOCK_SHORT)
        rec["wrong"] = []
        _write(me, rec)
        _alert("locked for %s after %d wrong tries (lockout %d in 24 h)"
               % ("24 hours" if long_ else "15 minutes", MAX_WRONG, len(rec["lockouts"])))
        print("abyss owner-pin lockout", len(rec["lockouts"]), flush=True)
        return album._err(429, "Too many wrong PINs. Locked for %s. Use the recovery code meanwhile."
                          % ("24 hours" if long_ else "15 minutes"), locked_until=int(rec["locked_until"]))
    _write(me, rec)
    return album._err(403, "Wrong PIN. %d %s left." % (left, "try" if left == 1 else "tries"), left=left)


def _records(me: str):
    """Jason's albums + managed items (the PIN covers both; shares made on /new have their own link keys)."""
    try:
        names = os.listdir(album.ALBUMS)
    except OSError:
        names = []
    for x in names:
        a = album.read_album(x)
        if a and a.get("by") == me and album._rkind(a) in ("album", "managed"):
            yield a


async def _body(request: Request):
    me = album._me(request)
    if not me:
        return None, None, album._err(403, "Only Jason can do that.")
    j = await album._json(request)
    if j is None:
        return me, None, album._err(400, "bad request")
    return me, j, None


@router.get("/api/owner-pin")
async def pin_state(request: Request):
    me = album._me(request)
    if not me:
        return album._err(403, "Only Jason can do that.")
    rec = _read(me)
    if not rec.get("verifier"):
        return {"set": False, "iter": ITER}
    lu = rec.get("locked_until", 0)
    return {"set": True, "iter": ITER, "salt_v": rec["salt_v"], "salt_k": rec["salt_k"],
            "locked_until": int(lu) if lu > time.time() else 0}


@router.post("/api/owner-pin/set")
async def pin_set(request: Request):
    me, j, bad = await _body(request)
    if bad:
        return bad
    if not (_salt_ok(j.get("salt_v")) and _salt_ok(j.get("salt_k")) and HEX64.match(str(j.get("verifier") or ""))):
        return album._err(400, "salt_v, salt_k (16 bytes each) and verifier (sha256 hex)")
    with _plock:
        if _read(me).get("verifier"):
            return album._err(409, "A PIN is already set. Change it instead.")
        _write(me, {"v": 1, "salt_v": j["salt_v"], "salt_k": j["salt_k"], "verifier": j["verifier"],
                    "s": album._b64e(secrets.token_bytes(32)), "set_at": int(time.time()), "wrong": [], "lockouts": []})
    album._say("owner PIN set")
    return JSONResponse({"ok": True}, status_code=201)


@router.post("/api/owner-pin/unlock")
async def pin_unlock(request: Request):
    me, j, bad = await _body(request)
    if bad:
        return bad
    with _plock:
        rec = _read(me)
        if not rec.get("verifier"):
            return album._err(404, "No PIN is set.")
        no = _check(me, rec, j.get("v"))
        if no:
            return no
        return {"s": rec["s"]}


@router.post("/api/owner-pin/change")
async def pin_change(request: Request):
    me, j, bad = await _body(request)
    if bad:
        return bad
    if not (_salt_ok(j.get("salt_v")) and _salt_ok(j.get("salt_k")) and HEX64.match(str(j.get("verifier") or ""))
            and isinstance(j.get("pwraps"), dict)):
        return album._err(400, "v, salt_v, salt_k, verifier, pwraps")
    pw = {}
    for k, w in j["pwraps"].items():
        w2 = album._pwrap_ok(w)
        if not album.ID_RE.match(str(k)) or not w2:
            return album._err(400, "pwraps: {id: {salt, box}}")
        pw[k] = w2
    with _plock:
        rec = _read(me)
        if not rec.get("verifier"):
            return album._err(404, "No PIN is set.")
        no = _check(me, rec, j.get("v"))
        if no:
            return no
        with album._alock:
            recs = list(_records(me))
            missing = [a["id"] for a in recs if a.get("pwrap") and a["id"] not in pw]
            if missing:
                return album._err(409, "Re-wrap every PIN album first (%d missing). Unlock them all, then try again."
                                  % len(missing))
            for a in recs:
                if a["id"] in pw:
                    a["pwrap"] = pw[a["id"]]
                    album.write_album(a)
        rec.update(salt_v=j["salt_v"], salt_k=j["salt_k"], verifier=j["verifier"], set_at=int(time.time()))
        _write(me, rec)
    album._say("owner PIN changed (%d records re-wrapped)" % len(pw))
    _alert("changed")
    return {"ok": True}


@router.post("/api/owner-pin/forget")
async def pin_forget(request: Request):
    me, j, bad = await _body(request)
    if bad:
        return bad
    # T1024 follow-up (2026-11-26): check and wipe in ONE block (was two: a change landing between them got wiped
    # by a check that never saw it). Lock order _plock then _alock, as in pin_change.
    with _plock, album._alock:
        rec = _read(me)
        if not rec.get("verifier"):
            return album._err(404, "No PIN is set.")
        no = _check(me, rec, j.get("v"))     # T1024: the PIN itself, not only the session
        if no:
            return no
        n = 0
        for a in _records(me):
            if a.pop("pwrap", None):
                album.write_album(a)
                n += 1
        _write(me, None)
    album._say("owner PIN removed (%d wraps dropped)" % n)
    _alert("removed (albums open again only by the browser that made them or a recovery code)")
    return {"ok": True}


@router.post("/api/owner-pin/wrap/{rid}")
async def pin_wrap(rid: str, request: Request):
    me, j, bad = await _body(request)
    if bad:
        return bad
    w = album._pwrap_ok(j.get("pwrap"))
    if not w:
        return album._err(400, "pwrap: {salt, box}")
    with _plock:
        rec = _read(me)
        if not rec.get("verifier"):
            return album._err(409, "Set a PIN first.")
        with album._alock:
            a = album.read_album(rid)
            if not a or a.get("by") != me or album._rkind(a) not in ("album", "managed"):
                return album._err(404, "No such album.")
            if a.get("pwrap"):                  # T1024: replacing a wrap needs the PIN
                no = _check(me, rec, j.get("v"))
                if no:
                    return no
            a["pwrap"] = w
            album.write_album(a)
    return {"ok": True}
