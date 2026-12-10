#!/usr/bin/env python3
"""legacy_report.py - turn out/sessions.json + out/tickets.json into one PDF for Paperless (Jason 2026-12-06:
"save them to the NUC under Paperless"; Paperless also feeds Hermes).

Sections: totals; per ticket (time, tokens, API-equivalent cost, lines +/- by language, files, links); per legacy
session (date, title, time, cost); appendix of links per ticket (secret-looking query values already REDACTED by
legacy_recover.py). Rendered with Playwright Chromium (already on the PC). Output: out/legacy-work-recovery.pdf
Usage: python legacy_report.py
"""
import html
import json
import pathlib

from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"
E = html.escape


def hm(m):
    return f"{m // 60}h {m % 60:02d}m" if m >= 60 else f"{m}m"


def lines(v):
    return " ".join(f"{k} +{a}/-{b}" for k, (a, b) in sorted(v["lines"].items(), key=lambda kv: -kv[1][0])) or "-"


def main():
    s = json.loads((OUT / "sessions.json").read_text(encoding="utf-8"))
    t = json.loads((OUT / "tickets.json").read_text(encoding="utf-8"))
    summ = (OUT / "summary.txt").read_text(encoding="utf-8")
    real = sorted(((k, v) for k, v in t.items() if not k.startswith("legacy:")), key=lambda kv: -kv[1]["active_min"])
    leg = sorted(s.items(), key=lambda kv: kv[1]["first"])
    h = ["<!doctype html><meta charset=utf-8><title>Legacy work recovery</title><style>",
         "body{font:10px/1.35 system-ui,Segoe UI,sans-serif;color:#1b1830}h1{font-size:18px}h2{font-size:13px;margin-top:18px}",
         "table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #ddd;padding:3px 4px;text-align:left;vertical-align:top}",
         "th{background:#efeafd}.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}.u{word-break:break-all;font-size:8.5px}",
         "</style>",
         "<h1>Legacy work recovery (#legacy) - 2026-12-06</h1>",
         "<p>Rebuilt from the PC's Claude Code session logs by legacy_recover.py (D:/scratchpad/tools/ticket_stats). "
         "Cost is API-equivalent USD (claude-api price table), not a bill. Active time counts gaps of 5 minutes or less. "
         "Work is credited to the ticket a session last named; before that it is the session's #legacy block. "
         "Links still need checking: ticket P2-DOC-verify-every-research-link-outside-source.</p>",
         "<pre>" + E(summ) + "</pre>",
         "<h2>Tickets with recovered work</h2><table><tr><th>Ticket</th><th class=n>Active</th><th class=n>Tokens</th>"
         "<th class=n>Cost $</th><th>Lines by language</th><th class=n>Files</th><th class=n>Shell</th><th class=n>Links</th></tr>"]
    for k, v in real:
        h.append(f"<tr><td>{E(k)}</td><td class=n>{hm(v['active_min'])}</td><td class=n>{v['tokens_total']:,}</td>"
                 f"<td class=n>{v['cost_usd'] or 0:,.2f}</td><td>{E(lines(v))}</td><td class=n>{len(v['files_edited'])}</td>"
                 f"<td class=n>{v['shell']}</td><td class=n>{len(v['links'])}</td></tr>")
    h.append("</table><h2>Sessions (#legacy)</h2><table><tr><th>Start</th><th>Title</th><th class=n>Active</th>"
             "<th class=n>Cost $</th><th>Tickets named</th></tr>")
    for sid, v in leg:
        h.append(f"<tr><td>{v['first'][:10]}</td><td>{E(v['title'][:110])}</td><td class=n>{hm(v['active_min'])}</td>"
                 f"<td class=n>{v['cost_usd'] or 0:,.2f}</td><td>{E(', '.join(list(v['tickets'])[:4]))}</td></tr>")
    h.append("</table><h2>Appendix: links used, per ticket</h2>")
    for k, v in real:
        if v["links"]:
            h.append(f"<p><b>{E(k)}</b></p><div class=u>" + "<br>".join(E(u) for u in v["links"]) + "</div>")
    page = "".join(h)
    (OUT / "legacy-work-recovery.html").write_text(page, encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        pg.set_content(page)
        pg.pdf(path=str(OUT / "legacy-work-recovery.pdf"), format="Letter",
               margin={"top": "12mm", "bottom": "12mm", "left": "10mm", "right": "10mm"})
        b.close()
    print(OUT / "legacy-work-recovery.pdf", (OUT / "legacy-work-recovery.pdf").stat().st_size)


if __name__ == "__main__":
    main()
