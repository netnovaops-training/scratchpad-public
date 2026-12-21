#!/usr/bin/env python3
"""caddy_local.py IN OUT - point the NUC Caddy at loopback app ports and add PC-only tailnet doors (T1115, 2026-11-30).

1. Every `192.168.1.86:{8000,8087,8100,8096}` upstream becomes `127.0.0.1:<same port>` (apps leave the LAN).
2. Two tailnet listeners for the PC's containers that used the LAN ports directly (casey -> paperless,
   auth + voice-narrate -> find). Bound to 100.64.0.10, only the PC (100.64.0.13) gets through, everyone else 403.
   Catch-all site (`http://:PORT`) on purpose: a host-named site gives an empty 200 to other hosts
   (memory forward-auth-catchall-host). Host header kept as before so the apps see the same request.
Writes OUT; the caller validates with caddy_apply.sh. Refuses if the doors already exist or the count is not 10.
OUTCOME: see T1115 Review in TODO-ALL.md.
"""
import re
import sys

src, dst = sys.argv[1], sys.argv[2]
text = open(src, encoding="utf-8").read()
if "http://:8551" in text:
    sys.exit("8551 door already there; nothing written")
text, n = re.subn(r"192\.168\.86\.86:(8000|8087|8100|8096)\b", r"127.0.0.1:\1", text)
if n != 10:
    sys.exit(f"replaced {n}, expected 10; nothing written")

DOOR = """
# T1115 (2026-11-30): PC-only tailnet doors. The apps left the LAN; the PC containers that called them directly
# (casey -> paperless; auth, voice-narrate -> find) now come here over Tailscale. Everyone else: 403.
http://:{port} {{
\tbind 100.64.0.10
\t@pc remote_ip 100.92.184.4/32
\thandle @pc {{
\t\treverse_proxy 127.0.0.1:{up} {{
\t\t\theader_up Host 192.168.1.86:{up}
\t\t}}
\t}}
\thandle {{
\t\trespond 403
\t}}
}}
"""
text = text.rstrip("\n") + "\n" + DOOR.format(port=8551, up=8087) + DOOR.format(port=8552, up=8000)
open(dst, "w", encoding="utf-8").write(text)
print(f"replaced {n}; doors 8551 (find) 8552 (paperless) added")
