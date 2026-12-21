"""invite_link_hits.py (2026-12-19): was a guest's invite link ever opened? Searches caddy-nuc access logs.

python3 -I invite_link_hits.py "<label>" <since, e.g. 2026-12-17T00:00:00>
Reads the link from ~/nuc-homelab/auth-data/guest-invite-links.json and the code hash from guest-invites.json;
prints time, IP, path (code replaced by <code>), status and browser for every request that carried the code.
Also counts requests to the invite redeem paths in general. The code itself is never printed.
"""
import collections
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import time
import urllib.parse

label, since = sys.argv[1], sys.argv[2]
d = pathlib.Path("/home/user/nuc-homelab/auth-data")
link = next(x for x in json.loads((d / "guest-invite-links.json").read_text()) if x.get("label") == label)["link"]
u = urllib.parse.urlsplit(link)
cands = [p for p in re.split(r"[/?=&#]", u.path + "?" + u.query) if len(p) >= 12]
want = next((x["code_hash"] for x in json.loads((d / "guest-invites.json").read_text())["invites"]
             if x.get("label") == label and not x.get("redeemed")), None)
code = next((c for c in cands if hashlib.sha256(c.encode()).hexdigest() == want), cands[-1] if cands else None)
print("link host:", u.netloc, "| path shape:", re.sub(re.escape(code or "@@"), "<code>", u.path + ("?" + u.query if u.query else "")),
      "| code matches stored hash:", bool(want and code and hashlib.sha256(code.encode()).hexdigest() == want))
out = subprocess.run(["docker", "logs", "--since", since, "caddy-nuc"], capture_output=True, text=True)
lines = (out.stdout + out.stderr).splitlines()
print("caddy lines searched:", len(lines), "| oldest:", lines[0][:60] if lines else "-")
hits, paths = [], collections.Counter()
prefix = "/" + (u.path.strip("/").split("/")[0] if u.path.strip("/") else "")
for ln in lines:
    if not ln.startswith("{"):
        continue
    try:
        j = json.loads(ln)
    except ValueError:
        continue
    r = j.get("request") or {}
    uri = r.get("uri", "")
    if code and code in uri:
        ua = ((r.get("headers") or {}).get("User-Agent") or ["-"])[0]
        hits.append((time.strftime("%m-%d %H:%M:%S", time.localtime(j.get("ts", 0))), r.get("client_ip") or r.get("remote_ip"),
                     r.get("host"), uri.replace(code, "<code>")[:80], j.get("status"), ua[:70]))
    elif r.get("host") == u.netloc and uri.startswith(prefix) and "invite" in uri.lower():
        paths[uri.split("?")[0][:50]] += 1
print("requests carrying this code:", len(hits))
for h in hits:
    print("  ", *h)
print("other invite-path requests on that host (count by path):", paths.most_common(8))
