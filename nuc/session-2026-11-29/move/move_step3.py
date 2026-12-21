#!/usr/bin/env python3
"""move_step3.py -- public pages and their generators off example.org / *.home.example.net
(T1088 code move, step 3, 2026-11-29). Host swap only, paths kept:
  example.org -> example.com ; <name>.home.example.net -> <name>.example.com
Files: the app/game update feeds and pages (apps/, game/, landing/, .keep), the wall page + space scene (DJ link),
the generators of the wall cards (home_cards.py, home_v2.py) and the owner portfolio (render_completed.py), and the
note sources that notes_sync.py publishes (Casey's and Mom's docs). Generated copies refresh on their own crons.
Left on purpose: code/ (published source snapshots), learning*/credits (credit link to www.example.net, the
service itself), MessageJay pages (retired; messagejay.example.net is a different, retired product), APK/IPA
binaries (need rebuilds: T1089, Sprout Pals). The caller backs up every file first (tar in ~/archive/).
"""
import re
from pathlib import Path

H = Path.home()
PUB = H / "nuc-homelab/web/public"
FILES = [PUB / p for p in ("apps/version.json", "apps/ios.json", "apps/altstore.json", "apps/index.html",
                           "game/version.json", "game/apps.json", "game/sidestore.json", "landing/index.html", ".keep",
                           "wall/index.html", "wall/scenes/space/home.js")] + [
    H / "learning-src/home_cards.py", H / "learning-src/home_v2.py", H / "render_completed.py",
    H / "documents/casey/docs/91-connection-details.json", H / "documents/casey/docs/03-set-up-chatgpt.md",
    H / "documents/mom/docs/mom-guide.md"]
SUB = re.compile(r"\b([a-z0-9-]+)\.example\.duckdns\.org")

total = 0
for f in FILES:
    s = f.read_text(encoding="utf-8")
    n = s.count("example.org") + len(SUB.findall(s))
    s = s.replace("example.org", "example.com")
    s = SUB.sub(r"\1.example.com", s)
    f.write_text(s, encoding="utf-8")
    total += n
    print(f"{n:3d} {f}")
print("replaced", total)
