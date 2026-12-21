"""patch_pics.py - follow-along pictures (P2-UI-one-ticket-app-beta part 9, 2026-12-09).

Jason 12-09: "I need to see what changed. Can we have the pc follow along or the nuc or the pi or you when doing
tickets. Send the image ... upload it to the ticket." Any machine (or Claude) that can ssh to the NUC uploads a picture:
    <image bytes> | ssh server@100.64.0.10 ~/nuc-homelab/bin/ticket_pic.py NAME|NO "caption" [--url U] [--by WHO]
It goes through case_page.save_pic (same store, checks and limits as Jason's own uploads, ~/ticket-stats/pics/<NO>/)
plus a caption in captions.json. The app's Pictures tab and the PDF show them in order under "While working".
Run on the NUC: python3 patch_pics.py (backups *.bak-pics-20261209).
"""
import pathlib
import shutil

H = pathlib.Path.home()


def edit(path, pairs):
    p = H / path
    shutil.copy2(p, p.with_name(p.name + ".bak-pics-20261209"))
    s = p.read_text()
    for old, new in pairs:
        assert s.count(old) == 1, (path, old[:70])
        s = s.replace(old, new)
    p.write_text(s)
    print("patched", path)


edit("learning-src/case_page.py", [
    ('''    return [{"file": f.name, "kb": round(f.stat().st_size / 1024)} for f in fs]''',
     '''    caps = captions(tid)   # 12-09: follow-along pictures carry a caption, the page it shows, and who took it
    return [dict({"file": f.name, "kb": round(f.stat().st_size / 1024)}, **caps.get(f.name, {})) for f in fs]


def captions(tid):
    """{file: {caption, url, by, taken}} from pics/<ID>/captions.json (12-09 follow-along pictures), else {}."""
    try:
        return json.loads((PICS / str(tid) / "captions.json").read_text())
    except (OSError, ValueError):
        return {}


def set_caption(tid, fn, caption, url="", by=""):
    """Store one picture's caption (plain text, 300 chars) next to it; atomic write."""
    import datetime as _dt
    caps = captions(tid)
    caps[fn] = {"caption": " ".join(str(caption).split())[:300], "url": str(url)[:300], "by": str(by)[:40],
                "taken": _dt.datetime.now().strftime("%Y-%m-%d %H:%M")}
    tmp = PICS / str(tid) / ".captions.tmp"
    tmp.write_text(json.dumps(caps, indent=1))
    os.replace(tmp, PICS / str(tid) / "captions.json")'''),
])

(H / "nuc-homelab/bin/ticket_pic.py").write_text(r'''#!/usr/bin/env python3
"""ticket_pic.py - put one picture on a ticket from stdin (2026-12-09, P2-UI-one-ticket-app-beta part 9).

Jason 12-09: "I need to see what changed ... have the pc follow along or the nuc or the pi or you when doing tickets
... upload it to the ticket." Used while working a ticket, after each step that changes something you can see:
    <png/jpeg bytes> | ssh server@100.64.0.10 ~/nuc-homelab/bin/ticket_pic.py NAME|NO "what it shows" [--url U] [--by W]
PC helper that signs in and takes the shot: D:\scratchpad\tools\ticket_shot.py.
Same store and checks as Jason's uploads (case_page.save_pic: type from magic bytes, 8 MB, 60 per ticket, sha256 name,
a repeat upload is a no-op). Prints the file name; exit 1 with the reason on any refusal.
"""
import argparse
import json
import sys

sys.path.insert(0, "/home/user/learning-src")
import case_page as cp  # noqa: E402
import tickets_lib as tl  # noqa: E402

MAX = 8 * 1024 * 1024


def main(a):
    ap = argparse.ArgumentParser()
    ap.add_argument("ticket"), ap.add_argument("caption")
    ap.add_argument("--url", default=""), ap.add_argument("--by", default="claude")
    o = ap.parse_args(a)
    tid = o.ticket if o.ticket.isdigit() else tl.read(o.ticket)["fields"].get("ID", "")
    data = sys.stdin.buffer.read(MAX + 1)
    if len(data) > MAX:
        print("refused: picture over 8 MB", file=sys.stderr)
        return 1
    code, body = cp.save_pic(int(tid), data)
    r = json.loads(body)
    if code != 200:
        print(f"refused: {r.get('error')}", file=sys.stderr)
        return 1
    cp.set_caption(int(tid), r["file"], o.caption, o.url, o.by)
    print(r["file"] + (" (already there, caption updated)" if r.get("dup") else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
''')
(H / "nuc-homelab/bin/ticket_pic.py").chmod(0o755)
print("wrote nuc-homelab/bin/ticket_pic.py")

edit("nuc-homelab/tickets-app/preview/graphs.js", [
    ('''function shotsPanel(shots, card){''',
     '''// 12-09 part 9: pictures taken while the ticket was worked (ticket_pic.py / Jason's uploads), in order, captioned
function workPics(c){
  const ps = (c?.pics || []);
  if (!ps.length) return "";
  const fig = (p, i) => `<li><button type="button" class="shot" data-shot="${esc(`api/case/${c.id}/pic/${p.file}`)}" data-cap="${esc(`${i + 1}. ${p.caption || "Picture"}${p.taken ? `, ${p.taken}` : ""}${p.url ? ` (${p.url})` : ""}`)}">
      <img src="${esc(`api/case/${c.id}/pic/${p.file}`)}" alt="${esc(p.caption || `Picture ${i + 1}`)}" loading="lazy"><span><b>${i + 1}.</b> ${esc(p.caption || "Picture")}${p.taken ? ` <i class="dim">${esc(p.taken)}</i>` : ""}</span></button></li>`;
  return `<h3 class="mini">While working</h3><ul class="shots work">${ps.map(fig).join("")}</ul>`;
}
function shotsPanel(shots, card){'''),
])
edit("nuc-homelab/tickets-app/preview/ticket.js", [
    ('''${evidenceCard(c, T)}${shotsPanel(T?.shots, !!evidenceCard(c, T))}''',
     '''${evidenceCard(c, T)}${workPics(c)}${shotsPanel(T?.shots, !!(evidenceCard(c, T) || (c.pics || []).length))}'''),
    ('''Pictures<em>${(T?.shots || []).length + (evidenceCard(c, T) ? 1 : 0)}</em>''',
     '''Pictures<em>${(T?.shots || []).length + (c.pics || []).length + (evidenceCard(c, T) ? 1 : 0)}</em>'''),
])
edit("nuc-homelab/tickets-app/preview/app.css", [
    (".shots{list-style:none;",
     ".shots.work{grid-template-columns:repeat(auto-fill,minmax(220px,1fr))}.shots.work img{width:100%;height:auto;max-height:420px;object-fit:contain;object-position:top}\n.shots{list-style:none;"),
])
