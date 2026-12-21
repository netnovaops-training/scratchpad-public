"""ai_art_tags.py - tags for every file on the /ai-art/ page (Jason 12-17: "sort by project, media, idea, type, theme,
size ... or just separate into tags and filter"). Files stay where they are (no moves); the page gets filter buttons.
tags(folder, path) -> {"project", "media", "idea", "theme", "size"}; filter_bar(items) and FILTER_JS build the UI.
Pixel size is read from the PNG / WebP / JPEG header (the NUC has no PIL); size classes: small < 400 px wide,
medium < 1200, large.
Outcome: written 2026-12-17; tested by test_ai_art_tags.py.
"""
import html
import re
import struct

FOLDERS = {  # folder -> (project, media)
    "pc-cards": ("PC card art", "card"), "pc-cards2": ("PC card art", "card"), "pc-bg": ("PC card art", "background"),
    "pc-sheets": ("PC card art", "sheet"), "renders": ("Reports", "render"), "cards": ("Tickets", "card"),
    "home-icons": ("Home", "icon"), "garden-icons": ("Garden", "icon"), "garden-scene": ("Garden", "scene"),
    "garden-sky": ("Garden", "sky"), "garden-sprite": ("Garden", "sprite"), "garden-sprites": ("Garden", "sprite"),
    "garden-xmas": ("Garden", "banner"), "garden-flower": ("Garden", "photo"), "garden-sheets": ("Garden", "sheet"),
    "garden-video": ("Garden", "video"), "garden-live": ("Garden", "video"), "screensaver": ("Screensaver", "background"),
    "workouts": ("Fitness", "card"), "kitchen-steps": ("Kitchen", "drawing"), "kitchen-foods": ("Kitchen", "drawing"),
    "audio": ("Garden", "audio"), "garden-scene-failed": ("Garden", "scene"),
}
FAILED = {"garden-scene-failed"}   # 12-17: fish-eye scenes, status "failure" (bottom of the page, out of rotation)
IDEAS = [("campfire", "fire"), ("chiminea", "fire"), ("fire", "fire"), ("lantern", "light"), ("light", "light"),
         ("torch", "light"), ("tree", "tree"), ("bed-", "flower bed"), ("flower", "flower"), ("plant", "plant"),
         ("pot-", "plant"), ("bush", "plant"), ("dog", "animal"), ("cat", "animal"), ("deer", "animal"),
         ("rabbit", "animal"), ("squirrel", "animal"), ("flamingo", "animal"), ("crane", "animal"),
         ("frog", "critter"), ("bee", "critter"), ("moth", "critter"), ("fly", "critter"), ("bug", "critter"),
         ("beetle", "critter"), ("person", "people"), ("neighbor", "people"), ("bike", "toy / ride"),
         ("bicycle", "toy / ride"), ("ball", "toy / ride"), ("playground", "toy / ride"), ("mower", "tool"),
         ("shovel", "tool"), ("hose", "tool"), ("tools", "tool"), ("wheelbarrow", "tool"), ("watering", "tool"),
         ("bench", "seat"), ("chair", "seat"), ("hammock", "seat"), ("patio", "seat"), ("pond", "water"),
         ("birdbath", "water"), ("basin", "water"), ("bridge", "building"), ("shed", "building"),
         ("greenhouse", "building"), ("minka", "building"), ("pagoda", "building"), ("house", "building"),
         ("fence", "building"), ("snow", "winter"), ("gnome", "ornament"), ("gazing", "ornament"),
         ("sky", "sky"), ("rain", "weather"), ("wind", "weather"), ("night", "night"), ("bbc", "sound effect")]
CRITTER_DIR = {"critters"}


def idea(name, media):
    """What the picture shows, from its file name (first matching word), else its media."""
    n = name.lower()
    for k, v in IDEAS:
        if k in n:
            return v
    return media


def theme(name, folder):
    """garden / japan / christmas-winter / farm / ticket moods / plain, from the name and folder."""
    n = name.lower()
    if folder == "garden-xmas" or "xmas" in n or "christmas" in n:
        return "christmas"
    if "winter" in n or "snow" in n:
        return "winter"
    if n.startswith("jp-") or "japan" in n:
        return "japan"
    if folder == "garden-live" or "farm" in n:
        return "farm"
    for s in ("spring", "summer", "autumn"):
        if s in n:
            return s
    return "garden" if folder.startswith(("garden", "audio")) else "none"


def pixels(path):
    """(width, height) from a PNG, WebP or JPEG header; None when unknown."""
    try:
        with open(path, "rb") as f:
            b = f.read(64 * 1024)
    except OSError:
        return None
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", b[16:24])
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        k = b[12:16]
        if k == b"VP8X":
            return 1 + int.from_bytes(b[24:27], "little"), 1 + int.from_bytes(b[27:30], "little")
        if k == b"VP8L":
            v = int.from_bytes(b[21:25], "little")
            return (v & 0x3FFF) + 1, ((v >> 14) & 0x3FFF) + 1
        if k == b"VP8 ":
            w, h = struct.unpack("<HH", b[26:30])
            return w & 0x3FFF, h & 0x3FFF
    if b[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(b):
            if b[i] != 0xFF:
                return None
            m, ln = b[i + 1], struct.unpack(">H", b[i + 2:i + 4])[0]
            if m in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack(">HH", b[i + 5:i + 9])
                return w, h
            i += 2 + ln
    return None


def tags(folder, path):
    """All five tags for one file in WEB/<folder>."""
    project, media = FOLDERS.get(folder, ("Other", "picture"))
    if folder in CRITTER_DIR:
        media = "sprite"
    px = pixels(path) if media not in ("video", "audio") else None
    w = px[0] if px else 0
    size = "small" if 0 < w < 400 else "medium" if 0 < w < 1200 else "large" if w else "n/a"
    return {"project": project, "media": media, "idea": idea(path.stem, media), "theme": theme(path.stem, folder),
            "size": size, "status": "failure" if folder in FAILED else "ok"}


def data_attrs(t):
    """The data-* attributes a page item carries for the filter."""
    return " ".join(f'data-{k}="{html.escape(v)}"' for k, v in t.items())


OPEN = ("project", "media")   # rows shown open at first; the others start folded (Jason 12-17: collapse / expand)
SHOW = 10                      # bubbles shown before "+N more"


def filter_bar(all_tags):
    """Tag bubbles: one foldable row per tag kind, values A-Z (case-insensitive) with live counts; "All" first,
    rows longer than SHOW bubbles end in a "+N more" bubble (12-17)."""
    rows = []
    for k in ("project", "media", "idea", "theme", "size", "status"):
        vals = {}
        for t in all_tags:
            vals[t[k]] = vals.get(t[k], 0) + 1
        ordered = sorted(vals.items(), key=lambda kv: kv[0].lower())
        btn = "".join(f'<button type="button" data-k="{k}" data-v="{html.escape(v)}" aria-pressed="false"'
                      f'{" data-extra" if i >= SHOW else ""}>{html.escape(v)} <small>{n}</small></button>'
                      for i, (v, n) in enumerate(ordered))
        more = (f'<button type="button" class="more" aria-expanded="false">+{len(ordered) - SHOW} more</button>'
                if len(ordered) > SHOW else "")
        rows.append(f'<details class="frow"{" open" if k in OPEN else ""}><summary>{k.capitalize()}: <b data-cur="{k}">All</b>'
                    f'</summary><div class="bubbles" role="group" aria-label="{k}">'
                    f'<button type="button" data-k="{k}" data-v="" aria-pressed="true">All</button>{btn}{more}</div></details>')
    return (f'<div class="filters">{"".join(rows)}<p class="fcount" aria-live="polite"></p>'
            f'<p class="sets-ctl"><button type="button" data-all="open">Expand all sets</button>'
            f'<button type="button" data-all="close">Collapse all sets</button></p></div>')


FILTER_CSS = """.filters{margin:0 0 20px;display:grid;gap:6px}.frow{border:1px solid var(--line);border-radius:14px;
background:var(--card);padding:6px 10px}.frow summary{cursor:pointer;min-height:32px;display:flex;align-items:center;gap:6px;
color:var(--dim);font-size:.9rem}.frow summary b{color:var(--ink)}.bubbles{display:flex;flex-wrap:wrap;gap:6px;padding:6px 0 2px}
.bubbles button,.sets-ctl button{font:inherit;font-size:.85rem;min-height:36px;padding:0 12px;border:1px solid var(--line);
border-radius:999px;background:var(--bg);color:var(--ink);cursor:pointer}.bubbles button[aria-pressed=true]{background:#2d6a4f;
border-color:#52b788;color:#fff}.bubbles button.zero{opacity:.4}.bubbles small{opacity:.7}.bubbles .more{border-style:dashed}
.bubbles:not(.wide) [data-extra]{display:none}.fcount{margin:4px 0 0;color:var(--dim);font-size:.85rem}
.sets-ctl{display:flex;gap:6px;margin:0}section>details>summary{cursor:pointer;list-style:none;display:flex;align-items:center;gap:8px}
section>details>summary::before{content:"\\25B8";transition:transform .2s}section>details[open]>summary::before{transform:rotate(90deg)}
section>details>summary::-webkit-details-marker{display:none}[hidden]{display:none!important}"""

FILTER_JS = """<script>(()=>{const pick={};const items=[...document.querySelectorAll("li[data-project]")];
const ok=(li,skip)=>Object.entries(pick).every(([k,v])=>k===skip||!v||li.dataset[k]===v);
const run=()=>{let n=0;for(const li of items){const y=ok(li);li.hidden=!y;if(y)n++}
for(const s of document.querySelectorAll("main section")){s.hidden=!s.querySelector("li[data-project]:not([hidden])")}
for(const b of document.querySelectorAll(".bubbles button[data-k]")){const k=b.dataset.k,v=b.dataset.v;
const c=items.filter(li=>ok(li,k)&&(!v||li.dataset[k]===v)).length;const sm=b.querySelector("small");
if(sm)sm.textContent=c;b.classList.toggle("zero",!c)}
document.querySelector(".fcount").textContent=n+" of "+items.length+" shown"};
document.querySelector(".filters").addEventListener("click",e=>{const b=e.target.closest("button");if(!b)return;
if(b.classList.contains("more")){const w=b.parentElement.classList.toggle("wide");b.setAttribute("aria-expanded",w);
if(!b.dataset.t)b.dataset.t=b.textContent;b.textContent=w?"Fewer":b.dataset.t;return}
if(b.dataset.all){for(const d of document.querySelectorAll("main section>details"))d.open=b.dataset.all==="open";return}
pick[b.dataset.k]=b.dataset.v;for(const o of document.querySelectorAll('.bubbles button[data-k="'+b.dataset.k+'"]'))
o.setAttribute("aria-pressed",o===b);document.querySelector('[data-cur="'+b.dataset.k+'"]').textContent=b.dataset.v||"All";run()});
run()})()</script>"""
