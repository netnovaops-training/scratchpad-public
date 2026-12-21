#!/usr/bin/env python3
"""move_step2.py -- app settings off zapto.org / duckdns.org (T1088 code move, step 2, 2026-11-29).

NUC only (the Pi's n8n and secrets page are left for their own step: an n8n webhook base change can break callers
registered elsewhere, and the secrets page's passkey RP ID change needs Jason to re-enrol his step-up passkey).
  * auth.nuc.env: LITELLM_URL -> https://llm.example.com (reqwest passes Cloudflare: 401 from LiteLLM, tested),
    HERMES_URL -> https://example.com/kitchen. ZEE_URL left: casey.home.example.net has no Caddy site, so
    it was already dead; which Casey address the auth service should call is a question for Jason.
  * docker-compose.yml OIDC_CLIENTS: drop each old-name redirect URI that has a .com twin (stirling, tandoor, kavita,
    homebox, jellyfin, audiobookshelf). cutthefluff keeps its zapto URI until the new APK ships (T1089).
  * paperless.env: PAPERLESS_URL -> https://example.com (served at /paperless, PAPERLESS_FORCE_SCRIPT_NAME).
  * scratchpad/docker-compose.yml: SCRATCHPAD_PUBLIC_URL -> https://example.com/scratchpad.
The tickets container is not in any compose file (started by hand; T-item already open): left as is.
Every replace is checked; the caller backs up first.
"""
from pathlib import Path

N = Path.home() / "nuc-homelab"


def patch(p, pairs):
    s = p.read_text()
    for a, b in pairs:
        assert s.count(a) == 1, (str(p), a[:70])
        s = s.replace(a, b)
    p.write_text(s)
    print("patched", p)


patch(N / "auth.nuc.env", [("LITELLM_URL=https://llm.home.example.net", "LITELLM_URL=https://llm.example.com"),
                           ("HERMES_URL=https://example.org/kitchen", "HERMES_URL=https://example.com/kitchen")])
patch(N / "docker-compose.yml", [
    ('"redirect_uris":["https://example.org/pdf/login/oauth2/code/household","https://example.com/pdf/login/oauth2/code/household"]',
     '"redirect_uris":["https://example.com/pdf/login/oauth2/code/household"]'),
    ('"redirect_uris":["https://tandoor.home.example.net/accounts/oidc/household/login/callback/","https://tandoor.example.com/accounts/oidc/household/login/callback/"]',
     '"redirect_uris":["https://tandoor.example.com/accounts/oidc/household/login/callback/"]'),
    ('"redirect_uris":["https://example.org/read/signin-oidc","https://example.com/read/signin-oidc"]',
     '"redirect_uris":["https://example.com/read/signin-oidc"]'),
    ('"redirect_uris":["https://homebox.home.example.net/api/v1/users/login/oidc/callback","https://homebox.example.com/api/v1/users/login/oidc/callback"]',
     '"redirect_uris":["https://homebox.example.com/api/v1/users/login/oidc/callback"]'),
    ('"redirect_uris":["https://media.home.example.net/sso/OID/redirect/household","https://media.example.com/sso/OID/redirect/household"]',
     '"redirect_uris":["https://media.example.com/sso/OID/redirect/household"]'),
    ('"redirect_uris":["https://example.org/audiobookshelf/auth/openid/callback","https://example.com/audiobookshelf/auth/openid/callback","audiobookshelf://oauth"]',
     '"redirect_uris":["https://example.com/audiobookshelf/auth/openid/callback","audiobookshelf://oauth"]'),
])
patch(N / "paperless.env", [("PAPERLESS_URL=https://example.org", "PAPERLESS_URL=https://example.com")])
patch(N / "scratchpad/docker-compose.yml", [("SCRATCHPAD_PUBLIC_URL=https://example.org/scratchpad",
                                              "SCRATCHPAD_PUBLIC_URL=https://example.com/scratchpad")])
