"""T1036 slice 2 patch (2026-11-28), run in a COPY of ~/nuc-homelab/abyss/static. Each replace must hit exactly once."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def sub(name, old, new):
    p = root / name
    s = p.read_text()
    assert s.count(old) == 1, (name, old[:60], s.count(old))
    p.write_text(s.replace(old, new))


# F11: the spaced, upper-case 11.8px ABYSS label -> sentence case, normal spacing, readable size (one rule, 7 pages).
sub("abyss.css",
    ".eyebrow{font-weight:700;font-size:.74rem;line-height:1;font-family:inherit;letter-spacing:.22em;text-transform:uppercase;color:var(--accent);margin:0 0 10px}",
    "/* T1036 F11 (2026-11-28): was .74rem, letter-spacing .22em, upper case (read as shouting, hard at 11.8px). */\n"
    ".eyebrow{font-weight:700;font-size:.9rem;line-height:1.2;font-family:inherit;letter-spacing:.01em;color:var(--accent);margin:0 0 10px}")

# album.css: the fold-out headers (New album / New named item / PIN row) get a 44px tap target like .sgroup>summary.
sub("album.css",
    "details.card summary{cursor:pointer;font-weight:700;min-height:28px;list-style-position:inside}",
    "/* T1036 (2026-11-28): min-height 28px -> 44px tap target, text centred in it (like .sgroup>summary). */\n"
    "details.card summary{cursor:pointer;font-weight:700;min-height:44px;padding:10px 0;box-sizing:border-box;list-style-position:inside}")

# trim.css: the Trim button on a thumbnail was 28px tall.
sub("trim.css",
    ".thumb .trimb{position:absolute;left:4px;bottom:4px;min-height:28px;",
    ".thumb .trimb{position:absolute;left:4px;bottom:4px;min-height:44px;")

# F10: the shareable viewer names the file and its size before Download, for photos/video/sound too (was: documents
# only, and as "0.0 MB" for small files); the Download button names the file for screen readers.
sub("sview.js",
    'p.textContent = (name || "A document") + " (" + (file.size / 1048576).toFixed(1) + " MB)"; stage.append(p);',
    'p.textContent = (name || "A document") + " (" + zsize(file.size) + ")"; stage.append(p);')
sub("sview.js",
    "  stage.classList.remove(\"hidden\");\n",
    "  // T1036 F10 (2026-11-28): photos, videos and sound also show their name and size (documents already did).\n"
    "  if (it.type === \"image\" || it.type === \"video\" || it.type === \"audio\") {\n"
    "    const p = document.createElement(\"p\"); p.className = \"dim\"; p.textContent = (name || \"The shared file\") + \" (\" + zsize(file.size) + \")\"; stage.append(p);\n"
    "  }\n"
    "  stage.classList.remove(\"hidden\");\n")
sub("sview.js",
    "    const a = $(\"dl\"); a.href = objUrl; a.download = safeName(name);\n    a.classList.remove(\"hidden\");",
    "    const a = $(\"dl\"); a.href = objUrl; a.download = safeName(name);\n"
    "    a.setAttribute(\"aria-label\", \"Download \" + (name || \"the file\"));   // T1036 F10\n"
    "    a.classList.remove(\"hidden\");")

# .copy is for Copy only now (T1025): the picker Add buttons and the recovery Open become .go.small.
sub("send.html", '<button type="button" class="copy" id="libAdd" disabled>Add</button>',
    '<button type="button" class="go small" id="libAdd" disabled>Add</button>')
sub("album.html", '<button type="button" class="copy" id="findAdd" disabled>Add</button>',
    '<button type="button" class="go small" id="findAdd" disabled>Add</button>')
sub("album.html", '<button class="copy" id="recUse" type="button">Open</button>',
    '<button class="go small" id="recUse" type="button">Open</button>')
sub("abyss.css", ".lib-actions .copy{min-height:44px;margin:12px 0 0}\n.lib-actions .copy:disabled{opacity:.45;cursor:default}",
    "/* T1036 (2026-11-28): the Add buttons are .go.small now (.copy is for Copy only, T1025). */\n"
    ".lib-actions .go.small{margin:12px 0 0}\n.lib-actions .go.small:disabled{opacity:.45;cursor:default}")
sub("abyss.css", ".lib-actions.picking .copy{min-width:7.5rem;font-size:1rem}",
    ".lib-actions.picking .go.small{min-width:7.5rem;font-size:1rem}")
print("patched OK")
