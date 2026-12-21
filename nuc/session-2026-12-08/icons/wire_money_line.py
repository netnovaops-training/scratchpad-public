r"""wire_money_line.py - add the Money card line to ~/learning-src/home_v2.py (2026-12-08, batch 5b).

Jason: "Add money too". Counts only, never amounts (cards are shared with family).
Reads ~/learning-src/state/money_today.json written by ~/bin/money-line (cron, every 30 min).
Line: "Today: N · 7 days: M transactions". Stale file (other day or older than 3 h) = no line.
Run on the NUC: python3 wire_money_line.py  (backs up home_v2.py first; anchor checked once).
"""
from pathlib import Path
import shutil

P = Path.home() / "learning-src/home_v2.py"
src = P.read_text()
if "def line_money" in src:
    raise SystemExit("already wired")

FUNC = r'''

def line_money():
    # 12-08 batch 5b: Jason "Add money too". COUNTS ONLY: cards are shared with family, so no amounts or payees.
    # ~/bin/money-line (cron */30) writes state/money_today.json from Actual Budget.
    f = Path.home() / "learning-src/state/money_today.json"
    d = json.loads(f.read_text())
    if d.get("day") != time.strftime("%Y-%m-%d") or time.time() - d.get("at", 0) > 3 * 3600:
        return None   # stale: say nothing rather than an old number
    return f"Today: {int(d['count'])} · 7 days: {int(d.get('week', 0))} transactions"
'''

OLD = '("Warranties", "line-warranties", 1800, line_warranties), ("Abyss", "line-abyss", 300, line_abyss)]'
NEW = ('("Warranties", "line-warranties", 1800, line_warranties), ("Abyss", "line-abyss", 300, line_abyss),\n'
       '              ("Money", "line-money", 120, line_money)]')
assert src.count(OLD) == 1, "CARD_LINES anchor not found once"
src = src.replace(OLD, NEW)
anchor = "\n\nCARD_LINES = ["
assert src.count(anchor) == 1
src = src.replace(anchor, FUNC + anchor)
for mod in ("import time", "import json"):
    assert mod in src or f"{mod}," in src or mod.replace("import ", "import ") in src, mod
shutil.copy2(P, Path.home() / "backups/moods-20261208/home_v2.py.before-money")
P.write_text(src)
print("wired")
