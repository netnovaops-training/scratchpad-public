#!/usr/bin/env python3
"""test_ticket_index.py LIB_DIR - tests for ticket_index.py (P2-API-one-sqlite-search-index-tickets-summaries, 2026-12-08).

Runs on a throwaway TICKETS_REPO and TICKET_STATS in a temp folder, never the real tickets or ~/ticket-stats.
Covers: all four kinds indexed, ranking by title, filters, private notes file mode 600, odd query text never raises,
a broken source file is skipped (not fatal), a rebuild replaces rather than duplicates, stale index rebuilt by search.
Run: python3 test_ticket_index.py ~/nuc-homelab/bin   -> "ALL PASS" or the failing checks; exit 1 on any FAIL."""
import importlib
import json
import os
import pathlib
import stat
import sys
import tempfile

LIB = pathlib.Path(sys.argv[1]).resolve()
ok = True


def check(name, cond, info=""):
    """Print PASS/FAIL."""
    global ok
    ok &= bool(cond)
    print("PASS" if cond else "FAIL", name, "" if cond else info)


with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d)
    (d / "tickets" / "closed").mkdir(parents=True)
    st = d / "stats"
    for sub in ("brief", "resolved", "legacy"):
        (st / sub).mkdir(parents=True)
    os.environ["TICKETS_REPO"] = str(d)
    os.environ["TICKET_STATS"] = str(st)
    sys.path.insert(0, str(LIB))
    tl = importlib.import_module("tickets_lib")
    ti = importlib.import_module("ticket_index")
    check("index path is in the temp folder", str(ti.DB).startswith(str(d)), ti.DB)

    a = tl.new("P1", "SEC", "Owner PIN never works", issue="the abyss owner pin is refused", env="NUC")
    b = tl.new("P3", "DOC", "Write the garden guide", issue="mentions pin once in passing")
    na, nb = (tl.read(x)["fields"]["ID"].strip() for x in (a, b))
    (st / "brief" / f"{na}.json").write_text(json.dumps({"summary": "keyring two rotation", "keywords": ["pin"]}))
    (st / "resolved" / f"{nb}.json").write_text(json.dumps({"fixed": "zebra chapter added", "not_fixed": ""}))
    (st / "brief" / f"{nb}.json").write_text("{broken json")
    (st / "legacy" / "notes.json").write_text(json.dumps({a: [["tool", "Bash: restart quokka service"],
                                                              ["you", "Base directory for this skill: noise"]]}))

    r = ti.build()
    check("four kinds counted", r["ticket"] == 2 and r["brief"] == 1 and r["resolved"] == 1 and r["notes"] == 1, r)
    check("broken brief skipped, not fatal", r["skipped"] == 1, r)
    check("index file is mode 600", stat.S_IMODE(ti.DB.stat().st_mode) == 0o600, oct(ti.DB.stat().st_mode))
    check("no temp file left", not ti.DB.with_suffix(".db.tmp").exists())

    hits = ti.search("pin")
    check("title match ranks first", hits and hits[0]["name"] == a, [h["name"] for h in hits])
    check("both tickets found", {h["name"] for h in hits} >= {a, b}, hits)
    check("brief searchable", any(h["kind"] == "brief" for h in ti.search("keyring")))
    check("resolved searchable", [h["name"] for h in ti.search("zebra")] == [b])
    check("notes searchable", [h["kind"] for h in ti.search("quokka")] == ["notes"])
    check("skill dumps left out of notes", ti.search("noise") == [])
    check("notes snippet is one line", "\n" not in ti.search("quokka")[0]["snippet"], ti.search("quokka"))
    check("snippet marks the hit", "[" in ti.search("zebra")[0]["snippet"])
    check("status filter", all(h["status"] == "Open" for h in ti.search("pin", status="Open")))
    check("env filter", {h["name"] for h in ti.search("pin", env="NUC")} == {a}, ti.search("pin", env="NUC"))
    check("kind filter", {h["kind"] for h in ti.search("pin", kinds=["ticket"])} == {"ticket"})
    check("words are ANDed", ti.search("pin zebra") == [] or all(h["name"] == b for h in ti.search("pin zebra")))
    for odd in ('"', "a OR", "NEAR(", "pin*", "-x", "'; DROP TABLE docs; --", "^", "{}", "été"):
        try:
            ti.search(odd)
            check(f"odd query {odd!r} does not raise", True)
        except Exception as e:  # noqa: BLE001
            check(f"odd query {odd!r} does not raise", False, repr(e))
    check("empty query -> []", ti.search("   ") == [] and ti.search("!!!") == [])

    ti.build()
    check("rebuild replaces, no duplicates", ti.stats().get("ticket") == 2, ti.stats())
    tl.new("P2", "OPS", "Platypus backup check")
    os.utime(ti.DB, (0, 0))   # make the index look old
    check("stale index rebuilt by search", [h["kind"] for h in ti.search("platypus")] == ["ticket"])
    check("fresh index not rebuilt", ti._fresh(ti.DB, 600))

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
