"""inventory.py - one sortable table of the garden art (Jason 12-17: "sort by project, media, idea, type, theme, size").
Columns: project (where it is used), media (sprite / photo / scene / icon / banner / video), idea (what it is, from
the file name: fire, lantern, plant, animal ...), theme (garden, japan, christmas, farm), size (pixels + KB) and
the mask check from scan_masks.py (flags.csv) when there is one. Click a column head to sort.
Usage: py -3 inventory.py ORIGDIR FLAGS.csv OUT.html [EXTRA_DIR=project ...]
Outcome: written 2026-12-17.
"""
import csv, html, pathlib, sys
from PIL import Image

src, flags, out = pathlib.Path(sys.argv[1]), sys.argv[2], pathlib.Path(sys.argv[3])
extra = [a.split("=", 1) for a in sys.argv[4:]]
fl = {r["file"]: r["problems"] for r in csv.DictReader(open(flags))} if pathlib.Path(flags).exists() else {}
MEDIA = {"item": "sprite", "sprite": "sprite", "critters": "sprite", "addon": "sprite", "flower": "photo",
         "robin": "photo", "icons": "icon", "xmas": "banner", "scene": "scene", "scene2": "scene", "sky": "scene"}
IDEAS = [("fire", "fire"), ("campfire", "fire"), ("chiminea", "fire"), ("lantern", "light"), ("light", "light"),
         ("torch", "light"), ("tree", "tree"), ("plant", "plant"), ("flower", "flower"), ("bed", "flower bed"),
         ("pot", "pot"), ("bush", "plant"), ("dog", "animal"), ("cat", "animal"), ("deer", "animal"), ("rabbit", "animal"),
         ("squirrel", "animal"), ("flamingo", "animal"), ("crane", "animal"), ("person", "people"), ("neighbor", "people"),
         ("bike", "toy / ride"), ("bicycle", "toy / ride"), ("ball", "toy / ride"), ("playground", "toy / ride"),
         ("mower", "tool"), ("shovel", "tool"), ("hose", "tool"), ("tools", "tool"), ("wheelbarrow", "tool"),
         ("watering", "tool"), ("bench", "seat"), ("chair", "seat"), ("hammock", "seat"), ("patio", "seat"),
         ("pond", "water"), ("birdbath", "water"), ("basin", "water"), ("fountain", "water"), ("bridge", "building"),
         ("shed", "building"), ("greenhouse", "building"), ("minka", "building"), ("pagoda", "building"),
         ("tea-house", "building"), ("fence", "building"), ("snowman", "winter"), ("gnome", "ornament"),
         ("gazing", "ornament"), ("jp-", "ornament")]
CRIT = "critter"


def idea(name, folder):
    if folder == "critters":
        return CRIT
    for k, v in IDEAS:
        if k in name:
            return v
    return folder


def theme(name, folder):
    if folder == "xmas" or "snow" in name:
        return "christmas / winter"
    if name.startswith("jp-") or "japan" in name or "moroccan" in name and False:
        return "japan"
    return "garden"


rows = []
for base, project in [(src, "home garden theme")] + [(pathlib.Path(d), p) for d, p in extra]:
    for f in sorted(base.rglob("*")):
        if f.suffix.lower() not in (".webp", ".png", ".mp4"):
            continue
        rel = f.relative_to(base).as_posix(); folder = rel.split("/")[0]
        if f.suffix == ".mp4":
            dims, media = "", "video"
        else:
            with Image.open(f) as im:
                dims = f"{im.width}x{im.height}"
            media = MEDIA.get(folder, "picture")
        thm = "farm" if project.startswith("life on the farm") else theme(f.stem, folder)
        rows.append([project, media, idea(f.stem, folder), folder, thm, dims, f.stat().st_size // 1024, rel,
                     fl.get(rel, "")])
rows.sort(key=lambda r: (r[0], r[1], r[2], r[4], -r[6]))
head = ["Project", "Media", "Idea", "Type (folder)", "Theme", "Pixels", "KB", "File", "Mask check"]
trs = "".join("<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in r) + "</tr>" for r in rows)
out.write_text(f"""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Garden art inventory</title><style>body{{font:14px system-ui;margin:1rem}}table{{border-collapse:collapse}}
th,td{{padding:.2rem .5rem;border-bottom:1px solid #ccc;text-align:left}}th{{cursor:pointer;background:#eee;position:sticky;top:0}}
td:nth-child(7){{text-align:right}}</style><h1>Garden art inventory ({len(rows)} files)</h1>
<p>Click a column head to sort. Mask check: problems found by scan_masks.py (photos, icons and banners are meant to be rectangles).</p>
<table><thead><tr>{''.join(f'<th>{h}</th>' for h in head)}</tr></thead><tbody>{trs}</tbody></table>
<script>document.querySelectorAll("th").forEach((th,i)=>th.onclick=()=>{{const tb=document.querySelector("tbody"),
rs=[...tb.rows],num=i===6,dir=th.dataset.d=th.dataset.d==="1"?"-1":"1";rs.sort((a,b)=>{{const x=a.cells[i].textContent,
y=b.cells[i].textContent;return(num?(+x)-(+y):x.localeCompare(y))*dir}});tb.append(...rs)}})</script>""")
print("Outcome:", len(rows), "rows ->", out)
