"""patch_r5_backend.py - round 5 (2026-12-07): screenshots, page speed history, findings in the beta ticket API.
Run on the NUC: python3 patch_r5_backend.py   (backups /tmp/*.bak-r5)
1. page_snap.py: page_history(key) -> [{date, stamp, perf, a11y, bp, seo}] oldest first.
2. beta_preview.py: payload gets shots / history / refs / findings; new GET /beta/api/shot/<ID|_pages>/<file>.jpg
   (strict names: only files that exist under ~/ticket-stats/snap/<dir>/, no other characters, no '..').
"""
import pathlib
import shutil

H = pathlib.Path.home()


def patch(p, pairs):
    """Apply exact unique replacements to one file after a backup."""
    shutil.copy(p, f"/tmp/{p.name}.bak-r5")
    s = p.read_text()
    for old, new in pairs:
        assert s.count(old) == 1, (p.name, old[:60])
        s = s.replace(old, new)
    p.write_text(s)
    print("patched", p)


patch(H / "nuc-homelab/bin/page_snap.py", [('''def snap_for(tid, key, opened, closed=None):''', '''def page_history(key, limit=60):
    """Round 5 (Jason 12-07: "a lighthouse graph in speed ... show trends"): the page's checks, oldest first,
    as [{date: YYYY-MM-DD, stamp, perf, a11y, bp, seo}] (a check that failed has no scores and is skipped)."""
    out = []
    for st, p in _page_hist(key)[-limit:] if key else []:
        try:
            r = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        if r.get("perf") is None:
            continue
        out.append({"date": f"{st[:4]}-{st[4:6]}-{st[6:8]}", "stamp": st,
                    **{k: r.get(k) for k in ("perf", "a11y", "bp", "seo")}})
    return out


def snap_for(tid, key, opened, closed=None):''')])

patch(H / "learning-src/beta_preview.py", [
    ('''PDFDIR = H / "ticket-stats/beta-pdf"''', '''PDFDIR = H / "ticket-stats/beta-pdf"
SNAP = H / "ticket-stats/snap"
# Round 5: screenshots. Dir = a ticket number or _pages; file = page_snap's own names only.
_SHOT = re.compile(r"/beta/api/shot/(\d{1,6}|_pages)/((?:before|mid|after|now)-\d{8}-\d{4}|[a-z0-9-]{1,40}-\d{8}-\d{4})\.jpg")'''),
    ('''    out = {"case": c, "brief": None, "speed": None, "page": None, "closed_on": _closed_on(t), "ai_text": t["text"]}''',
     '''    out = {"case": c, "brief": None, "speed": None, "page": None, "closed_on": _closed_on(t), "ai_text": t["text"],
           "shots": [], "history": [], "findings": None}'''),
    ('''        out["speed"] = page_snap.snap_for(str(tid), key, c.get("created") or None, out["closed_on"])
    except Exception as e:  # noqa: BLE001
        out["speed_error"] = type(e).__name__''', '''        out["speed"] = page_snap.snap_for(str(tid), key, c.get("created") or None, out["closed_on"])
        out["history"] = page_snap.page_history(key)
        out["shots"] = _shots(tid, key, page_snap)
    except Exception as e:  # noqa: BLE001
        out["speed_error"] = type(e).__name__
    try:
        import sec_findings
        out["findings"] = sec_findings.for_ticket(t, out["brief"], out["page"], c.get("created"), out["closed_on"])
    except ImportError:
        pass   # collector not installed yet: the page says "no findings matched yet"
    except Exception as e:  # noqa: BLE001
        out["findings_error"] = type(e).__name__'''),
    ('''def ticket_pdf(tid):''', '''def _shots(tid, key, page_snap):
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
    return out


def shot(m):
    """One screenshot by allow-listed name; the resolved file must sit directly in SNAP/<dir>."""
    d, name = m.group(1), m.group(2)
    p = (SNAP / d / f"{name}.jpg")
    try:
        if p.resolve().parent != (SNAP / d).resolve() or not p.is_file():
            return (404, '{"error":"no such screenshot"}', "application/json")
        return (200, p.read_bytes(), "image/jpeg")
    except OSError:
        return (404, '{"error":"no such screenshot"}', "application/json")


def ticket_pdf(tid):'''),
    ('''    m = re.fullmatch(r"/beta/api/ticket/(\d{1,6})(/pdf)?", path)''', '''    s = _SHOT.fullmatch(path)
    if s:
        return shot(s)
    if path.startswith("/beta/api/shot/"):
        return (404, '{"error":"no such screenshot"}', "application/json")
    m = re.fullmatch(r"/beta/api/ticket/(\d{1,6})(/pdf)?", path)'''),
])
