"""12-20 perf: 6 s Chrome trace of a live page (signed in, after 12 s settle); sums renderer main-thread time by event
name (style, layout, paint, script, GC...) so native "(program)" time in CPU profiles can be split.
Usage: trace_breakdown.py <url> [label] [js to run first, e.g. to hide a layer for an A/B]"""
import sys, json, collections
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
url = sys.argv[1]; label = sys.argv[2] if len(sys.argv) > 2 else "page"; js = sys.argv[3] if len(sys.argv) > 3 else ""
# optional A/B on a served file: argv[4] = url substring, argv[5] = old text, argv[6] = new text (page sees the change only)
rw = sys.argv[4:7] if len(sys.argv) > 6 else None
if rw: rw = [rw[0]] + [open(x[1:], encoding="utf-8").read() if x.startswith("@") else x for x in rw[1:]]   # @file = text from a file
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    ctx = b.new_context(viewport={"width": 1600, "height": 900}); pg = ctx.new_page(); sign_in(pg)
    if rw:
        def fix(route):
            r = route.fetch(); body = r.text(); assert rw[1] in body, "old text not in " + route.request.url
            route.fulfill(response=r, body=body.replace(rw[1], rw[2]))
        pg.route(lambda u: rw[0] in u, fix)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(12000)
    if js: pg.evaluate(js); pg.wait_for_timeout(2000)
    print("layers", pg.evaluate("() => document.querySelectorAll('canvas').length"), "canvases")
    b.start_tracing(page=pg, categories=["devtools.timeline", "disabled-by-default-devtools.timeline", "blink", "cc", "gpu"])
    pg.wait_for_timeout(6000)
    ev = json.loads(b.stop_tracing())["traceEvents"]
main = {(e["pid"], e["tid"]) for e in ev if e.get("name") == "thread_name" and e["args"].get("name") == "CrRendererMain"}
tot = collections.Counter(); cnt = collections.Counter(); src = collections.Counter()
for e in ev:
    if e.get("ph") == "X" and (e["pid"], e["tid"]) in main and "dur" in e:
        tot[e["name"]] += e["dur"] / 1000; cnt[e["name"]] += 1
        if e["name"] in ("Layout", "UpdateLayoutTree"):
            st = (e.get("args", {}).get("beginData", {}) or {}).get("stackTrace") or []
            if st: src[(e["name"], st[0].get("url", "").split("/")[-1].split("?")[0] + ":" + str(st[0].get("lineNumber")))] += e["dur"] / 1000
print(label, "renderer main-thread ms over 6 s (nested events overlap):")
for n, t in tot.most_common(22): print(f"  {t:8.1f} ms  x{cnt[n]:<6} {n}")
fails = collections.Counter()
for e in ev:
    if e.get("name") == "Animation" and e.get("ph") in ("b", "n"):
        d = (e.get("args") or {}).get("data") or {}
        if "compositeFailed" in d: fails[(d.get("compositeFailed"), tuple(d.get("unsupportedProperties") or ()))] += 1
print("animation composite results (failed bitmask, props):", dict(fails))
f = cnt["ProxyMain::BeginMainFrame"] or 1
print(f"SUMMARY {label}: frames {f}, Layerize {tot['Layerize']/f:.2f} ms/frame, main frame {tot['ProxyMain::BeginMainFrame']/f:.2f} ms/frame, rAF JS {tot['FireAnimationFrame']/f:.2f} ms/frame")
print("forced layout/style by first JS frame:")
for (n, s), t in src.most_common(12): print(f"  {t:8.1f} ms  {n} {s}")
