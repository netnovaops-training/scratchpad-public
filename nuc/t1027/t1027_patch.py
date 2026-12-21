#!/usr/bin/env python3
"""t1027_patch.py DIR - Abyss empty Albums and Shares pages: create first, PIN as one quiet row (T1027, finding F1).

DIR is an Abyss folder (a sandbox copy first, then live ~/nuc-homelab/abyss after the tests pass).
Every edit is an exact-text replace that must hit once; the script stops on a miss, so a drifted file is never
half-patched. Idempotent: an edit whose new text is already there (and old text gone) is skipped.

What it changes and why (review 2026-11-26, shots 08 + 09 in D:/scratchpad/nuc/review-2026-11-26/shots/):
  BEFORE: the first 1.5 phone screens were PIN setup, offered three ways (lockbar Unlock, an extra "Owner PIN"
          button, and the open card under the lockbar), and "New album" was a CLOSED <details> at the bottom,
          under the list and the "Loading..." line. The empty list even said "Make one below."
  AFTER:  #newBox sits right under the lockbar and opens itself when the list is empty (never force-closed, so a
          box the user opened stays open). The PIN card is a <details id="pinCard"> row at the END of #home: its
          <summary> is the only PIN button; Set / Not now / Remove and the stolen-disk note live inside it.
          Page load only draws the row (closed); it opens by itself only after the first album/item is made
          (the recovery-code "Done" step, a good moment to offer it) and only if no PIN is set and "Not now"
          was never pressed. Button ids pinSave / pinSkip / pinForget are unchanged (tests find them by id).
Tests updated in the same patch: "#newBox summary" is clicked only when the box is closed (clicking it on an empty
page would now CLOSE it), "#pinOpen" -> the #pinCard summary, "#pinCard:not(.hidden)" -> "#pinCard[open]".
"""
import pathlib
import sys

D = pathlib.Path(sys.argv[1])


def sub(rel, pairs, optional=False):
    """Apply exact replaces to D/rel; each old text must occur exactly once (or the new text already be there)."""
    p = D / rel
    if not p.exists():
        if optional:
            print("t1027_patch: skip missing", rel)
            return
        sys.exit("t1027_patch: missing " + rel)
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        # OUTCOME 2026-11-26: was 'new in s and old not in s'; a second run then re-applied pairs whose NEW text
        # contains the OLD text (the test-file 'if not ...: click' wraps), nesting a second if. New text present = done.
        if new in s:
            continue
        n = s.count(old)
        if n != 1:
            sys.exit("t1027_patch: %s: %d hits for %r" % (rel, n, old[:80]))
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="\n")
    print("t1027_patch: ok", rel)


# ---------- ownerpin.js: the card becomes a <details> row whose summary is the one PIN button
sub("static/ownerpin.js", [
    ('  // The gentle card: set (skippable), change, remove. mem() gives the page\'s open keys; done() redraws the page.\n'
     '  function card(noun, mem, done) {\n'
     '    const title = el("span", {className: "label", textContent: "Open these on your other devices"});\n',
     '  // The PIN row (T1027, 2026-11-26): a closed <details> whose summary is the ONLY PIN button on the page; set\n'
     '  // (skippable), change and remove live inside it. Was an open div card mounted under the lockbar plus a separate\n'
     '  // "Owner PIN" button, so an empty page spent its first 1.5 phone screens on PIN setup (review F1).\n'
     '  // mem() gives the page\'s open keys; done() redraws the page.\n'
     '  function card(noun, mem, done) {\n'
     '    const title = el("summary", {textContent: "PIN for your other devices (optional)"});\n'),
    ('    const box = el("div", {id: "pinCard", className: "card hidden"}, title, text, oldL, oldI, n1L, n1I, n2L, n2I,\n',
     '    const box = el("details", {id: "pinCard", className: "card"}, title, text, oldL, oldI, n1L, n1I, n2L, n2I,\n'),
    ('      title.textContent = st.set ? "Change your owner PIN" : "Set a PIN to open these on your other devices";\n',
     '      title.textContent = st.set ? "Owner PIN is on: change or remove it" : "PIN for your other devices (optional)";\n'),
    ('    skip.onclick = () => { ls.set("abyss-pin-skip", "1"); box.classList.add("hidden"); };\n',
     '    skip.onclick = () => { ls.set("abyss-pin-skip", "1"); box.open = false; };\n'),
    ('    box.show = async force => { await draw(); const st = await state();\n'
     '      if (force || (!st.set && !ls.get("abyss-pin-skip"))) box.classList.remove("hidden"); };\n',
     '    // show(true) opens the row; show(false) is the gentle offer after the first album/item (opens only when no PIN\n'
     '    // is set and "Not now" was never pressed); draw() only refreshes the summary words (page load: stays closed).\n'
     '    box.show = async force => { await draw(); const st = await state();\n'
     '      if (force || (!st.set && !ls.get("abyss-pin-skip"))) box.open = true; };\n'
     '    box.draw = draw;\n'),
])

# ---------- album.html / shares.html: the create box moves from the bottom to right under the lockbar
sub("static/album.html", [
    ('    <ul class="albums" id="albums" aria-label="Your albums"></ul>\n'
     '    <p class="msg" id="homeMsg" aria-live="polite">Loading...</p>\n'
     '    <details class="card" id="newBox">\n',
     '    <!-- T1027 (2026-11-26): the create box comes first (was last, under the list); album.js opens it when the\n'
     '         list is empty. The PIN row is appended after #homeMsg by album.js. -->\n'
     '    <details class="card" id="newBox">\n'),
    ('      <p class="msg" id="newMsg" aria-live="polite"></p>\n'
     '    </details>\n'
     '  </section>\n',
     '      <p class="msg" id="newMsg" aria-live="polite"></p>\n'
     '    </details>\n'
     '    <ul class="albums" id="albums" aria-label="Your albums"></ul>\n'
     '    <p class="msg" id="homeMsg" aria-live="polite">Loading...</p>\n'
     '  </section>\n'),
])
sub("static/shares.html", [
    ('    <ul class="albums" id="items" aria-label="Your named items"></ul>\n'
     '    <p class="msg" id="homeMsg" aria-live="polite">Loading...</p>\n'
     '    <details class="card" id="newBox">\n',
     '    <!-- T1027 (2026-11-26): the create box comes first (was last, under the list); shares.js opens it when the\n'
     '         list is empty. The PIN row is appended after #homeMsg by shares.js. -->\n'
     '    <details class="card" id="newBox">\n'),
    ('      <p class="msg" id="newMsg" aria-live="polite"></p>\n'
     '    </details>\n'
     '  </section>\n',
     '      <p class="msg" id="newMsg" aria-live="polite"></p>\n'
     '    </details>\n'
     '    <ul class="albums" id="items" aria-label="Your named items"></ul>\n'
     '    <p class="msg" id="homeMsg" aria-live="polite">Loading...</p>\n'
     '  </section>\n'),
])

# ---------- album.js / shares.js: no extra PIN button, row at the end, box open when empty, load only draws
for rel, empty_old, empty_new in (
        ("static/album.js",
         '  say("homeMsg", S.albums.length ? "" : "No albums yet. Make one below.");\n',
         '  say("homeMsg", S.albums.length ? "" : "No albums yet.");\n'
         '  if (!S.albums.length) $("newBox").open = true;   // T1027: empty list -> the create box is the page\n'),
        ("static/shares.js",
         '  say("homeMsg", S.items.length ? "" : "No named items yet. Make one below.");\n',
         '  say("homeMsg", S.items.length ? "" : "No named items yet.");\n'
         '  if (!S.items.length) $("newBox").open = true;    // T1027: empty list -> the create box is the page\n')):
    sub(rel, [
        ('const pinBtn = Object.assign(document.createElement("button"), {type: "button", className: "ghost", id: "pinOpen", textContent: "Owner PIN"});\n'
         'pinBtn.onclick = () => pinCard.show(true);\n'
         '$("unlock").classList.add("hidden"); $("unlock").after(pinRow, pinBtn);\n'
         '$("lockbar").after(pinCard);\n',
         '// T1027: the #pinCard row\'s summary is the one PIN button (the extra "Owner PIN" button #pinOpen is gone), and\n'
         '// the row sits at the END of #home, after the create box and the list (was right under the lockbar).\n'
         '$("unlock").classList.add("hidden"); $("unlock").after(pinRow);\n'
         '$("home").append(pinCard);\n'),
        (empty_old, empty_new),
        ('  await loadList();\n'
         '  pinCard.show(false).catch(() => {});\n',
         '  await loadList();\n'
         '  pinCard.draw().catch(() => {});                  // T1027: page load only draws the row; it stays closed\n'),
    ])

# ---------- tests: open the create box only when closed; open the PIN row by its summary
NEW_OPEN = ('if not {p}.eval_on_selector("#newBox", "e => e.open"):  # T1027: opens itself on an empty list\n'
            '{ind}    {p}.click("#newBox summary")\n')
for rel, ind, p in (("test_album_pw.py", "        ", "pa"), ("test_shares_pw.py", "        ", "jp")):
    sub(rel, [(ind + p + '.click("#newBox summary")\n', ind + NEW_OPEN.format(p=p, ind=ind))], optional=True)
sub("test_ios_pw.py", [
    ('        jp.click("#newBox summary"); jp.fill("#newName", "iPhone test"); jp.click("#create")\n',
     '        if not jp.eval_on_selector("#newBox", "e => e.open"):  # T1027: opens itself on an empty list\n'
     '            jp.click("#newBox summary")\n'
     '        jp.fill("#newName", "iPhone test"); jp.click("#create")\n'),
], optional=True)
