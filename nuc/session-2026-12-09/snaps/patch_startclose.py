"""patch_startclose.py - P2-UI-one-ticket-app-beta part 8 (2026-12-09): pictures only at start and close.

Jason 12-09: "I just need one when the page changed starts and closes the ticket." So:
- page_snap.auto(): only the "before" (start) capture; no "mid" per finished part.
- page_snap.pages(): daily run keeps the speed numbers (graph), writes no daily picture anymore.
- tickets_app._shots(): the ticket's own start + close pictures (mid hidden). A missing side falls back to the old
  daily page picture nearest the open / close date, marked "page check". The 14-day daily strip is gone.
The close picture still comes from closed_pdf at the real close (after the 10-min cool-down).
Run on the NUC: python3 patch_startclose.py (backups *.bak-startclose-20261209).
"""
import pathlib
import shutil

H = pathlib.Path.home()


def edit(path, pairs):
    p = H / path
    shutil.copy2(p, p.with_name(p.name + ".bak-startclose-20261209"))
    s = p.read_text()
    for old, new in pairs:
        assert s.count(old) == 1, (path, old[:70])
        s = s.replace(old, new)
    p.write_text(s)
    print("patched", path)


edit("nuc-homelab/bin/page_snap.py", [
    ('''        # a mid capture per FINISHED part (12-07: counting every Part line also fired on part-add)
        parts = [h for h in t["history"] if h.startswith("Part:") and " finished" in h]
        last_mid = sum(1 for s, _, _ in caps if s == "mid")
        stage = "before" if not any(s == "before" for s, _, _ in caps) else ("mid" if len(parts) > last_mid else "")''',
     '''        # 12-09 (Jason): start + close pictures only. WAS also a "mid" per finished part (12-07).
        stage = "before" if not any(s == "before" for s, _, _ in caps) else ""'''),
    ('''            if img:
                (out / f"{key}-{stamp}.jpg").write_bytes(img)
            print(f"{key}: {line(row)}")''',
     '''            # 12-09 (Jason): no daily picture, numbers only (speed graph). Old daily .jpg files stay as the
            # start/close fallback for tickets without their own capture (tickets_app._shots).
            print(f"{key}: {line(row)}")'''),
])

edit("learning-src/tickets_app.py", [
    ('''        out["shots"] = _shots(tid, key, page_snap)''',
     '''        out["shots"] = _shots(tid, key, page_snap, c.get("created") or None, out["closed_on"])'''),
    ('''def _shots(tid, key, page_snap):''',
     '''def _shots(tid, key, page_snap, opened=None, closed=None):'''),
    ('''    if key:
        for st, p in page_snap._page_hist(key)[-14:]:
            name, signed = _signed(p)
            if p.with_name(name + ".jpg").exists():
                out.append({"src": f"api/shot/_pages/{name}.jpg", "date": f"{st[:4]}-{st[4:6]}-{st[6:8]}",
                            "stage": "daily", "perf": json.loads(p.read_text()).get("perf"), "own": False,
                            "signed": signed})
    return out''',
     '''    # 12-09 (Jason): start + close only. Keep the first start and the last close; mid pictures stay on disk.
    starts = [s for s in out if s["stage"] in ("before", "now")][:1]
    ends = [s for s in out if s["stage"] == "after"][-1:]
    out = starts + ends
    if key and (not starts or (closed and not ends)):
        hist = [(st, p) for st, p in page_snap._page_hist(key) if p.with_name(_signed(p)[0] + ".jpg").exists()]

        def near(day, stage):   # first daily picture on or after the day, else the newest before it
            want = (day or "").replace("-", "")
            st, p = next(((st, p) for st, p in hist if st[:8] >= want), hist[-1])
            name, signed = _signed(p)
            return {"src": f"api/shot/_pages/{name}.jpg", "date": f"{st[:4]}-{st[4:6]}-{st[6:8]}", "stage": stage,
                    "perf": json.loads(p.read_text()).get("perf"), "own": False, "signed": signed, "how": "page check"}
        if hist and not starts:
            out.insert(0, near(opened, "before"))
        if hist and closed and not ends:
            out.append(near(closed, "after"))
        if len(out) == 2 and out[0]["src"] == out[1]["src"]:
            out = out[:1]   # one daily picture covers both: show it once
    return out'''),
])
