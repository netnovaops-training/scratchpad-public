"""patch_prep.py - Closing window runs the close prep, not the close (P2-UI-one-ticket-app-beta part 10b, 2026-12-09).

Jason 12-09: "You can allow judging and stuff to start but don't fully close it."
During the 10-min Closing window: Resolved note, AI-drafted badges, the judge, the AI summary and the close picture
start at once (prep_close spawns ticket_brief + closed_pdf --after). The real close (closed/, PDF, email, Paperless)
still waits for finish-closing. The /todo tick also uses the cool-down now (WAS instant close).
Run on the NUC: python3 patch_prep.py (backups *.bak-prep-20261209).
"""
import pathlib
import shutil

H = pathlib.Path.home()


def edit(path, pairs):
    p = H / path
    shutil.copy2(p, p.with_name(p.name + ".bak-prep-20261209"))
    s = p.read_text()
    for old, new in pairs:
        assert s.count(old) == 1, (path, old[:70])
        s = s.replace(old, new)
    p.write_text(s)
    print("patched", path)


edit("nuc-homelab/bin/tickets_lib.py", [
    ('''def finish_closing(now=None):''',
     '''def winding_down(t):
    """Closed, or in its Closing window: the close prep (Resolved note, drafted badges, judge) may run."""
    return t["closed"] or t["fields"].get("Status") == "Closing"


def prep_close(name):
    """12-09 (Jason: "allow judging and stuff to start but don't fully close it"): start the close prep now, in the
    background, never waiting: AI summary + Resolved + drafted badges + judge (ticket_brief, same lock as its cron)
    and the close picture (closed_pdf --after). Best effort; the crons pick up anything this misses."""
    import subprocess
    home = pathlib.Path.home()
    log = open(home / "ticket-stats" / "close-prep.log", "a")
    jobs = (["flock", "-n", "/tmp/ticket_brief.lock", "/usr/bin/python3",
             str(home / "nuc-homelab/bin/ticket_brief.py"), "--max", "8"],
            ["/usr/bin/python3", str(home / "learning-src/closed_pdf.py"), "--after", name])
    for cmd in jobs:
        try:
            subprocess.Popen(cmd, stdout=log, stderr=log, stdin=subprocess.DEVNULL, start_new_session=True,
                             cwd=str(home / "learning-src"))
        except OSError as e:
            log.write(f"prep {name}: {cmd[0]} failed: {e}\n")


def finish_closing(now=None):'''),
])

edit("nuc-homelab/bin/ticket_resolved.py", [
    ('''    return [i for i, t in tix.items() if t["closed"] and (get(i, t) or {"stale": True})["stale"]]''',
     '''    # 12-09: also tickets in their Closing window, so the Resolved note is ready before the real close
    return [i for i, t in tix.items() if tl.winding_down(t) and (get(i, t) or {"stale": True})["stale"]]'''),
])

edit("nuc-homelab/bin/ticket_draft_badges.py", [
    ('''    return t["closed"] and not tl.results(t) and''',
     '''    return tl.winding_down(t) and not tl.results(t) and'''),   # 12-09: Closing window too
])

edit("nuc-homelab/bin/tickets.py", [
    ("import argparse" + chr(10) + "import pathlib", "import argparse" + chr(10) + "import os" + chr(10) + "import pathlib"),
    ('''            until = tl.close_soon(o.name, o.evidence)   # 12-09 cool-down (Jason): the real close comes at `until`''',
     '''            until = tl.close_soon(o.name, o.evidence)   # 12-09 cool-down (Jason): the real close comes at `until`
            if not os.environ.get("TICKETS_NO_PREP"):
                tl.prep_close(o.name)   # judge, Resolved, summary, close picture start now'''),
])

edit("learning-src/closed_pdf.py", [
    ('''    todo = [n for n in closed_names() if n not in s["sent"] and s["fail"].get(n, 0) < MAX_FAIL][:PER_RUN]''',
     '''    if argv[:1] == ["--after"] and len(argv) == 2:   # 12-09: close picture during the Closing window
        take_after(argv[1])
        return log(f"after picture (Closing window): {argv[1]}")
    todo = [n for n in closed_names() if n not in s["sent"] and s["fail"].get(n, 0) < MAX_FAIL][:PER_RUN]'''),
])

edit("learning-src/todo_api.py", [
    ('''            tl.close(item_id, "ticked on the /todo page by Jason")''',
     '''            tl.close_soon(item_id, "ticked on the /todo page by Jason")   # 12-09: 10-min cool-down, prep now
            tl.prep_close(item_id)'''),
])
