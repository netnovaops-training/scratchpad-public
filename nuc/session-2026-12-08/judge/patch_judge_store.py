"""patch_judge_store.py - store AI-judged trophy scores (2026-12-08, plan part 2/4 + 3/4). Run on the NUC.
1. tickets_lib: Result tag may end in `j` (`#kind:NNj` = judged by ticket_judge.py); results() adds
   source (measured | typed | judged | None) and why (the `Judge:` History line right after a judged Result line);
   set_judged(name, n, score, why) and clear_judged(name, n) edit badge n in place under the lock.
2. ticket_brief.digest ignores Judge lines and `j` scores, so judging a badge does not make the brief and the
   Resolved note redo (tickets with no judged badge hash exactly as before: no cache is invalidated).
3. ticket_brief: after the Resolved notes, the AI budget left goes to ticket_judge.run().
4. tickets.py result: --rejudge N; the "score none" hint says the AI judge scores it within ~10 min.
5. progress_page rows: res = [[state, kind, score, source], ...]."""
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
    ('(?::(\\d{1,3})(m?))? (.+)$")',
     '(?::(\\d{1,3})([mj]?))? (.+)$")\n'
     '# 12-08 AI judge: "#kind:NNj" = scored by ticket_judge.py; its reason is the next History line (JUDGE_RE)\n'
     'JUDGE_RE = re.compile(r"^Judge: \\(\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2}\\) #(\\w+) (\\d{1,3}) (.+)$")'),
    ('''    out = []
    for h in t["history"]:
        m = RESULT_RE.match(h)
        if m and m.group(3) in RESULT_KINDS:
            sc = int(m.group(4)) if m.group(4) and int(m.group(4)) <= 100 else None
            out.append({"date": m.group(1), "state": m.group(2), "kind": m.group(3), "text": m.group(6).strip(),
                        "score": sc, "measured": sc is not None and m.group(5) == "m"})
    return out[:RESULT_MAX]''',
     '''    out, last = [], None
    for h in t["history"]:
        m = RESULT_RE.match(h)
        if m and m.group(3) in RESULT_KINDS:
            sc = int(m.group(4)) if m.group(4) and int(m.group(4)) <= 100 else None
            src = None if sc is None else {"m": "measured", "j": "judged"}.get(m.group(5), "typed")
            last = {"date": m.group(1), "state": m.group(2), "kind": m.group(3), "text": m.group(6).strip(),
                    "score": sc, "measured": src == "measured", "source": src, "why": ""}
            out.append(last)
            continue
        j = JUDGE_RE.match(h)
        if j and last and last["source"] == "judged" and j.group(1) == last["kind"]:
            last["why"] = j.group(3).strip()
        last = None
    return out[:RESULT_MAX]


def _result_line(lines, n):
    """Index in `lines` of the n-th (1-based) Result badge line, as results() counts them; TicketError if none."""
    seen = 0
    for i, line in enumerate(lines):
        m = RESULT_RE.match(line[2:]) if line.startswith("- Result: ") else None
        if m and m.group(3) in RESULT_KINDS:
            seen += 1
            if seen == n:
                return i, m
            if seen >= RESULT_MAX:
                break
    raise TicketError(f"no result badge {n}")


def set_judged(name, n, score, why):
    """Freeze an AI-judged score into badge n (`#kind` -> `#kind:NNj`) and add the `Judge:` reason line right after
    it. Refuses a badge that already has a score (measured and typed scores are never replaced)."""
    why = re.sub(r"\\s+", " ", why or "").strip()[:160]
    if not (isinstance(score, int) and 0 <= score <= 100) or not why:
        raise TicketError("judge: score 0-100 and a reason")
    with locked():
        t = read(name)
        lines = t["text"].split("\\n")
        i, m = _result_line(lines, n)
        if m.group(4):
            raise TicketError(f"{name} badge {n} already has a score")
        k = m.group(3)
        lines[i] = lines[i].replace(f" #{k} ", f" #{k}:{score}j ", 1)
        lines.insert(i + 1, f"- Judge: ({stamp()}) #{k} {score} {why}")
        write(t["path"], "\\n".join(lines))
        build_index()


def clear_judged(name, n):
    """Remove the AI-judged score of badge n and its Judge line, so the next judge run scores it again."""
    with locked():
        t = read(name)
        lines = t["text"].split("\\n")
        i, m = _result_line(lines, n)
        if m.group(5) != "j":
            raise TicketError(f"{name} badge {n} is not AI judged")
        k = m.group(3)
        lines[i] = lines[i].replace(f" #{k}:{m.group(4)}j ", f" #{k} ", 1)
        if i + 1 < len(lines) and JUDGE_RE.match(lines[i + 1][2:]):
            del lines[i + 1]
        write(t["path"], "\\n".join(lines))
        build_index()'''),
])

patch(B / "ticket_brief.py", [
    ('''    return hashlib.sha256((t["text"] + "\\0" + notes_for(t)).encode()).hexdigest()[:16]''',
     '''    # 12-08: AI-judge edits (Judge lines, ":NNj" scores) are left out, so judging a badge does not redo the brief
    text = re.sub(r"(?m)^- Judge: .*\\n?", "", re.sub(r"( #\\w+):\\d{1,3}j ", r"\\1 ", t["text"]))
    return hashlib.sha256((text + "\\0" + notes_for(t)).encode()).hexdigest()[:16]'''),
    ('''    if res_q and net < 3 and tried < mx:
        rm, rf, rs, rw = tr.run(tix, key, mx - tried)''',
     '''    if res_q and net < 3 and tried < mx:
        rm, rf, rs, rw = tr.run(tix, key, mx - tried)
    import ticket_judge as tj   # 12-08: then the AI judge for unscored result badges
    jm = jf = jw = 0
    if net < 3 and tried + rm + rf < mx and key:
        jm, jf, _, jw = tj.run(tix, key, mx - tried - rm - rf)'''),
    ('''resolved {rm}, failed {rf}, skipped {rs}, waiting {rw}")''',
     '''resolved {rm}, failed {rf}, skipped {rs}, waiting {rw}; "
        f"judged {jm}, failed {jf}, waiting {jw}")'''),
])

patch(B / "tickets.py", [
    ('''    rs.add_argument("text", nargs="?"), rs.add_argument("--list", action="store_true")''',
     '''    rs.add_argument("text", nargs="?"), rs.add_argument("--list", action="store_true")
    rs.add_argument("--rejudge", type=int, metavar="N", help="clear the AI-judged score of badge N (the judge "
                                                              "scores it again within ~10 min)")'''),
    ('''            if o.list:
                for r in tl.results(tl.read(o.name)):
                    sc = "  -" if r["score"] is None else f"{r['score']:>3}{'m' if r['measured'] else ' '}"
                    print(f"{r['date']}  {r['state']:<7} #{r['kind']:<11} {sc}  {r['text']}")''',
     '''            if o.rejudge:
                tl.clear_judged(o.name, o.rejudge)
                print(f"{o.name}: badge {o.rejudge} cleared; the AI judge scores it again within ~10 min")
            elif o.list:   # numbered: N is what --rejudge and ticket_judge.py --dry take; m measured, j AI judged
                for i, r in enumerate(tl.results(tl.read(o.name)), 1):
                    sc = "  -" if r["score"] is None else f"{r['score']:>3}" + {"measured": "m", "judged": "j"}.get(
                        r["source"], " ")
                    print(f"{i}. {r['date']}  {r['state']:<7} #{r['kind']:<11} {sc}  {r['text']}")
                    if r["why"]:
                        print(f"   judge: {r['why']}")'''),
    ('''("none (add --score N)" if sc is None else''',
     '''("none: the AI judge scores it within ~10 min (or add --score N)" if sc is None else'''),
])

patch(H / "learning-src/progress_page.py", [(
    '''"res": [[r["state"], r["kind"], r["score"]] for r in tl.results(t)]})''',
    '''"res": [[r["state"], r["kind"], r["score"], r["source"]] for r in tl.results(t)]})''')])
