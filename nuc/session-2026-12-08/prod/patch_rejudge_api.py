"""12-08 trophy Re-judge / Restore API (beta_preview.py): POST api/ticket/<No.>/rejudge {n} -> 202 and starts
ticket_judge.py --one <No.> <n> detached (fixed argv, no shell); POST .../restore {n} -> 200 {score}.
todo_api.do_POST has already checked owner, same-origin and JSON. Run on the NUC: python3 patch_rejudge_api.py"""
from pathlib import Path

P = Path.home() / "learning-src/beta_preview.py"
s = P.read_text(encoding="utf-8")


def sub(old, new):
    global s
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new, 1)


sub('_POST = re.compile(r"/beta/api/ticket/(\\d{1,6})/(answer|note|ask)")',
    '_POST = re.compile(r"/beta/api/ticket/(\\d{1,6})/(answer|note|ask|rejudge|restore)")   # 12-08: + trophy re-judge')
sub('''def _note(tid, body):''', '''def _badge(tid, body):
    """(ticket name, badge n) from the route number and {"n": 1-6}; or an error tuple."""
    import case_page
    name = case_page.name_for(tid)
    if not name:
        return None, _err(404, "no ticket with that number")
    n = body.get("n")
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 6:
        return None, _err(400, "pick a badge number 1 to 6")
    return (name, n), None


def _rejudge(tid, body):
    """12-08 (Jason: "a # for each trophy so I can try to make the score higher"): keep badge n's AI score as a Prev
    line, clear it, and start the judge for that badge now (about a minute). Measured / typed scores: 409."""
    import subprocess
    import tickets_lib as tl
    got, err = _badge(tid, body)
    if err:
        return err
    try:
        kept = tl.rejudge(*got)
    except tl.TicketError:
        return _err(409, "only AI-judged badges can be re-judged")
    home = pathlib.Path.home()
    env = {"HOME": str(home), "PATH": f"{home}/bin:{home}/.local/bin:/usr/bin:/bin", "PROTON_PASS_KEY_PROVIDER": "fs",
           "LANG": "C.UTF-8"}
    subprocess.Popen(["/usr/bin/python3", str(home / "nuc-homelab/bin/ticket_judge.py"), "--one", str(int(tid)),
                      str(int(got[1]))], cwd=str(home / "nuc-homelab/bin"), env=env, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return 202, json.dumps({"n": got[1], "kept": kept}), "application/json"


def _restore(tid, body):
    """12-08: put badge n's previous AI score back (the replaced one becomes the previous: works both ways)."""
    import tickets_lib as tl
    got, err = _badge(tid, body)
    if err:
        return err
    try:
        return 200, json.dumps({"n": got[1], "score": tl.restore(*got)}), "application/json"
    except tl.TicketError:
        return _err(409, "there is no earlier score to restore")


def _note(tid, body):''')
sub('''    return {"answer": _answer, "note": _note, "ask": _ask}[m.group(2)](int(m.group(1)), body)''',
    '''    return {"answer": _answer, "note": _note, "ask": _ask, "rejudge": _rejudge,
            "restore": _restore}[m.group(2)](int(m.group(1)), body)''')
P.write_text(s, encoding="utf-8")
print("patched")
