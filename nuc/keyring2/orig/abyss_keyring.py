"""abyss_keyring.py - Novashare keyring for Abyss albums (2026-11-24). New routes only; patched into intake like devices.py.

WHY: an Abyss album key (K_album) is wrapped to each of Jason's Novashare devices (Step 1 keys: X25519 + ML-KEM-768,
private halves NON-extractable in this origin's IndexedDB "novashare-devices"). Only a page on THIS origin can use
those private keys, so Abyss (another origin) opens this page as a popup and asks it by postMessage:
  {type:"keyring-wrap",   id:"abyss-album/<aid>", key:<32 bytes>}  -> {type:"keyring-wrapped", id, wraps:[...]}
  {type:"keyring-unwrap", jobs:[{id, wraps}]}                       -> {type:"keyring-keys", keys:[{id, key|null}]}
  errors                                                            -> {type:"keyring-error", why}
The page first says {type:"keyring-ready", device:{id,label}|null, devices:<trusted count>}.

RULES (soundcheck cryptographic-failures / broken-access-control, 2026-11-24)
  * Messages are taken ONLY from the Abyss origin (INTAKE_ABYSS_ORIGIN, exact match) AND only from window.opener,
    and answered only to that origin. Every request waits for a click on "Allow" (Jason sees what Abyss asks).
  * Only ids of the form abyss-album/<22 chars> are wrapped or unwrapped, so Abyss can never use this page to open
    a Novashare relay transfer key (relay wraps use the transfer id in the same wrap context).
  * Wrap format = relay.py's "novashare/wrap/v1" (wrapFor in relay_js.py, unchanged): eph X25519 + the sending
    device's static X25519 + ML-KEM-768, HKDF-SHA256 (salt 32 zero bytes, info = ctx), AES-256-GCM with AAD = ctx.
    Each wrap also names its sender_id (the device that made it), needed to open it.
  * Devices are trusted as relay.js trusts them: every fingerprint recomputed from the raw keys and equal to the
    server's AND to what this browser pinned on the Devices page (TOFU). Unpinned devices are skipped (the page
    says which), so a server that slips in a key does not get the album key.
  * The page holds the album key only while it wraps or after it unwraps, then zeroes its copy.

ROUTES (signed-in, devices.guard like /devices; the whole Novashare site is behind Caddy forward_auth already)
  GET /keyring                      the page (strict CSP, Trusted Types, COOP unsafe-none so Abyss keeps its handle)
  GET /keyring/static/keyring.js    its script (SRI in the page)
"""
from __future__ import annotations

import html
import os
import re

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, Response

import devices
import abyss_keyring_js as keyring_js

router = APIRouter()

_ORIGIN = os.environ.get("INTAKE_ABYSS_ORIGIN", "https://abyss.home.example.net").strip().rstrip("/")
ABYSS_ORIGIN = _ORIGIN if re.match(r"^https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?$", _ORIGIN) else ""
_JS_BYTES = keyring_js.JS.encode()
# Same strict headers as the Devices page, except COOP: the opener (Abyss /album/, COOP same-origin-allow-popups)
# must keep this window's handle to read the answer, which "same-origin" here would cut.
PAGE_HEADERS = dict(devices.PAGE_HEADERS, **{"Cross-Origin-Opener-Policy": "unsafe-none"})


def _page(name: str) -> str:
    t = html.escape(devices.themes.current().get("name", "Novashare"))
    v = devices.vendor_noble_pq
    return f"""<!doctype html><html lang=en><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1"><meta name=robots content="noindex,nofollow">
<meta name=referrer content=no-referrer><meta name=abyss-origin content="{html.escape(ABYSS_ORIGIN)}">
<title>Keyring - {t}</title>
<link rel=stylesheet href="/devices/static/devices.css" integrity="{devices._sri(devices.CSS)}">
<script type=module src="/devices/static/{v.NAME}" integrity="{v.SRI}"></script>
<script type=module src="/keyring/static/keyring.js" integrity="{devices._sri(_JS_BYTES)}"></script>
</head><body><main>
<h1>Keyring</h1>
<p class=dim>{t} for {html.escape(name)}. Abyss asks this device to lock or open album keys. The keys of this
device never leave it.</p>
<p id=support class=dim role=status>Checking this device...</p>
<div id=ask class=card hidden><p id=askText></p>
<div class=row><button id=allow type=button>Allow</button><button id=deny type=button class=quiet>Don't allow</button></div></div>
<div id=alerts role=alert></div>
<ul id=skipped class=plain></ul>
</main></body></html>"""


@router.get("/keyring", response_class=HTMLResponse)
async def keyring_page(request: Request):
    try:
        person = devices.guard(request, api=False)
    except devices.Refuse as e:
        return HTMLResponse(f"<!doctype html><title>Keyring</title><p>{e.words}</p>", status_code=e.status,
                            headers=PAGE_HEADERS)
    if not ABYSS_ORIGIN:
        return HTMLResponse("<!doctype html><title>Keyring</title><p>The keyring is not set up.</p>",
                            status_code=503, headers=PAGE_HEADERS)
    return HTMLResponse(_page(devices.portal.NAMES.get(person, person.title())), headers=PAGE_HEADERS)


@router.get("/keyring/static/{name}")
async def keyring_static(name: str, request: Request):
    try:
        devices.guard(request, api=False)
    except devices.Refuse as e:
        return Response(e.code, status_code=e.status, media_type="text/plain")
    if name == "keyring.js":
        return Response(_JS_BYTES, media_type="text/javascript",
                        headers={"Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff"})
    return Response("not found", status_code=404, media_type="text/plain")
