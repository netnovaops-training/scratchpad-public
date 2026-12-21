"""patch_page_snap.py - round 4 (2026-12-07): page_snap.py gets open-before, snap_for and a pages() return value.
Run on the NUC: python3 patch_page_snap.py ~/nuc-homelab/bin/page_snap.py   (backup at /tmp/page_snap.py.bak-r4)."""
import pathlib
import shutil
import sys

p = pathlib.Path(sys.argv[1])
shutil.copy(p, "/tmp/page_snap.py.bak-r4")
s = p.read_text()


def sub(old, new):
    """Replace one exact, unique block."""
    global s
    assert s.count(old) == 1, old[:60]
    s = s.replace(old, new)


sub('''    page_snap.py auto                   cron:''', '''    page_snap.py open-before            every open ticket with a page and no capture yet gets a "before" from ONE fresh
                                        run per page (12-07 round 4: ~15 pages serve ~560 tickets); row has from_page
    page_snap.py auto                   cron:''')
sub('''def pages():
    """Every page now, in parallel clones; writes ~/ticket-stats/snap/_pages/<key>-<stamp>.{json,jpg} and
    refreshes ~/ticket-stats/lighthouse.json through lh_collect.py (the ticket badges)."""''',
'''def pages():
    """Every page now, in parallel clones; writes ~/ticket-stats/snap/_pages/<key>-<stamp>.{json,jpg} and
    refreshes ~/ticket-stats/lighthouse.json through lh_collect.py (the ticket badges).
    Returns {key: (row, stamp)} for the pages that worked (12-07 round 4: open_before reuses them)."""
    got = {}''')
sub('''            row, img = trim(rep)
            (out / f"{key}-{stamp}.json").write_text(json.dumps(row, indent=1))''',
'''            row, img = trim(rep)
            got[key] = (row, stamp)
            (out / f"{key}-{stamp}.json").write_text(json.dumps(row, indent=1))''')
sub('''        subprocess.run([sys.executable, str(H / "nuc-homelab/bin/lh_collect.py"), tmp], check=False)
''', '''        subprocess.run([sys.executable, str(H / "nuc-homelab/bin/lh_collect.py"), tmp], check=False)
    return got


def open_before():
    """Round 4 (Jason 12-07: "lighthouse ... back date that speed of the tickets now and then again when it closes").
    One pages() run, then a "before" for every OPEN ticket whose page was measured and that has no capture at all.
    The row is the page's measurement (from_page names the _pages file; no screenshot copy, the page's .jpg is there)."""
    got, n = pages(), 0
    for t in tl.all_tickets():
        key, url = page_of(t)
        if not url or key not in got or captures(t["fields"]["ID"]):
            continue
        row, stamp = got[key]
        save(t["fields"]["ID"], "before", dict(row, from_page=f"{key}-{stamp}"), None, key)
        n += 1
    print(f"open-before: {n} open ticket(s) got a before from {len(got)} page(s)")
    return n


def _page_hist(key):
    """[(YYYYmmdd-HHMM, path)] of a page's measurements, oldest first."""
    return sorted((p.stem[len(key) + 1:], p) for p in (SNAP / "_pages").glob(f"{key}-*.json")
                  if re.fullmatch(r"\\d{8}-\\d{4}", p.stem[len(key) + 1:]))


def snap_for(tid, key, opened, closed=None):
    """Speed at open and at close for one ticket, back-dated (round 4). opened/closed = 'YYYY-MM-DD' or None.
    At open: the ticket's own first before/now capture, else the page's first measurement on or after `opened`
    (its earliest one if none is that late). At close: its own after (else latest mid) for a closed ticket, else the
    page's first measurement on or after `closed`; for an open ticket, the latest page measurement. Each side is
    {row, date (YYYYmmdd), how} with how = "measured" | "page check" | "earliest page check", or None."""
    caps = captures(tid)
    hist = _page_hist(key) if key else []

    def page_at(day, latest=False):
        if not hist:
            return None
        want = (day or "").replace("-", "")
        pick = hist[-1] if latest else next(((st, p) for st, p in hist if st[:8] >= want), hist[-1])
        return {"row": json.loads(pick[1].read_text()), "date": pick[0][:8], "how": "page check"}

    first = next((p for s, _, p in caps if s in ("before", "now")), None)
    if first:
        r = json.loads(first.read_text())
        at_open = {"row": r, "date": first.stem.split("-")[1], "how": "page check" if r.get("from_page") else "measured"}
    else:
        at_open = page_at(opened)
    if at_open and at_open["how"] == "page check" and opened and at_open["date"] > opened.replace("-", ""):
        at_open["how"] = "earliest page check"
    after = [p for s, _, p in caps if s == "after"] or ([p for s, _, p in caps if s == "mid"] if closed else [])
    if after:
        at_close = {"row": json.loads(after[-1].read_text()), "date": after[-1].stem.split("-")[1], "how": "measured"}
    else:
        at_close = page_at(closed) if closed else page_at(None, latest=True)
    if at_close and at_open and at_close["row"] == at_open["row"]:
        at_close = None   # the same single check: one dot, not two on top of each other
    return {"open": at_open, "close": at_close}
''')
sub('''    if a[:1] == ["snap"] and len(a) == 3:''', '''    if a == ["open-before"]:
        open_before()
        return
    if a[:1] == ["snap"] and len(a) == 3:''')
p.write_text(s)
print("patched", p)
