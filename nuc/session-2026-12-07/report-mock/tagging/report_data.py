#!/usr/bin/env python3
"""report_data.py - write one ticket's report data (tickets/report-data/<name>.json) for the garden case page.

Design: ~/nuc-homelab/report-props/mag/TAGGING-DESIGN.md (approved by Jason 2026-12-07). This is step 2 of 3: the
JSON writer and the secret-scan gate. Step 1 is report_tags.py (the read-only parser this builds on); step 3 hooks
`tickets.py close` and renders /tickets/t/<No.> with mag3.template.html.

What it writes, per ticket, in the shape build_mag.py uses for its samples:
    {id, name, title, closed, closedIso, sessions[], segs{tag: {min, tok, items[]}}, logs[{k, ts, text}],
     counts{tagged, untagged, logged_min, not_logged}}
- minutes come from report_tags (typed "(Nm)", else the History gap, else None = "not logged", never 0)
- tok is None ("not logged") until a History line names a Claude session (design section 2; not built yet)
- evidence keys map to the template's names: severity->sev, script->where; speed gets gain (percent) when before and
  after are numbers; a speed "diff:" is a repo-relative path to a .diff file, read (max 12 +/- lines) from the repo
- untagged History lines never go into segs or logs (they are counted only)

Secret-scan gate (design section 4), before anything is written:
1. Every string that came from a ticket is checked with secret_scan.py's own shapes and KEY=value rule. A hit stops
   the build and names the ticket file line (History line number), never the value.
2. The finished JSON is written to a temp file and scanned with gitleaks (Docker image pinned below, --redact). A hit
   stops the build, the temp file is removed, and only the rule name and JSON line are shown.
Only when both pass is the temp file renamed onto <name>.json (os.replace: two closes can never interleave a file).

Idempotent: the JSON holds no build time; re-running on unchanged files gives byte-identical output (sorted keys).
Prints one line per ticket: name, tagged, untagged, minutes logged vs not logged, and the file written.

Usage:  report_data.py NAME [NAME ...]           write the JSON (exit 1 on any refused ticket)
        report_data.py NAME --stdout              print the JSON, write nothing, gitleaks skipped (dry run)
        report_data.py NAME --no-gitleaks         write with the in-process scan only (tests; never on close)
OUTCOME 2026-12-07: built after step 1; tests in test_report_data.py.
"""
import datetime as dt
import json
import math
import os
import pathlib
import re
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import report_tags as rt   # noqa: E402
import secret_scan as ss  # noqa: E402

REPO = HERE.parent
OUT_DIR = REPO / "tickets" / "report-data"
DONE_LOG = REPO / "DONE-LOG.md"
GITLEAKS = "zricethezav/gitleaks:v8.21.2"
DIFF_MAX = 12
TITLE_MAX = 90
_SENT = re.compile(r"(?<=[.;:!?])\s")
_CLOSED = re.compile(r"^Closed:\s*\((\d{4}-\d{2}-\d{2})")


class ScanError(RuntimeError):
    """A possible secret in ticket text or the finished JSON; the message names where, never the value."""


def _title(text):
    """A short card title: the first sentence of the History text, cut at a word near TITLE_MAX."""
    first = _SENT.split(text, 1)[0].rstrip(".;: ")
    if len(first) <= TITLE_MAX:
        return first
    cut = first[:TITLE_MAX].rsplit(" ", 1)[0]
    return cut + "..."


def _num(s):
    try:
        v = float(s)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _diff_lines(name, no, rel):
    """Read up to DIFF_MAX changed lines from a repo .diff file; refuse paths outside the repo."""
    p = (REPO / rel).resolve()
    if REPO.resolve() not in p.parents or p.suffix != ".diff":
        raise rt.TagError(f"{name}:{no}: speed diff must be a .diff file inside the repo, got {rel!r}")
    if not p.is_file():
        raise rt.TagError(f"{name}:{no}: speed diff file not found: {rel}")
    out = [ln for ln in p.read_text(encoding="utf-8").splitlines()
           if ln[:1] in "+-" and not ln.startswith(("+++", "---"))]
    return out[:DIFF_MAX]


def _item(name, e):
    """One tagged History entry -> one card item in build_mag.py's names."""
    ev = e["evidence"]
    it = {"title": _title(e["text"]), "what": e["text"], "min": e["minutes"], "line": e["no"]}
    tag = e["tag"]
    if tag == "security":
        it.update({k: ev[k] for k in ("ref", "where", "before", "after", "steps") if k in ev})
        it["ref"] = ev.get("ref") or "none"          # design: a missing CVE shows as "none", never invented
        if "severity" in ev:
            it["sev"] = ev["severity"]
    elif tag == "speed":
        it.update({k: ev[k] for k in ("metric", "before", "after") if k in ev})
        b, a = _num(ev.get("before")), _num(ev.get("after"))
        if b and a is not None and b > 0:
            it["gain"] = round((b - a) / b * 100)
        if "diff" in ev:
            it["diff"] = _diff_lines(name, e["no"], ev["diff"])
    elif tag == "fix":
        if "script" in ev:
            it["where"] = ev["script"]
        if "lines" in ev:
            it["lines"] = ev["lines"]
    elif tag == "troubleshoot":
        it.update({k: ev[k] for k in ("outcome", "log") if k in ev})
    elif tag == "brainstorm":
        if "helped" in ev:
            it["helped"] = ev["helped"]
    return it


def _sessions(entries):
    """Work sessions from the clock times of tagged lines: 'Mon AM' / 'Mon PM', or 'Mon' for a one-half day."""
    halves = {}
    for e in entries:
        if e["tag"] and e["when"]:
            d = e["when"].date()
            halves.setdefault(d, set()).add("AM" if e["when"].hour < 12 else "PM")
    out = []
    for d in sorted(halves):
        day = d.strftime("%a")
        h = halves[d]
        out += [f"{day} AM", f"{day} PM"] if len(h) == 2 else [day]
    return out


def _closed_date(name, text):
    """The close date: the History 'Closed: (YYYY-MM-DD)' line, else the ticket's DONE-LOG line, else None."""
    for ln in text.splitlines():
        m = _CLOSED.match(ln[2:] if ln.startswith("- ") else ln)
        if m:
            return m.group(1)
    if DONE_LOG.exists():
        rx = re.compile(r"^- (\d{4}-\d{2}-\d{2}): " + re.escape(name) + r" closed")
        for ln in DONE_LOG.read_text(encoding="utf-8").splitlines():
            m = rx.match(ln)
            if m:
                return m.group(1)
    return None


def build(name, text, fields):
    """Ticket markdown + fields -> (report dict, summary). Raises TagError on a broken tag line."""
    entries = rt.parse(text, name)
    s = rt.summarize(entries)
    segs = {}
    for tag in rt.TAGS:
        items = [_item(name, e) for e in s["segs"][tag]["items"]]
        segs[tag] = {"min": s["segs"][tag]["min"], "tok": None, "items": items}
    logs = []
    for e in entries:
        if e["tag"]:
            ts = e["when"].strftime("%a %H:%M") if e["when"] else (
                dt.date.fromisoformat(e["date"]).strftime("%a") if e["date"] else "")
            logs.append({"k": e["tag"], "ts": ts, "text": _title(e["text"]), "line": e["no"]})
    iso = _closed_date(name, text)
    rep = {
        "id": f"T-{fields['ID']}" if fields.get("ID") else name,
        "name": name,
        "title": fields.get("Title", name),
        "closedIso": iso,
        "closed": dt.date.fromisoformat(iso).strftime("%-d %b %Y") if iso else None,
        "sessions": _sessions(entries),
        "segs": segs,
        "logs": logs,
        "counts": {k: s[k] for k in ("tagged", "untagged", "logged_min", "not_logged")},
    }
    return rep, s


def _strings(o, where=None):
    """Every string in the report with the History line it came from (None for ticket-level fields)."""
    if isinstance(o, dict):
        line = o.get("line", where)
        for v in o.values():
            yield from _strings(v, line)
    elif isinstance(o, list):
        for v in o:
            yield from _strings(v, where)
    elif isinstance(o, str):
        yield o, where


def scan_report(name, rep):
    """In-process gate with secret_scan.py's rules. Raises ScanError naming the ticket line; never the value."""
    for s, line in _strings(rep):
        kinds = [k for k, rx in ss.SHAPES.items() if rx.search(s)]
        kinds += ["KEY=value" for _n, v in ss.ASSIGN.findall(s) if not ss.PLACEHOLDER.match(v) and ss.entropy(v) > 3.3]
        if kinds:
            at = f"{name}.md line {line}" if line else f"{name} (title or fields)"
            raise ScanError(f"possible secret ({', '.join(sorted(set(kinds)))}) in {at}; report not written")


def gitleaks(path):
    """Scan one file with gitleaks in Docker (--redact, no network). Returns [] or ['rule at JSON line N', ...]."""
    d = path.parent
    rep = d / f".{path.name}.gitleaks.json"
    try:
        r = subprocess.run(
            ["docker", "run", "--rm", "--network", "none", "-v", f"{d}:/scan", GITLEAKS, "detect", "--no-git",
             "--no-banner", "--redact", "--source", f"/scan/{path.name}", "--report-format", "json",
             "--report-path", f"/scan/{rep.name}"],
            capture_output=True, text=True, timeout=120)
        if r.returncode not in (0, 1):
            raise ScanError(f"gitleaks did not run (exit {r.returncode}); report not written")
        found = json.loads(rep.read_text()) if rep.exists() and rep.stat().st_size else []
        return [f"{f.get('RuleID', '?')} at JSON line {f.get('StartLine', '?')}" for f in found]
    finally:
        rep.unlink(missing_ok=True)


def write(name, rep, use_gitleaks=True):
    """Temp file in OUT_DIR -> gitleaks -> os.replace onto <name>.json. Returns the final path."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    data = json.dumps(rep, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=f".{name}.", suffix=".json", dir=OUT_DIR)
    tmp = pathlib.Path(tmp)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(data)
        if use_gitleaks:
            hits = gitleaks(tmp)
            if hits:
                raise ScanError(f"gitleaks: {'; '.join(hits)} in the report for {name}; report not written")
        final = OUT_DIR / f"{name}.json"
        os.replace(tmp, final)
        return final
    finally:
        tmp.unlink(missing_ok=True)


def main(argv):
    import tickets_lib as tl
    to_stdout, use_gl = "--stdout" in argv, "--no-gitleaks" not in argv
    rc = 0
    for name in [a for a in argv if not a.startswith("--")]:
        try:
            t = tl.read(name)
            rep, s = build(name, t["text"], t["fields"])
            scan_report(name, rep)
            if to_stdout:
                print(json.dumps(rep, indent=1, sort_keys=True, ensure_ascii=False))
                continue
            path = write(name, rep, use_gl)
            print(rt.report_line(name, s) + f" -> {path.relative_to(REPO)}")
        except (rt.TagError, ScanError, tl.TicketError) as err:
            print(f"ERROR {err}", file=sys.stderr)
            rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
