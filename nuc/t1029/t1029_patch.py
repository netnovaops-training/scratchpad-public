#!/usr/bin/env python3
"""t1029_patch.py DIR - Abyss input and choice borders to 3:1 contrast (T1029, review F6, WCAG 1.4.11).

BEFORE: every control boundary used --line #2c2142: 1.24:1 on --card, 1.35:1 on --bg, 1.16:1 on --card2 (measured
2026-11-26 with the WCAG formula on the NUC), far below the 3:1 that WCAG 1.4.11 asks for UI component boundaries.
AFTER: a new --edge #73639a token (3.52 / 3.84 / 3.29:1 on card / bg / card2; #6e5f94 only just passed at 3.08 on
card2, so the lighter one was picked for margin) on the 11 control borders the 14:05 plan listed. --line stays for
dividers (card edges, list rules, tabs, the progress bar), which are not controls.
Anchored on each line's own text (not line numbers), so a drifted file stops instead of patching the wrong rule.
Idempotent: a line already on --edge is left alone.
"""
import pathlib
import sys

D = pathlib.Path(sys.argv[1]) / "static"

# (file, a unique text on the rule's line that must contain "var(--line)")
TARGETS = [
    ("abyss.css", "input[type=text],input[type=password]{width:100%;background:var(--card2);border:1px solid var(--line)"),
    ("abyss.css", ".seg button{flex:1 1 auto;min-height:46px;border-radius:999px;border:1px solid var(--line)"),
    ("abyss.css", "input[type=search]{width:100%;background:var(--card2);border:1px solid var(--line)"),
    ("abyss.css", ".pick{position:relative;aspect-ratio:1;border-radius:12px;overflow:hidden;background:var(--card2);border:2px solid var(--line)"),
    ("abyss.css", "  border:1px solid var(--line);border-radius:12px;color:var(--ink);font-weight:600;font-size:.95rem;line-height:1.2;font-family:inherit;padding:10px}"),
    ("abyss.css", ".fclear{flex:0 0 auto;min-width:44px;min-height:44px;padding:0 10px;border:1px solid var(--line)"),
    ("abyss.css", "  background:var(--card2);border:2px solid var(--line);color:var(--ink);cursor:pointer;font:inherit}"),
    ("abyss.css", "input[type=datetime-local]{display:block;width:100%;margin:10px 0 0;background:var(--card2);border:1px solid var(--line)"),
    ("album.css", "input[type=datetime-local]{display:block;width:100%;margin:6px 0 0;background:var(--card2);border:1px solid var(--line)"),
    ("album.css", ".namebar input{flex:1;min-width:0;font-size:1.4rem;font-weight:700;background:transparent;border:0;border-bottom:1px solid var(--line)"),
    ("album.css", "input[type=number],select{display:block;width:100%;margin:6px 0 0;background:var(--card2);border:1px solid var(--line)"),
]
TOKEN_OLD = "--ring:#ff8a3d;--line:#2c2142;"
TOKEN_NEW = "--ring:#ff8a3d;--line:#2c2142;--edge:#73639a;"
NOTE = ("/* T1029 (2026-11-26): --edge #73639a = control boundaries (inputs, choices), 3.29:1+ on card2/card/bg for\n"
        "   WCAG 1.4.11; --line #2c2142 (1.24:1) stays for dividers only. Was --line on every control. */\n")

texts = {}
for name in ("abyss.css", "album.css"):
    texts[name] = (D / name).read_text(encoding="utf-8")

s = texts["abyss.css"]
if TOKEN_NEW not in s:
    if s.count(TOKEN_OLD) != 1:
        sys.exit("t1029_patch: token line not found once")
    s = s.replace(TOKEN_OLD, TOKEN_NEW)
    s = s.replace(":root{", NOTE + ":root{", 1)
texts["abyss.css"] = s

for name, anchor in TARGETS:
    s = texts[name]
    done = anchor.replace("var(--line)", "var(--edge)")
    if done in s and anchor not in s:
        continue
    if s.count(anchor) != 1:
        sys.exit("t1029_patch: %s: %d hits for %r" % (name, s.count(anchor), anchor[:70]))
    texts[name] = s.replace(anchor, done)

for name, s in texts.items():
    (D / name).write_text(s, encoding="utf-8", newline="\n")
print("t1029_patch: ok,", sum(t.count("var(--edge)") for t in texts.values()), "uses of --edge")
