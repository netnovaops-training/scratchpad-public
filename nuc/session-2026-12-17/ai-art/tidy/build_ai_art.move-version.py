#!/usr/bin/env python3
"""build_ai_art.py - Jason's AI art as one owner-only page: example.com/ai-art/ (2026-12-08).

Jason 12-08: "using the images I made put them into an image folder on the website so that I can access them.
Ai-art with the same caddy." Sets (source -> web/public/ai-art/<set>/):
  pc-cards, pc-cards2, pc-bg   ~/ai-art-src/pc-2026-12-07/{cards,cards2,bg}  (PC Pictures\\card-art zips, 12-07)
  pc-sheets                    ~/ai-art-src/pc-2026-12-07/sheet-*.jpg      (the two contact sheets)
  renders                      ~/nuc-homelab/report-props/corporate/renders40 + renders (names: manifest.json)
  cards                        ~/nuc-homelab/tickets-app/preview/img (the ticket card pictures)
Copies only .jpg/.png/.webp, only when size or time changed; never deletes (a removed source stays on the page until
removed by hand). Writes index.html: one grid per set, lazy-loaded, each picture opens full size. No JavaScript, no
outside fonts. Caddy serves the folder at /ai-art/ behind the sign-in + owner check (same block as /documents).
Run: python3 build_ai_art.py   (cron nightly; by hand after new art). Prints copied / total per set.
2026-12-17 tidy (Jason: "sort by project, media, idea, type, theme, size ... much more organized with an index"):
folders are now <project>/<media>[/<idea>] (garden/scenes, garden/sprites/items, kitchen/steps, pc/cards ...), the
page groups its sets by project, and every folder gets an INDEX.md (what it is, where it comes from, file count,
total size). The old flat folders were moved with mv by tidy_ai_art.py (rollback list in its log).
screensaver/ stays at the top: Caddy (/screen) and the gallery slideshow read that exact path.
"""
import html
import json
import pathlib
import re
import shutil

H = pathlib.Path.home()
WEB = pathlib.Path("/mnt/vault/media/ai-art/web")   # 12-17 Jason: moved to the vault SSD (was web/public/ai-art)
SRC = H / "ai-art-src/pc-2026-12-07"
CORP = H / "nuc-homelab/report-props/corporate"
WALL = H / "nuc-homelab/web/public/wall"
EXT = {".jpg", ".jpeg", ".png", ".webp"}
SETS = [  # (folder, heading, note, [source dirs or files])
    ("pc/cards", "Card art, set 1", "Made on the PC 12-07: industrial, cyber and space looks for each ticket mood.", [SRC / "cards"]),
    ("pc/cards2", "Card art, set 2", "Made on the PC 12-07, second batch.", [SRC / "cards2"]),
    ("pc/backgrounds", "Backgrounds", "Made on the PC 12-07: plain backgrounds behind the cards.", [SRC / "bg"]),
    ("reports/renders", "Renders", "Made on the NUC 12-07 for the report pages.", [CORP / "renders40", CORP / "renders"]),
    ("tickets/cards", "Ticket card pictures", "The pictures the ticket app uses on its cards now.", [H / "nuc-homelab/tickets-app/preview/img"]),
    ("pc/sheets", "Contact sheets", "Overview sheets of the PC batch.", sorted(SRC.glob("sheet-*.jpg"))),
    # 12-17 Jason: "save all the images to correct project in the ai library": one set per project, heading starts
    # with the project. Garden = the live theme art (Robin's own photos in garden/robin are real photos, left out).
    ("home/icons", "Home: app card icons", "The picture on each /home app card, with its mood versions.", [WALL / "icons"]),
    ("garden/icons", "Home, Garden theme: app icons", "One garden-life picture per app, 12-17; the season ring is CSS.", [WALL / "garden/icons"]),
    ("garden/scenes", "Home, Garden theme: scenes", "Pre-rendered header scenes per region, season and time of day.", [WALL / "garden/scene"]),
    ("garden/sky", "Home, Garden theme: skies", "The 15 skies behind the stitched header.", [WALL / "garden/sky"]),
    ("garden/christmas", "Home, Garden theme: Christmas", "The 6 Christmas scenes (20 Dec - 1 Jan).", [WALL / "garden/xmas"]),
    ("garden/card-flowers", "Home, Garden theme: card flowers", "Drawn regional flowers behind the cards.", [WALL / "garden/flower"]),
    # 12-17 Jason: "live background ... shows just the backgrounds" -> Screensaver album (gallery.example.com
    # slideshow): the garden header scenes, skies and Christmas scenes plus the ticket card backgrounds, one folder.
    ("screensaver", "Screensaver: garden and ticket backgrounds", "For the gallery slideshow.",
     [WALL / "garden/scene", WALL / "garden/sky", WALL / "garden/xmas", H / "nuc-homelab/tickets-app/preview/img"]),
    # 12-17 Jason: "every sprite ... into a sprites folder": all Garden cut-outs in one set (items, beds, trees, critters)
    # 12-17 tidy: the sprites split by idea (was one garden-sprites set + a duplicate garden-sprite set)
    ("garden/sprites/items", "Home, Garden theme: sprites, items", "Cut-out yard items: seats, lights, fire, tools, animals, buildings.", [WALL / "garden/item"]),
    ("garden/sprites/trees-beds", "Home, Garden theme: sprites, trees and beds", "Cut-out trees and flower beds laid over the sky.", [WALL / "garden/sprite", WALL / "garden/addon"]),
    ("garden/sprites/critters", "Home, Garden theme: sprites, critters", "Bugs, birds and small animals that wander over the page.", [WALL / "garden/critters"]),
    ("fitness/workouts", "Workouts (fitness): card picture drafts", "The 3 drafts for the Workouts card, 12-17; number 2 is live.", [H / "ai-art-src/workouts-2026-12-17"]),
]

# 12-17 Jason: "any ai generated artwork I make be saved there": every folder dropped in ~/ai-art-src/<name>/ becomes
# its own set (heading from NAMES, else the folder name). The kitchen sync (PC, hourly) fills kitchen-steps/-foods.
# 12-17 tidy: (target folder, heading, note); a new ~/ai-art-src/<name> not listed here lands in misc/<name>.
NAMES = {"garden-sheets": ("garden/sheets", "Garden: check sheets", "Slot maps, cut-out sheets, item list and checks from building the Garden theme (12-17)."),
         "kitchen-steps": ("kitchen/steps", "Kitchen: recipe step drawings", "Drawn for each recipe step by the kitchen (PC imagine)."),
         "kitchen-foods": ("kitchen/foods", "Kitchen: drawn food pictures", "Food pictures the kitchen drew when no photo was found.")}
_used = {str(x) for _, _, _, srcs in SETS for x in srcs}
SKIP_SRC = {"garden-video", "garden-live"}   # video masters: the page plays the web copies in garden/video, garden/live
for _d in sorted((H / "ai-art-src").iterdir()):
    if _d.is_dir() and str(_d) not in _used and not _d.name.startswith(("pc-", ".")) and _d.name not in SKIP_SRC:
        _f, _h, _n = NAMES.get(_d.name, ("misc/" + _d.name, _d.name.replace("-", " ").capitalize(), "Added from ~/ai-art-src/" + _d.name + "."))
        SETS.append((_f, _h, _n, [_d]))

PROJECTS = [("garden", "Garden"), ("home", "Home"), ("kitchen", "Kitchen"), ("tickets", "Tickets"), ("pc", "PC card art"),
            ("reports", "Reports"), ("fitness", "Fitness"), ("audio", "Audio"), ("screensaver", "Screensaver"),
            ("misc", "Other")]


def sid(folder):
    """HTML id for a folder path (garden/sprites/items -> garden-sprites-items)."""
    return folder.replace("/", "-")


def write_index(folder, head, note, srcs):
    """WEB/<folder>/INDEX.md: what the folder is, where its files come from, how many and how big (12-17 tidy)."""
    d = WEB / folder
    if not d.is_dir():
        return
    fs = sorted(f for f in d.iterdir() if f.is_file() and f.name != "INDEX.md")
    kb = sum(f.stat().st_size for f in fs) // 1024
    src = "\n".join(f"- {s}" for s in srcs) or "- (made here)"
    (d / "INDEX.md").write_text(f"# {head}\n\n{note}\n\nFiles: {len(fs)}, {kb} KB. Built by "
                                f"~/nuc-homelab/bin/build_ai_art.py; do not edit by hand.\n\nSource:\n{src}\n")


def files_of(srcs):
    """Image files from a list of folders and/or files, sorted by name (numbers in natural order)."""
    out = []
    for s in srcs:
        out += [p for p in (sorted(s.iterdir()) if s.is_dir() else [s]) if p.is_file() and p.suffix.lower() in EXT]
    return sorted(out, key=lambda p: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", p.name)])


def label(p, names):
    """A short caption: the manifest name for numbered renders, else the file name made readable."""
    m = re.fullmatch(r"[A-Z]?(\d+)", p.stem)
    if m and int(m.group(1)) in names:
        return names[int(m.group(1))]
    s = re.sub(r"^(card2?|bg)-\d+-", "", p.stem).replace("-", ", ").replace("_", " ")
    return s or p.stem


def copy(src, dst):
    """Copy when missing or changed (size or newer); returns True when copied."""
    if dst.exists() and dst.stat().st_size == src.stat().st_size and dst.stat().st_mtime >= src.stat().st_mtime:
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return True


CSS = """:root{--bg:#f4f4f6;--ink:#17161c;--dim:#5c5a66;--line:#dcdbe2;--card:#fff}
@media (prefers-color-scheme:dark){:root{--bg:#0f0f13;--ink:#ecebf2;--dim:#a6a4b3;--line:#2a2933;--card:#18171e}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1400px;margin:0 auto;padding:24px 16px 48px}h1{font-size:1.6rem;margin:0 0 4px}
.lead{color:var(--dim);margin:0 0 16px}nav{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 24px}
nav a{display:inline-flex;align-items:center;min-height:44px;padding:0 14px;border:1px solid var(--line);border-radius:999px;color:var(--ink);text-decoration:none;background:var(--card)}
nav a:focus-visible,figure a:focus-visible{outline:2px solid currentColor;outline-offset:2px}
section{margin:0 0 40px}h2{font-size:1.2rem;margin:0}h2 small{color:var(--dim);font-weight:400;font-size:.9rem;margin-left:8px}
section>p{color:var(--dim);margin:2px 0 12px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:10px;list-style:none;margin:0;padding:0}
figure{margin:0;background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden}
figure a{display:block;aspect-ratio:1;background:var(--line)}figure img{width:100%;height:100%;object-fit:cover;display:block}
.wide{grid-column:span 2}video{width:100%;display:block;background:#000}audio{width:100%;display:block}
figcaption{font-size:.8rem;color:var(--dim);padding:6px 8px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}"""


VIDEO_DIRS = [("garden/video", "Garden: animated tests",
               "Animated garden clips (12-17). H.265 first, H.264 for browsers without it.")]


def video_section(folder, head, note):
    """One section of players for WEB/<folder> (the videos live there; nothing is copied). Pairs <stem>-h265.mp4 and
    <stem>-h264.mp4: the browser plays the first source it supports (Jason 12-17: no blank players)."""
    d = WEB / folder
    if not d.is_dir():
        return "", "", 0
    stems = sorted({f.name[:-9] for f in d.glob("*-h26[45].mp4")})
    items = []
    for st in stems:
        src = "".join(f'<source src="{folder}/{html.escape(st)}-{c}.mp4" type="{t}">'
                      for c, t in (("h265", "video/mp4; codecs=&quot;hvc1&quot;"), ("h264", "video/mp4"))
                      if (d / f"{st}-{c}.mp4").exists())
        items.append(f'<li class="wide"><figure><video controls loop muted playsinline preload="metadata">{src}'
                     f'</video><figcaption>{html.escape(st)}</figcaption></figure></li>')
    if not items:
        return "", "", 0
    nav = f'<a href="#{sid(folder)}">{html.escape(head)} ({len(items)})</a>'
    sec = (f'<section id="{sid(folder)}"><h2>{html.escape(head)}<small>{len(items)} videos</small></h2>'
           f'<p>{html.escape(note)}</p><ul class="grid">{"".join(items)}</ul></section>')
    return nav, sec, len(items)


AUDIO_EXT = {".mp3", ".ogg", ".wav", ".m4a"}


def audio_section(folder="audio/bbc", head="Audio: garden sounds",
                  note="Sound effects for the garden (BBC Sound Effects: personal use only, 12-17)."):
    """Players for every sound in WEB/<folder> (nothing copied). Returns (nav, section, count)."""
    d = WEB / folder
    fs = sorted(f for f in d.iterdir() if f.suffix.lower() in AUDIO_EXT) if d.is_dir() else []
    if not fs:
        return "", "", 0
    items = "".join(f'<li class="wide"><figure><audio controls preload="none" src="{folder}/{html.escape(f.name)}">'
                    f'</audio><figcaption>{html.escape(f.stem)}</figcaption></figure></li>' for f in fs)
    nav = f'<a href="#{sid(folder)}">{html.escape(head)} ({len(fs)})</a>'
    sec = (f'<section id="{sid(folder)}"><h2>{html.escape(head)}<small>{len(fs)} sounds</small></h2>'
           f'<p>{html.escape(note)}</p><ul class="grid">{items}</ul></section>')
    return nav, sec, len(fs)


def main():
    """Copy every set, write each folder's INDEX.md and index.html grouped by project; prints one line per set."""
    try:
        names = {m["num"]: m["name"] for m in json.loads((CORP / "manifest.json").read_text())}
    except (OSError, ValueError, KeyError):
        names = {}
    got, total = [], 0          # (folder, nav link, section html)
    for folder, head, note, srcs in SETS:
        fs = files_of(srcs)
        n = sum(copy(p, WEB / folder / p.name) for p in fs)
        print(f"{folder}: {n} copied, {len(fs)} total")
        write_index(folder, head, note, srcs)
        if not fs:
            continue
        total += len(fs)
        items = "".join(
            f'<li><figure><a href="{folder}/{html.escape(p.name)}"><img src="{folder}/{html.escape(p.name)}" '
            f'alt="{html.escape(label(p, names))}" loading="lazy" decoding="async" width="160" height="160"></a>'
            f'<figcaption>{html.escape(label(p, names))}</figcaption></figure></li>' for p in fs)
        got.append((folder, f'<a href="#{sid(folder)}">{html.escape(head)} ({len(fs)})</a>',
                    f'<section id="{sid(folder)}"><h2>{html.escape(head)}<small>{len(fs)} pictures</small></h2>'
                    f'<p>{html.escape(note)}</p><ul class="grid">{items}</ul></section>'))
    for vf, vh, vn in VIDEO_DIRS:   # 12-17: videos listed first in their project
        n_, s_, c_ = video_section(vf, vh, vn)
        if c_:
            got.insert(0, (vf, n_, s_)); write_index(vf, vh, vn, [])
            print(f"{vf}: {c_} videos")
    an, asec, ac = audio_section()
    if ac:
        got.append(("audio/bbc", an, asec)); write_index("audio/bbc", "Audio: garden sounds", "BBC Sound Effects, personal use only.", [])
        print(f"audio: {ac} sounds")
    # extra pages that live in the tree (12-17): the pond preview and the sortable inventory
    links = []
    if (WEB / "garden/live/index.html").exists():
        links.append('<a href="garden/live/">Garden: Life on the Farm (live pond preview)</a>')
    if (WEB / "inventory/index.html").exists():
        links.append('<a href="inventory/">Inventory: every file, sortable by project, media, idea, theme, size</a>')
    order = {k: i for i, (k, _) in enumerate(PROJECTS)}
    got.sort(key=lambda g: order.get(g[0].split("/")[0], 99))      # stable: keeps set order inside a project
    navs, parts, seen = [], [], None
    for folder, nv, sec in got:
        pr = folder.split("/")[0]
        if pr != seen:
            title = dict(PROJECTS).get(pr, pr.capitalize())
            navs.append(f'</nav><h3 class="proj">{html.escape(title)}</h3><nav aria-label="{html.escape(title)} sets">')
            parts.append(f'<h2 class="proj" id="p-{pr}">{html.escape(title)}</h2>')
            seen = pr
        navs.append(nv); parts.append(sec)
    extra = f'<nav aria-label="Pages">{"".join(links)}</nav>' if links else ""
    page = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>AI art</title>'
            f'<style>{CSS}h3.proj{{margin:16px 0 6px;font-size:1rem}}h2.proj{{font-size:1.5rem;margin:40px 0 12px;'
            f'border-bottom:1px solid var(--line)}}</style></head><body><main><h1>AI art</h1><p class="lead">{total} '
            f'pictures, sorted by project. Tap one to open it full size.</p>{extra}<nav aria-label="Sets">'
            f'{"".join(navs)}</nav>{"".join(parts)}</main></body></html>')
    WEB.mkdir(parents=True, exist_ok=True)
    (WEB / "index.html").write_text(page, encoding="utf-8")
    print(f"index.html: {total} pictures")


if __name__ == "__main__":
    main()
