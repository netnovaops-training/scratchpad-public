#!/usr/bin/env python3
"""todo_merge.py - add findings files ("fragments") to the unified list ~/nuc-homelab/TODO-ALL.md (2026-11-16, v2).

    python3 todo_merge.py fragment1.md [fragment2.md ...]        add them
    python3 todo_merge.py --dry fragment.md                       say what would be added, change nothing

THE LIST (what this writes, what todo_api.py reads) has three levels and one line of tags per item:

    ## NUC                                  <- computer: NUC, PC, Pi, NAS, All
    ### Sign-on                             <- project / site
    #### Lock down the sign-in cookies      <- section: about one 2-hour block
    - [ ] **T0001** [P1][30m][security][necessary][easy][rec] Short title
      Where: ...
      Found: ...
      Do: ...
      Ask: a question for Jason            <- he answers on the page; the answer is saved on the next line
      Answer: ...

    tags: priority P1/P2/P3/PARKED, time (15m..4h), kind (broken, security, code, ui, backup, automation,
    unfinished, cleanup, career, docs), class (necessary, optional, cosmetic, wish), level (easy, medium,
    hard), and "rec" when it is one of the recommended first items of its project.

A FRAGMENT item carries the same things as field lines instead (see audit/FORMAT-V2.md):

    - [ ] [P1][30m][security] Short title
      Computer: NUC
      Project: Sign-on
      Section: Lock down the sign-in cookies
      Class: necessary
      Level: easy
      Recommended: yes
      Where: ... / Found: ... / Do: ... / Ask: ...

What this does: gives each new item the next free T-number, files it under its computer / project /
section (making them when missing), and skips an item whose title is already anywhere in the list, so
running the same fragment again adds nothing. Lines starting "OK: " are kept in a notes file next to the
list (TODO-ALL-checked-ok.md). Items already in the list, ticked boxes and answers are never touched.
The page reads the file on every load, so there is nothing to restart.

OUTCOME 2026-11-16: second run of the same fragments added 0 items; a fragment item without the new
field lines lands in "All / Unsorted" instead of being dropped.
REVIEW 2026-11-16 evening: the example item from the format file ("Short title in plain words") had been merged
as a real item (T0556); such template items are now skipped. The whole file is rewritten from the parsed tree,
so the write is now refused unless (items before + added) == items after, which stops a heading mix-up from
silently dropping items. Writes hold ~/.todo-all.lock, the same lock the /todo page takes for ticks and answers.
FIX 2026-11-21 (T0064): BEFORE, load_master() kept only headings, items and their detail lines, so every other
line (each project's "Standard (read first)" line, notes under a heading) vanished on the next merge: 75 lines
were lost on 11-17 at 23:26 and again unnoticed until 11-21, because the guard counted items only. NOW every
other non-blank line is kept, in order, right under the heading it sat under (PRE below), and a second guard
refuses the write unless the "other lines" are exactly the same before and after.
OUTCOME 2026-11-21: on a copy of the list with the 75 Standard lines restored, a merge kept all 75.

Variables: TODO (the list; TODO_FILE env points it at a copy for tests), OKFILE (TODO-ALL-checked-ok.md),
LOCKFILE (shared with the page), NEW_ITEM / HAS_ID / FIELD (line patterns), TEMPLATE_TITLES (example items).
"""
import fcntl
import os
import re
import sys
from pathlib import Path

TODO = Path(os.environ.get("TODO_FILE", str(Path.home() / "nuc-homelab" / "TODO-ALL.md")))


def done_max() -> int:
    """T0955: the highest number already used in TODO-DONE.md (closed items move there), 0 if none.
    New numbers must be above it, or closing the top item and adding one would reuse its number."""
    done = TODO.with_name("TODO-DONE.md")
    if not done.exists():
        return 0
    nums = [int(a or b) for a, b in re.findall(r"\*\*T(\d{4,})\*\*|Also covers: T(\d{4,})",
                                                done.read_text(encoding="utf-8"))]
    return max(nums, default=0)

OKFILE = TODO.with_name("TODO-ALL-checked-ok.md")
NEW_ITEM = re.compile(r"^- \[( |x|X)\] (?!\*\*T\d)(.*)$")
HAS_ID = re.compile(r"^- \[( |x|X)\] \*\*(T\d{4,})\*\*\s*(.*)$")
FIELD = re.compile(r"^\s+(Computer|Project|Section|Class|Level|Recommended):\s*(.*)$", re.I)
LOCKFILE = Path.home() / ".todo-all.lock"     # shared with todo_api.py
TEMPLATE_TITLES = {"short title in plain words", "short title"}   # the format file's example item, never real
STANDARD = ("Standard (read first): docs/PROJECT-STANDARD.md. Document it (step-by-step guide in docs/projects/, "
            "headers in the code), back up before every change, make the new version next to the old, test, swap "
            "only if better, keep the old version restorable for 30+ days. Never erase working code.")
COMPUTERS = ["NUC", "PC", "Pi", "NAS", "All"]
CLASSES = ["necessary", "optional", "cosmetic", "wish"]
LEVELS = ["easy", "medium", "hard"]
HEADER = """# To do: everything, in one list

One list for every computer and project. Tick a box on the page, or change "[ ]" to "[x]" here. Each section is about one 2-hour block. Questions for Jason are the "Ask:" lines; answer them on the page.
"""


def norm(title):
    """Title without its [tags], lower-case, for the already-there check."""
    return re.sub(r"\s+", " ", re.sub(r"^(\[[^\]]*\]\s*)+", "", title)).strip().lower()


def other_lines(text):
    """Every non-blank line that is not a heading, an item or an item's detail line (T0064 guard)."""
    return [ln.rstrip() for ln in text.splitlines()
            if ln.strip() and not ln.startswith(("#", "- [", "  "))]


def load_master(text, pre=None):
    """-> ordered {computer: {project: {section: [block, ...]}}}; a block = the item line + its detail lines.

    pre (dict, filled in place): (computer, project-or-None, section-or-None) -> the other lines found right
    under that heading (e.g. a project's "Standard (read first)" line), so merge() writes them back.
    """
    tree, comp, proj, sect = {}, None, None, None
    pre = {} if pre is None else pre
    for line in text.splitlines():
        if comp and line.strip() and not line.startswith("#") and not (
                proj and sect and (line.startswith("- [") or (line.startswith("  ") and tree[comp][proj][sect]))):
            pre.setdefault((comp, proj, sect), []).append(line.rstrip())   # T0064: keep, do not drop
            continue
        if line.startswith("#### "):
            sect = line[5:].strip()
            if comp and proj:
                tree[comp][proj].setdefault(sect, [])
        elif line.startswith("### "):
            proj, sect = line[4:].strip(), None
            if comp:
                tree[comp].setdefault(proj, {})
        elif line.startswith("## "):
            comp, proj, sect = line[3:].strip(), None, None
            tree.setdefault(comp, {})
        elif comp and proj and sect and line.strip():
            blocks = tree[comp][proj][sect]
            if line.startswith("  ") and blocks:
                blocks[-1].append(line.rstrip())
            elif line.startswith("- ["):
                blocks.append([line.rstrip()])
    return tree


def fragment_items(text):
    """-> ([item block, ...], [ok note, ...]) from a fragment, whatever headings it uses."""
    items, oks, cur = [], [], None
    for line in text.splitlines():
        if NEW_ITEM.match(line) or HAS_ID.match(line):
            cur = [line.rstrip()]
            items.append(cur)
        elif cur is not None and line.startswith("  ") and line.strip():
            cur.append(line.rstrip())
        else:
            cur = None
            m = re.match(r"^\s*[-*]?\s*OK:\s*(.+)$", line)
            if m:
                oks.append(m.group(1).strip())
    return items, oks


def pick(value, allowed, default):
    v = (value or "").strip().lower()
    for a in allowed:
        if v.startswith(a.lower()):
            return a
    return default


def convert(block, next_id):
    """A fragment block -> (computer, project, section, master block)."""
    m = NEW_ITEM.match(block[0])
    done, rest = m.group(1).lower(), m.group(2).strip()
    tags = re.match(r"^((?:\[[^\]]*\]\s*)*)(.*)$", rest)
    tag_list = re.findall(r"\[([^\]]*)\]", tags.group(1))
    title = tags.group(2).strip()
    f, details = {}, []
    for line in block[1:]:
        fm = FIELD.match(line)
        if fm:
            f[fm.group(1).lower()] = fm.group(2).strip()
        else:
            details.append("  " + line.strip())
    pri = next((t.upper() for t in tag_list if re.fullmatch(r"(?i)p[1-3]|parked", t)), "P2")
    time_tag = next((t.lower() for t in tag_list if re.fullmatch(r"(?i)\d+(\.\d+)?[mh]", t)), "30m")
    kind = next((t.lower() for t in tag_list if t.upper() != pri and t.lower() != time_tag), "unfinished")
    default_class = "wish" if pri == "PARKED" else ("cosmetic" if pri == "P3" and kind in ("ui", "cleanup", "docs") else
                                                  ("optional" if pri == "P3" else "necessary"))
    cls = pick(f.get("class"), CLASSES, default_class)
    level = pick(f.get("level"), LEVELS, "medium")
    rec = (f.get("recommended") or "").strip().lower().startswith("y")
    comp = pick(f.get("computer"), COMPUTERS, "All")
    proj = re.sub(r"\s+", " ", f.get("project") or "Unsorted").strip(" #") or "Unsorted"
    sect = re.sub(r"\s+", " ", f.get("section") or "General").strip(" #") or "General"
    head = "- [%s] **T%04d** [%s][%s][%s][%s][%s]%s %s" % (done, next_id, pri, time_tag, kind, cls, level,
                                                           "[rec]" if rec else "", title)
    return comp, proj, sect, [head] + details, title


def count_items(text):
    return sum(1 for line in text.splitlines() if HAS_ID.match(line))


def main(argv):
    with open(LOCKFILE, "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)      # wait for any tick or answer being saved from the page
        return merge(argv)


def merge(argv):
    dry = "--dry" in argv
    files = [a for a in argv if not a.startswith("--")]
    text = TODO.read_text(encoding="utf-8") if TODO.exists() else HEADER
    before = count_items(text)
    pre = {}
    tree = load_master(text, pre)
    seen, next_id = set(), done_max() + 1   # T0955: never reuse a closed item's number
    for projs in tree.values():
        for sects in projs.values():
            for blocks in sects.values():
                for b in blocks:
                    m = HAS_ID.match(b[0])
                    if m:
                        seen.add(norm(m.group(3)))
                        next_id = max(next_id, int(m.group(2)[1:]) + 1)
                    for extra in b[1:]:          # items folded in by todo_dedupe.py stay "already there"
                        am = re.match(r"^\s+Also covers: T(\d{4,}) (.*)$", extra)
                        if am:
                            seen.add(norm(am.group(2)))
                            next_id = max(next_id, int(am.group(1)) + 1)
    old_oks = OKFILE.read_text(encoding="utf-8").splitlines() if OKFILE.exists() else ["# Checked and found OK (no action needed)", ""]
    added = skipped = new_projects = 0
    per = {}
    for f in files:
        items, oks = fragment_items(Path(f).read_text(encoding="utf-8"))
        for o in oks:
            if "- " + o not in old_oks:
                old_oks.append("- " + o)
        for b in items:
            if HAS_ID.match(b[0]):
                skipped += 1
                continue
            comp, proj, sect, block, title = convert(b, next_id)
            if norm(title) in seen or norm(title) in TEMPLATE_TITLES:
                skipped += 1
                continue
            seen.add(norm(title))
            if proj not in tree.get(comp, {}):   # a brand-new project gets the same Standard line as all others
                pre[(comp, proj, None)] = [STANDARD]
                new_projects += 1
            tree.setdefault(comp, {}).setdefault(proj, {}).setdefault(sect, []).append(block)
            next_id += 1
            added += 1
            per[comp] = per.get(comp, 0) + 1
    print("%s: %d added %s, %d already there. Next free number: T%04d" % ("DRY RUN" if dry else "merged", added, per, skipped, next_id))
    if dry:
        return 0
    head = text.split("\n## ")[0].rstrip() if "\n## " in text else HEADER.rstrip()
    out = [head, ""]
    order = [c for c in COMPUTERS if c in tree] + [c for c in tree if c not in COMPUTERS]
    for comp in order:
        out += ["## " + comp] + pre.get((comp, None, None), []) + [""]
        for proj, sects in tree[comp].items():
            out += ["### " + proj] + pre.get((comp, proj, None), []) + [""]
            for sect, blocks in sects.items():
                out += ["#### " + sect] + pre.get((comp, proj, sect), [])
                for b in blocks:
                    out += b
                out += [""]
    after = count_items("\n".join(out))
    if after != before + added:
        print("REFUSED: the list had %d items, %d were added, but the rewrite holds %d. Nothing written; "
              "look for an item outside a ## / ### / #### heading." % (before, added, after))
        return 1
    # T0064 second guard: the non-item lines (Standard lines, notes) must survive the rewrite unchanged.
    lost = sorted(set(other_lines(text)) - set(other_lines("\n".join(out))))
    if len(other_lines(text)) + new_projects != len(other_lines("\n".join(out))) or lost:
        print("REFUSED: %d non-item line(s) would be lost, e.g. %r. Nothing written." % (
            max(len(lost), 1), (lost or ["(count changed)"])[0][:80]))
        return 1
    tmp = TODO.with_suffix(".md.tmp")
    tmp.write_text("\n".join(out), encoding="utf-8")
    os.replace(tmp, TODO)
    OKFILE.write_text("\n".join(old_oks) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
