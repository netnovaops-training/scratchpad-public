"""patch_r8_backend.py - device filter + Resolved data for the beta (round 8, 2026-12-08). Run on the NUC:
python3 patch_r8_backend.py
1. tickets_v2.device(t): the Target Device / Env field as a list of NUC / PC / Pi 5 / NAS, ["All machines"], or
   ["Other"] (not recorded / anything else).
2. progress_page.rows(): "dev" per row, and "fixed" (first sentence of the Resolved note) for closed tickets.
3. beta_preview.ticket_json(): "resolved" (ticket_resolved.get) for closed tickets."""
import pathlib

H = pathlib.Path.home()


def patch(p, pairs):
    """Replace each old string (must occur exactly once) and write the file."""
    s = p.read_text()
    for old, new in pairs:
        assert s.count(old) == 1, (p.name, old[:60])
        s = s.replace(old, new)
    p.write_text(s)
    print("patched", p.name)


patch(H / "nuc-homelab/bin/tickets_v2.py", [(
    "# --- address tree ---",
    '''DEVICES = (("NUC", r"\\bnuc\\b"), ("PC", r"\\bpc\\b"), ("Pi 5", r"\\bpi\\s*5\\b|\\bpi5\\b|\\bpi\\b"), ("NAS", r"\\bnas\\b"))


def device(t):
    """Round 8 (12-08): the Target Device / Env field as a device list for the page's device chips: any of NUC / PC /
    Pi 5 / NAS in field order, ["All machines"], or ["Other"] (not recorded or none of those). Only the part before
    the first "(" counts: "PC (Windows 11, Docker Desktop, GPU)" -> ["PC"]."""
    v = t["fields"].get("Target Device / Env", "").split("(")[0].lower()
    if "all machines" in v:
        return ["All machines"]
    found = sorted((m.start(), name) for name, rx in DEVICES for m in [re.search(rx, v)] if m)
    return [name for _, name in found] or ["Other"]


# --- address tree ---''')])

patch(H / "learning-src/progress_page.py", [
    ('''                    "qopen": sum(1 for q in t["questions"] if not q.get("a"))})''',
     '''                    "qopen": sum(1 for q in t["questions"] if not q.get("a")),
                    "dev": tv.device(t), "fixed": _fixed(f.get("ID", "")) if t["closed"] else ""})'''),
    ('''def rows():''',
     '''def _fixed(tid):
    """Round 8: first sentence of the closed ticket's Resolved note (ticket_resolved cache), '' when none yet."""
    try:
        s = json.loads((pathlib.Path.home() / f"ticket-stats/resolved/{tid}.json").read_text()).get("fixed", "")
    except (OSError, ValueError):
        return ""
    return re.split(r"(?<=[.!?])\\s+", s, maxsplit=1)[0][:200]


def rows():'''),
])

patch(H / "learning-src/beta_preview.py", [(
    '''        out["draft"] = ticket_brief.draft(t)   # round 6b: the 12-06 local-model ## Brief, shown in the Summary\n''',
    '''        out["draft"] = ticket_brief.draft(t)   # round 6b: the 12-06 local-model ## Brief, shown in the Summary
        if t["closed"]:   # round 8: the Resolved note (fixed / not fixed / affects), None until made
            import ticket_resolved
            out["resolved"] = ticket_resolved.get(str(tid), t)
''')])
