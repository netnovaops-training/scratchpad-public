"""patch_brief3.py - 12-08 09:45 fix: the AI backfill stalled at 348 of 1162 from 03:03.
CAUSE: the "private" model has a 4096-token window; long tickets (#26: 12,021 chars = 4,074 prompt tokens) left ~20
tokens for the answer (finish_reason=length) -> "empty summary". The run stopped after 3 failures, and the same 3
tickets (#168, #26, #35) were first in the queue every run, so nothing else moved.
FIX: 1. the prompt fits the window: ticket body 4,500 chars + notes 2,000 chars (~2,400 tokens) and max_tokens 1,200.
        The cache hash still uses the 4,000-char notes, so the 348 finished briefs do not go stale.
     2. A ticket that fails is skipped for 6 h (~/ticket-stats/brief-fail.json), so one bad ticket never blocks the
        queue; only 3 connection errors in a row (PC off) end a run early.
Run on the NUC: python3 patch_brief3.py"""
import pathlib
import shutil

p = pathlib.Path.home() / "nuc-homelab/bin/ticket_brief.py"
shutil.copy(p, p.with_suffix(".py.bak-r6c"))
s = p.read_text(encoding="utf-8")


def sub(a, b):
    """Replace one exact unique block."""
    global s
    assert s.count(a) == 1, a[:60]
    s = s.replace(a, b)


sub('''NOTES_CHARS = 4000   # newest notes kept, oldest dropped first''',
    '''NOTES_CHARS = 4000   # newest notes kept, oldest dropped first (cache hash)
# 12-08: the private model's window is 4096 tokens (prompt + answer). WAS body 9000 + notes 4000 chars: #26 used 4074
# prompt tokens, the answer was cut off ("empty summary"). ~3.2 chars per token here.
PROMPT_BODY, PROMPT_NOTES, ANSWER_TOKENS = 4500, 2000, 1200
FAILS = H / "ticket-stats/brief-fail.json"   # {ID: unix time of last failure}; retried after RETRY_S
RETRY_S = 6 * 3600''')
sub('''def notes_for(t):
    """The ticket's work notes as lines 'kind: text', newest last, trimmed to NOTES_CHARS ('' when none / unreadable)."""''',
    '''def notes_for(t, limit=NOTES_CHARS):
    """The ticket's work notes as lines 'kind: text', newest last, trimmed to `limit` chars ('' when none / unreadable)."""''')
sub('''        if size + len(ln) + 1 > NOTES_CHARS:''', '''        if size + len(ln) + 1 > limit:''')
sub('''    """The user message for one ticket: <ticket> (9000 chars max) + <notes> when there are any."""''',
    '''    """The user message for one ticket: <ticket> (PROMPT_BODY chars) + <notes> (PROMPT_NOTES chars) when any."""''')
sub('''                      *t["history"][-10:]])[:9000]
    n = notes_for(t)''', '''                      *t["history"][-10:]])[:PROMPT_BODY]
    n = notes_for(t, PROMPT_NOTES)''')
sub('''"max_tokens": 1400,''', '''"max_tokens": ANSWER_TOKENS,''')
sub('''    made_a = fails = 0
    if not key and todo:''', '''    made_a = fails = net = skipped = 0
    try:
        failed = json.loads(FAILS.read_text())
    except (OSError, ValueError):
        failed = {}
    now = dt.datetime.now().timestamp()
    if not key and todo:''')
sub('''    for _, tid in sorted(todo)[:mx]:
        try:
            save(tid, tix[tid], ai(tix[tid], key))
            made_a += 1
        except Exception as e:  # noqa: BLE001  PC off or a bad answer: keep the rules brief, try next run
            fails += 1
            log(f"#{tid} AI failed: {type(e).__name__}: {str(e)[:150]}")
            if fails >= 3:
                break
    log(f"rules {made_r}, ai {made_a}, failed {fails}, waiting {max(0, len(todo) - made_a)}")''',
    '''    tried = 0
    for _, tid in sorted(todo):
        if tried >= mx:
            break
        if now - failed.get(tid, 0) < RETRY_S:   # failed recently: let the rest of the queue move
            skipped += 1
            continue
        tried += 1
        try:
            save(tid, tix[tid], ai(tix[tid], key))
            made_a += 1
            net = 0
            failed.pop(tid, None)
        except Exception as e:  # noqa: BLE001  PC off or a bad answer: keep the rules brief, retry in RETRY_S
            fails += 1
            failed[tid] = now
            log(f"#{tid} AI failed: {type(e).__name__}: {str(e)[:150]}")
            net = net + 1 if isinstance(e, OSError) else 0   # URLError/timeout = PC off or gateway down
            if net >= 3:
                break
    FAILS.write_text(json.dumps(failed))
    log(f"rules {made_r}, ai {made_a}, failed {fails}, skipped (failed < 6 h ago) {skipped}, "
        f"waiting {max(0, len(todo) - made_a)}")''')
p.write_text(s, encoding="utf-8", newline="\n")
print("patched", p)
