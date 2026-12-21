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
2026-12-17 tags (Jason: "sort by project, media, idea, type, theme, size ... or just separate into tags and filter"):
files stay in their folders; every picture, video and sound carries project / media / idea / theme / size tags
(ai_art_tags.py, same folder) and the page has filter buttons. Each set folder also gets an INDEX.md.
"""
import html
import json
import pathlib
import re
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ai_art_tags as T  # noqa: E402  (12-17 tags + filter)

H = pathlib.Path.home()
WEB = pathlib.Path("/mnt/vault/media/ai-art/web")   # 12-17 Jason: moved to the vault SSD (was web/public/ai-art)
SRC = H / "ai-art-src/pc-2026-12-07"
CORP = H / "nuc-homelab/report-props/corporate"
WALL = H / "nuc-homelab/web/public/wall"
EXT = {".jpg", ".jpeg", ".png", ".webp"}
SETS = [  # (folder, heading, note, [source dirs or files])
    ("pc-cards", "Card art, set 1", "Made on the PC 12-07: industrial, cyber and space looks for each ticket mood.", [SRC / "cards"]),
    ("pc-cards2", "Card art, set 2", "Made on the PC 12-07, second batch.", [SRC / "cards2"]),
    ("pc-bg", "Backgrounds", "Made on the PC 12-07: plain backgrounds behind the cards.", [SRC / "bg"]),
    ("renders", "Renders", "Made on the NUC 12-07 for the report pages.", [CORP / "renders40", CORP / "renders"]),
    ("cards", "Ticket card pictures", "The pictures the ticket app uses on its cards now.", [H / "nuc-homelab/tickets-app/preview/img"]),
    ("pc-sheets", "Contact sheets", "Overview sheets of the PC batch.", sorted(SRC.glob("sheet-*.jpg"))),
    # 12-17 Jason: "save all the images to correct project in the ai library": one set per project, heading starts
    # with the project. Garden = the live theme art (Robin's own photos in garden/robin are real photos, left out).
    ("home-icons", "Home: app card icons", "The picture on each /home app card, with its mood versions.", [WALL / "icons"]),
    ("garden-icons", "Home, Garden theme: app icons", "One garden-life picture per app, 12-17; the season ring is CSS.", [WALL / "garden/icons"]),
    # 12-17 Jason: fish-eye scenes are failures -> this set is now the straight-lens scenes /home really shows (scene2)
    ("garden-scene", "Home, Garden theme: scenes", "Pre-rendered header scenes per region, season and time of day (straight lens, live).", [WALL / "garden/scene2"]),
    ("garden-sky", "Home, Garden theme: skies", "The 15 skies behind the stitched header.", [WALL / "garden/sky"]),
    ("garden-sprite", "Home, Garden theme: trees and beds", "Cut-out trees and flower beds laid over the sky.", [WALL / "garden/sprite"]),
    ("garden-xmas", "Home, Garden theme: Christmas", "The 6 Christmas scenes (20 Dec - 1 Jan).", [WALL / "garden/xmas"]),
    ("garden-flower", "Home, Garden theme: card flowers", "Drawn regional flowers behind the cards.", [WALL / "garden/flower"]),
    # 12-17 Jason: "live background ... shows just the backgrounds" -> Screensaver album (gallery.example.com
    # slideshow): the garden header scenes, skies and Christmas scenes plus the ticket card backgrounds, one folder.
    ("screensaver", "Screensaver: garden and ticket backgrounds", "For the gallery slideshow.",
     # 12-17: straight-lens scenes only (the fish-eye v1 set is out of rotation); Casey's british set stays out
     sorted(p for p in (WALL / "garden/scene2").glob("*.webp") if not p.name.startswith("british-"))
     + [WALL / "garden/sky", WALL / "garden/xmas", H / "nuc-homelab/tickets-app/preview/img"]),
    # 12-17 Jason: "every sprite ... into a sprites folder": all Garden cut-outs in one set (items, beds, trees, critters)
    ("garden-sprites", "Home, Garden theme: sprites", "Every cut-out the Garden places on its scenes: items, beds, trees and critters.",
     [WALL / "garden/item", WALL / "garden/addon", WALL / "garden/sprite", WALL / "garden/critters"]),
    ("workouts", "Workouts (fitness): card picture drafts", "The 3 drafts for the Workouts card, 12-17; number 2 is live.", [H / "ai-art-src/workouts-2026-12-17"]),
]

# 12-17 Jason: "the bad perspective backgrounds that look like a fish eye: label them failures and put at the very
# bottom, out of rotation, not to be made into videos". Failure sets always go last on the page (status tag "failure").
FAILED_SETS = [("garden-scene-failed", "Failures: fish-eye garden scenes (v1)",
                "Bent, fish-eye perspective. Out of every rotation and never used for videos; kept for reference only.",
                [WALL / "garden/scene"])]

# 12-17 Jason: "any ai generated artwork I make be saved there": every folder dropped in ~/ai-art-src/<name>/ becomes
# its own set (heading from NAMES, else the folder name). The kitchen sync (PC, hourly) fills kitchen-steps/-foods.
NAMES = {"garden-sheets": ("Garden: check sheets", "Slot maps, cut-out sheets, item list and checks from building the Garden theme (12-17)."),
         "kitchen-steps": ("Kitchen: recipe step drawings", "Drawn for each recipe step by the kitchen (PC imagine)."),
         "kitchen-foods": ("Kitchen: drawn food pictures", "Food pictures the kitchen drew when no photo was found.")}
_used = {str(x) for _, _, _, srcs in SETS for x in srcs}
for _d in sorted((H / "ai-art-src").iterdir()):
    if _d.is_dir() and str(_d) not in _used and not _d.name.startswith(("pc-", ".")):
        _h, _n = NAMES.get(_d.name, (_d.name.replace("-", " ").capitalize(), "Added from ~/ai-art-src/" + _d.name + "."))
        SETS.append((_d.name, _h, _n, [_d]))
SETS += FAILED_SETS   # last on the page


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


CONV = {".png", ".jpg", ".jpeg"}   # 12-18: the library keeps these as WebP (ai_art_webp.py converts after copying)


def web_name(p):
    """The name a source picture has in WEB: <stem>.webp for PNG/JPG (converted), else its own name."""
    return p.stem + ".webp" if p.suffix.lower() in CONV else p.name


def copy(src, dst):
    """Copy when missing or changed (size or newer); returns True when copied. 12-18: a PNG/JPG whose WebP in WEB is
    at least as new is not copied again (the converter keeps the source's date on the WebP)."""
    if src.suffix.lower() in CONV:
        if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
            return False
        dst = dst.with_name(src.name)   # the PNG/JPG goes in; ai_art_webp.py turns it into dst and deletes it
    if dst.exists() and dst.stat().st_size == src.stat().st_size and dst.stat().st_mtime >= src.stat().st_mtime:
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return True


def to_webp():
    """12-18 P2-OPS-ai-library-convert-webp-keep-transparency: convert new PNG/JPG in the library (sources and the
    page copies) with ai_art_webp.py in its Pillow container; originals are deleted only after the WebP checks out."""
    import subprocess
    r = subprocess.run(["docker", "run", "--rm", "--network", "none", "-v", f"{WEB.parent}:/art", "ai-art-webp",
                        "/art/src", "/art/web"], capture_output=True, text=True, timeout=7200)
    print("webp:", (r.stdout.strip().splitlines() or ["(no output)"])[-1], "" if r.returncode == 0 else f"(exit {r.returncode})")


ALL_TAGS = []   # every item's tags, for the filter bar counts


def li(folder, path, cls, inner):
    """One page item with its filter tags (12-17)."""
    t = T.tags(folder, path); ALL_TAGS.append(t)
    return f'<li{cls} {T.data_attrs(t)}>{inner}</li>'


def write_index(folder, head, note, srcs):
    """WEB/<folder>/INDEX.md: what the folder is, where its files come from, how many and how big (12-17)."""
    d = WEB / folder
    if not d.is_dir():
        return
    fs = sorted(f for f in d.iterdir() if f.is_file() and f.name != "INDEX.md")
    kb = sum(f.stat().st_size for f in fs) // 1024
    src = "\n".join(f"- {x}" for x in srcs) or "- (made here)"
    (d / "INDEX.md").write_text(f"# {head}\n\n{note}\n\nFiles: {len(fs)}, {kb} KB. Built by "
                                f"~/nuc-homelab/bin/build_ai_art.py; do not edit by hand.\n\nSource:\n{src}\n")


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


VIDEO_DIRS = [("garden-video", "Garden: animated tests",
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
        items.append(li(folder, d / f"{st}.mp4", ' class="wide"', f'<figure><video controls loop muted playsinline preload="metadata">{src}'
                        f'</video><figcaption>{html.escape(st)}</figcaption></figure>'))
    if not items:
        return "", "", 0
    nav = f'<a href="#{folder}">{html.escape(head)} ({len(items)})</a>'
    sec = (f'<section id="{folder}"><h2>{html.escape(head)}<small>{len(items)} videos</small></h2>'
           f'<p>{html.escape(note)}</p><ul class="grid">{"".join(items)}</ul></section>')
    return nav, sec, len(items)


AUDIO_EXT = {".mp3", ".ogg", ".wav", ".m4a"}


def audio_section(folder="audio", head="Audio: garden sounds",
                  note="Sound effects for the garden (BBC Sound Effects: personal use only, 12-17)."):
    """Players for every sound in WEB/<folder> (nothing copied). Returns (nav, section, count)."""
    d = WEB / folder
    fs = sorted(f for f in d.iterdir() if f.suffix.lower() in AUDIO_EXT) if d.is_dir() else []
    if not fs:
        return "", "", 0
    items = "".join(li(folder, f, ' class="wide"', f'<figure><audio controls preload="none" src="{folder}/{html.escape(f.name)}">'
                       f'</audio><figcaption>{html.escape(f.stem)}</figcaption></figure>') for f in fs)
    nav = f'<a href="#{folder}">{html.escape(head)} ({len(fs)})</a>'
    sec = (f'<section id="{folder}"><h2>{html.escape(head)}<small>{len(fs)} sounds</small></h2>'
           f'<p>{html.escape(note)}</p><ul class="grid">{items}</ul></section>')
    return nav, sec, len(fs)


def main():
    """Copy every set and write index.html; prints one line per set."""
    try:
        names = {m["num"]: m["name"] for m in json.loads((CORP / "manifest.json").read_text())}
    except (OSError, ValueError, KeyError):
        names = {}
    parts, nav, total = [], [], 0
    copied = {f: sum(copy(p, WEB / f / web_name(p)) for p in files_of(srcs)) for f, _, _, srcs in SETS}
    to_webp()   # 12-18: convert first, so the page's sizes and links read the WebP files
    for folder, head, note, srcs in SETS:
        fs = files_of(srcs)
        n = copied[folder]
        print(f"{folder}: {n} copied, {len(fs)} total")
        write_index(folder, head, note, srcs)
        if not fs:
            continue
        total += len(fs)
        nav.append(f'<a href="#{folder}">{html.escape(head)} ({len(fs)})</a>')
        items = "".join(li(folder, WEB / folder / web_name(p), "",
            f'<figure><a href="{folder}/{html.escape(web_name(p))}"><img src="{folder}/{html.escape(web_name(p))}" '
            f'alt="{html.escape(label(p, names))}" loading="lazy" decoding="async" width="160" height="160"></a>'
            f'<figcaption>{html.escape(label(p, names))}</figcaption></figure>') for p in fs)
        parts.append(f'<section id="{folder}"><h2>{html.escape(head)}<small>{len(fs)} pictures</small></h2>'
                     f'<p>{html.escape(note)}</p><ul class="grid">{items}</ul></section>')
    for vf, vh, vn in VIDEO_DIRS:   # 12-17: videos listed too, first on the page
        n_, s_, c_ = video_section(vf, vh, vn)
        if c_:
            nav.insert(0, n_)
            parts.insert(0, s_)
            print(f"{vf}: {c_} videos")
    an, asec, ac = audio_section()   # 12-17: sounds listed after the videos
    if ac:
        nav.insert(1 if nav and nav[0].startswith('<a href="#garden-video"') else 0, an)
        parts.insert(1 if parts and parts[0].startswith('<section id="garden-video"') else 0, asec)
        print(f"audio: {ac} sounds")
    links = []   # 12-17: pages that live in the folder (pond preview, sortable inventory)
    if (WEB / "garden-live/index.html").exists():
        links.append('<a href="garden-live/">Garden: Life on the Farm (live pond preview)</a>')
    if (WEB / "inventory/index.html").exists():
        links.append('<a href="inventory/">Inventory: every file as one sortable table</a>')
    extra = f'<nav aria-label="Pages">{"".join(links)}</nav>' if links else ""
    page = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>AI art</title>'
            f'<style>{CSS}{T.FILTER_CSS}</style></head><body><main><h1>AI art</h1><p class="lead">{total} pictures. Filter by tag, '
            f'or tap one to open it full size.</p>{extra}{T.filter_bar(ALL_TAGS)}<nav aria-label="Sets">{"".join(nav)}</nav>'
            f'{"".join(parts)}</main>{T.FILTER_JS}</body></html>')
    # 12-17 Jason "collapse ... and then expand the content": every set folds under its heading
    page = re.sub(r'(<section id="[^"]+">)(<h2>.*?</h2>)', r'\1<details open><summary>\2</summary>', page)
    page = page.replace("</section>", "</details></section>")
    WEB.mkdir(parents=True, exist_ok=True)
    (WEB / "index.html").write_text(page, encoding="utf-8")
    print(f"index.html: {total} pictures")


if __name__ == "__main__":
    main()
