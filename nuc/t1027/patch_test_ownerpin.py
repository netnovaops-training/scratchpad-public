#!/usr/bin/env python3
"""patch_test_ownerpin.py FILE - T1027 (2026-11-26): test_ownerpin_pw.py follows the new empty-page layout.

Before: the test expected the PIN card to be OPEN on first visit (#pinCard visible + #pinSkip visible), opened it
with the extra #pinOpen button, waited for "#pinCard:not(.hidden)", and always clicked "#newBox summary".
After: #pinCard is a closed <details> row on load (its summary is the one PIN button), the create box opens itself
on an empty list (so a blind summary click would CLOSE it), and the A block now also checks the order
(create box above the list, PIN row last). Exact replaces, each must hit once; idempotent.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
OPEN_NEW = ('            if not p.eval_on_selector("#newBox", "e => e.open"):  # T1027: opens itself on an empty list\n'
            '                p.click("#newBox summary")\n')
PAIRS = [
    ('            p.click("#newBox summary")\n', OPEN_NEW),
    ('        check("A: no keyring button anywhere, the PIN card offered gently (skippable)",\n'
     '              not p1.is_visible("#unlock") and wait_until(lambda: p1.is_visible("#pinCard"), 10) and p1.is_visible("#pinSkip"))\n'
     '        p1.click("#pinSkip")\n'
     '        check("A: Not now hides the PIN card", not p1.is_visible("#pinCard"))\n',
     '        # T1027: empty page = the create box, open, first; the PIN is one closed row at the end; one PIN button.\n'
     '        check("A: empty page opens the create box (no click needed)",\n'
     '              wait_until(lambda: p1.eval_on_selector("#newBox", "e => e.open"), 10) and p1.is_visible("#newName"))\n'
     '        check("A: order is lockbar, create box, list, PIN row", p1.evaluate(\n'
     '              "[...document.querySelectorAll(\'#home > *\')].map(e => e.id).filter(Boolean).join(\',\')")\n'
     '              .startswith("lockbar,newBox,albums,homeMsg,pinCard"),\n'
     '              p1.evaluate("[...document.querySelectorAll(\'#home > *\')].map(e => e.id).join(\',\')"))\n'
     '        check("A: no keyring button, no extra Owner PIN button, the PIN row is closed on load",\n'
     '              not p1.is_visible("#unlock") and p1.locator("#pinOpen").count() == 0\n'
     '              and wait_until(lambda: p1.is_visible("#pinCard summary"), 10)\n'
     '              and not p1.eval_on_selector("#pinCard", "e => e.open") and not p1.is_visible("#pinSkip"))\n'
     '        check("A: empty list says No albums yet (no \'Make one below\')",\n'
     '              wait_until(lambda: p1.text_content("#homeMsg") == "No albums yet.", 10), p1.text_content("#homeMsg"))\n'
     '        p1.screenshot(path=str(out / "A-empty-album-page.png"), full_page=True)\n'
     '        p1.click("#pinCard summary")\n'
     '        check("A: the PIN row opens from its summary (Set PIN inside)",\n'
     '              wait_until(lambda: p1.is_visible("#pinSave"), 5) and p1.is_visible("#pinSkip"))\n'
     '        p1.click("#pinSkip")\n'
     '        check("A: Not now folds the PIN row back to one line",\n'
     '              not p1.eval_on_selector("#pinCard", "e => e.open") and p1.is_visible("#pinCard summary"))\n'),
    ('        p1.wait_for_selector("#albums li", timeout=30000)\n'
     '        p1.click("#pinOpen")\n'
     '        p1.wait_for_selector("#pinCard:not(.hidden)")\n'
     '        p1.fill("#pinNew", PIN)\n',
     '        p1.wait_for_selector("#albums li", timeout=30000)\n'
     '        p1.click("#pinCard summary")                     # T1027: was the extra #pinOpen button\n'
     '        p1.wait_for_selector("#pinCard[open]")\n'
     '        p1.fill("#pinNew", PIN)\n'),
    ('        p1.goto(AB + "/shares")\n'
     '        p1.wait_for_selector("#homeMsg")\n'
     '        p1.click("#newBox summary")\n',
     '        p1.goto(AB + "/shares")\n'
     '        p1.wait_for_selector("#homeMsg")\n'
     '        check("B: empty /shares opens its create box too",\n'
     '              wait_until(lambda: p1.eval_on_selector("#newBox", "e => e.open"), 10))\n'
     '        p1.screenshot(path=str(out / "B-empty-shares-page.png"), full_page=True)\n'
     '        if not p1.eval_on_selector("#newBox", "e => e.open"):\n'
     '            p1.click("#newBox summary")\n'),
    ('        p1.click("#pinOpen")\n'
     '        p1.wait_for_selector("#pinCard:not(.hidden)")\n'
     '        p1.on("dialog", lambda d: d.accept())',
     '        p1.click("#pinCard summary")                     # T1027: was the extra #pinOpen button\n'
     '        p1.wait_for_selector("#pinCard[open]")\n'
     '        p1.on("dialog", lambda d: d.accept())'),
]
for old, new in PAIRS:
    # OUTCOME 2026-11-26: was 'new in s and old not in s'; a second run then re-applied pairs whose NEW text
    # contains the OLD text (the test-file 'if not ...: click' wraps), nesting a second if. New text present = done.
    if new in s:
        continue
    n = s.count(old)
    if n != 1:
        sys.exit("patch_test_ownerpin: %d hits for %r" % (n, old[:70]))
    s = s.replace(old, new)
p.write_text(s, encoding="utf-8", newline="\n")
print("patch_test_ownerpin: ok")
