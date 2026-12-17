"""patch_write_check.py - one-off patch (2026-12-10 autopilot, P2-DB-novashare-finish-phase-4-boilerplate-others).

Moves the drop page's write-grant check into ONE helper (_write_check) and makes /intake (Telegram + mail) call it
too, looking up the sender's person in drop.toml (portal.WHO, built by dropconfig). Jason approved 2026-11-23:
"Telegram/email uploads get the same write-permission check as the drop page ... Build in the sandbox first."

Usage: python3 patch_write_check.py PATH/TO/app.py   (edits in place; refuses if any anchor is missing or doubled)
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
src = p.read_text()

OLD_ROUTE = '''    grant = classify_mod.GRANT_FOR_KIND.get(verdict["kind"])
    if verdict["kind"] == "video" and not grant:
        grant = VIDEO_GRANT or None       # review 11-23 #12: videos had no grant check at all
    if grant:
        lvl = level_for(email, grant)
        if lvl != "full":
            held = pathlib.Path(classify_mod.PENDING_ROOT) / (
                who or "unassigned") / verdict["kind"]
            verdict = {
                **verdict,
                "dest": str(held),
                "held": True,
                "level": lvl or "none",
                "why": verdict["why"] + " | held: {} has {} access to "
                       "{}, so it is not filed into the shared library"
                       .format(who or "unmapped", lvl or "no", grant),   # 11-23 #14
            }
'''
NEW_ROUTE = '''    verdict = _write_check(verdict, [email], who)   # 2026-12-10: shared with /intake (Telegram + mail)
'''

OLD_SYNC = '''    verdict = classify(str(tmp), name, caption, who)
    say(f"{source} from {who}: {name} ({size/1048576:.1f}MB) "'''
NEW_SYNC = '''    verdict = classify(str(tmp), name, caption, who)
    # 2026-12-10 (Jason yes 2026-11-23): this door filed recipes/documents/workouts with NO write-grant check,
    # while the drop page held them for anyone below 'full'. The sender's person comes from the allowlist; their
    # sign-in addresses come from drop.toml (portal.WHO). A person with no address there is checked as "no
    # access" and the file is HELD in pending, never filed into a shared library (fails closed).
    verdict = _write_check(verdict, _emails_of(who), who)
    say(f"{source} from {who}: {name} ({size/1048576:.1f}MB) "'''

OLD_DEF = '''@app.post("/upload")
async def upload('''
NEW_DEF = '''def _emails_of(who: str | None) -> list[str]:
    """Every sign-in address drop.toml lists for person id `who` (empty when unknown). 2026-12-10."""
    if not who:
        return []
    return sorted(e for e, pid in portal.WHO.items() if pid == who)


def _write_check(verdict: dict, emails: list[str], who: str | None) -> dict:
    """The ONE write-grant check (drop page, share sheet, resumable finish, /upload AND /intake).

    Returns `verdict` unchanged when the kind needs no grant or the person has 'full' on it; otherwise a copy
    pointed at PENDING_ROOT/<person>/<kind> with held=True and the reason in `why`. With several addresses
    (a person may sign in with more than one) the best level wins: they are one person, and the auth service
    keeps grants per address. No address -> level None -> held (fails closed, like level_for itself).

    History: written 2026-12-10 by lifting the block out of route_file unchanged (review 11-23 #12 video grant,
    #14 person id not email in notes); before that /intake never checked grants at all.
    """
    grant = classify_mod.GRANT_FOR_KIND.get(verdict["kind"])
    if verdict["kind"] == "video" and not grant:
        grant = VIDEO_GRANT or None       # review 11-23 #12: videos had no grant check at all
    if not grant:
        return verdict
    lvl = None
    for e in emails:
        got = level_for(e, grant)
        if got == "full":
            return verdict
        lvl = lvl or got                  # remember "view" so the note says what they DO have
    held = pathlib.Path(classify_mod.PENDING_ROOT) / (who or "unassigned") / verdict["kind"]
    return {
        **verdict,
        "dest": str(held),
        "held": True,
        "level": lvl or "none",
        "why": verdict["why"] + " | held: {} has {} access to "
               "{}, so it is not filed into the shared library"
               .format(who or "unmapped", lvl or "no", grant),   # 11-23 #14
    }


@app.post("/upload")
async def upload('''

for old, new in ((OLD_ROUTE, NEW_ROUTE), (OLD_SYNC, NEW_SYNC), (OLD_DEF, NEW_DEF)):
    n = src.count(old)
    if n != 1:
        sys.exit(f"anchor found {n} times, nothing written: {old.splitlines()[0]!r}")
    src = src.replace(old, new)
p.write_text(src)
print("patched", p)
