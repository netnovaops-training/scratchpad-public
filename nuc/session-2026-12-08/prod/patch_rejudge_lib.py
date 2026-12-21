"""12-08 (Jason: "a # for each trophy ... option to go back and be restored, an arrow either way"): tickets_lib gets
`Prev:` History lines that keep a replaced AI score, rejudge(name, n) and restore(name, n), and results() gives
`prev` / `prev_why` per badge. ticket_brief.digest leaves Prev lines out (re-judging must not redo the brief).
Run on the NUC: python3 patch_rejudge_lib.py"""
from pathlib import Path

B = Path.home() / "nuc-homelab/bin"


def sub(p, old, new):
    s = p.read_text(encoding="utf-8")
    assert s.count(old) == 1, (p.name, old[:70])
    p.write_text(s.replace(old, new, 1), encoding="utf-8")


L = B / "tickets_lib.py"
sub(L, '''JUDGE_RE = re.compile(r"^Judge: \\(\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2}\\) #(\\w+) (\\d{1,3}) (.+)$")
''', '''JUDGE_RE = re.compile(r"^Judge: \\(\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2}\\) #(\\w+) (\\d{1,3}) (.+)$")
# 12-08: an AI score that was replaced (re-judge or restore), kept so it can come back: badge N, its score and reason
PREV_RE = re.compile(r"^Prev: \\((\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2})\\) badge (\\d) #(\\w+) (\\d{1,3}) (.+)$")
''')
sub(L, '''            last["why"] = j.group(3).strip()
        last = None
    return out[:RESULT_MAX]
''', '''            last["why"] = j.group(3).strip()
        last = None
    out = out[:RESULT_MAX]
    for h in t["history"]:   # 12-08: newest Prev per badge number -> the arrow on the page
        p = PREV_RE.match(h)
        if p and 1 <= int(p.group(2)) <= len(out):
            out[int(p.group(2)) - 1].update(prev=int(p.group(4)), prev_why=p.group(5).strip())
    return out
''')
sub(L, '''# 12-08 Ask Hermes (beta part 6/8)''', '''def _judged_parts(lines, i, m):
    """(score, why) of an AI-judged badge line i (why from the Judge line right after it, '' if missing)."""
    j = JUDGE_RE.match(lines[i + 1][2:]) if i + 1 < len(lines) else None
    return int(m.group(4)), (j.group(3).strip() if j else "")


def _unscore(lines, i):
    """Drop the :NNj score from badge line i and its Judge line (in place)."""
    lines[i] = re.sub(r"( #\\w+~?):\\d{1,3}j ", r"\\1 ", lines[i], count=1)
    if i + 1 < len(lines) and JUDGE_RE.match(lines[i + 1][2:]):
        del lines[i + 1]


def rejudge(name, n):
    """12-08: ask the AI judge for a new score of badge n. A current AI score is kept as a `Prev:` line (Restore
    brings it back), then cleared, so the judge scores the badge again. Measured and typed scores are refused: they
    are facts, not the AI's opinion. -> the kept score, or None when the badge had none."""
    with locked():
        t = read(name)
        lines = t["text"].split("\\n")
        i, m = _result_line(lines, n)
        if m.group(4) and m.group(5) != "j":
            raise TicketError(f"{name} badge {n} has a measured or typed score; only AI scores are re-judged")
        kept = None
        if m.group(4):
            kept, why = _judged_parts(lines, i, m)
            _unscore(lines, i)
            text = _add_history("\\n".join(lines), f"Prev: ({stamp()}) badge {n} #{m.group(3)} {kept} {why or '(no reason)'}")
        else:
            text = "\\n".join(lines)
        write(t["path"], text)
        build_index()
        return kept


def restore(name, n):
    """12-08: put badge n's newest `Prev:` score back. The score it replaces becomes the newest Prev, so Restore
    works both ways (and the page arrow flips). -> the restored score."""
    with locked():
        t = read(name)
        lines = t["text"].split("\\n")
        pi = next((k for k in range(len(lines) - 1, -1, -1) if lines[k].startswith("- Prev: ")
                   and (p := PREV_RE.match(lines[k][2:])) and int(p.group(2)) == n), None)
        if pi is None:
            raise TicketError(f"{name} badge {n} has no earlier score to restore")
        p = PREV_RE.match(lines[pi][2:])
        old, old_why = int(p.group(4)), p.group(5).strip()
        del lines[pi]
        i, m = _result_line(lines, n)
        if m.group(4) and m.group(5) != "j":
            raise TicketError(f"{name} badge {n} has a measured or typed score")
        swap = None
        if m.group(4):
            swap = _judged_parts(lines, i, m)
            _unscore(lines, i)
            i, m = _result_line(lines, n)
        lines[i] = re.sub(r"( #\\w+~?) ", rf"\\g<1>:{old}j ", lines[i], count=1)
        lines.insert(i + 1, f"- Judge: ({stamp()}) #{m.group(3)} {old} {old_why}")
        text = "\\n".join(lines)
        if swap:
            text = _add_history(text, f"Prev: ({stamp()}) badge {n} #{m.group(3)} {swap[0]} {swap[1] or '(no reason)'}")
        write(t["path"], text)
        build_index()
        return old


# 12-08 Ask Hermes (beta part 6/8)''')

T = B / "ticket_brief.py"
sub(T, '''    text = re.sub(r"(?m)^- (?:Ask|Hermes): \\(.*\\n?", "", text)''',
    '''    text = re.sub(r"(?m)^- (?:Ask|Hermes|Prev): \\(.*\\n?", "", text)   # 12-08: + Prev (re-judge / restore)''')

C = B / "tickets.py"
sub(C, '''                tl.clear_judged(o.name, o.rejudge)''',
    '''                tl.rejudge(o.name, o.rejudge)   # 12-08: keeps the old AI score as a Prev line (Restore on the page)''')
print("patched")
