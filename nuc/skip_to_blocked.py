#!/usr/bin/env python3
"""Convert autopilot-skip.txt "waiting on Jason" lines into ticket Status: Blocked.

Why: since 2026-12-01 tickets.py next reads ticket Status and never returns Blocked
tickets, but it never reads ~/nuc-homelab/autopilot-skip.txt (T-number lines from the
old TODO-ALL.md list). So a ticket that only waited via the skip file shows up again
as "next". Ticket P2-OPS-autopilot-prompt-skip-list-still-use, fix part 2.

Rules: only lines containing "waiting on Jason"; only tickets whose Status is Open or
Next (Verified / Blocked / In Progress left alone); T-number mapped through the cutover
map. Status change goes through tickets.py status (its own lock + History line).
--dry prints the plan and changes nothing.

Outcome (2026-12-01 autopilot): see the Review line on the ticket for counts.
"""
import re
import subprocess
import sys
from pathlib import Path

HOME = Path.home()
REPO = HOME / "nuc-homelab"
MAP = HOME / "archive/2026-12-01/tickets-cutover/migration-map.tsv"
SKIP = REPO / "autopilot-skip.txt"
CLI = REPO / "bin/tickets.py"


def load_map():
    """Return {T-number: ticket name} from the cutover map (header line skipped)."""
    out = {}
    for line in MAP.read_text(encoding="utf-8").splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) >= 2 and parts[1]:
            out[parts[0]] = parts[1]
    return out


def status_of(name):
    """Read the Status field of an open ticket, or None if the file is not in tickets/."""
    f = REPO / "tickets" / f"{name}.md"
    if not f.exists():
        return None
    m = re.search(r"\*\*Status:\*\*\s*(.+)", f.read_text(encoding="utf-8"))
    return m.group(1).strip() if m else None


def main(argv):
    dry = "--dry" in argv
    tmap = load_map()
    done = skipped = 0
    for line in SKIP.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^(T\d{4})\s+(waiting on Jason:.*)$", line)
        if not m:
            continue
        tnum, why = m.group(1), m.group(2).strip()
        name = tmap.get(tnum)
        st = status_of(name) if name else None
        if st not in ("Open", "Next"):
            print(f"skip  {tnum} {name or '-'} [{st}]")
            skipped += 1
            continue
        why = (why[:200] + " (from autopilot-skip.txt, 2026-12-01)")
        print(f"block {tnum} {name} [{st}]")
        if not dry:
            subprocess.run([sys.executable, str(CLI), "status", name, "Blocked", why], check=True,
                           stdout=subprocess.DEVNULL)
        done += 1
    print(f"counts: blocked {done}, left alone {skipped}, dry={dry}")


if __name__ == "__main__":
    main(sys.argv[1:])
