"""patch_drafts_store.py - AI-drafted badges for finished tickets (2026-12-08, plan part 2/4 + 3/4). Run on the NUC.
Jason 12-08: backfill badges on closed tickets so the judge can score them; up to 6 per ticket, label "AI drafted".
1. tickets_lib: a `~` after the kind marks an AI-drafted badge (`#data~`, `#data~:80j`, `#speed~:92m`); the regex
   keeps its group numbers (the `~` is not a group). results() adds drafted; set_judged / clear_judged work on
   drafted tags; add_drafted(name, items) writes them all at once and refuses a ticket that has any badge;
   undraft(name) removes every drafted badge + its Judge line.
2. ticket_brief.digest leaves drafted Result lines out (else 158 briefs and Resolved notes would redo).
3. ticket_brief cron: briefs -> Resolved -> drafts -> judge, leftover budget each.
4. tickets.py result NAME --undraft; --list marks drafted badges with "~"."""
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
    ('(good|was-bad|left) #(\\w+)(?::(\\d{1,3})([mj]?))? (.+)$")',
     '(good|was-bad|left) #(\\w+)~?(?::(\\d{1,3})([mj]?))? (.+)$")\n'
     '# 12-08 AI drafts: "#kind~" = badge drafted by ticket_draft_badges.py from the Resolved note (old closed tickets)\n'
     'DRAFT_TAG = re.compile(r" #\\w+~(?::\\d{1,3}[mj]?)? ")'),
    ('''            last = {"date": m.group(1), "state": m.group(2), "kind": m.group(3), "text": m.group(6).strip(),
                    "score": sc, "measured": src == "measured", "source": src, "why": ""}''',
     '''            last = {"date": m.group(1), "state": m.group(2), "kind": m.group(3), "text": m.group(6).strip(),
                    "score": sc, "measured": src == "measured", "source": src, "why": "",
                    "drafted": bool(DRAFT_TAG.search(h[:60 + len(m.group(3))]))}'''),
    ('''        k = m.group(3)
        lines[i] = lines[i].replace(f" #{k} ", f" #{k}:{score}j ", 1)''',
     '''        k = m.group(3)
        lines[i] = re.sub(r"( #\\w+~?) ", rf"\\g<1>:{score}j ", lines[i], count=1)   # first tag = the badge's'''),
    ('''        k = m.group(3)
        lines[i] = lines[i].replace(f" #{k}:{m.group(4)}j ", f" #{k} ", 1)''',
     '''        lines[i] = re.sub(r"( #\\w+~?):\\d{1,3}j ", r"\\1 ", lines[i], count=1)'''),
    ('''def add_result(name, state, kind, text, score=None, measured=False):''',
     '''def add_drafted(name, items):
    """Write AI-drafted badges (`#kind~`) for a ticket with NO badges: items = [(state, kind, text, score|None,
    measured)], 1 to RESULT_MAX, checked like add_result. Refuses a ticket that already has any badge (Jason's own
    badges are never mixed with drafts). Returns the count written."""
    clean = []
    for state, kind, text, score, measured in items[:RESULT_MAX]:
        text = re.sub(r"\\s+", " ", text or "").strip()
        if state not in RESULT_STATES or kind not in RESULT_KINDS or not text or len(text) > 200:
            raise TicketError(f"draft badge refused: {state} {kind} {text[:40]!r}")
        if score is not None and not (isinstance(score, int) and 0 <= score <= 100):
            raise TicketError("draft score: a whole number 0 to 100")
        clean.append(f"Result: ({stamp()}) {state} #{kind}~" + ("" if score is None else
                     f":{score}{'m' if measured else ''}") + f" {text}")
    if not clean:
        raise TicketError("no draft badges")
    with locked():
        t = read(name)
        if results(t):
            raise TicketError(f"{name} already has badges; drafts only go on tickets with none")
        text = t["text"]
        for line in clean:
            text = _add_history(text, line)
        write(t["path"], text)
        build_index()
    return len(clean)


def undraft(name):
    """Remove every AI-drafted badge of a ticket and the Judge line under each. Returns how many were removed."""
    with locked():
        t = read(name)
        lines, out, n, skip = t["text"].split("\\n"), [], 0, False
        for line in lines:
            if skip and line.startswith("- Judge: "):
                skip = False
                continue
            skip = False
            if line.startswith("- Result: ") and RESULT_RE.match(line[2:]) and DRAFT_TAG.search(line):
                n, skip = n + 1, True
                continue
            out.append(line)
        if n:
            write(t["path"], "\\n".join(out))
            build_index()
    return n


def add_result(name, state, kind, text, score=None, measured=False):'''),
])

patch(B / "ticket_brief.py", [
    ('''    text = re.sub(r"(?m)^- Judge: .*\\n?", "", re.sub(r"( #\\w+):\\d{1,3}j ", r"\\1 ", t["text"]))''',
     '''    # 12-08 drafts: AI-drafted badge lines ("#kind~") are left out too
    text = re.sub(r"(?m)^- Judge: .*\\n?", "", re.sub(r"( #\\w+):\\d{1,3}j ", r"\\1 ", t["text"]))
    text = re.sub(r"(?m)^- Result: \\(.*? #\\w+~(?::\\d{1,3}[mj]?)? .*\\n?", "", text)'''),
    ('''    import ticket_judge as tj   # 12-08: then the AI judge for unscored result badges
    jm = jf = jw = 0''',
     '''    import ticket_draft_badges as td   # 12-08: then AI-drafted badges for closed tickets with none
    dm = df = dw = 0
    if net < 3 and tried + rm + rf < mx and key:
        dm, df, _, dw = td.run(tix, key, mx - tried - rm - rf)
        if dm:
            tix = by_id()   # re-read: the judge needs the new lines
    import ticket_judge as tj   # 12-08: then the AI judge for unscored result badges
    jm = jf = jw = 0'''),
    ('''    if net < 3 and tried + rm + rf < mx and key:
        jm, jf, _, jw = tj.run(tix, key, mx - tried - rm - rf)''',
     '''    if net < 3 and tried + rm + rf + dm + df < mx and key:
        jm, jf, _, jw = tj.run(tix, key, mx - tried - rm - rf - dm - df)'''),
    ('''        f"judged {jm}, failed {jf}, waiting {jw}")''',
     '''        f"drafted {dm}, failed {df}, waiting {dw}; judged {jm}, failed {jf}, waiting {jw}")'''),
])

patch(B / "tickets.py", [
    ('''    rs.add_argument("--rejudge", type=int, metavar="N",''',
     '''    rs.add_argument("--undraft", action="store_true", help="remove every AI-drafted badge (#kind~) of the ticket")
    rs.add_argument("--rejudge", type=int, metavar="N",'''),
    ('''            if o.rejudge:''',
     '''            if o.undraft:
                print(f"{o.name}: removed {tl.undraft(o.name)} AI-drafted badge(s)")
            elif o.rejudge:'''),
    ('''                    print(f"{i}. {r['date']}  {r['state']:<7} #{r['kind']:<11} {sc}  {r['text']}")''',
     '''                    kd = r["kind"] + ("~" if r.get("drafted") else "")   # ~ = AI drafted
                    print(f"{i}. {r['date']}  {r['state']:<7} #{kd:<12} {sc}  {r['text']}")'''),
])
