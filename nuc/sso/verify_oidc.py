#!/usr/bin/env python3
"""verify_oidc.py - check the 2026-11-24 OIDC rotation from the NUC. Prints codes/counts only.

Run: ~/bin/pass run --env-file ~/nuc-homelab/secrets.refs -- python3 verify_oidc.py

1. Discovery document answers and names the issuer.
2. Token endpoint, per client, with a bogus code (no login is created):
   new secret -> invalid_grant (secret accepted), old secret -> invalid_client (rejected),
   removed clients (immich, wikijs, jasonwiki) -> invalid_client.
3. Authorize, per client, with its registered redirect_uri and no session: must not be a 400
   (a 400 means unknown client or redirect_uri mismatch).
(App-side login starts and the 303 sweep of SSO sites are curl one-liners in CHANGES.md.)
"""
import base64
import hashlib
import json
import os
import re
import ssl
import subprocess
import urllib.error
import urllib.parse
import urllib.request

LOCAL_ISSUER = "http://127.0.0.1:8113"
ISS = "https://example.org/auth/oidc"
ARCH = "/home/user/archive/2026-11-24/oidc-rotate/auth.nuc.env"
VARS = {"stirling-pdf": "OIDC_SECRET_STIRLING", "tandoor": "OIDC_SECRET_TANDOOR",
        "kavita": "OIDC_SECRET_KAVITA", "homebox": "OIDC_SECRET_HOMEBOX",
        "jellyfin": "OIDC_SECRET_JELLYFIN", "audiobookshelf": "OIDC_SECRET_ABS",
        "synology-dsm": "OIDC_SECRET_DSM", "actual": "OIDC_SECRET_ACTUAL"}
CTX = ssl.create_default_context()
# PKCE S256 challenge for a throwaway verifier; the probe never redeems a code.
CHALLENGE = base64.urlsafe_b64encode(hashlib.sha256(b"verify-probe").digest()).rstrip(b"=").decode()


class NoRedir(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


OPEN = urllib.request.build_opener(NoRedir, urllib.request.HTTPSHandler(context=CTX))


def req(url, data=None, headers=None, method=None):
    r = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with OPEN.open(r, timeout=20) as x:
            return x.status, dict(x.headers), x.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()
    except Exception as e:  # noqa: BLE001 - report, keep going
        return f"ERR {type(e).__name__}", {}, b""


def token(cid, secret):
    body = urllib.parse.urlencode({"grant_type": "authorization_code", "code": "verify-bogus-code",
                                   "client_id": cid, "client_secret": secret,
                                   "redirect_uri": "https://example.invalid/"}).encode()
    s, _, b = req(LOCAL_ISSUER + "/oidc/token", body, {"Content-Type": "application/x-www-form-urlencoded"})
    try:
        return s, json.loads(b).get("error")
    except Exception:  # noqa: BLE001
        return s, "?"


def main():
    old_env = dict(l.split("=", 1) for l in open(ARCH).read().splitlines()
                   if "=" in l and not l.lstrip().startswith("#"))
    old = {c["id"]: c for c in json.loads(old_env["OIDC_CLIENTS"])}
    s, _, b = req(ISS + "/.well-known/openid-configuration")
    d = json.loads(b) if s == 200 else {}
    print(f"discovery: {s}, issuer ok {d.get('issuer') == ISS}, token_endpoint {d.get('token_endpoint')}")

    print("token probe (new -> invalid_grant, old -> invalid_client):")
    for cid, var in VARS.items():
        n = token(cid, os.environ[var])
        o = token(cid, old[cid]["secret"])
        print(f"  {cid}: new {n[1]}, old {o[1]}")
    for cid in [k for k in old if k.startswith("immich") or k in ("wikijs", "jasonwiki")]:
        print(f"  {cid.split('-3291')[0]} (removed): old {token(cid, old[cid]['secret'])[1]}")

    print("authorize with registered redirect_uri, no session (400 = rejected):")
    for cid in VARS:
        for ru in old[cid]["redirect_uris"][:1]:
            q = urllib.parse.urlencode({"client_id": cid, "redirect_uri": ru, "response_type": "code",
                                        "scope": "openid", "state": "v", "nonce": "v",
                                        "code_challenge": CHALLENGE,
                                        "code_challenge_method": "S256"})
            st, h, _ = req(LOCAL_ISSUER + "/oidc/authorize?" + q)
            print(f"  {cid}: {st} -> {h.get('Location', h.get('location', ''))[:60]}")


if __name__ == "__main__":
    main()
