#!/usr/bin/env python3
"""todo_steps.py - 5-minute steps on to-do items (T0069, 2026-11-21 autopilot).

Jason 11-16: with five free minutes he wants to pick something small, stop, resume later and tick it off,
with Claude (or another model) reading and updating the same list. This file owns the three item lines that
make that work, and is the ONE place that reads or changes them (todo_api.py and the T0411 MCP tool import it):

    Steps: write the parser | add the page filter | add the button | test on a copy
    Step: 2/4 add the page filter          the step to do now (k of N)
    Left off: 2026-11-21 step 1/4 done (by claude): parser in todo_steps.py

"Steps:" is the whole plan split on " | ". "Step:" names the current one. Marking a step done moves Step
to k+1 (its text comes from Steps), or to "Step: done N/N" after the last one, and rewrites "Left off:".
An item with no Steps line has no 5-minute steps yet; nothing here invents them.

Design choice (autopilot default, 2026-11-21): the item hint only named "Step: 1/4 <action>", which cannot
tell the page what step 2 says, so the full plan lives on its own "Steps:" line. One line, not one line per
step, so the existing item format (one-line fields, two-space indent) stays the same for todo_merge.py and
todo_note.py.

Who may tick: Jason's Answer on T0069 (2026-11-21) = a local model may tick a step it finished, after Claude
checks it. So done() records who did it (--by) in the Left off line; the check is the caller's job (the MCP
tool must not offer done() to a model without that check).

    python3 todo_steps.py show T0069
    python3 todo_steps.py set T0069 "write the parser | add the page filter | add the button"
    python3 todo_steps.py done T0069 [--by claude] [--note "parser in todo_steps.py"] [--dry]
    python3 todo_steps.py small [--minutes 5] [--json]     items whose current step is open

Undo (T0069 step 3, the page's "Done this step" button): raw_lines() keeps the old Step / Left off values,
restore() puts them back only while Step still holds what the tick wrote (no CLI command; the page uses it).

Writes hold ~/.todo-all.lock (same lock as the /todo page, todo_merge.py, todo_note.py) and leave a backup
next to the list (TODO-ALL.md.bak-steps-<time>). Tests: test_todo_steps.py (runs on a temp copy only).
"""
import fcntl
import json
import os
import re
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

TODO = Path(os.environ.get("TODO_FILE", str(Path.home() / "nuc-homelab" / "TODO-ALL.md")))
LOCKFILE = Path(os.environ.get("TODO_LOCK", str(Path.home() / ".todo-all.lock")))
TZ = ZoneInfo(os.environ.get("TODO_TZ", "America/New_York"))   # same as todo_api.py: Jason's local date
ITEM = re.compile(r"^- \[( |x|X)\] \*\*(T\d{4,})\*\*")
STEP = re.compile(r"^(\d+)/(\d+)\s+(.*)$")
DONE_STEP = re.compile(r"^done\s+(\d+)/(\d+)$")
MAX_STEPS = 12          # a plan longer than this is not 5-minute steps any more; set() refuses it
MAX_TEXT = 200          # one step's text; longer is cut (the page shows one line)


def split_steps(text):
    """'a | b | c' -> ['a', 'b', 'c']; empty parts are dropped, each part is one line of at most MAX_TEXT."""
    return [re.sub(r"\s+", " ", p).strip()[:MAX_TEXT] for p in (text or "").split("|") if p.strip()]


def read_state(body):
    """Item detail lines -> {"steps": [...], "k": current 1-based step or None, "n", "text", "done", "left"}.

    k is None when the item has no Step line. done is True after the last step ("Step: done N/N").
    A Step line that does not parse is reported as k=None with "bad" holding the raw text, never guessed.
    """
    state = {"steps": [], "k": None, "n": 0, "text": "", "done": False, "left": "", "bad": ""}
    for line in body:
        s = line.strip()
        if s.startswith("Steps:"):
            state["steps"] = split_steps(s[6:])
        elif s.startswith("Step:"):
            raw = s[5:].strip()
            if (m := DONE_STEP.match(raw)):
                state.update(k=int(m.group(1)), n=int(m.group(2)), done=True)
            elif (m := STEP.match(raw)):
                state.update(k=int(m.group(1)), n=int(m.group(2)), text=m.group(3).strip())
            else:
                state["bad"] = raw
        elif s.startswith("Left off:"):
            state["left"] = s[9:].strip()
    if not state["n"] and state["steps"]:
        state["n"] = len(state["steps"])
    return state


def _put(body, key, value):
    """Replace the item's `key:` line IN PLACE with `value` (None removes it), else add it before Done:/at the end.

    OUTCOME 2026-11-21 (T0069 step 3): this used to delete the line and re-add it before Done:/at the end, so a
    tick moved Step/Left off below newer Review lines and an Undo did not give back the same file (diff showed
    the same lines in a new order, found by the :8799 test on a list copy). Now the first match keeps its place.
    """
    prefix = "  " + key + ":"
    hit = [i for i, l in enumerate(body) if l.startswith(prefix + " ") or l == prefix]
    line = None if value is None else "%s %s" % (prefix, value)
    if hit:
        out = [l for i, l in enumerate(body) if i not in hit[1:]]
        if line is None:
            del out[hit[0]]
        else:
            out[hit[0]] = line
        return out
    out = list(body)
    if line is not None:
        at = next((i for i, l in enumerate(out) if l.startswith("  Done: ")), len(out))
        out.insert(at, line)
    return out


def set_steps(body, text):
    """New plan for an item: writes Steps:, puts Step: at 1/N. Raises ValueError for 0 or > MAX_STEPS steps."""
    steps = split_steps(text)
    if not steps or len(steps) > MAX_STEPS:
        raise ValueError("need 1-%d steps split by ' | ', got %d" % (MAX_STEPS, len(steps)))
    body = _put(body, "Steps", " | ".join(steps))
    return _put(body, "Step", "1/%d %s" % (len(steps), steps[0]))


def mark_done(body, by="jason", note="", today=None):
    """Current step done: Step moves to k+1 (or 'done N/N'), Left off says which step, who, and the note.

    Raises ValueError when there is nothing to tick (no Step line, a Step line that does not parse, or all
    steps already done), so a caller never silently writes a wrong step.
    """
    st = read_state(body)
    if st["bad"]:
        raise ValueError("Step line does not parse: %r" % st["bad"])
    if st["k"] is None:
        raise ValueError("item has no Step line")
    if st["done"]:
        raise ValueError("all %d steps are already done" % st["n"])
    k, n = st["k"], st["n"]
    today = today or datetime.now(TZ).strftime("%Y-%m-%d")
    who = re.sub(r"[^\w .-]", "", by or "jason")[:40] or "jason"
    left = "%s step %d/%d done (by %s)" % (today, k, n, who)
    if note:
        left += ": " + re.sub(r"\s+", " ", note).strip()[:MAX_TEXT]
    if k >= n:
        nxt = "done %d/%d" % (n, n)
    else:
        text = st["steps"][k] if k < len(st["steps"]) else "(next step not written yet)"
        nxt = "%d/%d %s" % (k + 1, n, text)
    body = _put(body, "Step", nxt)
    return _put(body, "Left off", left)


def raw_lines(body):
    """-> {"step": text after 'Step:' or "", "left": text after 'Left off:' or ""}: what an undo must put back."""
    out = {"step": "", "left": ""}
    for line in body:
        s = line.strip()
        if s.startswith("Step:"):
            out["step"] = s[5:].strip()
        elif s.startswith("Left off:"):
            out["left"] = s[9:].strip()
    return out


def restore(body, step, left, expect):
    """Undo one mark_done (T0069 step 3, the page's Undo): put the old Step and Left off lines back.

    step/left are the raw values raw_lines() gave BEFORE the tick ("" left = no Left off line). expect is the
    Step value the tick wrote; if the item's Step line is no longer exactly that (someone ticked again, or the
    CLI/a model changed it), raises ValueError and writes nothing, so a late Undo can never clobber newer work.
    step must parse as 'k/N text' or 'done N/N': the page sends it back, so it is checked, never trusted.
    """
    now = raw_lines(body)["step"]
    if now != (expect or "").strip():
        raise ValueError("step changed since the tick (now %r); nothing undone" % now)
    step = re.sub(r"\s+", " ", step or "").strip()[:MAX_TEXT + 12]
    if not (STEP.match(step) or DONE_STEP.match(step)):
        raise ValueError("old step does not parse: %r" % step)
    left = re.sub(r"\s+", " ", left or "").strip()[:MAX_TEXT + 80]
    body = _put(body, "Step", step)
    return _put(body, "Left off", left or None)


def find_item(lines, tid):
    """-> (index of the item line, index just past its detail lines) or None. Same rule as todo_api.find_item."""
    for i, line in enumerate(lines):
        m = ITEM.match(line)
        if m and m.group(2) == tid:
            j = i + 1
            while j < len(lines) and lines[j].startswith("  ") and lines[j].strip():
                j += 1
            return i, j
    return None


def items_with_steps(text):
    """Every open item that has an open current step -> [{"id", "title", "k", "n", "text", "left"}]."""
    lines, out = text.split("\n"), []
    for i, line in enumerate(lines):
        m = ITEM.match(line)
        if not m or m.group(1) != " ":
            continue
        at = find_item(lines, m.group(2))
        st = read_state(lines[at[0] + 1:at[1]])
        if st["k"] is not None and not st["done"] and not st["bad"]:
            title = re.sub(r"^- \[.\] \*\*T\d+\*\*\s*(\[[^\]]*\])*\s*", "", line).strip()
            out.append({"id": m.group(2), "title": title[:160], "k": st["k"], "n": st["n"],
                        "text": st["text"], "left": st["left"]})
    return out


def edit(tid, change, dry=False):
    """Apply change(body) -> new body to item tid under the shared lock. Returns (old_state, new_state).

    Raises KeyError for an unknown item; whatever change() raises (ValueError) passes through unwritten.
    """
    if not re.fullmatch(r"T\d{4,}", tid or ""):
        raise KeyError(tid)
    with open(LOCKFILE, "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        lines = TODO.read_text(encoding="utf-8").split("\n")
        at = find_item(lines, tid)
        if not at:
            raise KeyError(tid)
        i, j = at
        old = lines[i + 1:j]
        new = change(list(old))
        if not dry and new != old:
            shutil.copy2(TODO, str(TODO) + ".bak-steps-" + time.strftime("%Y%m%d-%H%M%S"))
            lines[i + 1:j] = new
            tmp = TODO.with_suffix(".md.steps.tmp")
            tmp.write_text("\n".join(lines), encoding="utf-8")
            os.replace(tmp, TODO)
        return read_state(old), read_state(new)


def _arg(argv, flag, default=""):
    return argv[argv.index(flag) + 1] if flag in argv and argv.index(flag) + 1 < len(argv) else default


def main(argv):
    if not argv or argv[0] not in ("show", "set", "done", "small"):
        print(__doc__.split("\n\n")[-2])
        return 2
    cmd, dry = argv[0], "--dry" in argv
    if cmd == "small":
        rows = items_with_steps(TODO.read_text(encoding="utf-8"))
        if "--json" in argv:
            print(json.dumps(rows, indent=1))
        else:
            for r in rows:
                print("%s  %d/%d  %s   [%s]" % (r["id"], r["k"], r["n"], r["text"], r["title"][:60]))
            print("%d items with an open 5-minute step" % len(rows))
        return 0
    tid = argv[1] if len(argv) > 1 else ""
    try:
        if cmd == "show":
            old, _ = edit(tid, lambda b: b, dry=True)
            print(json.dumps(old, indent=1))
            return 0
        if cmd == "set":
            old, new = edit(tid, lambda b: set_steps(b, argv[2] if len(argv) > 2 else ""), dry=dry)
        else:
            old, new = edit(tid, lambda b: mark_done(b, by=_arg(argv, "--by", "jason"),
                                                     note=_arg(argv, "--note")), dry=dry)
    except KeyError:
        print("no such item: %s" % tid)
        return 1
    except ValueError as e:
        print("not changed: %s" % e)
        return 1
    print("%s %s: step %s/%s -> %s" % ("DRY RUN" if dry else "written", tid, old["k"], old["n"],
                                       "done" if new["done"] else "%s/%s %s" % (new["k"], new["n"], new["text"])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
