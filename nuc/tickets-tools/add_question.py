#!/usr/bin/env python3
"""add_question.py NAME QUESTION - append one "Questions for Jason" entry to a ticket.

tickets.py has `answer` but no `ask`, so autopilot runs add questions with this helper.
It uses tickets_lib's lock, read and atomic write, so the /todo page and the CLI never race it,
then rebuilds TODO.md. Outcome: written 2026-12-03 by the autopilot; tested on
P1-BAK-broadview-syncing-simplefin-says-auth-required (no Questions field there yet, so the
field is created right before "Verification Checklist").
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path.home() / "nuc-homelab" / "bin"))
import tickets_lib as tl  # noqa: E402


def add_question(name, q):
    """Add `Q: q` with an unanswered A line; create the field if the ticket has none."""
    q = " ".join(q.split())
    with tl.locked():
        t = tl.read(name)
        lines = t["text"].split("\n")
        entry = [f"  - Q: {q}", "    A: (not answered)"]
        head = next((i for i, l in enumerate(lines) if l.startswith("- **Questions for Jason:**")), None)
        if head is None:
            at = next(i for i, l in enumerate(lines) if l.startswith("- **Verification Checklist:**"))
            lines[at:at] = ["- **Questions for Jason:**"] + entry
        else:
            # the field line may carry "none" text; keep the label only
            lines[head] = "- **Questions for Jason:**"
            end = head + 1
            while end < len(lines) and lines[end].startswith("    ") or (end < len(lines) and lines[end].startswith("  - ")):
                end += 1
            lines[end:end] = entry
        tl.write(t["path"], "\n".join(lines))
        tl.build_index()


if __name__ == "__main__":
    add_question(sys.argv[1], sys.argv[2])
    print("question added to", sys.argv[1])
