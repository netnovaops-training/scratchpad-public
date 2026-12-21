#!/usr/bin/env python3
"""2026-12-13 Vegas page (tour.example.com/vegas) fixes, Jason's phone screenshot:
1. Price row showed $ 0 / $$ 0 / $$$ 0 and "being added a few places a day" -- false: no place has a price yet
   (places_enrich.py needs a Google Places key and is not scheduled). Row now hides until any place has a price.
2. Every card said "Price and rating: coming soon" -- dropped; the line shows only when there is data.
3. "Include chains 1421" next to "1490 places (no chains)" read as a smaller total. Now "Also show chains +1421".
4. Cuisine list "Thai, mexican, american" -> each item capitalized.
Edits the file in place (same inode); backup index.html.bak-20261213 beside it. Fails loudly if a target is missing.
"""
import shutil, sys
from pathlib import Path

p = Path.home() / "nuc-homelab/web/public/tour/vegas/index.html"
s = p.read_text()
shutil.copy2(p, p.with_name("index.html.bak-20261213"))
R = [
    ('<fieldset class="foodonly"><legend>Price</legend><div class="pills three" id="e-price"></div><p class="hint">Prices and star ratings are being added a few places a day.</p></fieldset>',
     '<fieldset class="foodonly" id="e-pricebox"><legend>Price</legend><div class="pills three" id="e-price"></div><p class="hint">Not every place has a price yet.</p></fieldset>'),
    ('  for (const f of document.querySelectorAll("#eat ~ .foodonly")) f.hidden = es.kind !== "food";\n',
     '  for (const f of document.querySelectorAll("#eat ~ .foodonly")) f.hidden = es.kind !== "food";\n'
     '  $("e-pricebox").hidden = es.kind !== "food" || !PL.some(q => q.p);\n'),
    ('pill("chains", "Include chains", es.chains, pc.filter(q => q.chain).length)',
     'pill("chains", "Also show chains", es.chains, "+" + pc.filter(q => q.chain).length)'),
    ('${esc(food[0].toUpperCase() + food.slice(1))}',
     '${esc(food.split(", ").map(w => w[0].toUpperCase() + w.slice(1)).join(", "))}'),
    ('${KNAME[q.k] ? "" : `<div class="src">${q.p || q.r ? esc(stars.trim()) : "Price and rating: coming soon"}</div>`}',
     '${KNAME[q.k] || !(q.p || q.r) ? "" : `<div class="src">${esc(stars.trim())}</div>`}'),
]
for a, b in R:
    if s.count(a) != 1:
        sys.exit(f"target not found exactly once: {a[:60]}")
    s = s.replace(a, b)
with open(p, "r+") as f:
    f.write(s); f.truncate()
print("vegas page patched:", len(R), "edits")
