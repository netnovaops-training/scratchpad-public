#!/usr/bin/env python3
"""perf_meter.py - efficiency "tachometer" for one page: 1 (red, slow/heavy) to 10 (blue, fast/light), plus security.

Ticket: P2-OPS-page-efficiency-meter (Jason 2026-12-06: "after a ticket is done ... run an efficiency scale with a
tachometer where 1 is red and 10 is blue ... a browser that's chromium and ... apple, collect in-page metrics of
bandwidth, memory, CPU, and suggestions ... defense against XSS, buffer overflow, SQL injection").
Engines: Playwright Chromium (CDP metrics: JS heap, CPU task time, layouts, DOM nodes) and WebKit (Safari's engine;
timings and bytes only, WebKit has no CDP). Runs on the PC. Reaches a NUC page over an ssh tunnel to its loopback
port, so nothing new is opened; the sign-in header is the same one Caddy sets after sign-in.

Usage: python perf_meter.py URL [--ticket NAME] [--header "X-Auth-Email: you@x"] [--search "#security"] [--out FILE]
Writes one JSON line per engine to --out (default: metrics/perf.jsonl next to this file) and prints a summary.
Score rules (kept simple on purpose, see score()): time until the first rows are on screen sets the base; heavy
memory, too many DOM nodes, slow search/sort, big transfer each take points off. Security checks are listed, not
scored: missing headers, 'unsafe-inline' scripts (weakens XSS defence, CWE-79), HTML sinks.
OUTCOME: first run 2026-12-06 on /todo/progress, see README.md in this folder.
"""
import argparse
import json
import pathlib
import time

from playwright.sync_api import sync_playwright

STEPS = [(300, 10), (500, 9), (800, 8), (1200, 7), (1800, 6), (2500, 5), (3500, 4), (5000, 3), (8000, 2)]


def score(m):
    """1..10 from the measured numbers; returns (score, reasons)."""
    base = next((s for limit, s in STEPS if m["rows_ms"] <= limit), 1)
    why = [f"rows on screen in {m['rows_ms']} ms -> base {base}"]
    pen = 0
    if m.get("heap_mb", 0) > 50:
        pen += 1
        why.append(f"JS heap {m['heap_mb']} MB > 50")
    if m.get("nodes", 0) > 6000:
        pen += 1
        why.append(f"{m['nodes']} DOM nodes > 6000")
    for k in ("search_ms", "sort_ms"):
        if m.get(k, 0) > 150:
            pen += 1
            why.append(f"{k} {m[k]} ms > 150 (feels laggy)")
    if m.get("bytes", 0) > 1_000_000:
        pen += 1
        why.append(f"{m['bytes'] // 1024} KB transferred > 1 MB")
    return max(1, base - pen), why


def security(headers, html):
    """Defence notes for this page (not a pentest): headers and risky patterns visible from the outside."""
    out = []
    csp = headers.get("content-security-policy", "")
    if not csp:
        out.append("No Content-Security-Policy (XSS, CWE-79)")
    elif "'unsafe-inline'" in next((d for d in csp.split(";") if d.strip().startswith("script-src")),
                                   next((d for d in csp.split(";") if d.strip().startswith("default-src")), "")):
        out.append("CSP allows inline <script> ('unsafe-inline'): an injected script tag would run. Move JS to a file "
                   "and use script-src 'self' (XSS, CWE-79)")
    if "frame-ancestors" not in csp and "x-frame-options" not in headers:
        out.append("Page can be framed (clickjacking, CWE-1021)")
    if headers.get("x-content-type-options", "").lower() != "nosniff":
        out.append("No X-Content-Type-Options: nosniff (MIME sniffing)")
    if ".innerHTML" in html or "insertAdjacentHTML" in html or "document.write" in html:
        out.append("HTML sink in page script (innerHTML/insertAdjacentHTML/document.write): check every input (CWE-79)")
    if "cache-control" not in headers:
        out.append("No Cache-Control: private data could be cached by a proxy")
    return out


def run(engine, url, headers, search, ticket, strip=""):
    b = engine.launch()
    ctx = b.new_context(extra_http_headers=headers)
    pg = ctx.new_page()
    if strip:   # loopback test: Caddy's handle_path strips /todo; do the same for the page's own fetches
        pg.route(f"**{strip}/**", lambda r: r.continue_(url=r.request.url.replace(strip + "/", "/", 1)))
    total = {"n": 0}
    pg.on("response", lambda r: total.__setitem__("n", total["n"] + int(r.headers.get("content-length") or 0)))
    cdp = ctx.new_cdp_session(pg) if engine.name == "chromium" else None
    if cdp:
        cdp.send("Performance.enable")
    t0 = time.perf_counter()
    resp = pg.goto(url, wait_until="commit")
    ttfb = round((time.perf_counter() - t0) * 1000)
    html = pg.content()
    pg.wait_for_selector("#tb tr:not(.gap)", state="attached", timeout=30000)
    rows_ms = round((time.perf_counter() - t0) * 1000)
    m = {"engine": engine.name, "url": url, "ticket": ticket, "ttfb_ms": ttfb, "rows_ms": rows_ms,
         "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    before = pg.locator("#shown").text_content()
    t1 = time.perf_counter()
    pg.fill("#q", search)
    pg.wait_for_function("b => document.querySelector('#shown').textContent !== b", arg=before, timeout=10000)
    m["search_ms"] = round((time.perf_counter() - t1) * 1000) - 120   # minus the page's 120 ms typing debounce
    pg.fill("#q", "")
    pg.wait_for_timeout(300)
    # timed inside the page (click -> next painted frame), so Playwright's own click overhead (scroll, actionability
    # checks; ~120 ms extra in WebKit on 12-06) is not counted as the page being slow
    m["sort_ms"] = round(pg.evaluate("""() => { const b = document.querySelector('th:nth-child(5) button');
        const t = performance.now(); b.click();
        return new Promise(r => requestAnimationFrame(() => setTimeout(() => r(performance.now() - t), 0))); }"""))
    m["nodes"] = pg.evaluate("document.getElementsByTagName('*').length")
    if cdp:
        met = {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
        m["heap_mb"] = round(met.get("JSHeapUsedSize", 0) / 1e6, 1)
        m["cpu_task_ms"] = round(met.get("TaskDuration", 0) * 1000)
        m["layouts"] = int(met.get("LayoutCount", 0))
    m["bytes"] = total["n"]
    m["score"], m["why"] = score(m)
    m["security"] = security({k.lower(): v for k, v in resp.headers.items()}, html)
    b.close()
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url"), ap.add_argument("--ticket", default=""), ap.add_argument("--header", action="append")
    ap.add_argument("--search", default="#security")
    ap.add_argument("--strip", default="", help="path prefix the reverse proxy strips, e.g. /todo")
    ap.add_argument("--out", default=str(pathlib.Path(__file__).with_name("metrics") / "perf.jsonl"))
    o = ap.parse_args()
    headers = dict(h.split(": ", 1) for h in (o.header or []))
    out = pathlib.Path(o.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        for eng in (p.chromium, p.webkit):
            m = run(eng, o.url, headers, o.search, o.ticket, o.strip)
            with out.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(m) + "\n")
            extra = f" heap {m.get('heap_mb')} MB cpu {m.get('cpu_task_ms')} ms" if "heap_mb" in m else ""
            print(f"{m['engine']:9} score {m['score']}/10  ttfb {m['ttfb_ms']} ms  rows {m['rows_ms']} ms  "
                  f"search {m['search_ms']} ms  sort {m['sort_ms']} ms  nodes {m['nodes']}  "
                  f"{m['bytes'] // 1024} KB{extra}")
            for w in m["why"][1:]:
                print("   -", w)
    for s in m["security"]:
        print("  security:", s)


if __name__ == "__main__":
    main()
