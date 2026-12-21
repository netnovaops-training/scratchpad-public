#!/usr/bin/env python3
"""verify_app_redirects.py - each NUC app's login start sends the right client_id + redirect_uri.

Apps are hit directly on the docker network (the SSO gate would answer 303 first), with the
Host / X-Forwarded-* headers Caddy would send, so the redirect_uri they build is the public one.
No secrets involved. Run on the NUC: python3 verify_app_redirects.py  (2026-11-24)
"""
import http.client
import json
import subprocess
import urllib.parse as u


def ip(c):
    return subprocess.run(["docker", "inspect", c, "--format",
                           "{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}"],
                          capture_output=True, text=True).stdout.split()[0]


def show(name, status, url):
    p = u.urlparse(url)
    q = u.parse_qs(p.query)
    print(f"{name}: {status} {p.netloc}{p.path} client_id={','.join(q.get('client_id', []))} "
          f"redirect_uri={','.join(q.get('redirect_uri', []))}")


def get(name, cont, port, path, host, method="GET", body=None):
    c = http.client.HTTPConnection(ip(cont), port, timeout=20)
    h = {"Host": host, "X-Forwarded-Proto": "https", "X-Forwarded-Host": host,
         "X-Forwarded-Port": "443", "X-Forwarded-For": "192.168.1.10"}
    if body:
        h["Content-Type"] = "application/json"
    c.request(method, path, body=body, headers=h)
    r = c.getresponse()
    data = r.read()
    if body:
        d = json.loads(data)
        show(name, d.get("status"), (d.get("data") or {}).get("returnUrl", ""))
    else:
        show(name, r.status, r.getheader("Location") or "")


get("homebox", "homebox", 7745, "/api/v1/users/login/oidc", "homebox.home.example.net")
get("stirling-pdf", "nuc-homelab-stirling-pdf-1", 8080, "/pdf/oauth2/authorization/household", "example.org")
get("jellyfin", "jellyfin", 8096, "/sso/OID/start/household", "media.home.example.net")
get("kavita", "kavita", 5000, "/oidc/login", "example.org")
get("actual", "actual", 5006, "/account/login", "money.home.example.net", "POST",
    json.dumps({"loginMethod": "openid", "returnUrl": "https://money.home.example.net"}))
