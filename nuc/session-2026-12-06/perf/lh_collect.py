#!/usr/bin/env python3
"""lh_collect.py - turn a folder of Lighthouse JSON reports (one per page key) into ~/ticket-stats/lighthouse.json.

Usage: python3 lh_collect.py REPORT_DIR [OUT_JSON]
REPORT_DIR holds <key>.json files written by `lighthouse URL --output=json` (Chrome's own page audit, mobile profile
with its default network/CPU throttling). Keys match tickets_perf.SITE_KEY / SUB_KEY. Keeps the four category scores
(0-100) and the Core Web Vitals lab numbers; a report Lighthouse could not finish is recorded with its error so the
badge stays empty instead of showing a wrong number. Writes atomically (temp file + rename).
"""
import datetime
import json
import os
import pathlib
import sys

AUDITS = {"lcp_ms": "largest-contentful-paint", "fcp_ms": "first-contentful-paint", "tbt_ms": "total-blocking-time",
          "cls": "cumulative-layout-shift", "si_ms": "speed-index"}
CATS = {"perf": "performance", "a11y": "accessibility", "bp": "best-practices", "seo": "seo"}


def one(path):
    """Scores and lab metrics from one Lighthouse report."""
    r = json.loads(path.read_text(encoding="utf-8"))
    final = r.get("finalDisplayedUrl") or r.get("finalUrl") or ""
    req = r.get("requestedUrl", "")
    row = {"url": req, "final_url": final, "fetched": r.get("fetchTime", ""),
           "signed_out_redirect": "/auth/" in final and "/auth/" not in req,
           "error": (r.get("runtimeError") or {}).get("message")}
    for k, c in CATS.items():
        s = (r.get("categories", {}).get(c) or {}).get("score")
        row[k] = None if s is None else round(s * 100)
    for k, a in AUDITS.items():
        v = (r.get("audits", {}).get(a) or {}).get("numericValue")
        row[k] = None if v is None else (round(v, 3) if k == "cls" else round(v))
    # What slows this page most: Lighthouse "opportunities" with their estimated saving, biggest first (top 3).
    opp = [(a.get("details", {}).get("overallSavingsMs") or 0, a.get("title", ""))
           for a in r.get("audits", {}).values()
           if (a.get("details") or {}).get("type") == "opportunity" and (a.get("score") or 0) < 0.9]
    row["slowest"] = [{"title": t, "saves_ms": round(ms)} for ms, t in sorted(opp, reverse=True)[:3] if ms > 0]
    return row


def main():
    src = pathlib.Path(sys.argv[1])
    out = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else pathlib.Path.home() / "ticket-stats" / "lighthouse.json"
    pages = {}
    for f in sorted(src.glob("*.json")):
        try:
            pages[f.stem] = one(f)
        except (OSError, ValueError) as e:
            pages[f.stem] = {"error": f"unreadable report: {e.__class__.__name__}"}
    data = {"measured": datetime.date.today().isoformat(), "tool": "Lighthouse (Chrome), mobile, signed out",
            "pages": pages}
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    os.replace(tmp, out)
    for k, p in pages.items():
        print(k, p.get("perf"), p.get("a11y"), p.get("bp"), p.get("seo"), p.get("lcp_ms"), p.get("tbt_ms"),
              p.get("cls"), "signed-out->sign-in" if p.get("signed_out_redirect") else "", p.get("error") or "")


if __name__ == "__main__":
    main()
