#!/usr/bin/env python3
"""todo_close.py - end-of-session close-out for the to-do list (T0066, 2026-11-21).

Replaces the one-off close_items_<date>.py copies (16 of them by 11-21): one tool that ticks finished items with
their proof, adds the new items a session found, and updates the project's "Left off" so the next session (or the
hourly overnight run) knows where it stopped.

    todo_close.py PROJECT --done T0280 "proof: what was run and what it showed" [--done T0281 "proof" ...]
                          --add "title | Where | Found | Do"       (zero or more; P2, 1h, filed under PROJECT)
                          --left-off "one or two lines"            (needs docs/projects/<slug>.md)
                          --dry                                    (say what would change, write nothing)

What it does, all under ~/.todo-all.lock (the lock the /todo page, todo_merge.py and todo_note.py share):
  1. backs up TODO-ALL.md and TODO-DONE.md to ~/archive/<date>/todo-close/ (not next to the list)
  2. --done: refuses an empty proof; ticks [x], appends "Review: (<date> <time>) <proof>" and "Done: <date>",
     and moves the item's block to TODO-DONE.md under "## <date>" (HANDOFF section 2)
  3. --add: writes a fragment and calls todo_merge.merge() (next free T-number, no duplicates, Standard lines kept)
  4. --left-off: inserts a dated bullet at the top of the "## Left off" section of docs/projects/<slug>.md
     (older bullets stay below as history)
  5. checks: items after == items before - done + added, and the "Standard (read first)" count is unchanged;
     otherwise restores the backup and exits 1

Variables: HOME, TODO (TODO_FILE env for a test copy), DONE (TODO-DONE.md next to TODO), DOCS (docs/projects),
LOCK, ITEM (item-line pattern), STD (Standard line prefix). Exit: 0 ok, 1 refused/restored, 2 bad arguments.
OUTCOME 2026-11-21: first used to close T0064 and the finished Atomic Drop items (see their Done lines).
"""
from __future__ import annotations

import argparse
import fcntl
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

HOME = Path.home()
TODO = Path(os.environ.get("TODO_FILE", str(HOME / "nuc-homelab" / "TODO-ALL.md")))
DONE = TODO.with_name("TODO-DONE.md")
DOCS = TODO.parent / "docs" / "projects"
LOCK = HOME / ".todo-all.lock"
ITEM = re.compile(r"^- \[( |x|X)\] \*\*(T\d{4,})\*\*")
STD = "Standard (read first)"
sys.path.insert(0, str(HOME / "learning-src"))


def count(lines: list[str], prefix: str | None = None) -> int:
    """Item lines (prefix None) or lines starting with prefix."""
    if prefix:
        return sum(1 for ln in lines if ln.startswith(prefix))
    return sum(1 for ln in lines if ITEM.match(ln))


def block(lines: list[str], tid: str) -> tuple[int, int]:
    """(start, end) of an item's block: its line plus the indented detail lines below it."""
    for i, ln in enumerate(lines):
        m = ITEM.match(ln)
        if m and m.group(2) == tid:
            j = i + 1
            while j < len(lines) and lines[j].startswith("  ") and lines[j].strip():
                j += 1
            return i, j
    raise SystemExit(f"not found: {tid}")


def slug(project: str) -> str:
    """'Atomic Share' -> 'atomic-share' (the docs/projects file name)."""
    return re.sub(r"[^a-z0-9]+", "-", project.lower()).strip("-")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Tick finished items with proof, add found items, update Left off.")
    ap.add_argument("project")
    ap.add_argument("--done", nargs=2, action="append", default=[], metavar=("T####", "PROOF"))
    ap.add_argument("--add", action="append", default=[], metavar="TITLE | WHERE | FOUND | DO")
    ap.add_argument("--left-off", default="")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args(argv)
    for tid, proof in a.done:
        if not re.fullmatch(r"T\d{4,}", tid) or len(proof.strip()) < 15:
            print(f"REFUSED: {tid} needs a real proof (what was run and what it showed)")
            return 2
    for add in a.add:
        # T0963 (2026-11-21): exactly four NON-EMPTY parts. Before, empty parts were dropped before counting, so
        # "a||b|c|d" passed here and then crashed in the split below AFTER the done items had been moved.
        parts = add.split("|")
        if len(parts) != 4 or not all(p.strip() for p in parts):
            print(f"REFUSED: --add needs 'title | Where | Found | Do': {add[:60]}")
            return 2
    doc = DOCS / (slug(a.project) + ".md")
    if a.left_off and not doc.is_file():
        print(f"REFUSED: no project doc {doc} for --left-off")
        return 2

    today, now = time.strftime("%Y-%m-%d"), time.strftime("%H:%M")
    with open(LOCK, "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        lines = TODO.read_text(encoding="utf-8").split("\n")
        items0, std0 = count(lines), count(lines, STD)
        bak = HOME / "archive" / today / "todo-close"
        if not a.dry:
            bak.mkdir(parents=True, exist_ok=True)
            stamp = time.strftime("%H%M%S")
            shutil.copy2(TODO, bak / f"TODO-ALL.md.{stamp}")
            if DONE.exists():
                shutil.copy2(DONE, bak / f"TODO-DONE.md.{stamp}")
        done_existed = DONE.exists()

        def restore() -> None:
            """Put both lists back as they were before this run (T0963: one place, used by every refusal)."""
            shutil.copy2(bak / f"TODO-ALL.md.{stamp}", TODO)
            if (bak / f"TODO-DONE.md.{stamp}").exists():
                shutil.copy2(bak / f"TODO-DONE.md.{stamp}", DONE)
            elif not done_existed and DONE.exists():
                # this run created TODO-DONE.md: move it aside (never deleted) so the list is as before
                shutil.move(str(DONE), str(bak / f"TODO-DONE.md.created-{stamp}"))
        moved = []
        for tid, proof in a.done:
            i, j = block(lines, tid)
            blk = lines[i:j] + [f"  Review: ({today} {now}) {proof.strip()}", f"  Done: {today}"]
            blk[0] = blk[0].replace("- [ ]", "- [x]", 1)
            del lines[i:j]
            moved.append("\n".join(blk))
            print(f"done {tid}: {blk[0][:90]}")
        if a.dry:
            print(f"DRY: would move {len(moved)}, add {len(a.add)}, left-off {'yes' if a.left_off else 'no'}")
            return 0
        tmp = TODO.with_suffix(".md.tmp")
        tmp.write_text("\n".join(lines), encoding="utf-8")
        os.replace(tmp, TODO)
        if moved:
            if not DONE.exists():
                DONE.write_text("# Finished to-do items\n\nMoved here from TODO-ALL.md when ticked (HANDOFF section 2).\n",
                                encoding="utf-8")
            with open(DONE, "a", encoding="utf-8") as d:
                d.write("\n## " + today + "\n" + "\n".join(moved) + "\n")
        added = 0
        lines_before_add = TODO.read_text(encoding="utf-8").split("\n")
        if a.add:
            import todo_merge  # the lock is already held here, so call merge() (not main(), which locks again)
            frag = Path(tempfile.mkstemp(suffix=".md")[1])
            frag.write_text("".join(
                f"- [ ] [P2][1h][unfinished] {t.strip()}\n  Computer: All\n  Project: {a.project}\n"
                f"  Section: Found {today}\n  Where: {w.strip()}\n  Found: {f.strip()}\n  Do: {d.strip()}\n"
                for t, w, f, d in (x.split("|") for x in a.add)), encoding="utf-8")
            before = count(TODO.read_text(encoding="utf-8").split("\n"))
            try:
                rc = todo_merge.merge([str(frag)])
            except Exception as e:  # T0963: a crash in merge used to leave the done items moved and no restore
                print(f"todo_merge crashed ({type(e).__name__}: {e}); restoring the backups")
                restore()
                return 1
            finally:
                frag.unlink(missing_ok=True)
            added = count(TODO.read_text(encoding="utf-8").split("\n")) - before
            if rc:
                # Restore BOTH files: the done items were already appended to TODO-DONE.md above.
                # OUTCOME 2026-11-21: found by the doc review; before, only TODO-ALL.md came back, so a
                # refused --add left the closed items in both files.
                print("REFUSED by todo_merge; restoring the backups")
                restore()
                return 1
        final = TODO.read_text(encoding="utf-8").split("\n")
        # A project that --add creates gets its own Standard line from todo_merge (11-21), so the expected
        # Standard count grows by the number of new "### " project headings. OUTCOME 2026-11-21: found while
        # closing T0068; before this, an --add into a new project would have been refused and rolled back.
        std_want = std0 + count(final, "### ") - count(lines_before_add, "### ")
        if count(final) != items0 - len(moved) + added or count(final, STD) != std_want:
            print(f"REFUSED: items {items0} -> {count(final)} (expected {items0 - len(moved) + added}), "
                  f"Standard {std0} -> {count(final, STD)}; restoring the backup")
            restore()
            return 1
        if a.left_off:
            text = doc.read_text(encoding="utf-8")
            m = re.search(r"^## Left off[^\n]*\n", text, re.M)
            if m:
                text = text[:m.end()] + f"- {today} {now}: {a.left_off.strip()}\n" + text[m.end():]
            else:
                text += f"\n## Left off\n- {today} {now}: {a.left_off.strip()}\n"
            doc.write_text(text, encoding="utf-8")
        print(f"closed {len(moved)}, added {added}, items {items0} -> {count(final)}, Standard lines {std0} -> "
              f"{count(final, STD)} (all kept)"
              + (f", Left off updated in {doc.name}" if a.left_off else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
