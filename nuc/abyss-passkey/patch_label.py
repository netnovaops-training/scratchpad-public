"""patch_label.py - gate fix for P2-SEC-abyss-passkey-re-check-step-up (2026-12-05 autopilot).

Audit finding: the passkey label went into the alert line unfiltered, so a newline in it could add a fake line
to the mailed alert file. Patch: control characters become spaces before the length cut. Test: the first register
in test_ownerpasskey.py sends a label with a newline and checks the stored label has none.
Usage: python3 patch_label.py <abyss dir>   (edits ownerpasskey.py + test_ownerpasskey.py in place; exits 1 if an
anchor is missing, changing nothing).
"""
import pathlib
import sys

d = pathlib.Path(sys.argv[1])
src, tst = d / "ownerpasskey.py", d / "test_ownerpasskey.py"
a, b = src.read_text(), tst.read_text()

A1 = '    label = str(j.get("label") or "passkey")[:LABEL_MAX]\n'
A1N = ('    # Gate audit 2026-12-05: control characters -> spaces, so a label can never add a line to the mailed alert\n'
       '    # file (_alert below). Outcome: test_ownerpasskey.py "label newline stripped" passes.\n'
       '    label = "".join(" " if ord(ch) < 32 or ord(ch) == 127 else ch\n'
       '                    for ch in str(j.get("label") or "passkey"))[:LABEL_MAX].strip() or "passkey"\n')
B1 = 'json={"v": vh, "credential": a.create(o), "pkwrap": w, "label": "Brave"})\n    check("register with right v -> 201", r.status_code == 201, r.text)\n'
B1N = ('json={"v": vh, "credential": a.create(o), "pkwrap": w, "label": "Brave\\nFAKE alert\\r"})\n'
       '    check("register with right v -> 201", r.status_code == 201, r.text)\n'
       '    lab = ownerpin._read(ADMIN)["passkeys"][0]["label"]\n'
       '    check("label newline stripped", "\\n" not in lab and "\\r" not in lab and lab.startswith("Brave"), repr(lab))\n')
if a.count(A1) != 1 or b.count(B1) != 1:
    print("anchor missing; nothing changed")
    sys.exit(1)
src.write_text(a.replace(A1, A1N))
tst.write_text(b.replace(B1, B1N))
print("patched")
