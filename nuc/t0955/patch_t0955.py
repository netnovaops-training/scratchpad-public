#!/usr/bin/env python3
"""patch_t0955.py - T0955 in COPIES of todo_merge.py and todo_api.py: a closed to-do number is never given out again.

    python3 patch_t0955.py DIR      (DIR holds copies of todo_merge.py and todo_api.py)

Why (11-21 doc review): new numbers came from TODO-ALL.md only, but todo_close.py MOVES finished items to
TODO-DONE.md. Closing the highest-numbered item and then adding one gave its number out again (on 11-22 the
highest open was T0967 and the highest done T0963, so it was one close away).
Now both places that hand out numbers also read the highest **T####** (and "Also covers: T####") in
TODO-DONE.md, which sits next to TODO-ALL.md. A missing TODO-DONE.md counts as 0 (nothing closed yet).
Refuses the live folder, an already patched file, or old text not found exactly once.
Variables: d (the folder of copies), texts (name -> text), swap() (exact-once replace), HELPER (the shared code).
"""
import sys
from pathlib import Path

d = Path(sys.argv[1]).expanduser() if len(sys.argv) == 2 else None
if d is None or not (d / "todo_merge.py").is_file() or not (d / "todo_api.py").is_file():
    raise SystemExit("usage: patch_t0955.py <folder with copies of todo_merge.py and todo_api.py>")
if d.resolve() == (Path.home() / "learning-src").resolve():
    raise SystemExit("refusing to patch the LIVE learning-src folder")
texts = {n: (d / n).read_text(encoding="utf-8") for n in ("todo_merge.py", "todo_api.py")}
if any("done_max" in t for t in texts.values()):
    raise SystemExit("already patched")


def swap(name, old, new):
    if texts[name].count(old) != 1:
        raise SystemExit(f"{name}: expected exactly one copy of {old[:60]!r}, found {texts[name].count(old)}")
    texts[name] = texts[name].replace(old, new)


HELPER = '''

def done_max() -> int:
    """T0955: the highest number already used in TODO-DONE.md (closed items move there), 0 if none.
    New numbers must be above it, or closing the top item and adding one would reuse its number."""
    done = TODO.with_name("TODO-DONE.md")
    if not done.exists():
        return 0
    nums = [int(a or b) for a, b in re.findall(r"\\*\\*T(\\d{4,})\\*\\*|Also covers: T(\\d{4,})",
                                                done.read_text(encoding="utf-8"))]
    return max(nums, default=0)
'''
# The helper goes right after the TODO path line in both files. OUTCOME 11-22: the first try put it before the
# first "def", which split a @contextmanager decorator from its function in todo_api.py and broke LOCKED().
TODO_LINE = 'TODO = Path(os.environ.get("TODO_FILE", str(Path.home() / "nuc-homelab" / "TODO-ALL.md")))\n'
swap("todo_merge.py", TODO_LINE, TODO_LINE + HELPER + "\n")
swap("todo_merge.py", "    seen, next_id = set(), 1\n",
     "    seen, next_id = set(), done_max() + 1   # T0955: never reuse a closed item's number\n")
# todo_api.py: same helper, and add() counts it
swap("todo_api.py", TODO_LINE, TODO_LINE + HELPER + "\n")
swap("todo_api.py", '''        new_id = "T%04d" % (max(nums) + 1 if nums else 1)
''', '''        new_id = "T%04d" % (max(nums + [done_max()]) + 1)   # T0955: above closed numbers too
''')
for name, text in texts.items():
    compile(text, name, "exec")
    (d / name).write_text(text, encoding="utf-8")
print("patched: todo_merge.py, todo_api.py")
