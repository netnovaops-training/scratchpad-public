"""Pro mode ticket report demo (2026-12-07): five sliding-door panels per ticket (Troubleshooting, Fix, Security, Speed,
Brainstorming), door width = share of time or tokens, white seams carry the percent, hover/print pulls down a bracket
with the details. Short tickets (< 15 min) fall back to the moon walk cartoon characters.

Usage: py -3.14 build_pro.py OUT_DIR   (writes OUT_DIR/index.html and OUT_DIR/img/<91..130>.jpg)
The ticket numbers below are SAMPLE data; the real report will feed the same shape from the ticket system.
"""
import json
import pathlib
import sys

from PIL import Image

from build_gallery import check

HERE = pathlib.Path(__file__).parent
OUT = pathlib.Path(sys.argv[1])
(OUT / "img").mkdir(parents=True, exist_ok=True)

corp = json.loads((HERE / "renders40" / "manifest.json").read_text())
for c in corp:
    c["id"] = c["num"]
    Image.open(HERE / "renders40" / f"{c['num']}.png").convert("RGB").resize((960, 640), Image.LANCZOS) \
        .save(OUT / "img" / f"{c['num']}.jpg", quality=80)
toons = [{"id": p["id"], "role": p["role"], "name": p["name"], "svg": p["svg"]}
         for p in json.loads((HERE / "moonwalk-props.json").read_text(encoding="utf-8")) if not check(p["svg"])]


def seg(m, tok, *notes):
    return {"min": m, "tok": tok, "notes": [{"text": n[0], "min": n[1]} for n in notes]}


TICKETS = [
    {"id": "T-1060", "closed": "7 Dec 2026", "title": "Moon walk graph for the closed-ticket report",
     "sessions": ["Mon AM", "Mon PM", "Tue AM", "Tue PM", "Wed", "Thu"],
     "segs": {"troubleshoot": seg(58, 41200, ("Chart clipped in Gotenberg print", 22), ("Helper model returned empty output", 19), ("Props failed the safety check", 17)),
              "fix": seg(64, 52300, ("Rebuilt the graph template", 30), ("Swapped the glare ball for a satellite", 12), ("Raised helper token limit", 22)),
              "security": seg(22, 9100, ("Allow-list check for drawn props", 14), ("Blocked DOCTYPE and entities", 8)),
              "speed": seg(18, 14400, ("Cached prop packs on the NUC", 10), ("Smaller render sizes", 8)),
              "brainstorm": seg(30, 27000, ("Tried a local model for props; too slow, none used", 12), ("Sketched the 60s neon set", 10), ("Read the Gotenberg print docs", 8))}},
    {"id": "T-1071", "closed": "5 Dec 2026", "title": "NAS share drops after every reboot",
     "sessions": ["Tue", "Wed AM", "Wed PM", "Fri"],
     "segs": {"troubleshoot": seg(96, 61000, ("Mount raced the network at boot", 40), ("Wrong SMB version in fstab", 31), ("Logs rotated before the error", 25)),
              "fix": seg(20, 12500, ("systemd automount with a network wait", 20)),
              "security": seg(35, 18200, ("Moved the share password to Proton Pass", 20), ("Read-only mount for the media share", 15)),
              "speed": seg(8, 3100, ("Cut boot wait from 90 s to 20 s", 8)),
              "brainstorm": seg(15, 9800, ("Looked at NFS instead; kept SMB", 9), ("Asked a second model for boot-order ideas", 6))}},
    {"id": "T-1074", "closed": "6 Dec 2026", "title": "Rename the Wi-Fi label on the dashboard",
     "sessions": ["Sat"],
     "segs": {"troubleshoot": seg(0.5, 300), "fix": seg(4, 2100, ("Changed one label", 4)), "security": seg(0.5, 200),
              "speed": seg(0.5, 150), "brainstorm": seg(1, 600, ("Picked the shorter name", 1))}},
]

tpl = (HERE / "pro.template.html").read_text(encoding="utf-8")
data = json.dumps({"corp": corp, "toons": toons, "tickets": TICKETS}).replace("</", "<\\/")
(OUT / "index.html").write_text(tpl.replace("__DATA__", data), encoding="utf-8")
print("wrote", OUT / "index.html", len(corp), "panels", len(toons), "characters")
