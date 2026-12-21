"""AFK 12-18 (Jason: "Different amounts of petals and pollen"): petals and pollen ease to an amount, not always full.

- Each day draws its own amount (seeded by the date, same on every screen that day): petals 25-100 %, pollen
  spring 35-100 %, summer 20-70 %, none in autumn and winter.
- The amount ebbs and flows over minutes (two slow waves, 55-100 % of the day's amount); pollen drops after rain
  (sky.wet) as the air is washed.
- A live pollen reading can drive it later: st.pollen (data-pollen) "off" / "low" / "medium" / "high" / "very high"
  or a number 0-1. Nothing sets it yet (no US pollen feed without a Google Cloud key).
Run in the folder holding living/living.js.
"""
import sys
P = "living/living.js"
s = open(P, encoding="utf-8").read()
OLD = "      for (const kk in want) lvl[kk] += ((want[kk] ? 1 : 0) - lvl[kk])"
NEW = ("      const amt = { petals: dayAmt(1, .25, 1) * ebb(ts / 1000, 1), pollen: pollenAmt() * ebb(ts / 1000, 2) };\n"
       "      for (const kk in want) lvl[kk] += ((want[kk] ? amt[kk] ?? 1 : 0) - lvl[kk])")
HELP_AT = "    window.gardenMeteor = () => { nextMeteor = 0; };\n"
HELP = HELP_AT + (
    "    // 12-18 Jason \"different amounts of petals and pollen\": a day's amount (date-seeded, the same on every screen\n"
    "    // that day) times a slow ebb over minutes; a pollen reading (st.pollen) wins over the season guess.\n"
    "    const hash = n => { const v = Math.sin(n * 12.9898) * 43758.5453; return v - Math.floor(v); };\n"
    "    const dayAmt = (k, lo, hi) => lo + (hi - lo) * hash(Math.floor((Date.now() - new Date().getTimezoneOffset() * 6e4) / 864e5) * 7 + k);\n"
    "    const ebb = (t, k) => .775 + .225 * Math.sin(t / 97 + k * 2.1) * Math.sin(t / 233 + k);\n"
    "    const POLLEN = { off: 0, none: 0, low: .25, medium: .55, moderate: .55, high: 1, \"very high\": 1 };\n"
    "    function pollenAmt() {\n"
    "      const p = st.pollen, wet = L.sky ? Math.min(1, L.sky.wet || 0) : 0;\n"
    "      const base = p ? (p in POLLEN ? POLLEN[p] : Math.max(0, Math.min(1, parseFloat(p) || 0)))\n"
    "        : st.season === \"spring\" ? dayAmt(2, .35, 1) : st.season === \"summer\" ? dayAmt(2, .2, .7) : 0;\n"
    "      return base * (1 - .7 * wet);\n"
    "    }\n")
POLL_OLD = "pollen: st.pollen ? st.pollen === \"high\" && !"
POLL_NEW = "pollen: st.pollen ? pollenAmt() > 0 && !"
for old, new in ((OLD, NEW), (HELP_AT, HELP), (POLL_OLD, POLL_NEW)):
    if s.count(old) != 1:
        sys.exit(f"pattern count {s.count(old)}: {old[:50]}")
    s = s.replace(old, new)
open(P, "w", encoding="utf-8").write(s)
print("ok")
