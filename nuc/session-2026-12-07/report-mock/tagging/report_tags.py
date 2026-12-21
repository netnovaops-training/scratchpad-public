#!/usr/bin/env python3
"""report_tags.py - read the work tags, minutes and evidence blocks out of a ticket's History (ticket report, 2026-12-07).

Design: ~/nuc-homelab/report-props/mag/TAGGING-DESIGN.md, approved by Jason 2026-12-07. This is step 1 of 3 (the
parser). It only reads: it never writes a ticket, DONE-LOG.md or any report file. Step 2 adds the JSON writer and the
secret-scan gate, step 3 hooks it into `tickets.py close` and the case page.

A History line takes one work tag at its very end, optionally followed by typed minutes:
    - Review: (2026-12-07 14:05) Refused DOCTYPE before parsing #security (14m)
Tags: #troubleshoot #fix #security #speed #brainstorm. One per line; an unknown tag or two tags stop the build.

Minutes, in this order (Jason 2026-12-07): typed (Nm) on the line; else the gap to the previous History line of the
same ticket that has a clock time, if 1 to 240 minutes; else None ("not logged", never 0, never guessed).
Lines written before 2026-12-06 often carry a date only; the clock time may sit in an inner "(2026-12-02 16:30 ...)".

Evidence block: indented "key: value" lines right under a tagged History line ("steps:" takes "  - step" lines):
    security: ref severity where before after steps     speed: metric before after diff (before/after numbers)
    fix: script lines                                    troubleshoot: outcome log        brainstorm: helped

Usage (read-only): report_tags.py NAME [NAME ...] [--json]   one summary line per ticket, or the parsed JSON.
OUTCOME: tests in test_report_tags.py (synthetic cases + every real closed ticket parses with no error).
"""
import datetime as dt
import json
import re
import sys

TAGS = ("troubleshoot", "fix", "security", "speed", "brainstorm")
KEYS = {
    "security": {"ref", "severity", "where", "before", "after", "steps"},
    "speed": {"metric", "before", "after", "diff"},
    "fix": {"script", "lines"},
    "troubleshoot": {"outcome", "log"},
    "brainstorm": {"helped"},
}
SEVERITY = ("None", "Low", "Medium", "High", "Critical")
OUTCOMES = ("Cause found", "Dead end", "Worked around", "Dead end, then fixed")
BOOKKEEPING = ("Created", "Status", "Part", "Reopened", "Closed")   # system lines, never untagged work ("Closed" added 12-07 step 2)
GAP_MIN, GAP_MAX = 1, 240

_ENTRY = re.compile(r"^- ([A-Za-z]+)(?: \[(\w+)\])?:\s*(.*)$")
_STAMP = re.compile(r"^\((\d{4}-\d{2}-\d{2})(?: (\d{2}):(\d{2}))?[^)]*\)\s*")
_INNER = re.compile(r"^(?:[A-Za-z]+: )?\((\d{4}-\d{2}-\d{2}) (\d{2}):(\d{2})")
_TAIL = re.compile(r"((?:\s+#[A-Za-z][\w-]*)+)(?:\s+\((\d+(?:\.\d+)?)m\))?\s*$")
_KV = re.compile(r"^\s+([a-z]+):\s?(.*)$")
_ITEM = re.compile(r"^\s+- (.*)$")
_LINES = re.compile(r"^\+(\d+) / -(\d+)$")


class TagError(ValueError):
    """A broken tag or evidence block; the message names the ticket and the file line (1-based)."""


def _clock(date, hh, mm):
    return dt.datetime.fromisoformat(f"{date}T{hh}:{mm}") if hh else None


def _entry(name, no, kind, note_kind, rest):
    """One History line -> dict(no, kind, note_kind, date, when, text, tag, typed, evidence)."""
    date = when = None
    m = _STAMP.match(rest)
    if m:
        date, when = m.group(1), _clock(m.group(1), m.group(2), m.group(3))
        rest = rest[m.end():]
        if when is None:                       # date-only stamp: look for "(2026-12-02 16:30 autopilot)" inside
            i = _INNER.match(rest)
            if i and i.group(1) == date:
                when = _clock(i.group(1), i.group(2), i.group(3))
    else:
        d = re.match(r"^(\d{4}-\d{2}-\d{2})\b", rest)
        date = d.group(1) if d else None
    tag = typed = None
    t = _TAIL.search(rest)
    if t:
        found = t.group(1).split()
        if len(found) > 1:
            raise TagError(f"{name}:{no}: two tags on one line ({' '.join(found)}); use one")
        tag = found[0][1:]
        if tag not in TAGS:
            raise TagError(f"{name}:{no}: unknown tag #{tag}; use one of " + " ".join("#" + x for x in TAGS))
        typed = float(t.group(2)) if t.group(2) else None
        rest = rest[:t.start()].rstrip()
    return {"no": no, "kind": kind, "note_kind": note_kind, "date": date, "when": when, "text": rest,
            "tag": tag, "typed": typed, "evidence": {}}


def _check_evidence(name, e):
    """Keys allowed for the tag, numbers where numbers are needed, known severity/outcome words."""
    ev, tag, no = e["evidence"], e["tag"], e["no"]
    if not ev:
        return
    if tag is None:
        raise TagError(f"{name}:{no}: evidence block under a line with no tag")
    bad = set(ev) - KEYS[tag]
    if bad:
        raise TagError(f"{name}:{no}: #{tag} does not take {', '.join(sorted(bad))}; allowed: {', '.join(sorted(KEYS[tag]))}")
    if tag == "speed":
        for k in ("before", "after"):
            if k in ev:
                try:
                    float(ev[k])
                except ValueError:
                    raise TagError(f"{name}:{no}: speed {k} must be a number, got {ev[k]!r}") from None
    if tag == "security" and "severity" in ev and ev["severity"] not in SEVERITY:
        raise TagError(f"{name}:{no}: severity must be one of {', '.join(SEVERITY)}")
    if tag == "troubleshoot" and "outcome" in ev and ev["outcome"] not in OUTCOMES:
        raise TagError(f"{name}:{no}: outcome must be one of {', '.join(OUTCOMES)}")
    if tag == "fix" and "lines" in ev and not _LINES.match(ev["lines"]):
        raise TagError(f"{name}:{no}: lines must look like +12 / -3")


def parse(text, name="?"):
    """Ticket markdown -> list of History entries with tag, minutes and evidence. Raises TagError on a broken line."""
    lines = text.splitlines()
    try:
        start = next(i for i, ln in enumerate(lines) if ln.startswith("## History"))
    except StopIteration:
        return []
    out, cur, key = [], None, None
    for i in range(start + 1, len(lines)):
        ln, no = lines[i], i + 1
        if ln.startswith("## "):
            break
        m = _ENTRY.match(ln)
        if m:
            cur, key = _entry(name, no, m.group(1), m.group(2), m.group(3)), None
            out.append(cur)
            continue
        if cur is None or not ln.strip():
            continue
        if cur["tag"] is None:                 # indented text under an untagged line: old free text, not evidence
            continue
        it, kv = _ITEM.match(ln), _KV.match(ln)
        if it and key == "steps":
            cur["evidence"].setdefault("steps", []).append(it.group(1))
        elif kv:
            key = kv.group(1)
            cur["evidence"][key] = [] if key == "steps" else kv.group(2).strip()
        else:
            raise TagError(f"{name}:{no}: cannot read this evidence line: {ln.strip()[:60]!r}")
    prev = None
    for e in out:
        _check_evidence(name, e)
        gap = None
        if e["when"] and prev:
            g = (e["when"] - prev).total_seconds() / 60
            gap = round(g) if GAP_MIN <= g <= GAP_MAX else None
        e["minutes"] = e["typed"] if e["typed"] is not None else (gap if e["tag"] else None)
        e["source"] = "typed" if e["typed"] is not None else ("gap" if e["minutes"] is not None else None)
        if e["when"]:
            prev = e["when"]
    return out


def summarize(entries):
    """-> {tagged, untagged, logged_min, not_logged, segs{tag: {min, items[]}}}; bookkeeping lines are ignored."""
    segs = {t: {"min": 0, "items": []} for t in TAGS}
    tagged = untagged = not_logged = 0
    logged = 0.0
    for e in entries:
        if e["tag"] is None:
            untagged += e["kind"] not in BOOKKEEPING
            continue
        tagged += 1
        segs[e["tag"]]["items"].append(e)
        if e["minutes"] is None:
            not_logged += 1
        else:
            segs[e["tag"]]["min"] += e["minutes"]
            logged += e["minutes"]
    return {"tagged": tagged, "untagged": untagged, "logged_min": round(logged), "not_logged": not_logged, "segs": segs}


def report_line(name, s):
    """The one observability line the design asks for."""
    return (f"{name}: {s['tagged']} tagged, {s['untagged']} untagged, {s['logged_min']} min logged, "
            f"{s['not_logged']} not logged")


def main(argv):
    import tickets_lib as tl
    want_json = "--json" in argv
    rc = 0
    for name in [a for a in argv if not a.startswith("--")]:
        t = tl.read(name)
        try:
            entries = parse(t["text"], name)
        except TagError as err:
            print(f"ERROR {err}", file=sys.stderr)
            rc = 1
            continue
        s = summarize(entries)
        if want_json:
            print(json.dumps({"name": name, **s}, default=str, indent=1))
        else:
            print(report_line(name, s))
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
