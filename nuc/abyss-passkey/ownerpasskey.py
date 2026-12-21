"""ownerpasskey.py - Abyss owner PASSKEY unlock (P2-SEC-abyss-passkey-re-check-step-up, 2026-12-05 autopilot).

A passkey tap replaces TYPING the owner PIN on browsers whose passkey returns the WebAuthn PRF extension. It does not
replace the PIN's crypto (ownerpin.py docstring): every album/managed pwrap stays wrapped under Pk || S, so nothing
is re-wrapped when a passkey is added.

  browser (register, after a right PIN):  prf = PRF(passkey, PRF_SALT)                       32 bytes, never sent
                                         KEK = HKDF-SHA256(prf, salt = 16 random bytes,
                                                           info = "abyss-owner-pin/passkey/v1|<cred_id>")
                                         pkwrap = {salt, box = AES-GCM(KEK, Pk)}             same shape as a pwrap
  server:  stores per credential {id, public_key, sign_count, pkwrap, label, added, last_used} in the owner-PIN
           record (rec["passkeys"]). It releases {s, pkwrap} ONLY after a verified, single-use, user-verified
           assertion. So the disk alone (S + pkwrap) opens nothing: Pk needs the authenticator's PRF output.
  browser (unlock):  assertion with PRF -> server -> {s, pkwrap, salt_k}; KEK from prf opens Pk; Pk || S opens
           every pwrap exactly as a typed PIN would.

RULES
  - Adding a passkey needs the PIN (v): the PIN is the step-up for enrolling. Removing one needs v too.
  - Failed unlock assertions count toward the PIN's 5-in-15-minutes lockout (ownerpin._check), so a passkey is no
    side door around it. A locked owner gets 429 here as well.
  - Challenges: 32 random bytes, one per (owner, purpose), 120 s, popped on first use (replay -> 403).
  - A PIN change or Forget drops every passkey: change makes a new Pk (pkwraps dead), forget deletes the record.
    (ownerpin.pin_change pops rec["passkeys"]; pin_forget already deletes the whole record.)
  - Nothing here logs a PRF output, Pk, S, v or a wrap; log lines name only the credential id prefix.
  - At most MAX_KEYS passkeys.

ROUTES (admin only like /album/; POSTs pass app's Origin check)
  POST /api/owner-pin/passkey/options   {purpose: "register"|"unlock"} -> {publicKey options JSON, prf_salt}
  POST /api/owner-pin/passkey/register  {v, credential, pkwrap, label} -> 201 {id}
  POST /api/owner-pin/passkey/unlock    {credential} -> {s, pkwrap, salt_k}
  POST /api/owner-pin/passkey/remove    {v, id} -> {ok}

CHOICES (2026-12-05, autopilot defaults)
  - py_webauthn 3.0.1 (Duo Labs) does the assertion checks; hand-written WebAuthn verification is the riskier
    choice (Answer line on the ticket). It enforces rpId hash, origin, challenge, UV flag and the sign-count
    clone rule (new count must exceed a stored non-zero count).
  - "Bound to the session" = bound to the signed-in admin email (album._me); Abyss has no per-tab session id.
    A challenge made for one purpose is refused for the other.
  - remove needs v only (the plan also allowed "or an assertion"); one path is less to get wrong.
OUTCOME: test_ownerpasskey.py (software authenticator, server side). Browser side (ownerpin.js) is build step 3.
"""
from __future__ import annotations

import hashlib
import json
import secrets
import time
from urllib.parse import urlsplit

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
import webauthn
from webauthn.helpers import base64url_to_bytes
from webauthn.helpers.structs import (AuthenticatorSelectionCriteria, PublicKeyCredentialDescriptor,
                                      ResidentKeyRequirement, UserVerificationRequirement)

import album
import app as core
import ownerpin

router = APIRouter()
CHAL_TTL, MAX_KEYS, LABEL_MAX = 120, 10, 40
# Fixed PRF input: the same passkey must give the same 32 bytes on every device it syncs to, so the salt is a
# constant of this app (WebAuthn PRF hashes it with a context string itself). Published here, not secret.
PRF_SALT = album._b64e(hashlib.sha256(b"abyss-owner-pin/prf/v1").digest())
_chal: dict[tuple[str, str], tuple[bytes, float]] = {}       # (me, purpose) -> (challenge, expires); under ownerpin._plock


def _rp(request: Request) -> tuple[str, str]:
    """(rp_id, origin): PUBLIC_URL's host and origin live; the request's own host in tests and the sandbox."""
    base = core.PUBLIC_URL or str(request.base_url).rstrip("/")
    u = urlsplit(base)
    return u.hostname or "", "%s://%s" % (u.scheme, u.netloc)


def _take(me: str, purpose: str) -> bytes | None:
    """Pop the owner's challenge for this purpose; None if missing or expired (single use either way)."""
    c = _chal.pop((me, purpose), None)
    return c[0] if c and c[1] > time.time() else None


def _say(msg: str) -> None:
    print("abyss passkey " + msg, flush=True)


def _cred_id(credential) -> str:
    """The credential's id (base64url) from the browser's JSON, or "" when it is not a sane string."""
    i = credential.get("id") if isinstance(credential, dict) else None
    return i if isinstance(i, str) and album._b64d(i, lo=16, hi=1023) else ""


def public_list(rec: dict) -> list[dict]:
    """What GET /api/owner-pin shows about passkeys: no keys, no wraps."""
    return [{"id": p["id"], "label": p.get("label", ""), "added": p.get("added", 0), "last_used": p.get("last_used", 0)}
            for p in rec.get("passkeys", [])]


@router.post("/api/owner-pin/passkey/options")
async def pk_options(request: Request):
    me, j, bad = await ownerpin._body(request)
    if bad:
        return bad
    purpose = j.get("purpose")
    if purpose not in ("register", "unlock"):
        return album._err(400, "purpose: register or unlock")
    rp_id, _ = _rp(request)
    with ownerpin._plock:
        rec = ownerpin._read(me)
        if not rec.get("verifier"):
            return album._err(409, "Set a PIN first.")
        keys = rec.get("passkeys", [])
        descs = [PublicKeyCredentialDescriptor(id=base64url_to_bytes(p["id"])) for p in keys]
        if purpose == "register":
            if len(keys) >= MAX_KEYS:
                return album._err(409, "%d passkeys already. Remove one first." % MAX_KEYS)
            opts = webauthn.generate_registration_options(
                rp_id=rp_id, rp_name="Abyss", user_name=me, user_display_name="Abyss owner",
                user_id=hashlib.sha256(("abyss-owner|" + me).encode()).digest(), exclude_credentials=descs,
                authenticator_selection=AuthenticatorSelectionCriteria(
                    resident_key=ResidentKeyRequirement.PREFERRED,
                    user_verification=UserVerificationRequirement.REQUIRED))
        else:
            if not keys:
                return album._err(404, "No passkey yet. Unlock with the PIN, then add one.")
            opts = webauthn.generate_authentication_options(
                rp_id=rp_id, allow_credentials=descs, user_verification=UserVerificationRequirement.REQUIRED)
        _chal[(me, purpose)] = (opts.challenge, time.time() + CHAL_TTL)
    return {"publicKey": json.loads(webauthn.options_to_json(opts)), "prf_salt": PRF_SALT}


@router.post("/api/owner-pin/passkey/register")
async def pk_register(request: Request):
    me, j, bad = await ownerpin._body(request)
    if bad:
        return bad
    w = album._pwrap_ok(j.get("pkwrap"))
    cred = j.get("credential")
    label = str(j.get("label") or "passkey")[:LABEL_MAX]
    if not w or not _cred_id(cred):
        return album._err(400, "v, credential, pkwrap {salt, box}")
    rp_id, origin = _rp(request)
    with ownerpin._plock:
        rec = ownerpin._read(me)
        if not rec.get("verifier"):
            return album._err(409, "Set a PIN first.")
        no = ownerpin._check(me, rec, j.get("v"))          # the PIN is the step-up for adding a passkey
        if no:
            return no
        chal = _take(me, "register")
        if not chal:
            return album._err(403, "That request expired. Try again.")
        try:
            ok = webauthn.verify_registration_response(credential=cred, expected_challenge=chal, expected_rp_id=rp_id,
                                                       expected_origin=origin, require_user_verification=True)
        except Exception as e:      # py_webauthn raises its own Invalid*Response types; any failure is a refusal
            _say("register refused: %s" % type(e).__name__)
            return album._err(403, "The passkey could not be checked.")
        cid = album._b64e(ok.credential_id)
        keys = rec.setdefault("passkeys", [])
        if len(keys) >= MAX_KEYS or any(p["id"] == cid for p in keys):
            return album._err(409, "That passkey is already added, or there are %d." % MAX_KEYS)
        keys.append({"id": cid, "public_key": album._b64e(ok.credential_public_key), "sign_count": ok.sign_count,
                     "pkwrap": w, "label": label, "added": int(time.time()), "last_used": 0,
                     "salt_k": rec["salt_k"]})       # the PIN generation this wrap belongs to (belt to change's pop)
        ownerpin._write(me, rec)
    _say("added %s" % cid[:8])
    ownerpin._alert("passkey added (%s)" % label)
    return JSONResponse({"id": cid}, status_code=201)


@router.post("/api/owner-pin/passkey/unlock")
async def pk_unlock(request: Request):
    me, j, bad = await ownerpin._body(request)
    if bad:
        return bad
    cred = j.get("credential")
    cid = _cred_id(cred)
    if not cid:
        return album._err(400, "credential")
    rp_id, origin = _rp(request)
    with ownerpin._plock:
        rec = ownerpin._read(me)
        if not rec.get("verifier"):
            return album._err(404, "No PIN is set.")
        if rec.get("locked_until", 0) > time.time():
            return ownerpin._check(me, rec, None)          # the 429 answer; a locked check counts nothing
        chal = _take(me, "unlock")
        p = next((p for p in rec.get("passkeys", []) if p["id"] == cid and p.get("salt_k") == rec["salt_k"]), None)
        err = "no challenge" if not chal else "unknown passkey" if not p else ""
        if not err:
            try:
                ok = webauthn.verify_authentication_response(
                    credential=cred, expected_challenge=chal, expected_rp_id=rp_id, expected_origin=origin,
                    credential_public_key=base64url_to_bytes(p["public_key"]),
                    credential_current_sign_count=p["sign_count"], require_user_verification=True)
            except Exception as e:  # bad signature, origin, rpId, UV flag, or a sign count that went back (clone)
                err = type(e).__name__
        if err:
            _say("unlock refused: %s" % err)
            no = ownerpin._check(me, rec, None)            # counts toward the same 5/15 min lockout
            if no.status_code == 403:
                return album._err(403, "The passkey did not unlock. Use the PIN.", left=json.loads(no.body).get("left"))
            return no
        p["sign_count"], p["last_used"] = ok.new_sign_count, int(time.time())
        rec["wrong"] = []
        ownerpin._write(me, rec)
        return {"s": rec["s"], "pkwrap": p["pkwrap"], "salt_k": rec["salt_k"]}


@router.post("/api/owner-pin/passkey/remove")
async def pk_remove(request: Request):
    me, j, bad = await ownerpin._body(request)
    if bad:
        return bad
    cid = j.get("id")
    with ownerpin._plock:
        rec = ownerpin._read(me)
        if not rec.get("verifier"):
            return album._err(404, "No PIN is set.")
        no = ownerpin._check(me, rec, j.get("v"))
        if no:
            return no
        keys = rec.get("passkeys", [])
        left = [p for p in keys if p["id"] != cid]
        if len(left) == len(keys):
            return album._err(404, "No such passkey.")
        rec["passkeys"] = left
        ownerpin._write(me, rec)
    _say("removed %s" % str(cid)[:8])
    ownerpin._alert("passkey removed")
    return {"ok": True}
