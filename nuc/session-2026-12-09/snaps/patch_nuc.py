"""patch_nuc.py - signed-in screenshots, NUC side (2026-12-09, Jason: "You have my password" + "Run from the PC").

page_snap.py: new mode `signin-todo` lists captures that landed on the sign-in page and have no signed-in copy yet.
tickets_app.py: the Screenshots tab prefers <stem>-signed.jpg (made by the PC's snap_signed_in.py) and says when it
was taken; the shot route accepts the -signed name. graphs.js: the caption says "signed in, <date>".
Run on the NUC: python3 patch_nuc.py (backups *.bak-signed-20261209 first; every edit asserts its anchor once).
"""
import pathlib
import shutil

H = pathlib.Path.home()


def edit(path, pairs):
    p = H / path
    shutil.copy2(p, p.with_name(p.name + ".bak-signed-20261209"))
    s = p.read_text()
    for old, new in pairs:
        assert s.count(old) == 1, (path, old[:60])
        s = s.replace(old, new)
    p.write_text(s)
    print("patched", path)


edit("nuc-homelab/bin/page_snap.py", [(
    """def main(a):
    if a == ["open-before"]:""",
    '''def signin_todo():
    """12-09: captures that landed on the sign-in page and have no signed-in copy yet, as [{dir, stem, url}].
    The PC (D:\\\\scratchpad\\\\tools\\\\snap_signed_in.py) signs in as Jason, shoots each url at the same 412 px width and
    copies <stem>-signed.jpg + .json back next to the capture. WAS: 237 of 436 captures showed only the sign-in page."""
    out = []
    for p in sorted(SNAP.glob("*/*.json")):
        if p.stem.endswith("-signed") or p.with_name(p.stem + "-signed.jpg").exists():
            continue
        try:
            r = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        if r.get("signed_out_redirect") and str(r.get("url", "")).startswith("https://example.com/"):
            out.append({"dir": p.parent.name, "stem": p.stem, "url": r["url"]})
    return out


def main(a):
    if a == ["signin-todo"]:
        print(json.dumps(signin_todo()))
        return
    if a == ["open-before"]:'''), (
    '''        m = re.match(r"(before|mid|after|now)-(\\d{8}-\\d{4})$", p.stem)''',
    '''        m = re.match(r"(before|mid|after|now)-(\\d{8}-\\d{4})$", p.stem)   # -signed.json copies do not match''')])

edit("learning-src/tickets_app.py", [(
    r'''_SHOT = re.compile(r"/beta/api/shot/(\d{1,6}|_pages)/((?:before|mid|after|now)-\d{8}-\d{4}|[a-z0-9-]{1,40}-\d{8}-\d{4})\.jpg")''',
    r'''_SHOT = re.compile(r"/beta/api/shot/(\d{1,6}|_pages)/((?:before|mid|after|now)-\d{8}-\d{4}(?:-signed)?|[a-z0-9-]{1,40}-\d{8}-\d{4}(?:-signed)?)\.jpg")'''), (
    '''def _shots(tid, key, page_snap):
    """Round 5 screenshots: the ticket's own captures, then the page's last 14 daily shots; only files that exist."""
    out = []
    for stage, st, p in page_snap.captures(str(tid)):
        if p.with_suffix(".jpg").exists():
            r = json.loads(p.read_text())
            out.append({"src": f"api/shot/{tid}/{p.stem}.jpg", "date": f"{st[:4]}-{st[4:6]}-{st[6:8]}", "stage": stage,
                        "perf": r.get("perf"), "own": True})
    if key:
        for st, p in page_snap._page_hist(key)[-14:]:
            if p.with_suffix(".jpg").exists():
                out.append({"src": f"api/shot/_pages/{p.stem}.jpg", "date": f"{st[:4]}-{st[4:6]}-{st[6:8]}",
                            "stage": "daily", "perf": json.loads(p.read_text()).get("perf"), "own": False})
    return out''',
    '''def _signed(p):
    """12-09: (name, signed-in date) of the PC's signed-in copy of capture p, else (p's own name, None)."""
    s = p.with_name(p.stem + "-signed.json")
    if p.with_name(p.stem + "-signed.jpg").exists() and s.exists():
        try:
            return p.stem + "-signed", str(json.loads(s.read_text()).get("taken", ""))[:10] or None
        except (OSError, ValueError):
            pass
    return p.stem, None


def _shots(tid, key, page_snap):
    """Round 5 screenshots: the ticket's own captures, then the page's last 14 daily shots; only files that exist.
    12-09: a capture that hit the sign-in page shows the PC's signed-in copy when there is one (signed = its date)."""
    out = []
    for stage, st, p in page_snap.captures(str(tid)):
        name, signed = _signed(p)
        if p.with_name(name + ".jpg").exists():
            r = json.loads(p.read_text())
            out.append({"src": f"api/shot/{tid}/{name}.jpg", "date": f"{st[:4]}-{st[4:6]}-{st[6:8]}", "stage": stage,
                        "perf": r.get("perf"), "own": True, "signed": signed})
    if key:
        for st, p in page_snap._page_hist(key)[-14:]:
            name, signed = _signed(p)
            if p.with_name(name + ".jpg").exists():
                out.append({"src": f"api/shot/_pages/{name}.jpg", "date": f"{st[:4]}-{st[4:6]}-{st[6:8]}",
                            "stage": "daily", "perf": json.loads(p.read_text()).get("perf"), "own": False,
                            "signed": signed})
    return out''')])

edit("nuc-homelab/tickets-app/preview/graphs.js", [(
    '''data-cap="${esc(`${s.stage === "daily" ? "Daily check" : s.stage}, ${s.date}${s.perf != null ? `, performance ${s.perf}` : ""}`)}">''',
    '''data-cap="${esc(`${s.stage === "daily" ? "Daily check" : s.stage}, ${s.date}${s.perf != null ? `, performance ${s.perf}` : ""}${s.signed ? ` (picture signed in, ${s.signed})` : ""}`)}">'''), (
    '''<span>${esc(s.stage === "daily" ? s.date : `${s.stage}, ${s.date}`)}${s.perf != null ? ` <b>${s.perf}</b>` : ""}</''',
    '''<span>${esc(s.stage === "daily" ? s.date : `${s.stage}, ${s.date}`)}${s.perf != null ? ` <b>${s.perf}</b>` : ""}${s.signed ? ` <i class="dim">signed in ${esc(s.signed)}</i>` : ""}</''')])
