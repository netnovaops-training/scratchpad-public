#!/usr/bin/env python3
"""patch_email_feedback.py - T1079 step 1 (autopilot 2026-11-28): route /email/<token>/wellness to wellness_prefs.

Usage: python3 patch_email_feedback.py <folder with email_feedback.py>
One exact edit after the journal branch in handle(); refuses a second run; writes nothing if the anchor is missing.
"""
import pathlib
import sys

ANCHOR = '''        return journal_email.handle(req, method, _send)
'''
ADD = '''        return journal_email.handle(req, method, _send)
    if who and action == "wellness":   # T1079 2026-11-28: how often + when for wellness emails (wellness_prefs.py)
        import wellness_prefs
        return wellness_prefs.handle(req, method, _send, who)
'''


def main(folder: str) -> int:
    p = pathlib.Path(folder) / "email_feedback.py"
    text = p.read_text(encoding="utf-8")
    if "wellness_prefs" in text:
        print("already patched: nothing written")
        return 1
    if text.count(ANCHOR) != 1:
        print(f"anchor found {text.count(ANCHOR)} times, expected 1: nothing written")
        return 1
    p.write_text(text.replace(ANCHOR, ADD), encoding="utf-8")
    print("patched email_feedback.py")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
