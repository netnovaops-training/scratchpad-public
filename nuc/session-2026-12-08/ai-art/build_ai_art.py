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
"""
import html
import json
import pathlib
import re
import shutil

H = pathlib.Path.home()
WEB = H / "nuc-homelab/web/public/ai-art"
SRC = H / "ai-art-src/pc-2026-12-07"
CORP = H / "nuc-homelab/report-props/corporate"
EXT = {".jpg", ".jpeg", ".png", ".webp"}
SETS = [  # (folder, heading, note, [source dirs or files])
    ("pc-cards", "Card art, set 1", "Made on the PC 12-07: industrial, cyber and space looks for each ticket mood.", [SRC / "cards"]),
    ("pc-cards2", "Card art, set 2", "Made on the PC 12-07, second batch.", [SRC / "cards2"]),
    ("pc-bg", "Backgrounds", "Made on the PC 12-07: plain backgrounds behind the cards.", [SRC / "bg"]),
    ("renders", "Renders", "Made on the NUC 12-07 for the report pages.", [CORP / "renders40", CORP / "renders"]),
    ("cards", "Ticket card pictures", "The pictures the ticket app uses on its cards now.", [H / "nuc-homelab/tickets-app/preview/img"]),
    ("pc-sheets", "Contact sheets", "Overview sheets of the PC batch.", sorted(SRC.glob("sheet-*.jpg"))),
]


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
figcaption{font-size:.8rem;color:var(--dim);padding:6px 8px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}"""


def main():
    """Copy every set and write index.html; prints one line per set."""
    try:
        names = {m["num"]: m["name"] for m in json.loads((CORP / "manifest.json").read_text())}
    except (OSError, ValueError, KeyError):
        names = {}
    parts, nav, total = [], [], 0
    for folder, head, note, srcs in SETS:
        fs = files_of(srcs)
        n = sum(copy(p, WEB / folder / p.name) for p in fs)
        print(f"{folder}: {n} copied, {len(fs)} total")
        if not fs:
            continue
        total += len(fs)
        nav.append(f'<a href="#{folder}">{html.escape(head)} ({len(fs)})</a>')
        items = "".join(
            f'<li><figure><a href="{folder}/{html.escape(p.name)}"><img src="{folder}/{html.escape(p.name)}" '
            f'alt="{html.escape(label(p, names))}" loading="lazy" decoding="async" width="160" height="160"></a>'
            f'<figcaption>{html.escape(label(p, names))}</figcaption></figure></li>' for p in fs)
        parts.append(f'<section id="{folder}"><h2>{html.escape(head)}<small>{len(fs)} pictures</small></h2>'
                     f'<p>{html.escape(note)}</p><ul class="grid">{items}</ul></section>')
    page = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>AI art</title>'
            f'<style>{CSS}</style></head><body><main><h1>AI art</h1><p class="lead">{total} pictures. Tap one to open it '
            f'full size.</p><nav aria-label="Sets">{"".join(nav)}</nav>{"".join(parts)}</main></body></html>')
    WEB.mkdir(parents=True, exist_ok=True)
    (WEB / "index.html").write_text(page, encoding="utf-8")
    print(f"index.html: {total} pictures")


if __name__ == "__main__":
    main()
