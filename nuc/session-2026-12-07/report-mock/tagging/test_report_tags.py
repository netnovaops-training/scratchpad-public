#!/usr/bin/env python3
"""test_report_tags.py LIB_DIR CLOSED_DIR - tests for report_tags.py (ticket report tagging, step 1, 2026-12-07).

Synthetic cases cover the design rules; then every real closed ticket in CLOSED_DIR must parse with no error (they
carry no tags yet, so all must come back untagged). Read-only: nothing is written anywhere. PASS/FAIL per case; exit 1
on any FAIL.
"""
import importlib
import pathlib
import sys

sys.path.insert(0, sys.argv[1])
rt = importlib.import_module("report_tags")
fails = 0


def check(label, ok):
    """Print PASS/FAIL for one case and count failures."""
    global fails
    print(("PASS " if ok else "FAIL ") + label)
    fails += not ok


def raises(label, text, needle):
    """The text must raise TagError whose message contains needle (and a file line number)."""
    try:
        rt.parse(text, "T")
    except rt.TagError as e:
        check(label, needle in str(e) and str(e).startswith("T:"))
        return
    check(label + " (no error raised)", False)


def doc(*hist):
    return "# T\n\n- **Status:** Closed\n\n## History\n\n" + "\n".join(hist) + "\n"


# 1. tags, typed minutes, gap minutes
e = rt.parse(doc(
    "- Created: 2026-12-07",
    "- Status: (2026-12-07 10:00) In Progress",
    "- Review: (2026-12-07 10:14) Refused DOCTYPE before parsing #security",
    "- Review: (2026-12-07 10:30) Cached the packs #speed (9m)",
    "- Review: (2026-12-07 16:00) Back after lunch, sketched ideas #brainstorm",
    "- Review: (2026-12-07 16:20) plain note, no tag",
))
check("tag read from line end", [x["tag"] for x in e] == [None, None, "security", "speed", "brainstorm", None])
check("tag removed from text", e[2]["text"] == "Refused DOCTYPE before parsing")
check("gap minutes 10:00 -> 10:14 = 14", e[2]["minutes"] == 14 and e[2]["source"] == "gap")
check("typed (9m) wins over the 16-minute gap", e[3]["minutes"] == 9 and e[3]["source"] == "typed")
check("gap over 240 min is not logged", e[4]["minutes"] is None and e[4]["source"] is None)
s = rt.summarize(e)
check("summary counts (3 tagged, 1 untagged; Created/Status ignored)", (s["tagged"], s["untagged"]) == (3, 1))
check("summary minutes 14+9, 1 not logged", (s["logged_min"], s["not_logged"]) == (23, 1))
check("report line", rt.report_line("T", s) == "T: 3 tagged, 1 untagged, 23 min logged, 1 not logged")

# 2. date-only stamps: inner clock time is used, a bare date gives no minutes
e = rt.parse(doc(
    "- Review: (2026-12-02) Review: (2026-12-02 16:30 autopilot) done: scripts repointed",
    "- Review: (2026-12-02) Review: (2026-12-02 16:52 autopilot) checked the run #fix",
    "- Review: (2026-12-03) note with a date only #troubleshoot",
))
check("inner '(date HH:MM autopilot)' time used for the gap", e[1]["minutes"] == 22)
check("date-only line: not logged, never 0", e[2]["minutes"] is None)

# 3. evidence blocks
e = rt.parse(doc(
    "- Review: (2026-12-07 11:00) Untrusted SVG from helper models #security (14m)",
    "  ref: CWE-611 (XML external entities)",
    "  severity: Medium",
    "  before: parsed with no limits",
    "  after: <! and <? refused",
    "  steps:",
    "    - Refuse DOCTYPE",
    "    - Allow-list tags",
    "- Review: (2026-12-07 11:20) Props cached #speed",
    "  metric: seconds to build a report",
    "  before: 9.1",
    "  after: 3.2",
))
ev = e[0]["evidence"]
check("security evidence keys", ev["ref"].startswith("CWE-611") and ev["severity"] == "Medium")
check("steps list", ev["steps"] == ["Refuse DOCTYPE", "Allow-list tags"])
check("speed evidence numbers", e[1]["evidence"]["before"] == "9.1" and e[1]["minutes"] == 20)

# 4. failures the design says must stop the build, naming the line
raises("unknown tag", doc("- Review: (2026-12-07 10:00) x #secrity"), "T:7: unknown tag #secrity")
raises("two tags", doc("- Review: (2026-12-07 10:00) x #fix #speed"), "two tags")
raises("speed before not a number", doc("- Review: (2026-12-07 10:00) x #speed", "  before: fast"), "must be a number")
raises("key not allowed for the tag", doc("- Review: (2026-12-07 10:00) x #fix", "  severity: High"), "does not take severity")
raises("unknown severity", doc("- Review: (2026-12-07 10:00) x #security", "  severity: Huge"), "severity must be")
raises("bad lines format", doc("- Review: (2026-12-07 10:00) x #fix", "  lines: lots"), "+12 / -3")
raises("unreadable evidence line", doc("- Review: (2026-12-07 10:00) x #fix", "  just some words"), "cannot read")

# 5. things that must NOT be read as tags
e = rt.parse(doc("- Review: (2026-12-07 10:00) see /tickets/#list for the page", "- Review: (2026-12-07 10:05) C# code"))
check("'#list' inside a path and 'C#' are not tags", all(x["tag"] is None for x in e))
e = rt.parse(doc("- Review: (2026-12-07 10:00) old note", "  indented free text under an untagged line"))
check("indented text under an untagged line is ignored", len(e) == 1 and e[0]["evidence"] == {})
check("no History section -> no entries", rt.parse("# T\n\nnothing\n", "T") == [])

# 6. every real closed ticket parses with no error and nothing tagged yet
closed = sorted(pathlib.Path(sys.argv[2]).glob("P*.md"))
errs, tagged, lines, timed = [], 0, 0, 0
for p in closed:
    try:
        ent = rt.parse(p.read_text(encoding="utf-8"), p.stem)
    except rt.TagError as err:
        errs.append(str(err))
        continue
    tagged += sum(x["tag"] is not None for x in ent)
    lines += len(ent)
    timed += sum(x["when"] is not None for x in ent)
check(f"all {len(closed)} real closed tickets parse ({lines} History lines, {timed} with a clock time)", not errs and len(closed) > 0)
for x in errs[:5]:
    print("   ", x)
check("none of them is tagged yet", tagged == 0)

print(f"\n{'ALL PASS' if not fails else f'{fails} FAIL'}")
sys.exit(1 if fails else 0)
