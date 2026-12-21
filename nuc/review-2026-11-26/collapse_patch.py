#!/usr/bin/env python3
"""collapse_patch.py - Abyss /new: each share's link list folds up (2026-11-26, Jason: "collapse the shared links and
make them expand when I click them and a notification that there are more than one").

Native <details>/<summary> (keyboard + screen reader for free, no new script surface under the strict CSP). Closed by
default; the summary reads "4 links" with a "3 live" badge when there is more than one link. The open/closed state
survives the list reload after a Revoke (kept per share id in OPEN_SHARES). Patches ~/nuc-homelab/abyss/static/send.js
and abyss.css in place (backups in ~/archive/2026-11-26/abyss-before-collapse/); refuses if an anchor is missing.
"""
import sys

ROOT = "/home/user/nuc-homelab/abyss/static/"
js = open(ROOT + "send.js", encoding="utf-8").read()
css = open(ROOT + "abyss.css", encoding="utf-8").read()

old_js = "  li.append(ul);\n"
new_js = """  if (s.links.length) {   // 11-26: the link list folds up; a badge says how many when there is more than one
    const det = document.createElement("details"); det.className = "sgroup";
    const sum = document.createElement("summary"), live = s.links.filter(g => g.state === "live").length;
    const lab = document.createElement("span"); lab.textContent = s.links.length === 1 ? "1 link" : s.links.length + " links";
    sum.append(lab);
    if (s.links.length > 1) {
      const bd = document.createElement("span"); bd.className = "badge"; bd.textContent = live + " live";
      sum.append(bd);
    }
    det.open = OPEN_SHARES.has(s.id);
    det.ontoggle = () => { if (det.open) OPEN_SHARES.add(s.id); else OPEN_SHARES.delete(s.id); };
    det.append(sum, ul); li.append(det);
  }
"""
anchor_fn = "async function shareRow(s, owner) {\n"
if js.count(old_js) != 1 or js.count(anchor_fn) != 1 or "OPEN_SHARES" in js:
    sys.exit("send.js anchors not as expected (or already patched)")
js = js.replace(old_js, new_js).replace(
    anchor_fn, "const OPEN_SHARES = new Set();   // share ids whose link list is unfolded (kept across reloads)\n" + anchor_fn)

old_css = "ul.slinks{margin:8px 0 0;"
new_css = """.sgroup{margin:8px 0 0}
.sgroup>summary{min-height:44px;display:flex;align-items:center;gap:8px;cursor:pointer;list-style:none;color:var(--ink);
  font-weight:600;font-size:.95rem;border-radius:12px;padding:0 4px}
.sgroup>summary::-webkit-details-marker{display:none}
.sgroup>summary::before{content:"\\25B8";color:var(--accent);transition:transform .15s}
.sgroup[open]>summary::before{transform:rotate(90deg)}
.sgroup>summary:focus-visible{outline:2px solid var(--ring);outline-offset:2px}
.badge{padding:3px 10px;border-radius:999px;background:var(--accent);color:var(--on-accent);font-size:.8rem;font-weight:700;line-height:1.3}
@media (prefers-reduced-motion:reduce){.sgroup>summary::before{transition:none}}
ul.slinks{margin:4px 0 0;"""
if css.count(old_css) != 1 or ".sgroup" in css:
    sys.exit("abyss.css anchor not as expected (or already patched)")
css = css.replace(old_css, new_css)
open(ROOT + "send.js", "w", encoding="utf-8").write(js)
open(ROOT + "abyss.css", "w", encoding="utf-8").write(css)
print("patched send.js + abyss.css")
