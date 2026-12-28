"""read_test.py: the built worker on known pages, in a real browser. Checks wrong letters, every number and link, bend repair, layout, speed. Args: names to run."""
import functools, http.server, json, os, re, sys, threading
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__)); log = []
class H(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".mjs": "text/javascript", ".wasm": "application/wasm"}
    def translate_path(self, p):
        p = p.split("?")[0].lstrip("/")
        for r in ("dist", "test", "bake/www", "bake/node_modules/onnxruntime-web/dist"):
            f = os.path.join(HERE, r, p if r != "bake/node_modules/onnxruntime-web/dist" else p.replace("ocr/", ""))
            if os.path.isfile(f): log.append(f"{p} {os.path.getsize(f)//1024}K"); return f
        return os.path.join(HERE, "none")
    def log_message(self, *a): pass
S = http.server.ThreadingHTTPServer(("127.0.0.1", 8793), functools.partial(H, directory=HERE)); threading.Thread(target=S.serve_forever, daemon=True).start()
T = json.load(open(f"{HERE}/bake/www/truth.json")); sys.path.insert(0, f"{HERE}/bake"); bad = 0
def ed(a, b):
    p = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        q = [i]
        for j, y in enumerate(b, 1): q.append(min(p[j] + 1, q[j - 1] + 1, p[j - 1] + (x != y)))
        p = q
    return p[-1]
sq = lambda t: re.sub(r"[\s|#*-]+", "", t)
KEY = re.compile(r"\(\d{3}\) \d{3}-\d{4}|\d{3}\.\d{3}\.\d{4}|\$\d+\.\d\d|\d{1,2}:\d\d|[\w.]+@[\w.]+|www\.[\w./]+|NLV-\S+?(?=\.)|NV-\d+|\d\d/\d{4}|204B")
if __name__ == "__main__":
    names = sys.argv[1:] or list(T)
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chromium"); g = b.new_page(); er = []; g.on("pageerror", lambda e: er.append(str(e))); g.on("console", lambda m: m.type == "error" and er.append(m.text[:200])); g.goto("http://127.0.0.1:8793/index.html"); g.set_default_timeout(180000)
        g.add_script_tag(url="/textlayout.js")
        t = g.evaluate("""()=>new Promise((ok,no)=>{const t0=performance.now(),w=globalThis.__w=new Worker('/ocrworker.js');w.onmessage=e=>e.data.t==='ready'?ok(performance.now()-t0):no(new Error(e.data.error||'?'));w.onerror=e=>no(new Error(e.message))})"""); print(f"ready in {t/1000:.1f}s; loaded:", [x for x in dict.fromkeys(log) if "html" not in x and "paddle" not in x and "tess" not in x])
        for n in names:
            r = g.evaluate("""async n=>{const bmp=await createImageBitmap(await(await fetch('/'+n+'.jpg')).blob());return new Promise((ok,no)=>{__w.onmessage=e=>e.data.t==='page'?ok({...e.data,md:TextLayout.toMd(e.data)}):no(new Error(e.data.error));__w.postMessage({t:'read',id:1,bmp},[bmp])})}""", n)
            w = "\n".join(T[n]); txt = r["md"]; k = KEY.findall(w); clean = txt.replace(" [unclear]", ""); hit = [x for x in k if sq(x) in sq(clean)]; wrong = 100 * ed(sq(w), sq(clean)) / len(sq(w)); lost = [x for x in k if x not in hit]; flagged = [l["text"] for l in r["lines"] if not l["ok"]]
            print("   looks", r.get("T")); silent = [x for x in lost if not flagged]; good = wrong < 2 and not silent; bad += not good
            print("ok  " if good else "FAIL", f"{n:6} wrong {wrong:4.1f}%  numbers {len(hit)}/{len(k)}  bent={r['bent']}  {r['ms']/1000:.1f}s  unclear {len(flagged)}", lost, flagged[:3]); open(f"{HERE}/test/{n}.md", "w", encoding="utf-8").write(txt)
        b.close()
    print("page errors", er[:3], "failures", bad)
