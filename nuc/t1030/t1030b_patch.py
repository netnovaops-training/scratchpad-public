"""t1030b_patch.py - T1030 finish stage (2026-11-27 autopilot): fixes from the finish audit of Abyss /new.

    python3 t1030b_patch.py STATIC_DIR        (STATIC_DIR = the folder holding send.html, send.js, abyss.css)

Idempotent: a step whose new text is already there is skipped; a step whose old anchor is missing makes the script
refuse (exit 1) and write nothing. Audit that found these (web-design-guidelines + better-accessibility, source):
  1. Sticky Make on phones (abyss.css, < 40rem) is 54px + 12px off the bottom and can sit fully over a focused field
     when tabbing down the form (WCAG 2.4.11 Focus Not Obscured). Fix: html scroll-padding-bottom on phones, so the
     browser scrolls a focused field clear of the sticky button.
  2. sayAt() scrolled with behavior "smooth" even under prefers-reduced-motion (2.3.3; guideline: honor reduced
     motion). Fix: "auto" when the user asked for less motion.
  3. sayAt() wrote the error next to the field but did not tie it to the field: no aria-invalid / aria-describedby
     (3.3.1, 1.3.1), so a screen reader on the focused field heard no error. Fix: set both; clear aria-invalid when
     Stream only changes or the end date becomes valid.
  4. "Loading..." -> "Loading…" (3 places; guideline typography). No test reads the old text (grep 11-27).
"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])
STEPS = [
    ("send.js",
     '  if (inlineId) $(inlineId).textContent = t;\n'
     '  try { f.focus(); f.scrollIntoView({block: "center", behavior: "smooth"}); } catch (e) {}\n',
     '  if (inlineId) $(inlineId).textContent = t;\n'
     '  // T1030 finish (2026-11-27 autopilot): the finish audit found the error was shown next to the field but not\n'
     '  // tied to it (no aria-invalid / aria-describedby, WCAG 3.3.1 + 1.3.1), and the scroll stayed smooth under\n'
     '  // prefers-reduced-motion. endAt has no inlineId: its error already sits in #endMsg (endCheck writes it).\n'
     '  f.setAttribute("aria-invalid", "true");\n'
     '  const tip = inlineId || (id === "endAt" ? "endMsg" : "");\n'
     '  if (tip) f.setAttribute("aria-describedby", tip);\n'
     '  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;\n'
     '  try { f.focus(); f.scrollIntoView({block: "center", behavior: calm ? "auto" : "smooth"}); } catch (e) {}\n'),
    ("send.js",
     '$("moreOpts").addEventListener("change", e => { if (e.target.id === "stream") $("streamMsg").textContent = ""; drawMore(); });\n',
     '// T1030 finish: changing Stream only clears its error AND its aria-invalid (set by sayAt).\n'
     '$("moreOpts").addEventListener("change", e => {\n'
     '  if (e.target.id === "stream") { $("streamMsg").textContent = ""; $("stream").removeAttribute("aria-invalid"); }\n'
     '  drawMore();\n'
     '});\n'),
    ("send.js",
     '  $("endMsg").classList.toggle("err", !endOk()); ready();\n',
     '  $("endMsg").classList.toggle("err", !endOk());\n'
     '  if (endOk()) $("endAt").removeAttribute("aria-invalid");  // T1030 finish: a valid date clears sayAt\'s mark\n'
     '  ready();\n'),
    ("send.js", '  libSay("Loading...");\n', '  libSay("Loading…");\n'),
    ("send.html", 'aria-live="polite">Loading...</p>', 'aria-live="polite">Loading…</p>'),
    ("send.html", '<p class="msg" id="notesMsg">Loading...</p>', '<p class="msg" id="notesMsg">Loading…</p>'),
    ("abyss.css",
     '    box-shadow:0 6px 18px rgba(0,0,0,.6)}\n}\n',
     '    box-shadow:0 6px 18px rgba(0,0,0,.6)}\n'
     '  /* T1030 finish (2026-11-27 autopilot): keep a focused field clear of the sticky Make (WCAG 2.4.11). 54px\n'
     '     button + 12px gap + 18px room; the browser uses scroll-padding when it scrolls focus into view. */\n'
     '  html{scroll-padding-bottom:calc(env(safe-area-inset-bottom,0px) + 84px)}\n'
     '}\n'),
]

texts = {n: (ROOT / n).read_text(encoding="utf-8") for n in {s[0] for s in STEPS}}
bad = 0
for i, (name, old, new) in enumerate(STEPS, 1):
    t = texts[name]
    if new in t:
        print(f"step {i} {name}: already done")
    elif t.count(old) == 1:
        texts[name] = t.replace(old, new)
        print(f"step {i} {name}: ok")
    else:
        print(f"step {i} {name}: ANCHOR {'MISSING' if old not in t else 'NOT UNIQUE'}")
        bad += 1
if bad:
    print(f"refused: {bad} step(s) failed, nothing written")
    sys.exit(1)
for name, t in texts.items():
    (ROOT / name).write_text(t, encoding="utf-8", newline="\n")
print("all ok")
