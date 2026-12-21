"""AFK 12-18 hurricane rain: each streak follows the drop's own path (sideways in a gale), length capped.
Run in the folder holding living/living.js (keeps its line endings)."""
import sys
p = "living/living.js"
s = open(p, encoding="utf-8", newline="").read()
PAIRS = [
    ("ctx.moveTo(d.x * W, d.y * H); ctx.lineTo((d.x - sl * (1.5 - .9 * gale)) * W, d.y * H - 20 * k * d.s * (1 + .2 * gale));",
     "const vx = sl * W, vy = .026 * d.s * sp * H, ln = 20 * k * d.s * (1 + .5 * gale) / Math.hypot(vx, vy);   // streak along the drop's own path\n"
     "          ctx.moveTo(d.x * W, d.y * H); ctx.lineTo(d.x * W - vx * ln, d.y * H - vy * ln);"),
    ("ctx.strokeStyle = `rgba(215,225,240,${(.55 - .2 * gale) * Math.min(1, rn * 1.4)})`; ctx.lineWidth = (1.5 - .3 * gale) * k;",
     "ctx.strokeStyle = `rgba(215,225,240,${(.55 - .12 * gale) * Math.min(1, rn * 1.4)})`; ctx.lineWidth = (1.5 - .2 * gale) * k;"),
]
for a, b in PAIRS:
    if s.count(a) != 1:
        sys.exit("count " + str(s.count(a)) + ": " + a[:50])
    s = s.replace(a, b)
open(p, "w", encoding="utf-8", newline="").write(s)
print("ok")
