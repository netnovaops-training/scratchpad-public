"""patch_cooldown.py - 10-minute close cool-down (P2-UI-one-ticket-app-beta part 10, 2026-12-09).

Jason 12-09: "Maybe there needs to be a 10 minute cool down to close a ticket. To allow more information to be added
before instantly closing it." `tickets.py close` now sets Status Closing + a History line
"Closing: (stamp) until YYYY-MM-DD HH:MM | evidence"; the ticket stays open (notes, results, answers still work).
`tickets.py finish-closing` (cron every minute) does the real close when the time has passed, with that evidence.
A status change during the window (tickets.py status NAME "In Progress") cancels it. `close --now` = old behaviour
(automation: pr_queue, tests, todo_api keep calling tl.close directly). PDF, email, close picture, judge and Paperless
already wait: they only look at closed/.
Run on the NUC: python3 patch_cooldown.py (backups *.bak-cooldown-20261209; each edit asserts its anchor once).
"""
import pathlib
import shutil

H = pathlib.Path.home()


def edit(path, pairs):
    p = H / path
    shutil.copy2(p, p.with_name(p.name + ".bak-cooldown-20261209"))
    s = p.read_text()
    for old, new in pairs:
        assert s.count(old) == 1, (path, old[:70])
        s = s.replace(old, new)
    p.write_text(s)
    print("patched", path)


edit("nuc-homelab/bin/tickets_lib.py", [
    ('STATUSES = ("Open", "Next", "In Progress", "Blocked", "Verified")',
     'STATUSES = ("Open", "Next", "In Progress", "Blocked", "Closing", "Verified")   # 12-09: Closing = 10-min cool-down'),
    ('''    if status not in STATUSES or status == "Verified":
        raise TicketError(f"status one of {', '.join(s for s in STATUSES if s != 'Verified')} (use close for Verified)")''',
     '''    if status not in STATUSES or status in ("Verified", "Closing"):
        raise TicketError(f"status one of {', '.join(s for s in STATUSES if s not in ('Verified', 'Closing'))} "
                          "(use close for Closing / Verified)")'''),
    ('''def reopen(name, why):''',
     '''COOL_MIN = 10   # 12-09 (Jason): minutes between `close` and the real close
_CLOSING = re.compile(r"Closing: \\((\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2})\\) until (\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2}) \\| (.+)")


def close_soon(name, evidence, minutes=COOL_MIN):
    """12-09 cool-down: Status Closing + a History line with the close time and the evidence; the file stays open so
    notes and evidence can still be added. finish_closing() does the real close. Returns the close time (text)."""
    evidence = re.sub(r"\\s+", " ", evidence or "").strip()
    if not evidence:
        raise TicketError("closing needs evidence (what was tested and what it showed)")
    with locked():
        t = read(name)
        if t["closed"]:
            raise TicketError(f"{name} is already closed")
        until = (dt.datetime.now(TZ) + dt.timedelta(minutes=minutes)).strftime("%Y-%m-%d %H:%M")
        text = _set_field(t["text"], "Status", "Closing")
        text = _add_history(text, f"Closing: ({stamp()}) until {until} | {evidence}")
        write(t["path"], text)
        build_index()
    return until


def closing_due(t, now=None):
    """(evidence, until) of an open ticket in its cool-down, else None. Only the newest Closing line counts."""
    if t["closed"] or t["fields"].get("Status") != "Closing":
        return None
    hits = _CLOSING.findall(t["text"])
    if not hits:
        return None
    _, until, evidence = hits[-1]
    return evidence.strip(), until


def finish_closing(now=None):
    """Cron: close every Closing ticket whose time has passed, with its Closing evidence. -> names closed."""
    now = now or dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M")
    done = []
    for t in all_tickets():
        due = closing_due(t)
        if due and due[1] <= now:
            close(t["name"], due[0])
            done.append(t["name"])
    return done


def reopen(name, why):'''),
    ('flag = {"Blocked": " · blocked", "Next": " · next", "In Progress": " · in progress"}.get(st, "")',
     'flag = {"Blocked": " · blocked", "Next": " · next", "In Progress": " · in progress", '
     '"Closing": " · closing (10-min cool-down)"}.get(st, "")'),
    ('now = [t for t in open_t if t["fields"].get("Status") in ("Next", "In Progress")]',
     'now = [t for t in open_t if t["fields"].get("Status") in ("Next", "In Progress", "Closing")]'),
])

edit("nuc-homelab/bin/tickets_v2.py", [
    ('RANK = {"In Progress": 1, "Next": 2, "Open": 3, "Blocked": 4}',
     'RANK = {"Closing": 1, "In Progress": 1, "Next": 2, "Open": 3, "Blocked": 4}   # 12-09 Closing = cool-down'),
])

edit("nuc-homelab/tickets-app/preview/app.js", [
    ('const tabOf = s => s === "Next" ? "In Progress" : s;',
     'const tabOf = s => s === "Next" || s === "Closing" ? "In Progress" : s;   // 12-09 Closing = 10-min close cool-down'),
])

edit("nuc-homelab/bin/tickets.py", [
    ('''        p.add_argument("name"), p.add_argument(arg)
        if c == "note":''',
     '''        p.add_argument("name"), p.add_argument(arg)
        if c == "close":
            p.add_argument("--now", action="store_true", help="close at once (no 10-minute cool-down)")
        if c == "note":'''),
    ('''        elif o.cmd == "close":
            tl.close(o.name, o.evidence)
            report(o.name)''',
     '''        elif o.cmd == "close" and not o.now:
            until = tl.close_soon(o.name, o.evidence)   # 12-09 cool-down (Jason): the real close comes at `until`
            print(f"{o.name}: Closing, closes at {until}. Notes and evidence can still be added; "
                  f"`tickets.py status {o.name} \\"In Progress\\"` cancels.")
        elif o.cmd == "finish-closing":
            for n in tl.finish_closing():
                print(f"closed {n}")
        elif o.cmd == "close":
            tl.close(o.name, o.evidence)
            report(o.name)'''),
    ('''    s = sub.add_parser("status")''',
     '''    sub.add_parser("finish-closing", help="cron: close tickets whose 10-minute cool-down has passed")
    s = sub.add_parser("status")'''),
])
