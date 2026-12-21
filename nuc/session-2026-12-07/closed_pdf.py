#!/usr/bin/env python3
"""closed_pdf.py - tickets v2 part 5: a PDF of every closed ticket, emailed to Jason (2026-12-07, Jason: "Yes").

When a ticket closes, this builds a short write-up from the same data the case page shows (case_page.case):
title, what changed (the Closed evidence and Jason's own notes, in bold), the problem, acceptance, plan, the work
log and affected files, plus a link to https://example.com/tickets/t/<ID>. The Pi's studio turns the Markdown
into a PDF (pandoc + gotenberg on the Pi, no paid calls, nothing leaves the house: ssh to the Pi, Markdown in on
stdin, PDF bytes back on stdout). The PDF is mailed from Jason's Gmail with the same sender the Friday letters use
(weekly_email.smtp_send, app password from Proton Pass at run time).

    python3 closed_pdf.py --baseline      mark every ticket closed so far as done, send nothing (run once)
    python3 closed_pdf.py --test NAME     build + send this one ticket now (also marks it sent)
    python3 closed_pdf.py --dry NAME      build the PDF only, save it to ~/ticket-stats/closed-pdf/ (no email)
    python3 closed_pdf.py                 cron: send closed tickets not sent yet, oldest first, at most 5 a run

Decoupled from `tickets.py close` on purpose: a close never waits on the Pi or Gmail and never fails because of
them. A ticket that fails is retried on the next run; after 3 failures it is skipped and listed in the log.
State: ~/ticket-stats/closed-pdf.json {"sent": {name: when}, "fail": {name: count}}. Log: ~/ticket-stats/closed-pdf.log.
"""
import base64
import datetime as dt
import json
import pathlib
import re
import subprocess
import sys
from email.message import EmailMessage

sys.path.insert(0, str(pathlib.Path.home() / "nuc-homelab/bin"))
sys.path.insert(0, str(pathlib.Path.home() / "learning-src"))
import case_page  # noqa: E402  same data as the /tickets/t/<ID> page
import page_snap  # noqa: E402  before/mid/after screenshots + Lighthouse metrics (2026-12-07)
import tickets_lib as tl  # noqa: E402

H = pathlib.Path.home()
STATE = H / "ticket-stats/closed-pdf.json"
OUTDIR = H / "ticket-stats/closed-pdf"
SITE = "https://example.com/tickets/t/"
PI = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-p", "1143", "jason@100.64.0.11"]
# Runs on the Pi: the studio's own md_to_pdf (sanitizes the Markdown, renders, logs the call), PDF bytes to stdout.
# 2026-12-07: now render_ticket.py (stdin JSON {markdown, title, images}): each screenshot goes through
# server.store_image (PNG/JPEG/WebP only), then md_to_pdf(theme="ticket"). PDF bytes to stdout.
PI_CMD = "cd /home/user/studio-mcp && venv/bin/python render_ticket.py"
PER_RUN, MAX_FAIL = 5, 3
SNAPDIR = H / "ticket-stats/snap"
PICS = H / "ticket-stats/pics"


def log(msg):
    with open(H / "ticket-stats/closed-pdf.log", "a") as f:
        f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M} {msg}\n")
    print(msg, flush=True)


def load():
    return json.loads(STATE.read_text()) if STATE.exists() else {"sent": {}, "fail": {}}


def save(s):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(s, indent=1))


def closed_names():
    """Closed ticket names, oldest file first."""
    return [p.stem for p in sorted(tl.CLOSED.glob("P*.md"), key=lambda p: p.stat().st_mtime)]


def one_line(s, n=400):
    return " ".join(str(s).split())[:n]


def chip_text(s):
    """Text safe inside a [..]{.chip} span: no brackets/braces that would end the span early."""
    return one_line(s, 60).translate({ord(ch): None for ch in "[]{}"})


# "Review [feature]: (2026-12-06 22:47) (Jason) text" / "Review: (2026-12-06) (2026-12-06 Jason) text" -> date + text.
NOTE_HEAD = re.compile(r"^[A-Za-z ]+(?:\[[a-z]+\])?: \(([\d\- :]+)\) \((?:\d{4}-\d{2}-\d{2} )?Jason\)\s*")


def note_text(s):
    """One of Jason's notes without the History stamp, dated; up to 1500 chars (12-07: at 400 the long scope notes
    were cut mid-word in the #1099 test)."""
    m = NOTE_HEAD.match(str(s))
    return one_line(f"{m.group(1)[:10]} · {s[m.end():]}" if m else s, 1500)


def markdown(c):
    """The write-up for one closed ticket (case_page.case dict) as Markdown for the studio's "ticket" colour theme
    (2026-12-07, Jason: "make it colorful"; look taken from the CVE starter pack artifact). Pandoc fenced divs and
    bracketed spans carry the classes the theme styles: violet hero, green "What changed", amber notes, coloured
    cards, a timeline work log. WAS plain Markdown on the studio's default black-and-white page (first test, #1147)."""
    f = c["fields"]
    closed = next((e["text"] for e in reversed(c["ai"]) if e.get("kind") == "Closed" or
                   str(e.get("text", "")).startswith("Closed:")), "")
    when = closed[len("Closed: ("):].split(")", 1)[0][:10] if closed.startswith("Closed: (") else str(dt.date.today())
    closed = closed.split(")", 1)[1].strip() if closed.startswith("Closed: (") else closed.removeprefix("Closed:").strip()
    pri = (f.get("Priority / Category", "") or c["name"][:2])
    pcls = {"P1": ".p1", "P2": ".p2"}.get(c["name"][:2], ".p3")
    chips = [f"[{chip_text(pri)}]{{.chip {pcls}}}", (f"[Closed {when}]{{.chip .ok}}" if c["closed"] else "[Still open (preview)]{.chip}")]
    chips += [f"[{chip_text(f[k])}]{{.chip}}" for k in ("Address", "Target Device / Env")
              if f.get(k) and f[k] != "Not recorded"]
    out = ["::: hero", f"[Ticket #{c['id']} · {c['name']}]{{.eyebrow}}", "", f"# {c['title'] or c['name']}", "",
           " ".join(chips), ":::", "", "::: changed", "## What changed", ""]
    out.append(f"**{one_line(closed, 1500)}**" if closed else "_No closing note was written._")
    out.append(":::")
    if c["jason"]:
        out += ["", "::: notes", "## Your notes", ""] + [f"- **{note_text(e.get('text', ''))}**" for e in c["jason"]]
        out.append(":::")
    # Before/after sits right under what changed (12-07 #1060 test: at the end it fell after a 2-page work log,
    # heading on one page, table on the next).
    ba, images = before_after(c)
    out += ba
    skip = ("Not recorded", "Not written yet: write one sentence before starting.")
    val = lambda k: (lambda v: "" if v in skip else v)(one_line(f.get(k, ""), 1200))
    pair = [(cls, label, val(k)) for cls, label, k in (("problem", "The problem", "Issue"),
                                                       ("done", "Done when", "Acceptance Criteria")) if val(k)]
    if pair:
        out += ["", "::: grid"] + sum(([f"::: {{.card .{cls}}}", f"### {label}", "", v, ":::"]
                                       for cls, label, v in pair), []) + [":::"]
    for cls, label, k in (("plan", "Plan", "Plan"), ("files", "Files and places", "Affected Files")):
        if val(k):
            out += ["", f"::: {{.card .{cls}}}", f"### {label}", "", val(k), ":::"]
    log_rows = [e for e in c["ai"] if not str(e.get("text", "")).startswith("Closed:")][-12:]
    if log_rows:
        out += ["", "::: log", "## Work log", ""] + [f"- {one_line(e.get('text', ''), 700)}" for e in log_rows]
        out += ([f"- Closed {when}"] if c["closed"] else []) + [":::"]
    # One paragraph: as two, the credit line alone spilled onto an empty page 2 (12-07 colour test, #1147).
    out += ["", "::: foot", f"[Open the case page]({SITE}{c['id']}){{.btn}} &nbsp; Made by closed_pdf.py on the NUC, "
            f"rendered on the Pi, {dt.date.today()}.", ":::"]
    return "\n".join(out) + "\n", images


def before_after(c):
    """Markdown lines + {name: image bytes} for "Before and after" (2026-12-07, Jason: show whether the work made the
    page better or worse). Metrics table with the change per row (green = better, claret = worse), then numbered
    figures: before and after screenshots, then pictures Jason uploaded on the case page. Data: page_snap captures
    in ~/ticket-stats/snap/<ID>/. Nothing when the ticket has neither captures nor pictures."""
    caps = page_snap.captures(c["id"])
    pdir = PICS / str(c["id"])
    pics = sorted(p for p in pdir.glob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")) \
        if pdir.exists() else []
    if not caps and not pics:
        return [], {}
    out, images, figs = ["", "::: ba", "## Before and after", ""], {}, []
    cmp_ = page_snap.compare(c["name"]) if caps else None
    if cmp_:
        a, b, rows = cmp_
        so = (" Signed out: this page is behind sign-in, so these are the sign-in page's numbers."
              if b.get("signed_out_redirect") else "")
        out += [f"[{b.get('url', '')} · Chrome Lighthouse, mobile · {a['stage']} {a['taken'][:8]} vs "
                f"{b['stage']} {b['taken'][:8]}.{so}]{{.sub}}", "",
                f"| Metric | {a['stage'].title()} | {b['stage'].title()} | Change |", "|---|---:|---:|---:|"]
        out += [f"| {lab} | {'–' if x is None else x} | {'–' if y is None else y} | "
                + (f"[{d}]{{.{how}}}" if how in ("up", "down") else (d or "–")) + " |" for lab, x, y, d, how in rows]
        shots = [(a, "Before"), (b, "After" if b["stage"] == "after" else "Middle")]
    elif caps:
        first = json.loads(caps[0][2].read_text())
        out += [f"[One capture only ({first['stage']} {first['taken'][:8]}): page captures started 2026-12-07, "
                f"so there is no earlier one to compare.]{{.sub}}", ""]
        shots = [(first, first["stage"].title())]
    else:
        shots = []
    for row, label in shots:
        jpg = SNAPDIR / str(c["id"]) / row["shot"] if row.get("shot") else None
        if jpg and jpg.is_file():
            name = f"fig{len(figs) + 1}.jpg"
            images[name] = jpg.read_bytes()
            tk = row["taken"]
            figs.append(f"![Figure {len(figs) + 1}. {label}, {tk[:4]}-{tk[4:6]}-{tk[6:8]}](att:{name})")
    for p in pics[:6]:
        name = f"fig{len(figs) + 1}{p.suffix.lower()}"
        images[name] = p.read_bytes()
        figs.append(f"![Figure {len(figs) + 1}. Your picture: {p.stem[:40]}](att:{name})")
    if figs:
        out += ["", "::: shots"] + sum(([f, ""] for f in figs), []) + [":::"]
    return out + [":::"], images


def take_after(name):
    """Best-effort "after" capture at close; never blocks the PDF. Only when the page is measured and none exists."""
    try:
        t = page_snap.ticket(name)
        if page_snap.page_of(t)[1] and not any(s == "after" for s, _, _ in page_snap.captures(t["fields"]["ID"])):
            page_snap.snap(name, "after")
    except Exception as e:  # noqa: BLE001
        log(f"after capture failed {name}: {type(e).__name__}: {str(e)[:150]}")


def pdf_for(c):
    """PDF bytes from the Pi studio; raises on any failure."""
    md, images = markdown(c)
    job = {"markdown": md, "title": (c["title"] or c["name"])[:80],
           "images": {k: base64.b64encode(v).decode() for k, v in images.items()}}
    r = subprocess.run(PI + [PI_CMD], input=json.dumps(job).encode(), capture_output=True, timeout=180)
    if r.returncode != 0 or not r.stdout.startswith(b"%PDF"):
        raise RuntimeError(f"Pi render failed rc {r.returncode}: {r.stderr.decode(errors='replace')[-200:]}")
    return r.stdout


def send(c, pdf):
    import weekly_email
    msg = EmailMessage()
    msg["Subject"] = f"Closed: {c['title'] or c['name']} (#{c['id']})"
    msg["From"] = f"Tickets <{weekly_email.GMAIL}>"
    msg["To"] = weekly_email.GMAIL
    msg.set_content(f"Ticket #{c['id']} closed.\n\n{SITE}{c['id']}\n\nThe write-up is attached as a PDF.\n")
    msg.add_attachment(pdf, maintype="application", subtype="pdf", filename=f"{c['id']}-{c['name']}.pdf"[:120])
    weekly_email.smtp_send(msg)


def case_of(name):
    t = tl.read(name)
    return case_page.case(int(t["fields"]["ID"]))


def main(argv):
    s = load()
    if argv[:1] == ["--baseline"]:
        now = dt.datetime.now().isoformat(timespec="minutes")
        new = [n for n in closed_names() if n not in s["sent"]]
        s["sent"].update({n: f"baseline {now}" for n in new})
        save(s)
        return log(f"baseline: {len(new)} closed ticket(s) marked done, nothing sent")
    if argv[:1] in (["--test"], ["--dry"]) and len(argv) == 2:
        c = case_of(argv[1])
        pdf = pdf_for(c)
        if argv[0] == "--dry":
            OUTDIR.mkdir(parents=True, exist_ok=True)
            p = OUTDIR / f"{c['id']}-{c['name']}.pdf"
            p.write_bytes(pdf)
            return log(f"dry: {p} ({len(pdf)} bytes)")
        send(c, pdf)
        s["sent"][c["name"]] = dt.datetime.now().isoformat(timespec="minutes")
        save(s)
        return log(f"test sent: #{c['id']} {c['name']} ({len(pdf)} bytes)")
    todo = [n for n in closed_names() if n not in s["sent"] and s["fail"].get(n, 0) < MAX_FAIL][:PER_RUN]
    for name in todo:
        try:
            take_after(name)
            c = case_of(name)
            send(c, pdf_for(c))
            s["sent"][name] = dt.datetime.now().isoformat(timespec="minutes")
            s["fail"].pop(name, None)
            log(f"sent: #{c['id']} {name}")
        except Exception as e:  # noqa: BLE001  one bad ticket never stops the rest; retried next run
            s["fail"][name] = s["fail"].get(name, 0) + 1
            log(f"FAILED ({s['fail'][name]}/{MAX_FAIL}) {name}: {type(e).__name__}: {str(e)[:200]}")
        save(s)


if __name__ == "__main__":
    main(sys.argv[1:])
