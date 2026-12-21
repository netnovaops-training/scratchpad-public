"""12-08 batch 4b (Jason: "putting the mood right on there in the cards as words"): a small mood pill after the
status line on each /home app tile. Run on the NUC; anchors checked once."""
from pathlib import Path
W = Path.home() / "nuc-homelab/web/public/wall"


def once(p, old, new):
    s = p.read_text(); assert s.count(old) == 1, (p.name, old[:60]); p.write_text(s.replace(old, new))


once(W / "home.js",
     'const s = el("span", "s"); s.append(dot(c.status), el("span", null, detail));',
     'const s = el("span", "s"); s.append(dot(c.status), el("span", null, detail));\n'
     '    const MOODW = { calm: "Calm", action: "Action", drama: "Drama", celebration: "Celebrating", busy: "Busy", frantic: "Frantic" };\n'
     '    if (MOODW[c.mood]) { const m = el("span", "mood", MOODW[c.mood]); m.dataset.m = c.mood; s.append(m); }   // 12-08: the mood in words')
css = W / "home.css"
s = css.read_text(); assert "/* 12-08 mood words */" not in s
css.write_text(s + """
/* 12-08 mood words: a small pill after the status, coloured like the mood picture (text mixed with ink: readable) */
.app .s .mood { --m: var(--ink-2); flex: none; padding: 0 .5rem; border-radius: 999px; font-size: .75rem; font-weight: 600;
  line-height: 1.5rem; color: color-mix(in oklab, var(--m) 60%, var(--ink)); background: color-mix(in oklab, var(--m) 16%, transparent); }
.app .s .mood[data-m=calm] { --m: #3d8bff; } .app .s .mood[data-m=action] { --m: #22b8e0; }
.app .s .mood[data-m=drama] { --m: #e8455b; } .app .s .mood[data-m=celebration] { --m: #d4a11e; }
.app .s .mood[data-m=busy] { --m: #f08a2c; } .app .s .mood[data-m=frantic] { --m: #ff3b4e; }
""")
print("mood words wired")

# applied by hand after this script on 12-08 (phone: the pill drops below, the status stays on one line):
# .app .s { flex-wrap: wrap; row-gap: 4px; } .app .s > span:not(.mood):not(.dot) { white-space: nowrap; }
