#!/usr/bin/env python3
"""t1028_patch.py (T1028, 2026-11-26): Abyss dead link page says it ended and what to do (review F4).

Usage (NUC):  python3 t1028_patch.py <abyss dir>      e.g. ~/sandbox/abyss-t1028/new, later ~/nuc-homelab/abyss
Edits static/view.js, aview.js, sview.js, abyss.css and the browser tests that looked for "Nothing here.".
Each edit is exact-text: old text must be there once, or the new text already there (then it is skipped),
else the script stops before writing anything. Idempotent: a second run changes nothing.
OUTCOME: see the T1028 Review line in TODO-ALL.md for the sandbox and live results.
"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1]).expanduser()

ENDED_H = "This link has ended"
WHY = "It was already opened, it expired, or the sender stopped it."
NEXT = "Ask the person who sent it for a new one."

# view.js (one-time viewer): it can always add "Nobody can open it again." because every link it opens is one-time.
VIEW_OLD = """// After, and for anything gone: black, nothing to say what it was.
function nothing(word) {
  k = ""; dropKeyFromUrl();
  document.body.textContent = "";
  const v = document.createElement("div"); v.id = "void"; v.textContent = word || "Nothing here.";
  document.body.append(v);
  document.title = "Abyss";
}"""
VIEW_NEW = """// After, and for anything gone: black, and nothing that names what it was.
// T1028 (2026-11-26): was a bare "Nothing here." on black (review F4: no header, no reason, no next step).
// A dead link (no word) now gets the Abyss header + "This link has ended" + why + what to do. The server
// still answers 404/410 the same for opened, expired, stopped and never-existed, so the text names no content.
// Callers that pass a word ("Done.", the PIN-burned words, endQuiet(msg)) keep their own one-line text.
function nothing(word) {
  k = ""; dropKeyFromUrl();
  document.body.textContent = "";
  const v = document.createElement("div"); v.id = "void";
  if (word) v.textContent = word;
  else v.append(endedPage("%s Nobody can open it again. %s"));
  document.body.append(v);
  document.title = "Abyss";
}
// T1028: the dead-link block (hole, eyebrow, h1, one line), built with createElement because the CSP allows no
// inline HTML tricks and nothing() has just emptied the body. Same block in aview.js; sview.js has its own page.
function endedPage(text) {
  const m = document.createElement("main"); m.className = "ended";
  const hole = document.createElement("div"); hole.className = "hole"; hole.setAttribute("aria-hidden", "true");
  const eb = document.createElement("p"); eb.className = "eyebrow"; eb.textContent = "Abyss";
  const h = document.createElement("h1"); h.textContent = "%s";
  const p = document.createElement("p"); p.className = "dim"; p.textContent = text;
  m.append(hole, eb, h, p);
  return m;
}""" % (WHY, NEXT, ENDED_H)

# aview.js (album links): it cannot know whether the link was one-time, so no "Nobody can open it again.".
AVIEW_OLD = """function nothing(word) {
  k = ""; dropKeyFromUrl(); document.body.textContent = "";
  const v = document.createElement("div"); v.id = "void"; v.textContent = word || "Nothing here."; document.body.append(v);
  document.title = "Abyss";
}"""
AVIEW_NEW = """// T1028 (2026-11-26): was a bare "Nothing here." (review F4). A dead link (no word) now gets the header +
// "This link has ended" + why + what to do; no "Nobody can open it again." here: an album link may be shareable,
// and the server's 404/410 does not say which. Words ("Done.", PIN-burned, endQuiet) keep their one line.
function nothing(word) {
  k = ""; dropKeyFromUrl(); document.body.textContent = "";
  const v = document.createElement("div"); v.id = "void";
  if (word) v.textContent = word; else v.append(endedPage("%s %s"));
  document.body.append(v);
  document.title = "Abyss";
}
// T1028: same block as view.js endedPage() (hole, eyebrow, h1, one line), createElement only (strict CSP).
function endedPage(text) {
  const m = document.createElement("main"); m.className = "ended";
  const hole = document.createElement("div"); hole.className = "hole"; hole.setAttribute("aria-hidden", "true");
  const eb = document.createElement("p"); eb.className = "eyebrow"; eb.textContent = "Abyss";
  const h = document.createElement("h1"); h.textContent = "%s";
  const p = document.createElement("p"); p.className = "dim"; p.textContent = text;
  m.append(hole, eb, h, p);
  return m;
}""" % (WHY, NEXT, ENDED_H)

# sview.js (shareable links) keeps its own page and header; only the words change, so all three viewers agree.
SVIEW_OLD = """function nothing() { show("Nothing here.", "This link has ended, was stopped by the sender, or never existed.");"""
SVIEW_NEW = """// T1028 (2026-11-26): was "Nothing here." / "...or never existed."; now the same words as view.js and aview.js.
function nothing() { show("%s", "%s %s");""" % (ENDED_H, WHY, NEXT)

# abyss.css: #void is a centred flex box with line-height:1 and no padding; a two-line message would touch the
# phone's edges. The .ended block resets that and reuses main's 32rem column and 16px side gutter.
CSS_OLD = "#void{position:fixed;inset:0;background:#000;z-index:20;display:flex;align-items:center;justify-content:center;color:var(--dim);font-weight:500;font-size:15px;line-height:1;font-family:inherit}"
CSS_NEW = CSS_OLD + """
/* T1028 (2026-11-26): dead-link page inside #void (header + h1 + one line). Was "Nothing here." only. */
#void .ended{width:100%;max-width:32rem;padding:24px 16px;line-height:1.55;font-size:1rem;color:var(--ink);font-weight:400}
#void .ended .dim{margin:0;font-size:1.05rem}"""

# Browser tests: they matched the old words exactly.
T_OLD_NEW = [
    ("test_share_pw.py", '"Nothing here." in p.text_content("body")', '"This link has ended" in p.text_content("body")'),
    ("test_shares_pw.py", "(document.getElementById('void') || {}).textContent === 'Nothing here.'",
     "((document.getElementById('void') || {}).textContent || '').startsWith('AbyssThis link has ended')"),
    ("test_shares_pw.py", "check(\"revoked zip link shows 'Nothing here.'\", True)",
     "check(\"revoked zip link shows 'This link has ended'\", True)"),
    ("test_album_pw.py", '"Nothing here" in txt', '"This link has ended" in txt'),
    ("test_share.py", "(Nothing here.)", "(This link has ended)"),
    ("album.py", 'which shows "Nothing here." for a dead token.', 'which shows "This link has ended" for a dead token.'),
]

EDITS = [("static/view.js", VIEW_OLD, VIEW_NEW, 1), ("static/aview.js", AVIEW_OLD, AVIEW_NEW, 1),
         ("static/sview.js", SVIEW_OLD, SVIEW_NEW, 1), ("static/abyss.css", CSS_OLD, CSS_NEW, 1)]
EDITS += [(f, o, n, None) for f, o, n in T_OLD_NEW]


def main():
    """Check every edit first, then write; stop with a message if any old text is missing."""
    out = {}
    for rel, old, new, count in EDITS:
        p = ROOT / rel
        s = out.get(rel, p.read_text(encoding="utf-8"))
        if new in s and old not in s.replace(new, ""):
            print("skip (done):", rel, old[:50])
            out[rel] = s
            continue
        n = s.count(old)
        if n == 0 or (count and n != count):
            sys.exit("STOP: %s has %d copies of: %s" % (rel, n, old[:70]))
        out[rel] = s.replace(old, new)
        print("edit:", rel, "x%d" % n)
    for rel, s in out.items():
        (ROOT / rel).write_text(s, encoding="utf-8")
    print("written", len(out), "files")


if __name__ == "__main__":
    main()
