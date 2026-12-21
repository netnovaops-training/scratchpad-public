"""patch_ask_store.py - Ask Hermes storage (2026-12-08, beta part 6/8, plan part 1/4). Run on the NUC.
Jason 12-08: one-off Q&A, saved in the ticket's History. History lines:
    Ask: (YYYY-MM-DD HH:MM) <question>
    Hermes: (YYYY-MM-DD HH:MM) <answer>        (right after its Ask line)
1. tickets_lib: ASK_RE / HERMES_RE, asks(t), add_ask(name, q), set_answer(name, n, text).
2. ticket_brief.digest leaves Ask / Hermes lines out (asking must not redo the brief, Resolved note or judge)."""
import pathlib

H = pathlib.Path.home()
B = H / "nuc-homelab/bin"


def patch(p, pairs):
    """Replace each old string (exactly once) and write."""
    s = p.read_text()
    for old, new in pairs:
        assert s.count(old) == 1, (p.name, old[:70])
        s = s.replace(old, new)
    p.write_text(s)
    print("patched", p.name)


patch(B / "tickets_lib.py", [
    ('''def add_drafted(name, items):''',
     '''# 12-08 Ask Hermes (beta part 6/8): Jason's question and Hermes' answer, one History line each
ASK_RE = re.compile(r"^Ask: \\((\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2})\\) (.+)$")
HERMES_RE = re.compile(r"^Hermes: \\((\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2})\\) (.+)$")
ASK_MAX, ANSWER_MAX = 1000, 1200


def asks(t):
    """[{date, q, answer, at}] for the ticket's Ask lines, oldest first; answer/at '' while Hermes has not answered
    (the Hermes line must come right after its Ask line)."""
    out = []
    for h in t["history"]:
        a = ASK_RE.match(h)
        if a:
            out.append({"date": a.group(1), "q": a.group(2).strip(), "answer": "", "at": ""})
            continue
        m = HERMES_RE.match(h)
        if m and out and not out[-1]["answer"] and out[-1].get("_open", True):
            out[-1].update(answer=m.group(2).strip(), at=m.group(1))
        if out:
            out[-1]["_open"] = False   # only the line straight after an Ask can answer it
    for x in out:
        x.pop("_open", None)
    return out


def add_ask(name, q):
    """Write one `Ask:` line (Jason's question, 1-ASK_MAX chars, whitespace collapsed). Returns its number (1-based)."""
    q = re.sub(r"\\s+", " ", q or "").strip()
    if not q or len(q) > ASK_MAX:
        raise TicketError(f"question: 1 to {ASK_MAX} characters")
    with locked():
        t = read(name)
        write(t["path"], _add_history(t["text"], f"Ask: ({stamp()}) {q}"))
        build_index()
        return len(asks(read(name)))


def set_answer(name, n, text):
    """Put Hermes' answer right after ask n (1-based). Refuses an ask that already has an answer."""
    text = re.sub(r"\\s+", " ", text or "").strip()
    if not text:
        raise TicketError("empty answer")
    text = text[:ANSWER_MAX - 3].rsplit(" ", 1)[0] + "..." if len(text) > ANSWER_MAX else text
    with locked():
        t = read(name)
        lines, seen = t["text"].split("\\n"), 0
        for i, line in enumerate(lines):
            if line.startswith("- Ask: ") and ASK_RE.match(line[2:]):
                seen += 1
                if seen == n:
                    if i + 1 < len(lines) and HERMES_RE.match(lines[i + 1][2:]):
                        raise TicketError(f"{name} ask {n} already answered")
                    lines.insert(i + 1, f"- Hermes: ({stamp()}) {text}")
                    write(t["path"], "\\n".join(lines))
                    build_index()
                    return
        raise TicketError(f"{name} has no ask {n}")


def add_drafted(name, items):'''),
])

patch(B / "ticket_brief.py", [
    ('''    text = re.sub(r"(?m)^- Result: \\(.*? #\\w+~(?::\\d{1,3}[mj]?)? .*\\n?", "", text)''',
     '''    text = re.sub(r"(?m)^- Result: \\(.*? #\\w+~(?::\\d{1,3}[mj]?)? .*\\n?", "", text)
    text = re.sub(r"(?m)^- (?:Ask|Hermes): \\(.*\\n?", "", text)   # 12-08 Ask Hermes: questions do not redo the brief'''),
])

# 3/4 cron: answer waiting asks after the judge; fetch the gateway key whenever any AI work waits (asks / drafts /
# judge do not change the brief digest, so "briefs or Resolved waiting" alone missed them)
patch(B / "ticket_brief.py", [
    ('''    key = gw_key() if todo or res_q else ""''',
     '''    import ticket_ask as ta, ticket_draft_badges as td0, ticket_judge as tj0   # 12-08: later AI steps
    later = bool(ta.todo(tix) or td0.todo(tix) or tj0.todo(tix))
    key = gw_key() if todo or res_q or later else ""'''),
    ('''    if not key and (todo or res_q):''', '''    if not key and (todo or res_q or later):'''),
    ('''        f"drafted {dm}, failed {df}, waiting {dw}; judged {jm}, failed {jf}, waiting {jw}")''',
     '''        f"drafted {dm}, failed {df}, waiting {dw}; judged {jm}, failed {jf}, waiting {jw}; "
        f"asks {am}, failed {af}, waiting {aw}")'''),
    ('''        jm, jf, _, jw = tj.run(tix, key, mx - tried - rm - rf - dm - df)''',
     '''        jm, jf, _, jw = tj.run(tix, key, mx - tried - rm - rf - dm - df)
    am = af = 0
    aw = len(ta.todo(tix))
    if net < 3 and key and aw:   # 12-08 Ask Hermes: questions the page could not get answered (PC off)
        am, af, aw = ta.run(tix, key, max(1, mx - tried - rm - rf - dm - df - jm - jf))'''),
])

