#!/usr/bin/env python3
"""close_fill.py - write what a ticket is missing the moment it goes Closing (2026-12-09).

Jason 12-09: "when the ticket closes go ahead and write all the information it needs right then". He picked all four:
page + speed, empty fields from history, result badge, before speed at open (that last one is page_snap.auto).
Found first: 16 of the last 40 closed tickets had no Address, so their PDFs had no speed table; many still said
"Plan: Not written yet" / "Reproduction Steps: Not recorded" although their History held the answer.

Fills, each only when the field is still empty, each with one History line "Filled at close: ...":
  1. Address        <- the page page_snap.page_of finds (Area, or an Interface ticket's name), as
                       "example.com > <label>" (the form tickets_perf.page_key reads back).
  2. Plan           <- the newest History line that names a plan ("Plan:" / "Suggested Plan:"), copied.
     Reproduction Steps <- the newest History line that names repro steps, copied.
     Affected Files <- file paths named in the History and the closing evidence (max 8), copied.
     Nothing is guessed: no such line = the field stays as it was.
  3. Result badge   <- only when the ticket has none: "good #<kind>" with the closing evidence's first sentence;
                       kind from the category (SEC security, UI ux, BAK data, else reliability).
The after speed capture is closed_pdf.py --after (prep_close starts both).

    close_fill.py NAME          fill one ticket (prep_close calls it when Closing starts, finish_closing again
                                just before the real close, so notes added during the 10-minute delay count)
    close_fill.py NAME --dry    print what would be filled, change nothing
    close_fill.py --backfill [--dry]   every closed ticket (evidence = its "Closed:" History line); no speed tests
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tickets_lib as tl  # noqa: E402
import tickets_perf as tp  # noqa: E402

EMPTY = ("", "not written yet", "not recorded", "none", "unknown", "-")
PATH_RE = re.compile(r"(?<![\w/])(?:~/|/home/user/|[A-Z]:[\\/]|[\w.-]+/)[\w./\\-]*?[\w-]+\.(?:py|sh|ps1|mjs|js|css|html|"
                     r"rs|md|json|ya?ml|toml|conf|refs|service|cmd)\b")
KIND = {"SEC": "security", "UI": "ux", "BAK": "data"}


def set_or_add(text, key, value):
    """tl._set_field, or a new field line after the ID line when the ticket never had that field (older tickets
    have no Address line at all: the first live test failed on exactly that)."""
    try:
        return tl._set_field(text, key, value)
    except tl.TicketError:
        m = re.search(r"^- \*\*ID:\*\*.*$", text, re.M) or re.search(r"^- \*\*Title:\*\*.*$", text, re.M)
        if not m:
            raise
        return text[:m.end()] + f"\n- **{key}:** {value}" + text[m.end():]


def empty(v):
    return (v or "").strip().rstrip(".").lower() in EMPTY


def label_for(key):
    """Page key -> the Address text tickets_perf.page_key maps back to that key."""
    if key in tp.SUB_KEY.values():
        sub = next(s for s, k in tp.SUB_KEY.items() if k == key)
        return f"example.com > msdee (Mom) > {sub}"
    lab = next((s for s, k in tp.SITE_KEY.items() if k == key), None)
    return f"example.com > {lab}" if lab else None


def newest(history, rx):
    """Text after the matched label in the newest History line matching rx (whole line when no label)."""
    for h in reversed(history):
        m = rx.search(h)
        if m:
            return re.sub(r"\s+", " ", h[m.end():]).strip(" :.-")[:400]
    return ""


def plan_fill(t, evidence):
    """{field: value} of what can be filled from the ticket itself (Address via page_snap)."""
    import page_snap
    f, hist, out = t["fields"], t["history"], {}
    if empty(f.get("Address")):
        key = page_snap.page_of(t)[0]
        lab = label_for(key) if key else None
        if lab:
            out["Address"] = lab
    if "Plan" in f and empty(f.get("Plan")):
        v = newest(hist, re.compile(r"(?i)\b(?:suggested )?plan:"))
        if v:
            out["Plan"] = v
    if "Reproduction Steps" in f and empty(f.get("Reproduction Steps")):
        v = newest(hist, re.compile(r"(?i)\b(?:repro(?:duction)?(?: steps)?|steps to reproduce):"))
        if v:
            out["Reproduction Steps"] = v
    if "Affected Files" in f and empty(f.get("Affected Files")):
        seen = []
        for s in hist + [evidence or ""]:
            for p in PATH_RE.findall(s):
                if p not in seen:
                    seen.append(p)
        if seen:
            out["Affected Files"] = ", ".join(seen[:8])
    return out


def result_fill(t, evidence):
    """(kind, sentence) for a first Result badge, or None when the ticket already has one or no evidence."""
    if tl.results(t) or not (evidence or "").strip():
        return None
    cat = (t["name"].split("-") + ["", ""])[1]
    first = re.split(r"(?<=[.!?])\s", evidence.strip(), maxsplit=1)[0]
    return KIND.get(cat, "reliability"), first[:200]


def evidence_of(t):
    """The closing evidence: the Closing line during the delay, else the newest "Closed:" History line."""
    due = tl.closing_due(t)
    if due:
        return due[0]
    return newest(t["history"], re.compile(r"^Closed: \([^)]*\)"))


def fill(name, dry=False, label="Filled at close"):
    """Fill one ticket; prints what it filled (or would). Returns the number of things filled."""
    t = tl.read(name)
    evidence = evidence_of(t)
    fills, res = plan_fill(t, evidence), result_fill(t, evidence)
    for k, v in fills.items():
        print(f"{name}: {k} <- {v[:120]}")
    if res:
        print(f"{name}: Result good #{res[0]} <- {res[1][:120]}")
    if dry or (not fills and not res):
        if not fills and not res and label == "Filled at close":
            print(f"{name}: nothing to fill")
        return len(fills) + bool(res)
    if fills:
        with tl.locked():
            t = tl.read(name)
            text = t["text"]
            done = []
            for k, v in fills.items():
                if empty(t["fields"].get(k)):   # re-checked under the lock
                    text = set_or_add(text, k, v)
                    done.append(k)
            if done:
                text = tl._add_history(text, f"{label}: ({tl.stamp()}) {', '.join(done)} (from the ticket's "
                                             "own Area, name, History and closing evidence)")
                tl.write(t["path"], text)
                tl.build_index()
    if res:
        tl.add_result(name, "good", res[0], res[1])
    return len(fills) + bool(res)


def main(argv):
    if not argv:
        sys.exit(__doc__)
    dry = "--dry" in argv
    if argv[0] == "--backfill":
        names = sorted(p.stem for p in tl.CLOSED.glob("P*.md") if tl.NAME_RE.match(p.stem))
        n = sum(1 for nm in names if fill(nm, dry, label="Filled later (backfill)"))
        print(f"backfill: {n} of {len(names)} closed tickets {'would get' if dry else 'got'} something filled")
        return
    fill(argv[0], dry)


if __name__ == "__main__":
    main(sys.argv[1:])
