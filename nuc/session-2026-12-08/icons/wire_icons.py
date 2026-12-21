"""12-08 batch 3, part 2/4: /home app tiles show the RealVisXL picture for their card (icons/<slug>.webp next to
home.js); the sprite glyph stays as the fallback (no art, or the picture fails to load). Run on the NUC; each edit
checks its anchor once so a changed file stops the script instead of guessing."""
from pathlib import Path
H = Path.home()

def once(p, old, new):
    s = p.read_text(); assert s.count(old) == 1, (p.name, old[:50]); p.write_text(s.replace(old, new))

# 1) home_v2.py: card name -> picture
v2 = H / "learning-src/home_v2.py"
once(v2, 'LINE = {"Garden Library"', '''# 12-08: the RealVisXL picture per card (Jason: "smart icons ... based on what it is"); files in wall/icons/.
ART = {"Library": "library", "Garden Library": "garden", "For each other": "us", "Reader": "reader", "Listen": "listen",
       "Recipes": "recipes", "To-do": "todo", "Money": "money", "Receipts": "receipts", "Warranties": "warranties",
       "Documents": "documents", "PDF tools": "pdf", "Utilities": "utilities", "Code": "code", "Containers": "containers",
       "Android": "android", "Engine Bay": "engine", "Log history": "logs"}
LINE = {"Garden Library"''')
once(v2, '''        ctx = (extra.get("ctx") or {}).get(name)
        if ctx:''', '''        if name in ART:
            card["art"] = f"icons/{ART[name]}.webp"
        ctx = (extra.get("ctx") or {}).get(name)
        if ctx:''')

# 2) home.js: picture in the glyph box, sprite back if it fails
js = H / "nuc-homelab/web/public/wall/home.js"
once(js, r'''    const g = el("span", "glyph"); g.append(icon(c.icon || "dot"));
    const detail = (c.items''', r'''    const g = el("span", "glyph"); g.append(icon(c.icon || "dot"));
    if (typeof c.art === "string" && /^icons\/[a-z-]+\.webp$/.test(c.art)) {   // 12-08: the card's picture; sprite stays if it fails
      const im = new Image(96, 96); im.alt = ""; im.decoding = "async"; im.src = c.art;
      im.onload = () => { g.replaceChildren(im); g.classList.add("art"); };
    }
    const detail = (c.items''')

# 3) home.css: the picture fills the rounded box
css = H / "nuc-homelab/web/public/wall/home.css"
s = css.read_text(); assert "/* 12-08 app art */" not in s
css.write_text(s + '''
/* 12-08 app art: the RealVisXL picture fills the glyph box (same size, so nothing shifts when it loads) */
.app .glyph.art { padding: 0; overflow: hidden; background: #1b2236; border-color: color-mix(in oklab, var(--c) 35%, transparent); }
.app .glyph.art img { width: 100%; height: 100%; object-fit: cover; display: block; }
''')
print("wired: home_v2.py ART, home.js art img, home.css")
