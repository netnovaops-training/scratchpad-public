"""patch_r7_backend.py - P2-UI-one-ticket-app-beta part 4/8 (2026-12-08): the beta's writes become real.
Adds beta_preview.handle_post (answer a question, add a note, new ticket) and one elif in todo_api.do_POST that calls
it AFTER todo_api's owner check, same-origin check and JSON parse (those stay the only gate; nothing new is opened).
Run on the NUC: python3 patch_r7_backend.py"""
import pathlib
import shutil

H = pathlib.Path.home()


def patch(p, pairs):
    """Exact unique replacements in one file (backup .bak-r7 first)."""
    shutil.copy(p, p.with_suffix(p.suffix + ".bak-r7"))
    s = p.read_text(encoding="utf-8")
    for a, b in pairs:
        assert s.count(a) == 1, (p.name, a[:60], s.count(a))
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")
    print("patched", p)


patch(H / "learning-src/beta_preview.py", [
    (r'''def handle_get(path):''', r'''# ------------------------------------------------------------------ part 4/8 (12-08): real writes
_POST = re.compile(r"/beta/api/ticket/(\d{1,6})/(answer|note)")
ANSWER_MAX, TITLE_MIN, TITLE_MAX = 1500, 3, 140


def _err(code, msg):
    """A plain-words JSON error (msg is ours, never user input)."""
    return code, json.dumps({"error": msg}), "application/json"


def _answer(tid, body):
    """Answer question q of ticket tid. The page sends the first chars of the question (stem); if the file's question
    q no longer starts with it (questions added/removed since the page loaded) nothing is written (409)."""
    import case_page
    import tickets_lib as tl
    name = case_page.name_for(tid)
    if not name:
        return _err(404, "no ticket with that number")
    q, text, stem = body.get("q"), str(body.get("text") or ""), str(body.get("stem") or "")
    if not isinstance(q, int) or isinstance(q, bool) or q < 0:
        return _err(400, "bad question number")
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return _err(400, "write an answer first")
    if len(text) > ANSWER_MAX:
        return _err(400, f"keep the answer under {ANSWER_MAX} characters")
    qs = tl.read(name)["questions"]
    norm = lambda s: re.sub(r"\s+", " ", str(s or "")).strip()
    if q >= len(qs) or not stem.strip() or not norm(qs[q].get("q")).startswith(norm(stem)[:60]):
        return _err(409, "the questions on this ticket changed; reload it and answer again")
    if not tl.answer(name, q, text):
        return _err(409, "the questions on this ticket changed; reload it and answer again")
    return 200, '{"ok":true}', "application/json"


def _note(tid, body):
    """A Jason note (History line), same rules as the case page (case_page.add_note)."""
    import case_page
    code, out = case_page.add_note(tid, body.get("text"), body.get("kind"))
    return code, out, "application/json"


def _new(body):
    """A new open ticket from the page: title + priority P1-P3 + category; returns its number."""
    import tickets_lib as tl
    title = re.sub(r"\s+", " ", str(body.get("title") or "")).strip()
    pri, cat = str(body.get("pri") or "P2").upper(), str(body.get("cat") or "OPS").upper()
    if not (TITLE_MIN <= len(title) <= TITLE_MAX):
        return _err(400, f"the title needs {TITLE_MIN} to {TITLE_MAX} characters")
    if pri not in ("P1", "P2", "P3") or cat not in tl.CATS:
        return _err(400, "pick a priority and a category from the lists")
    try:
        name = tl.new(pri, cat, title, area="All / Inbox / Added from the page")
    except tl.TicketError:
        return _err(400, "the ticket could not be created")
    tid = tl.read(name)["fields"].get("ID", "")
    return 200, json.dumps({"id": tid, "name": name}), "application/json"


def handle_post(path, body):
    """JSON POSTs for the beta (todo_api.do_POST has already checked owner, same-origin and parsed body). None = not
    ours. OUTCOME 12-08: see D:/scratchpad/nuc/session-2026-12-08/round7/README.md."""
    if path == "/beta/api/new":
        return _new(body)
    m = _POST.fullmatch(path)
    if not m:
        return None
    return (_answer if m.group(2) == "answer" else _note)(int(m.group(1)), body)


def handle_get(path):'''),
])

patch(H / "learning-src/todo_api.py", [
    (r'''        elif path == "/api/add":
            new_id = add(str(body.get("title", "")))''',
     r'''        elif beta_preview and path.startswith("/beta/api/") and (bp := beta_preview.handle_post(path, body)):
            # 12-08 beta part 4/8: answer / note / new ticket from /tickets/beta/ (owner + same-origin + JSON checked above)
            self.send(*bp)
        elif path == "/api/add":
            new_id = add(str(body.get("title", "")))'''),
])
