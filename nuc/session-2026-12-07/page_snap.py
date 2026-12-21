#!/usr/bin/env python3
"""page_snap.py - screenshot + Chrome Lighthouse metrics of a ticket's page: now, before, middle and after the work.

Jason 2026-12-07: "a script to capture the page now and then before, in the middle and after the fixes to show if
working on it improves or decreases efficiency; do it when you're building". Each capture runs in a throw-away copy
of the page-snap image (~/nuc-homelab/page-snap/Dockerfile: Chromium + Lighthouse 12): `docker run --rm`, so every
run starts from the same clean snapshot and several can run at once (MAX_PAR). One run = ~12 s and gives the four
Lighthouse scores, the lab timings and a full-page screenshot (mobile, 412 px wide).

    page_snap.py snap NAME STAGE        STAGE = before | mid | after | now; NAME = ticket name or its #ID
    page_snap.py url URL [LABEL]        any page (for a build whose page is not a ticket address); prints the scores
    page_snap.py compare NAME           first "before" vs the latest mid/after, with the change per metric
    page_snap.py pages                  every measured page now (parallel); also refreshes lighthouse.json badges
    page_snap.py auto                   cron: In Progress ticket without a "before" -> before; a new Part line
                                        since its last capture -> mid. At most AUTO_MAX runs per call.
The "after" capture is taken by closed_pdf.py when the ticket closes, right before its PDF is built.

Files: ~/ticket-stats/snap/<ID>/<stage>-<YYYYmmdd-HHMM>.json (trimmed metrics) + .jpg (screenshot), never pruned.
SIGNED OUT: the runner has no household sign-in yet, so a page behind sign-in records the sign-in page; the JSON
says so (signed_out_redirect) and the PDF labels it. Tested 12-07: example.com/ -> 99/100/93/92, 412x823 shot.
"""
import base64
import concurrent.futures as cf
import datetime as dt
import json
import pathlib
import re
import subprocess
import sys
import tempfile

H = pathlib.Path.home()
sys.path.insert(0, str(H / "nuc-homelab/bin"))
import tickets_lib as tl  # noqa: E402
import tickets_perf as tp  # noqa: E402

SNAP = H / "ticket-stats/snap"
IMAGE = "page-snap:latest"
MAX_PAR, AUTO_MAX = 3, 4
STAGES = ("before", "mid", "after", "now")
# Page key (tickets_perf.page_key) -> URL. 12-07: /todo became /tickets; lighthouse.json still had /todo/.
PAGES = {"home": "https://example.com/", "signin": "https://example.com/auth/",
         "todo": "https://example.com/tickets/", "mom": "https://example.com/mom/",
         **{k: f"https://{k}.example.com/" for k in ("abyss", "cloud", "dj", "drop", "homebox", "media",
                                                          "msdee", "studio", "tandoor")}}
METRICS = {"lcp_ms": "largest-contentful-paint", "fcp_ms": "first-contentful-paint", "tbt_ms": "total-blocking-time",
           "cls": "cumulative-layout-shift", "si_ms": "speed-index"}
CATS = {"perf": "performance", "a11y": "accessibility", "bp": "best-practices", "seo": "seo"}


def lighthouse(url, tries=2):
    """Raw Lighthouse report (dict) for url from a fresh page-snap container; raises on failure. Tried twice: the
    12-07 first run of all pages lost drop to "Something went wrong with recording the trace (NO_NAVSTART)", a
    Lighthouse flake that its own message says to re-run."""
    for n in range(tries):
        try:
            return _lighthouse(url)
        except RuntimeError:
            if n == tries - 1:
                raise


def _lighthouse(url):
    r = subprocess.run(["docker", "run", "--rm", "--shm-size=1g", IMAGE, url, "--output=json", "--output-path=stdout",
                        "--quiet", "--chrome-flags=--headless=new --no-sandbox"], capture_output=True, timeout=240)
    if r.returncode != 0 or not r.stdout.strip().startswith(b"{"):
        raise RuntimeError(f"lighthouse rc {r.returncode}: {r.stderr.decode(errors='replace')[-200:]}")
    return json.loads(r.stdout)


def trim(rep):
    """The numbers we keep from a report, plus the full-page screenshot bytes (or None)."""
    final = rep.get("finalDisplayedUrl") or rep.get("finalUrl") or ""
    req = rep.get("requestedUrl", "")
    row = {"url": req, "final_url": final, "fetched": rep.get("fetchTime", ""),
           "signed_out_redirect": "/auth/" in final and "/auth/" not in req,
           "error": (rep.get("runtimeError") or {}).get("message")}
    for k, c in CATS.items():
        s = (rep.get("categories", {}).get(c) or {}).get("score")
        row[k] = round(s * 100) if s is not None else None
    for k, a in METRICS.items():
        v = (rep.get("audits", {}).get(a) or {}).get("numericValue")
        row[k] = (round(v, 3) if k == "cls" else round(v)) if v is not None else None
    shot = (rep.get("fullPageScreenshot") or {}).get("screenshot", {}).get("data", "")
    if not shot:
        shot = ((rep.get("audits", {}).get("final-screenshot") or {}).get("details") or {}).get("data", "")
    img = base64.b64decode(shot.split(",", 1)[1]) if shot.startswith("data:image/") else None
    return row, img


def ticket(name_or_id):
    """Parsed ticket by name or #ID (open or closed)."""
    s = str(name_or_id).lstrip("#")
    if s.isdigit():
        for t in tl.all_tickets(closed=True):
            if t["fields"].get("ID") == s:
                return t
        raise SystemExit(f"no ticket #{s}")
    return tl.read(s)


def page_of(t):
    """(key, url) of the page a ticket's Address points at, or (None, None)."""
    key = tp.page_key(t["fields"].get("Address", ""))
    return key, PAGES.get(key)


def captures(tid):
    """[(stage, stamp, json path)] for one ticket, oldest first."""
    d = SNAP / str(tid)
    out = []
    for p in sorted(d.glob("*.json")) if d.exists() else []:
        m = re.match(r"(before|mid|after|now)-(\d{8}-\d{4})$", p.stem)
        if m:
            out.append((m.group(1), m.group(2), p))
    return sorted(out, key=lambda x: x[1])


def save(tid, stage, row, img, key):
    d = SNAP / str(tid)
    d.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M")
    row = dict(row, stage=stage, page=key, taken=stamp, shot=f"{stage}-{stamp}.jpg" if img else "")
    (d / f"{stage}-{stamp}.json").write_text(json.dumps(row, indent=1))
    if img:
        (d / f"{stage}-{stamp}.jpg").write_bytes(img)
    return row


def line(row):
    so = " (signed out: sign-in page)" if row.get("signed_out_redirect") else ""
    if row.get("error"):
        return f"ERROR {row['error'][:120]}"
    return (f"perf {row['perf']} a11y {row['a11y']} bp {row['bp']} seo {row['seo']} | LCP {row['lcp_ms']} ms "
            f"TBT {row['tbt_ms']} ms CLS {row['cls']}{so}")


def snap(name, stage):
    """Capture one stage for one ticket; returns the saved row, or None when the ticket has no measured page."""
    if stage not in STAGES:
        raise SystemExit(f"stage must be one of {STAGES}")
    t = ticket(name)
    key, url = page_of(t)
    if not url:
        return None
    row, img = trim(lighthouse(url))
    return save(t["fields"]["ID"], stage, row, img, key)


GOOD_UP = {"perf", "a11y", "bp", "seo"}   # higher is better; for the timings and CLS lower is better
LABEL = {"perf": "Performance", "a11y": "Accessibility", "bp": "Best practices", "seo": "SEO",
         "lcp_ms": "Largest paint (ms)", "fcp_ms": "First paint (ms)", "tbt_ms": "Blocking time (ms)",
         "cls": "Layout shift (CLS)", "si_ms": "Speed index (ms)"}


def delta(k, a, b):
    """(text, 'up'|'down'|'same') for before a -> after b; 'up' means better whatever the direction of the number."""
    if a is None or b is None:
        return "", "same"
    d = round(b - a, 3) if k == "cls" else b - a
    if not d:
        return "0", "same"
    better = d > 0 if k in GOOD_UP else d < 0
    return (f"+{d}" if d > 0 else f"{d}"), ("up" if better else "down")


def compare(name):
    """(before row, latest later row, [(label, before, after, change text, up/down/same)]) or None."""
    t = ticket(name)
    caps = captures(t["fields"]["ID"])
    before = next((p for s, _, p in caps if s == "before"), None) or next((p for s, _, p in caps if s == "now"), None)
    later = [p for s, _, p in caps if s in ("mid", "after") and p != before]
    if not before or not later:
        return None
    a, b = json.loads(before.read_text()), json.loads(later[-1].read_text())
    rows = [(LABEL[k], a.get(k), b.get(k), *delta(k, a.get(k), b.get(k))) for k in LABEL]
    return a, b, rows


def pages():
    """Every page now, in parallel clones; writes ~/ticket-stats/snap/_pages/<key>-<stamp>.{json,jpg} and
    refreshes ~/ticket-stats/lighthouse.json through lh_collect.py (the ticket badges)."""
    out = SNAP / "_pages"
    out.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M")
    with tempfile.TemporaryDirectory() as tmp, cf.ThreadPoolExecutor(MAX_PAR) as ex:
        futs = {ex.submit(lighthouse, url): key for key, url in PAGES.items()}
        for f in cf.as_completed(futs):
            key = futs[f]
            try:
                rep = f.result()
            except Exception as e:  # noqa: BLE001  one page failing never stops the rest
                print(f"{key}: FAILED {type(e).__name__}: {str(e)[:150]}")
                continue
            (pathlib.Path(tmp) / f"{key}.json").write_text(json.dumps(rep))
            row, img = trim(rep)
            (out / f"{key}-{stamp}.json").write_text(json.dumps(row, indent=1))
            if img:
                (out / f"{key}-{stamp}.jpg").write_bytes(img)
            print(f"{key}: {line(row)}")
        subprocess.run([sys.executable, str(H / "nuc-homelab/bin/lh_collect.py"), tmp], check=False)


def auto():
    """Before for started tickets that have none; mid after each new Part line. Never more than AUTO_MAX runs."""
    runs = 0
    for t in tl.all_tickets():
        if runs >= AUTO_MAX:
            break
        if t["fields"].get("Status") != "In Progress" or not page_of(t)[1]:
            continue
        tid = t["fields"]["ID"]
        caps = captures(tid)
        # a mid capture per FINISHED part (12-07: counting every Part line also fired on part-add)
        parts = [h for h in t["history"] if h.startswith("Part:") and " finished" in h]
        last_mid = sum(1 for s, _, _ in caps if s == "mid")
        stage = "before" if not any(s == "before" for s, _, _ in caps) else ("mid" if len(parts) > last_mid else "")
        if stage:
            try:
                row = snap(t["name"], stage)
                print(f"#{tid} {stage}: {line(row)}")
            except Exception as e:  # noqa: BLE001
                print(f"#{tid} {stage}: FAILED {type(e).__name__}: {str(e)[:150]}")
            runs += 1


def main(a):
    if a[:1] == ["snap"] and len(a) == 3:
        row = snap(a[1], a[2])
        print(line(row) if row else "no measured page for this ticket's Address")
    elif a[:1] == ["url"] and len(a) in (2, 3):
        row, img = trim(lighthouse(a[1]))
        row = save(f"_url/{a[2] if len(a) == 3 else 'adhoc'}", "now", row, img, a[1])
        print(line(row))
    elif a[:1] == ["compare"] and len(a) == 2:
        c = compare(a[1])
        if not c:
            print("needs a before (or now) capture and a later mid/after one")
            return
        for lab, x, y, d, how in c[2]:
            print(f"{lab:22} {x!s:>8} -> {y!s:<8} {d:>7} {'better' if how == 'up' else 'worse' if how == 'down' else ''}")
    elif a == ["pages"]:
        pages()
    elif a == ["auto"]:
        auto()
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
