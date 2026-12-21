#!/usr/bin/env python3
"""assign_ids.py - one-off: give every ticket (open and closed) a permanent number. Dry run unless --apply.

Ticket: P2-OPS-ticket-system-v2-parts-1-n (Jason 2026-12-06: "assigning numbers to the left of the ticket ... easy
and uniquely identified, so if 77 gets done and 77 comes in again it's a new ticket").
Order: oldest first by the "Created:" history date (migrated tickets share 2026-12-01, so the name breaks ties),
closed tickets included so their numbers are never handed out again. Adds "- **ID:** N" after the Title line;
tickets that already have an ID keep it. Then writes tickets/.next-id; tickets_lib.new() continues from there.
OUTCOME: see D:/scratchpad/nuc/session-2026-12-06/tickets-v2/README.md.
"""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import tickets_lib as tl  # noqa: E402

ID_RE = re.compile(r"^- \*\*ID:\*\* (\d+)$", re.M)


def created(text):
    m = re.search(r"^- Created: (\d{4}-\d{2}-\d{2})", text, re.M)
    return m.group(1) if m else "2026-12-01"


def main():
    apply = "--apply" in sys.argv
    with tl.locked():
        files = [p for p in list(tl.ROOT.glob("P*.md")) + list(tl.CLOSED.glob("P*.md")) if tl.NAME_RE.match(p.stem)]
        texts = {p: p.read_text(encoding="utf-8") for p in files}
        used = [int(m.group(1)) for t in texts.values() for m in [ID_RE.search(t)] if m]
        n = max(used or [0]) + 1
        todo = sorted((p for p in files if not ID_RE.search(texts[p])), key=lambda p: (created(texts[p]), p.stem))
        for p in todo:
            new, k = re.subn(r"^(- \*\*Title:\*\*.*)$", lambda m: m.group(1) + f"\n- **ID:** {n}", texts[p],
                             count=1, flags=re.M)
            if k != 1:
                print(f"skip (no Title line): {p.stem}")
                continue
            if apply:
                tl.write(p, new)
            n += 1
        if apply:
            tl.write(tl.NEXT_ID, f"{n}\n")
            tl.build_index()
    print(f"{'applied' if apply else 'DRY RUN'}: {len(todo)} tickets numbered, next id {n}")


if __name__ == "__main__":
    main()
