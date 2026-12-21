"""Prop gallery for the three new packs (2026-12-07): Neon 60s (21-40), Comedy (41-60), Deep-space station (61-80).
Every prop goes through build_gallery.check() (the same allow-list as the moon walk pack); a prop that fails is shown
as rejected with the reason, never drawn. Usage: py build_all.py OUT.html"""
import json
import pathlib
import sys

from build_gallery import ROLE, check

HERE = pathlib.Path(__file__).parent
PACKS = [("neon", "Neon 60s", "Glowing tubes like a 1960s space film.", "neon"),
         ("comedy", "Comedy", "Friendly cartoons; the humour comes from what is happening.", "moon"),
         ("station", "Deep-space station", "Hull, deck and gear of an orbiting station.", "deck"),
         ("park", "Space alien park", "A day out at the alien park, for the friends-and-family reports.", "moon"),
         ("corporate", "Corporate space", "Machined solids in matte black, graphite and titanium, edge-lit in blue, red, "
          "yellow and purple. Built as real 3D shapes, not drawn by a model.", "corp")]
WANT = sys.argv[2].split(",") if len(sys.argv) > 2 else [k for k, *_ in PACKS]
PACKS = [p for p in PACKS if p[0] in WANT]

packs = []
for key, title, blurb, stage in PACKS:
    cards = []
    for p in json.loads((HERE / "packs" / f"{key}.json").read_text(encoding="utf-8")):
        why = check(p["svg"])
        cards.append({"id": p["id"], "name": p["name"], "role": ROLE[p["role"]], "ok": not why, "why": why,
                      "svg": "" if why else p["svg"]})
        if why:
            print(p["id"], "REJECTED:", why)
    packs.append({"title": title, "blurb": blurb, "stage": stage, "cards": cards})
    print(key, sum(c["ok"] for c in cards), "of", len(cards), "ok")
tpl = (HERE / "gallery-all.template.html").read_text(encoding="utf-8")
pathlib.Path(sys.argv[1]).write_text(tpl.replace("__PACKS__", json.dumps(packs).replace("</", "<\\/")), encoding="utf-8")
print("wrote", sys.argv[1])
