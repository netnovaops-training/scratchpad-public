"""12-09 afk: /home weather card said "weather where you are" twice while it had no forecast
("Weather where you are" sub-line + "Allow location to see the weather where you are.").
The sub-line now shows only next to a forecast. Run on the NUC: python3 patch_wx_where_once.py ~/nuc-homelab/web/public/wall/home.js"""
import sys
from pathlib import Path

p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
old = '''      card.querySelector(".card-h").after(where);'''
new = '''      if (c.now) card.querySelector(".card-h").after(where);   // 12-09: without a forecast the line below says it once'''
assert s.count(old) == 1
p.write_text(s.replace(old, new), encoding="utf-8")
print("patched", p)
