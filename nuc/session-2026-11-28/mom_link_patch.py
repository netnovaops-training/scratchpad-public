#!/usr/bin/env python3
"""mom_link_patch.py - 2026-11-28: Mom's Friday letter links her no-sign-in page (/m/<MOM_LINK>/).

Jason: "No sign in she never set it up". Patches ~/learning-src/weekly_family.py in place (backup made by caller).
"""
from pathlib import Path

p = Path.home() / "learning-src" / "weekly_family.py"
s = p.read_text()
old = ' "mom": {"name": "Mom", "link": f"{SITE}/mom", '
assert s.count(old) == 1, s.count(old)
s = s.replace(old, ' "mom": {"name": "Mom", "link": _mom_link(), ')
anchor = "P = {\n"
helper = '''def _mom_link() -> str:
    """Mom's no-sign-in link (2026-11-28, Jason: "No sign in she never set it up"). The secret part is MOM_LINK in
    ~/nuc-homelab/web/caddy.nuc.env (git-ignored, Caddy route /m/<it>/); falls back to the signed-in /mom page."""
    try:
        for line in (HOME / "nuc-homelab" / "web" / "caddy.nuc.env").read_text().splitlines():
            if line.startswith("MOM_LINK=") and len(line) > 20:
                return "https://example.com/m/" + line.split("=", 1)[1].strip() + "/"
    except OSError:
        pass
    return f"{SITE}/mom"


'''
assert s.count(anchor) == 1
s = s.replace(anchor, helper + anchor)
p.write_text(s)
print("patched")
