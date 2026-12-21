"""patch_p5b_scores.py - trophy scores on Result badges (2026-12-08, Jason: gold 90-100, silver 80-89, bronze 70-79,
plain yellow 50-69, red under 50; score measured where possible, else typed). Run on the NUC.
1. tickets_lib: Result line `#kind` may carry `:NN` (typed) or `:NNm` (measured); results() returns score + measured;
   add_result(..., score=None, measured=False).
2. tickets.py result: --score N; a measured score (badge_score.measured) wins and is frozen into the line.
3. progress_page rows: res = [[state, kind, score], ...]."""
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
    ('RESULT_RE = re.compile(r"^Result: \\((\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2})\\) (good|was-bad|left) #(\\w+) (.+)$")',
     '# 12-08 trophies: "#kind:NN" = typed score, "#kind:NNm" = measured when written (badge_score.py); no ":" = no score\n'
     'RESULT_RE = re.compile(r"^Result: \\((\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2})\\) (good|was-bad|left) #(\\w+)(?::(\\d{1,3})(m?))? (.+)$")'),
    ('''            out.append({"date": m.group(1), "state": m.group(2), "kind": m.group(3), "text": m.group(4).strip()})''',
     '''            sc = int(m.group(4)) if m.group(4) and int(m.group(4)) <= 100 else None
            out.append({"date": m.group(1), "state": m.group(2), "kind": m.group(3), "text": m.group(6).strip(),
                        "score": sc, "measured": sc is not None and m.group(5) == "m"})'''),
    ('def add_result(name, state, kind, text):', 'def add_result(name, state, kind, text, score=None, measured=False):'),
    ('''    if not text or len(text) > 200:
        raise TicketError("result text: one sentence, 1 to 200 characters")''',
     '''    if not text or len(text) > 200:
        raise TicketError("result text: one sentence, 1 to 200 characters")
    if score is not None and not (isinstance(score, int) and 0 <= score <= 100):
        raise TicketError("score: a whole number 0 to 100")
    tag = f"#{kind}" + ("" if score is None else f":{score}{'m' if measured else ''}")'''),
    ('''        write(t["path"], _add_history(t["text"], f"Result: ({stamp()}) {state} #{kind} {text}"))''',
     '''        write(t["path"], _add_history(t["text"], f"Result: ({stamp()}) {state} {tag} {text}"))'''),
])

patch(B / "tickets.py", [
    ('''    rs.add_argument("text", nargs="?"), rs.add_argument("--list", action="store_true")''',
     '''    rs.add_argument("text", nargs="?"), rs.add_argument("--list", action="store_true")
    rs.add_argument("--score", type=int, help="0-100 trophy score when no measurement exists (speed, ux and security "
                                              "are measured; a measurement wins)")'''),
    ('''                    print(f"{r['date']}  {r['state']:<7} #{r['kind']:<11} {r['text']}")''',
     '''                    sc = "  -" if r["score"] is None else f"{r['score']:>3}{'m' if r['measured'] else ' '}"
                    print(f"{r['date']}  {r['state']:<7} #{r['kind']:<11} {sc}  {r['text']}")'''),
    ('''                print(f"{o.name}: {tl.add_result(o.name, o.state, o.kind, o.text)} result(s)")''',
     '''                try:
                    import badge_score
                    m = badge_score.measured(tl.read(o.name), o.kind)
                except ImportError:
                    m = None
                if m is not None and o.score is not None and m != o.score:
                    print(f"note: measured {o.kind} score {m} used instead of --score {o.score}")
                sc = m if m is not None else o.score
                n = tl.add_result(o.name, o.state, o.kind, o.text, sc, measured=m is not None)
                print(f"{o.name}: {n} result(s); score " + ("none (add --score N)" if sc is None else
                      f"{sc} {'measured' if m is not None else 'typed'}"))'''),
])

patch(H / "learning-src/progress_page.py", [(
    '''"res": [[r["state"], r["kind"]] for r in tl.results(t)]})''',
    '''"res": [[r["state"], r["kind"], r["score"]] for r in tl.results(t)]})''')])
