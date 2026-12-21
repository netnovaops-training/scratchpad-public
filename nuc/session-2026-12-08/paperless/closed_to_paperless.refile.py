#!/usr/bin/env python3
"""closed_to_paperless.py - every closed ticket as a PDF in Paperless, so Hermes can search them (2026-12-07, Jason:
"Save to paperless not the nuc, do them all in batches and load into Hermes").

The PDF is built in memory by closed_pdf.pdf_for (Pi studio, pandoc + gotenberg, nothing leaves the house) and posted
straight to Paperless with paperless_load's least-privilege hermes-docs token; no PDF file is kept on the NUC.
Tags: "closed-tickets" and "homelab-docs". Hermes' docs_search already reads Paperless as hermes-docs, so the
documents are searchable once Paperless has read their text (a minute or two each).

    python3 closed_to_paperless.py [--batch 20] [--pause 30] [--dry]
        uploads closed tickets not in Paperless yet, oldest first, `batch` at a time with `pause` seconds
        between batches, until none are left. --dry lists what it would upload.

Re-runs are safe: a ticket is skipped if its title is already in Paperless or in the state file
~/ticket-stats/closed-paperless.json. A ticket that fails is logged and tried again on the next run.
Log: ~/ticket-stats/closed-paperless.log.
OUTCOME 2026-12-07: written; first run filled the backlog (see log).
"""
import datetime as dt
import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path.home()))
import closed_pdf as cp  # noqa: E402  (same folder, ~/learning-src)
import paperless_load as pl  # noqa: E402

STATE = pathlib.Path.home() / "ticket-stats/closed-paperless.json"
LOG = pathlib.Path.home() / "ticket-stats/closed-paperless.log"
TAGS = ("closed-tickets", "homelab-docs")


def log(msg):
    """Print and append one dated line to the log."""
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M} {msg}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def title_of(c):
    """Paperless title: 'Ticket #<No.>: <title>' (also the duplicate check)."""
    return f"Ticket #{c['id']}: {(c['title'] or c['name'])[:150]}"


def main(argv):
    """Upload the backlog in batches; returns the number of failures."""
    batch = int(argv[argv.index("--batch") + 1]) if "--batch" in argv else 20
    pause = int(argv[argv.index("--pause") + 1]) if "--pause" in argv else 30
    dry = "--dry" in argv
    done = json.loads(STATE.read_text()) if STATE.exists() else {}
    # 12-08: state value = {"at", "fp"}; a ticket whose PDF fingerprint changed (or an old string entry) is re-filed
    fps = {}
    for n in cp.closed_names():
        try:
            fps[n] = cp.fingerprint(cp.tl.read(n))
        except Exception:  # noqa: BLE001  unreadable ticket: leave it for the next run
            pass
    todo = [n for n in fps if not isinstance(done.get(n), dict) or done[n].get("fp") != fps[n]]
    tok = pl.token()
    tag_ids = [pl.ensure_tag(tok, t) for t in TAGS] if not dry else []
    log(f"start: {len(todo)} closed ticket(s) not filed yet, batch {batch}")
    sent = fails = 0
    for i, name in enumerate(todo):
        if i and i % batch == 0:
            STATE.write_text(json.dumps(done, indent=1))
            log(f"batch done ({sent} filed so far), pause {pause}s")
            time.sleep(pause)
        try:
            c = cp.case_of(name)
            title = title_of(c)
            if dry:
                print("would file:", title, "(replaces the old copy)" if name in done else "")
                continue
            pdf = cp.pdf_for(c)   # build first: a Pi failure must not leave the ticket with no copy at all
            old = pl.api(tok, "/api/documents/?page_size=10&fields=id&title__iexact=" + pl.urllib.parse.quote(title))
            for d in old.get("results", []):
                pl.api(tok, f"/api/documents/{int(d['id'])}/", method="DELETE")   # Paperless trash, restorable
            pl.upload(tok, title, pdf, tag_ids, ext=".pdf")
            done[name] = {"at": dt.datetime.now().isoformat(timespec="minutes"), "fp": fps[name]}
            sent += 1
            log(f"filed: {title}" + (f" (replaced {len(old.get('results', []))} old)" if old.get("results") else ""))
        except Exception as e:  # noqa: BLE001  one bad ticket must not stop the batch
            fails += 1
            log(f"FAILED {name}: {type(e).__name__}: {str(e)[:150]}")
    if not dry:
        STATE.write_text(json.dumps(done, indent=1))
    log(f"end: {sent} filed, {fails} failed, {len(done)} in state")
    return fails


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1:]) else 0)
