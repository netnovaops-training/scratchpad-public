"""patch_sendjs_t1084b.py - T1084 step 3 (autopilot 2026-11-29): keep the "over 200 MB" message on screen.

Found by test_pieces_pw.py check 5: addFiles() said "That's over 200 MB in all." and then, after the loop, the
`else say("")` branch wiped it, so a too-big pick failed SILENTLY (bug in live too, older than T1084). Now the loop
only sets a flag and the message is said once, after the loop, with the other refusals.
Usage: python3 patch_sendjs_t1084b.py <send.js>   (refuses when an anchor is missing or it already ran)
"""
import sys

EDITS = [
    ('  let bad = 0, over = false, added = 0;\n',
     '  let bad = 0, over = false, big = false, added = 0;\n'),
    ('    if (total() + f.size > MAX) { say("That\'s over 200 MB in all.", true); break; }\n',
     '    if (total() + f.size > MAX) { big = true; break; }   // T1084: said after the loop (else say("") wiped it)\n'),
    ('  if (over) say("20 files at most in one album.", true);\n',
     '  if (over) say("20 files at most in one album.", true);\n  else if (big) say("That\'s over 200 MB in all.", true);\n'),
]


def main(path: str) -> int:
    """Apply every edit, or change nothing and exit 1."""
    s = open(path, encoding="utf-8").read()
    if "big = false" in s:
        print("already patched"); return 1
    for old, _ in EDITS:
        if s.count(old) != 1:
            print("anchor not found exactly once:", old.strip()[:50]); return 1
    for old, new in EDITS:
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8", newline="\n").write(s)
    print("patched", path); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
