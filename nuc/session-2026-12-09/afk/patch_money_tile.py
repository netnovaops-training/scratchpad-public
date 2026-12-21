"""12-09 afk: the /home Money tile linked /money, a 404 on purpose since 12-03 (Actual Budget is tailnet-only,
Jason: "only allow me"). Caddy log: Jason's browser hit /money at 01:13 and 01:18 12-09. The tile was also on
Mom's and a guest's pages (a dead 404 for them).
Now: the Money tile is Jason's only (same pattern as the Tickets tile) and opens the tailnet address.
History: a first try changed only the link, which put the address in Mom's and a guest's card files for ~6 min
(Caddy: no one but this PC loaded /home then). Reverted, then this version.
Run on the NUC: python3 patch_money_tile.py ~/learning-src"""
import sys
from pathlib import Path

URL = "https://nuc.tail42aedd.ts.net:8443/"
d = Path(sys.argv[1])
edits = [
    ("home_cards.py", '"Actual Budget: your budget, accounts and spending.", "/money", "#4fc79b"),',
     f'"Actual Budget: your budget, accounts and spending.", "{URL}", "#4fc79b"),'
     '  # 12-09: /money is a 404 on purpose (12-03, tailnet only)'),
    ("home_cards.py", '    if app == "receipts":',
     '    if app == "money":  # 12-09: Actual Budget is tailnet-only and Jason\'s alone since 12-03 ("only allow me")\n'
     '        return (person.get("email") or "").strip().lower() == "user1@example.com"\n'
     '    if app == "receipts":'),
    ("home_v2.py", '"/money": ("http", "http://127.0.0.1:5006/"),', f'"{URL}": ("http", "http://127.0.0.1:5006/"),'),
]
texts = {}
for name, old, new in edits:
    s = texts.get(name) or (d / name).read_text(encoding="utf-8")
    assert s.count(old) == 1, (name, old[:40])
    texts[name] = s.replace(old, new)
for name, s in texts.items():   # write only when every edit matched
    (d / name).write_text(s, encoding="utf-8")
    print("patched", d / name)
