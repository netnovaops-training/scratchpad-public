"""patch_ask_api.py - Ask Hermes API (2026-12-08, beta part 6/8, plan part 3/4). Run on the NUC (~/learning-src).
POST /beta/api/ticket/<No.>/ask {text}   writes the Ask line, starts ticket_ask.py --one <No.> detached -> 202 {n}
GET  /beta/api/ticket/<No.>/asks         [{date, q, answer, at, failed}] (light: the page polls this, not the ticket)
Ticket JSON gets "asks" too. Owner-only + same-origin come from todo_api.do_POST / do_GET (unchanged)."""
import pathlib

L = pathlib.Path.home() / "learning-src"


def patch(p, pairs):
    """Replace each old string (exactly once) and write."""
    s = p.read_text()
    for old, new in pairs:
        assert s.count(old) == 1, (p.name, old[:70])
        s = s.replace(old, new)
    p.write_text(s)
    print("patched", p.name)


patch(L / "beta_preview.py", [
    ('''_POST = re.compile(r"/beta/api/ticket/(\\d{1,6})/(answer|note)")''',
     '''_POST = re.compile(r"/beta/api/ticket/(\\d{1,6})/(answer|note|ask)")'''),
    ('''def _note(tid, body):''',
     '''def asks_of(tid, t):
    """The ticket's Ask Hermes Q&A for the page: [{date, q, answer, at, failed}], oldest first (part 6/8)."""
    import tickets_lib as tl
    try:
        import ticket_ask
        fail = lambda n: ticket_ask.failed(str(tid), n)   # noqa: E731
    except Exception:  # noqa: BLE001
        fail = lambda n: False   # noqa: E731
    return [dict(a, failed=not a["answer"] and fail(n)) for n, a in enumerate(tl.asks(t), 1)]


def _ask(tid, body):
    """Part 6/8 (12-08): Jason asks Hermes about this ticket. Writes the Ask line, then starts the answerer for this
    ticket in its own process (fixed argv, no shell; the number is digits only, from the route) and returns 202 at
    once: the page polls /asks. No rate limit (Jason 12-07: ask freely); one answerer per ticket (its lock)."""
    import subprocess
    import case_page
    import tickets_lib as tl
    name = case_page.name_for(tid)
    if not name:
        return _err(404, "no ticket with that number")
    text = re.sub(r"\\s+", " ", str(body.get("text") or "")).strip()
    if not text:
        return _err(400, "write a question first")
    if len(text) > tl.ASK_MAX:
        return _err(400, f"keep the question under {tl.ASK_MAX} characters")
    n = tl.add_ask(name, text)
    home = pathlib.Path.home()
    env = {"HOME": str(home), "PATH": f"{home}/bin:{home}/.local/bin:/usr/bin:/bin", "PROTON_PASS_KEY_PROVIDER": "fs",
           "LANG": "C.UTF-8"}
    subprocess.Popen(["/usr/bin/python3", str(home / "nuc-homelab/bin/ticket_ask.py"), "--one", str(int(tid))],
                     cwd=str(home / "nuc-homelab/bin"), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)
    return 202, json.dumps({"n": n}), "application/json"


def _note(tid, body):'''),
    ('''    return (_answer if m.group(2) == "answer" else _note)(int(m.group(1)), body)''',
     '''    return {"answer": _answer, "note": _note, "ask": _ask}[m.group(2)](int(m.group(1)), body)'''),
    ('''            out["resolved"] = ticket_resolved.get(str(tid), t)''',
     '''            out["resolved"] = ticket_resolved.get(str(tid), t)
        out["asks"] = asks_of(tid, t)   # part 6/8: Ask Hermes Q&A'''),
    ('''    m = re.fullmatch(r"/beta/api/ticket/(\\d{1,6})(/pdf)?", path)''',
     '''    ma = re.fullmatch(r"/beta/api/ticket/(\\d{1,6})/asks", path)
    if ma:   # part 6/8: light poll for Hermes' answers
        c, t = _ticket(int(ma.group(1)))
        return (200, json.dumps(asks_of(int(ma.group(1)), t), ensure_ascii=False), "application/json") if c else NOT_FOUND
    m = re.fullmatch(r"/beta/api/ticket/(\\d{1,6})(/pdf)?", path)'''),
])
