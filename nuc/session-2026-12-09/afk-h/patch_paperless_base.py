"""AFK h 2026-12-09: paperless_load.py's default Paperless address -> http://localhost:8000/paperless.

Evidence: since T1115 (2026-11-30..12-01) Paperless answers only on loopback; the old default
http://192.168.1.86:8000 no longer connects (curl: 000). Every cron caller sets PAPERLESS_BASE, but
receipts_api.py (the /receipts page, started by receipts_api_ensure.sh with no PAPERLESS_BASE) and
receipts_homebox.py import paperless_load and use the default, so a receipt upload cannot reach Paperless.
load_all.sh (restored 12-09) also had to export the address by hand.

Run on the NUC:  python3 patch_paperless_base.py [path]   (backup <file>.bak-base-20261209 when patching ~)
After applying: restart the receipts page so it re-imports (pkill -f /home/user/learning-src/receipts_api.py;
receipts_api_ensure.sh starts it again within 5 minutes).
"""
import shutil
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1 else Path.home() / "paperless_load.py")
s = p.read_text()
old = 'BASE = os.environ.get("PAPERLESS_BASE", "http://192.168.1.86:8000")'
new = ('# 12-09: was http://192.168.1.86:8000, dead since T1115 (Paperless loopback only); the /receipts page\n'
       '# imports this module without PAPERLESS_BASE set, so its uploads failed from 11-30.\n'
       'BASE = os.environ.get("PAPERLESS_BASE", "http://localhost:8000/paperless")')
assert s.count(old) == 1, "BASE line not found"
if p.resolve() == (Path.home() / "paperless_load.py").resolve():
    shutil.copy2(p, p.with_name(p.name + ".bak-base-20261209"))
p.write_text(s.replace(old, new))
print("patched", p)
