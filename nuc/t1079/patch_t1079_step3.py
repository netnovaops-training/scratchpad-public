#!/usr/bin/env python3
"""patch_t1079_step3.py - one-shot patch for T1079 step 3 (autopilot 2026-11-28). Run in ~/learning-src.

1. weekly_family.py + weekly_email.py: add friday_features.html(...) (the passkey + wellness box) after the photos /
   one-off rows, and friday_features.text(...) in the plain-text part.
2. weekly_family.py, weekly_email.py, email_feedback.py, word_pick.py, library_pick.py: https://example.org -> https://example.com.
   Why: example.org stopped resolving on 2026-11-28 (dig @1.1.1.1: no answer; T1080 Review), so every
   zapto link in the Friday email (page button, library, mentor, thumbs/stop, and the new wellness button) was dead.
   Checked before the swap, 2026-11-28: on the .com /mom /robin /jason/notes /casey answer 308 to the same path + "/",
   /library/ /garden/ /robin/mentor/ /casey/mentor/ answer 303 to sign-in, /email/<jason token>/wellness answers 200.

Every edit is an exact-string replace that must match exactly once, or the script stops before writing anything.
Backups: ~/archive/2026-11-28/t1079-step3/<file>.before (written first, by the caller).
"""
import pathlib
import sys

OLD_HOST, NEW_HOST = "https://example.org", "https://example.com"

EDITS = {
    "weekly_family.py": [
        ("import letter  # the shared quiet layout",
         "import friday_features  # T1079 step 3 (2026-11-28): passkey + wellness-emails box\n"
         "import letter  # the shared quiet layout"),
        ('            + photos_html(person, c, p["lang"])\n            + letter.box(p["track"], week_box)',
         '            + photos_html(person, c, p["lang"])\n'
         '            + friday_features.html(person, c, p["track"], p["lang"])\n'
         '            + letter.box(p["track"], week_box)'),
        ("    return f\"{p['ask']}\\n\\n{p['link']}\\n\\n{p['close']}\\n{sign}\\n\"",
         "    feat = friday_features.text(person, p[\"lang\"])\n"
         "    return f\"{p['ask']}\\n\\n{p['link']}\\n\\n\" + (feat + \"\\n\" if feat else \"\") + f\"{p['close']}\\n{sign}\\n\""),
    ],
    "weekly_email.py": [
        ('                    if (oo := one_off()) else "")\n                 + letter.box(TRACK, week_box)',
         '                    if (oo := one_off()) else "")\n'
         '                 + __import__("friday_features").html("casey", PURPLE, TRACK)  # T1079 step 3, 2026-11-28\n'
         '                 + letter.box(TRACK, week_box)'),
        ('            + (f"{oo[\'text\']} {oo[\'url\']}\\n\\n" if oo else "") +\n',
         '            + (f"{oo[\'text\']} {oo[\'url\']}\\n\\n" if oo else "")\n'
         '            + ((ft := __import__("friday_features").text("casey")) and ft + "\\n") +\n'),
    ],
    "email_feedback.py": [
        ('BASE = "https://example.org/email/"',
         "# 2026-11-28 (T1079 step 3): was the zapto.org name, which stopped resolving that day, so every thumbs /\n"
         "# stop / wellness link in sent mail was dead. The .com serves the same Caddy /email/ route (checked: Jason's\n"
         "# token GET /wellness -> 200, a wrong token -> 404). Mail already sent keeps the dead zapto links.\n"
         'BASE = "https://example.org/email/"'),
    ],
    # The word-of-the-week link (/g/<code>/<word>) and the library links in the same letters. Checked 2026-11-28:
    # a real /g/ link from Mom's preview -> 200 on the .com; /library/read.html -> 303 to sign-in on the .com.
    "word_pick.py": [],
    "library_pick.py": [],
}


def main() -> int:
    out = {}
    for name, edits in EDITS.items():
        src = pathlib.Path(name).read_text(encoding="utf-8")
        for old, new in edits:
            if src.count(old) != 1:
                print(f"STOP {name}: anchor found {src.count(old)} times: {old[:60]!r}")
                return 1
            src = src.replace(old, new)
        n = src.count(OLD_HOST)
        src = src.replace(OLD_HOST, NEW_HOST)
        out[name] = src
        print(f"{name}: {len(edits)} edits, {n} zapto -> .com")
    if "--dry" in sys.argv:
        return 0
    for name, src in out.items():
        tmp = pathlib.Path(name + ".t1079s3.new")
        tmp.write_text(src, encoding="utf-8")
        tmp.replace(name)  # same dir rename: never a half-written file
    return 0


if __name__ == "__main__":
    sys.exit(main())
