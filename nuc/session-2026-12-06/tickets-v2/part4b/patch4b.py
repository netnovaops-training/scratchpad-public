"""patch4b.py DIR - apply ticket v2 part 4b to tickets_lib.py, tickets_v2.py, tickets.py in DIR (stamps, note kinds,
part-added History lines). Each replacement must match exactly once, else nothing is written for that file."""
import sys

D = sys.argv[1]


def sub(path, pairs):
    s = open(f"{D}/{path}").read()
    for a, b in pairs:
        assert s.count(a) == 1, (path, a[:60], s.count(a))
        s = s.replace(a, b)
    open(f"{D}/{path}", "w").write(s)


sub("tickets_lib.py", [
    ('''def today():
    return dt.datetime.now(TZ).strftime("%Y-%m-%d")
''', '''def today():
    return dt.datetime.now(TZ).strftime("%Y-%m-%d")


def stamp():
    """History time stamp, date + minute (since 2026-12-06 part 4b; the stopwatch in tickets_time.py reads it)."""
    return dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M")
'''),
    ('f"Status: ({today()}) {status}"', 'f"Status: ({stamp()}) {status}"'),
    ('''def note(name, line):
    line = re.sub(r"\\s+", " ", line).strip()
    if not line:
        raise TicketError("empty note")''', '''NOTE_KINDS = ("ui", "feature", "security", "design", "efficiency", "problem")


def note(name, line, kind=""):
    """One History line. kind (one of NOTE_KINDS) tags it as scope added, counted by tickets_time.growth()."""
    line = re.sub(r"\\s+", " ", line).strip()
    if not line:
        raise TicketError("empty note")
    if kind and kind not in NOTE_KINDS:
        raise TicketError(f"kind one of {', '.join(NOTE_KINDS)}")'''),
    ('f"Review: ({today()}) {line}"', '(f"Review [{kind}]: " if kind else "Review: ") + f"({stamp()}) {line}"'),
    ('f"Closed: ({today()}) {evidence}"', 'f"Closed: ({stamp()}) {evidence}"'),
    ('f"Reopened: ({today()}) {why}"', 'f"Reopened: ({stamp()}) {why}"'),
])
sub("tickets_v2.py", [
    ('f"Part: ({tl.today()}) {n}/{len(plist)} {MARKS[mark]}"', 'f"Part: ({tl.stamp()}) {n}/{len(plist)} {MARKS[mark]}"'),
    ('''    text = re.sub(r"\\s+", " ", text or "").strip()
    if not text:
        raise tl.TicketError("part text is empty")''', '''    text = re.sub(r"\\s+", " ", text or "").strip()
    if not text:
        raise tl.TicketError("part text is empty")
    text_in = text'''),
    ('''        tl.write(t["path"], _write_parts(t["text"], plist))
        tl.build_index()
    return len(plist)''', '''        new = _write_parts(t["text"], plist)
        # 4b: every added part leaves a History line; tickets_time counts the ones after work started as sub-steps
        new = tl._add_history(new, f"Part: ({tl.stamp()}) added {len(plist)}/{len(plist)}: {text_in}")
        tl.write(t["path"], new)
        tl.build_index()
    return len(plist)'''),
])
sub("tickets.py", [
    ('''    for c, arg in (("note", "text"), ("close", "evidence"), ("reopen", "why")):
        p = sub.add_parser(c)
        p.add_argument("name"), p.add_argument(arg)''', '''    for c, arg in (("note", "text"), ("close", "evidence"), ("reopen", "why")):
        p = sub.add_parser(c)
        p.add_argument("name"), p.add_argument(arg)
        if c == "note":
            p.add_argument("--kind", default="", help="scope added after start: ui feature security design efficiency problem")'''),
    ('tl.note(o.name, o.text)', 'tl.note(o.name, o.text, o.kind)'),
])
print("patched", D)
