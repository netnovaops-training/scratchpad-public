"""t1036_patch1.py - T1036 step 1 (2026-11-27 autopilot): Abyss send page small UI fixes F7, F8, F9.

F7: every "x.x MB" on the send page goes through sizeText() (KB under 1 MB), so small files stop reading "0.0 MB".
F8: the play-time choice label "At most, in all" becomes "Longest it can play"; summary "At most:" -> "Longest:".
F9: the thumbnail remove button gets class "thumbx" and a 44x44 hit area; the visible dot stays 28px (drawn by
    ::before). A class, not ".thumb button", because ".thumb button" also styled the Trim button (trim.css).

Run on the NUC in ~/nuc-homelab/abyss/static. Each replacement must match exactly once or the script stops
before writing anything (outcome noted by the caller in T1036's Review line).
"""
from pathlib import Path

EDITS = {
    "send.js": [
        ('" (about " + (total() / 1048576).toFixed(1) + " MB), locked',
         '" (about " + sizeText(total()) + "), locked'),
        ('(total() / 1048576).toFixed(1) + " MB" + (files.length < MAX_FILES',
         'sizeText(total()) + (files.length < MAX_FILES'),
        ('b.title = it.name + " · " + (it.size / 1048576).toFixed(1) + " MB · "',
         'b.title = it.name + " · " + sizeText(it.size) + " · "'),
        ('bits.push("At most: " + labelOf(', 'bits.push("Longest: " + labelOf('),
        ('const x = document.createElement("button"); x.type = "button"; x.textContent = "×";',
         'const x = document.createElement("button"); x.type = "button"; x.className = "thumbx"; x.textContent = "×";'
         '   // T1036 F9: 44x44 tap area (abyss.css .thumbx)'),
    ],
    "send.html": [
        ('<span class="label" id="viewLabel">At most, in all</span>',
         '<span class="label" id="viewLabel">Longest it can play</span>'),
    ],
    "abyss.css": [
        ('.thumb button{position:absolute;top:4px;right:4px;width:28px;height:28px;border:0;border-radius:50%;'
         'background:rgba(7,5,13,.85);\n  color:var(--ink);',
         '/* T1036 F9 (2026-11-27): the remove button is a 44x44 tap target at the corner; ::before draws the old 28px dot,\n'
         '   so it looks the same. isolation keeps the dot (z-index:-1) above the photo but under the x. */\n'
         '.thumb .thumbx{position:absolute;top:0;right:0;width:44px;height:44px;padding:0;border:0;border-radius:50%;'
         'background:none;isolation:isolate;\n  color:var(--ink);'),
    ],
}
EXTRA_CSS = ('.thumb .thumbx::before{content:"";position:absolute;inset:8px;border-radius:50%;'
             'background:rgba(7,5,13,.85);z-index:-1}\n')

out = {}
for name, pairs in EDITS.items():
    text = Path(name).read_text(encoding="utf-8")
    for old, new in pairs:
        n = text.count(old)
        if n != 1:
            raise SystemExit(f"STOP {name}: expected 1 match, found {n}: {old[:60]!r}")
        text = text.replace(old, new)
    out[name] = text

css = out["abyss.css"]
anchor = "/* step 5: \"From library\" picker */"
if css.count(anchor) != 1:
    raise SystemExit("STOP abyss.css: picker anchor not found once")
out["abyss.css"] = css.replace(anchor, EXTRA_CSS + anchor)

for name, text in out.items():
    Path(name).write_text(text, encoding="utf-8")
    print("patched", name)
