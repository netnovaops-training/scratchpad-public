"""Magazine-page ticket report demo (2026-12-07). Pages = the five tags (#troubleshoot #fix #security #speed
#brainstorm); tapping a page turns it over to an off-white back with time badges, tag-specific detail (security: reference,
before/after, mitigation steps; speed: scores and the code diff; programming: scripts and minutes; troubleshooting:
attempts and log excerpts; brainstorming: how it helped) and a bracket wire down to the tagged log lines.

Usage: py -3.14 build_mag.py OUT_DIR [TEMPLATE]   (reuses the panel JPGs that build_pro.py writes into OUT_DIR/img, building them
if missing). All ticket numbers are SAMPLE data shaped like the proposed tagged done.md entries.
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
    dst = OUT / "img" / f"{c['num']}.jpg"
    if not dst.exists():
        Image.open(HERE / "renders40" / f"{c['num']}.png").convert("RGB").resize((960, 640), Image.LANCZOS).save(dst, quality=80)
# main colour of each panel (circular mean hue of bright, saturated pixels): the garden pages show a panel in its
# real dark colours only when it matches the page's colour, so it never looks out of place.
import math
for c in corp:
    im = Image.open(OUT / "img" / f"{c['num']}.jpg").convert("HSV").resize((96, 64))
    px = [(h, s, v) for h, s, v in (im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata()) if s > 90 and v > 110]
    if len(px) < 40:
        c["hue"] = None
    else:
        x = sum(math.cos(h / 255 * 2 * math.pi) for h, _, _ in px); y = sum(math.sin(h / 255 * 2 * math.pi) for h, _, _ in px)
        c["hue"] = round(math.degrees(math.atan2(y, x)) % 360)
toons = [{"id": p["id"], "role": p["role"], "name": p["name"], "svg": p["svg"]}
         for p in json.loads((HERE / "moonwalk-props.json").read_text(encoding="utf-8")) if not check(p["svg"])]


def seg(tok, *items):
    return {"min": sum(i["min"] for i in items), "tok": tok, "items": list(items)}


T1060 = {
    "id": "T-1060", "closed": "7 Dec 2026", "closedIso": "2026-12-07",
    "title": "Moon walk graph for the closed-ticket report",
    "sessions": ["Mon AM", "Mon PM", "Tue AM", "Tue PM", "Wed", "Thu"],
    "segs": {
        "troubleshoot": seg(41200,
            {"title": "Chart clipped in the print render", "min": 22, "outcome": "Cause found",
             "what": "Gotenberg printed at a different page width than the browser, so the right edge of the graph fell off.",
             "log": "gotenberg | chromium: page width 816px, content 1180px\nreport  | overflow-x: hidden on .chart"},
            {"title": "Helper model returned empty output", "min": 19, "outcome": "Cause found",
             "what": "A 7,000-token limit cut every answer off before the drawing began.",
             "log": "delegate_batch | tier=cheap-code max_tokens=7000 -> output ''\ndelegate_batch | max_tokens=24000 -> 4 props"},
            {"title": "Props failed the safety check", "min": 17, "outcome": "Dead end, then fixed",
             "what": "One prop used fill-opacity, which the allow-list does not accept; rewritten as opacity."}),
        "fix": seg(52300,
            {"title": "Rebuilt the graph template", "min": 30, "where": "index.template.html", "lines": "+212 / -64",
             "what": "New moon-strip graph with the props placed on the line by role."},
            {"title": "Prop gallery and safety check", "min": 22, "where": "build_gallery.py", "lines": "+138 / -0",
             "what": "Allow-list check for every drawn prop and the review gallery."},
            {"title": "Satellite in place of the glare ball", "min": 12, "where": "index.template.html", "lines": "+41 / -19",
             "what": "Swapped one prop and re-lit it from the upper left."}),
        "security": seg(9100,
            {"title": "Untrusted SVG from helper models", "min": 14, "ref": "CWE-611 (XML external entities)", "sev": "Medium",
             "where": "build_gallery.py check()",
             "before": "Helper-model SVG parsed as XML with no limits; a DOCTYPE could pull in a file or blow up memory.",
             "after": "Any <! or <? is refused before parsing; only 8 tags and 24 attributes pass; colours must be plain hex.",
             "steps": ["Refuse DOCTYPE, entities and processing instructions", "Allow-list tags and attributes", "Reject anything that is not a plain colour or number", "Show rejected props with the reason, never draw them"]},
            {"title": "Script injection through prop names", "min": 8, "ref": "CWE-79 (cross-site scripting)", "sev": "Low",
             "where": "gallery templates",
             "before": "Prop names went into the page with innerHTML.",
             "after": "Names are escaped; the JSON is embedded with </ escaped.",
             "steps": ["Escape text before it reaches innerHTML", "Escape </ inside embedded JSON"]}),
        "speed": seg(14400,
            {"title": "Props cached on the NUC", "min": 10, "metric": "seconds to build a report", "before": "9.1", "after": "3.2", "gain": 65,
             "note": "Packs load once from disk instead of being rebuilt per report.",
             "diff": ["- props = [draw(p) for p in pack]", "+ props = cache.get(pack_key) or cache.put(pack_key, [draw(p) for p in pack])"]},
            {"title": "Smaller panel images", "min": 8, "metric": "MB per report page", "before": "48", "after": "2.4", "gain": 95,
             "note": "1200 px PNG renders saved as 960 px JPG at quality 80.",
             "diff": ["- shutil.copy(src, dst)", "+ Image.open(src).convert('RGB').resize((960, 640)).save(dst, quality=80)"]}),
        "brainstorm": seg(27000,
            {"title": "Local model for drawing props", "min": 12, "helped": "Too slow to use, but it showed the prompt shape that worked on the paid model."},
            {"title": "Sketched the 60s neon set", "min": 10, "helped": "Became the Neon 60s pack (props 21 to 40)."},
            {"title": "Read the Gotenberg print docs", "min": 8, "helped": "Explained the page-width cut-off, which made the print fix quick."}),
    },
    "logs": [
        {"k": "troubleshoot", "ts": "Mon 09:14", "text": "gotenberg render: graph clipped at 816px"},
        {"k": "troubleshoot", "ts": "Mon 09:31", "text": "delegate_batch: empty output at max_tokens=7000"},
        {"k": "troubleshoot", "ts": "Mon 10:02", "text": "check(): G rejected, attribute fill-opacity not allowed"},
        {"k": "fix", "ts": "Mon 13:20", "text": "index.template.html: moon strip + role placement"},
        {"k": "fix", "ts": "Tue 10:05", "text": "build_gallery.py: 20 of 20 props ok"},
        {"k": "fix", "ts": "Tue 15:40", "text": "report-1060.html rebuilt, satellite in"},
        {"k": "security", "ts": "Tue 11:12", "text": "check(): refuse '<!' and '<?' before parsing"},
        {"k": "security", "ts": "Tue 11:26", "text": "gallery: names escaped, '</' escaped in JSON"},
        {"k": "speed", "ts": "Wed 14:02", "text": "report build 9.1 s -> 3.2 s (packs cached)"},
        {"k": "speed", "ts": "Wed 14:19", "text": "panel images 48 MB -> 2.4 MB"},
        {"k": "brainstorm", "ts": "Mon 16:40", "text": "local model: 1 prop in 4 min, dropped"},
        {"k": "brainstorm", "ts": "Thu 09:05", "text": "neon set sketched, 20 ideas"},
    ],
}

T1071 = {
    "id": "T-1071", "closed": "5 Dec 2026", "closedIso": "2026-12-05",
    "title": "NAS share drops after every reboot",
    "sessions": ["Tue", "Wed AM", "Wed PM", "Fri"],
    "segs": {
        "troubleshoot": seg(61000,
            {"title": "Mount raced the network at boot", "min": 40, "outcome": "Cause found",
             "what": "fstab mounted the share before the network was up, so it failed and never retried.",
             "log": "systemd | mnt-nas.mount: Mount process exited, code=32\nkernel  | CIFS: VFS: Error connecting to socket"},
            {"title": "Wrong SMB version in fstab", "min": 31, "outcome": "Dead end",
             "what": "vers=3.0 vs 3.1.1 made no difference once the boot order was fixed."},
            {"title": "Logs rotated before the error", "min": 25, "outcome": "Worked around",
             "what": "journald kept only one boot; turned on persistent logs to catch the next failure."}),
        "fix": seg(12500,
            {"title": "Automount with a network wait", "min": 20, "where": "/etc/fstab", "lines": "+1 / -1",
             "what": "x-systemd.automount and _netdev, so the share mounts when first used."}),
        "security": seg(18200,
            {"title": "Share password in plain text", "min": 20, "ref": "CWE-256 (plaintext password storage)", "sev": "High",
             "where": "/etc/fstab",
             "before": "username= and password= written straight into fstab, readable by every user.",
             "after": "Credentials file owned by root, mode 600, filled from Proton Pass at boot.",
             "steps": ["Move the password to Proton Pass", "Write a root-only credentials file at boot", "Point fstab at credentials=", "Rotate the old password"]},
            {"title": "Media share mounted read-write", "min": 15, "ref": "Least privilege", "sev": "Medium",
             "where": "/etc/fstab",
             "before": "Every container could change or delete media.",
             "after": "Media share mounted read-only; only the download box can write.",
             "steps": ["Mount the media share with ro", "Give write access only to the downloader"]}),
        "speed": seg(3100,
            {"title": "Boot no longer waits on the NAS", "min": 8, "metric": "seconds of boot wait", "before": "90", "after": "20", "gain": 78,
             "note": "The 90-second mount timeout is gone; the share mounts on first use.",
             "diff": ["- //nas/media /mnt/nas cifs vers=3.0,credentials=/root/.nas 0 0",
                      "+ //nas/media /mnt/nas cifs vers=3.1.1,credentials=/root/.nas,ro,_netdev,x-systemd.automount 0 0"]}),
        "brainstorm": seg(9800,
            {"title": "Looked at NFS instead", "min": 9, "helped": "Kept SMB, but the NFS notes showed the automount option."},
            {"title": "Asked a second model for boot-order ideas", "min": 6, "helped": "Pointed at network-online.target."}),
    },
    "logs": [
        {"k": "troubleshoot", "ts": "Tue 21:03", "text": "mnt-nas.mount failed, code=32"},
        {"k": "troubleshoot", "ts": "Wed 09:40", "text": "journald: persistent storage on"},
        {"k": "fix", "ts": "Wed 14:12", "text": "fstab: x-systemd.automount,_netdev"},
        {"k": "security", "ts": "Wed 15:01", "text": "credentials file 600 root:root, password from pass://"},
        {"k": "security", "ts": "Wed 15:20", "text": "media share remounted ro"},
        {"k": "speed", "ts": "Fri 08:30", "text": "boot to login 1m52s -> 0m42s"},
        {"k": "brainstorm", "ts": "Tue 22:10", "text": "NFS vs SMB notes"},
    ],
}

T1074 = {
    "id": "T-1074", "closed": "6 Dec 2026", "closedIso": "2026-12-06",
    "title": "Rename the Wi-Fi label on the dashboard",
    "sessions": ["Sat"],
    "segs": {
        "troubleshoot": seg(300, {"title": "Found which file holds the label", "min": .5, "outcome": "Cause found", "what": "One grep."}),
        "fix": seg(2100, {"title": "Changed one label", "min": 4, "where": "dashboard.html", "lines": "+1 / -1", "what": "Wi-Fi label renamed."}),
        "security": seg(200, {"title": "No secrets touched", "min": .5, "ref": "None", "sev": "None", "where": "dashboard.html",
                              "before": "Label only.", "after": "Label only.", "steps": ["Checked the diff for secrets"]}),
        "speed": seg(150, {"title": "No speed change", "min": .5, "metric": "ms page load", "before": "310", "after": "310", "gain": 0,
                           "note": "Text change only.", "diff": ['- <span>WiFi 2</span>', '+ <span>Upstairs Wi-Fi</span>']}),
        "brainstorm": seg(600, {"title": "Picked the shorter name", "min": 1, "helped": "Fits on the phone layout."}),
    },
    "logs": [{"k": "fix", "ts": "Sat 10:02", "text": "dashboard.html label renamed"}],
}

tpl = (HERE / (sys.argv[2] if len(sys.argv) > 2 else "mag.template.html")).read_text(encoding="utf-8")   # mag2.template.html = premium version
data = json.dumps({"corp": corp, "toons": toons, "tickets": [T1060, T1071, T1074]}).replace("</", "<\\/")
(OUT / "index.html").write_text(tpl.replace("__DATA__", data), encoding="utf-8")
print("wrote", OUT / "index.html")
