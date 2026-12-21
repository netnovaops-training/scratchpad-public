"""time_song.py - how long a song takes to start (Jason 12-17: "why is music have so much latency").
Signs in with house sign-in, opens Navidrome, reads its Subsonic login from the page (variables only). Times first
byte and first 512 KB for 5 random songs (a) through music.example.com (Cloudflare -> NUC -> Pi), from this PC,
and (b) straight NUC -> Pi (the Pi only accepts the NUC), by running a small timer on the NUC with the login on
stdin. 12-18 lesson: an exception once printed the request URL with the token; every error is now reduced to its
type name and no URL is ever printed."""
import sys, json, time, subprocess, urllib.request, urllib.parse
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(); pg = ctx.new_page(); sign_in(pg)
    pg.goto("https://music.example.com/app/", wait_until="load"); pg.wait_for_timeout(5000)
    ls = pg.evaluate("({u: localStorage.getItem('username'), t: localStorage.getItem('subsonic-token'), s: localStorage.getItem('subsonic-salt')})")
    cookie = "; ".join(f"{c['name']}={c['value']}" for c in ctx.cookies("https://music.example.com"))
    b.close()
if not ls.get("t"): sys.exit("no Navidrome login found in the page")
q = {"u": ls["u"], "t": ls["t"], "s": ls["s"], "v": "1.16.1", "c": "latency-test", "f": "json"}

def timed(url, params, cookie_hdr=None, n=524288):
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params), headers=dict({"User-Agent": "Mozilla/5.0 latency-test"}, **({"Cookie": cookie_hdr} if cookie_hdr else {})))
    try:
        t0 = time.perf_counter(); r = urllib.request.urlopen(req, timeout=60)
        first = r.read(1); fb = time.perf_counter() - t0; rest = r.read(n - 1)
        return {"fb": fb, "tot": time.perf_counter() - t0, "body": first + rest}
    except Exception as e:
        return {"err": type(e).__name__ + " " + str(getattr(e, "code", ""))}

PUB = "https://music.example.com/rest/"
lst = timed(PUB + "getRandomSongs", dict(q, size=5), cookie, 10**7)
if "err" in lst: sys.exit("song list failed: " + lst["err"])
_r = json.loads(lst["body"])["subsonic-response"]
if "randomSongs" not in _r: sys.exit("song list refused: " + str(sorted(_r.keys())) + " " + str(_r.get("status")) + " " + str(_r.get("error", {}).get("code")) + " " + str(_r.get("error", {}).get("message", ""))[:80])
songs = _r["randomSongs"]["song"]

REMOTE = r'''
import sys, json, time, urllib.request, urllib.parse
d = json.load(sys.stdin); q = d["q"]
for sid in d["ids"]:
    try:
        t0 = time.perf_counter(); r = urllib.request.urlopen("http://100.64.0.11:4533/rest/stream?" + urllib.parse.urlencode(dict(q, id=sid)), timeout=60)
        r.read(1); fb = time.perf_counter() - t0; r.read(524287); print(json.dumps({"fb": fb, "tot": time.perf_counter() - t0}))
    except Exception as e:
        print(json.dumps({"err": type(e).__name__}))
'''
subprocess.run(["ssh", "server@100.64.0.10", "cat > /tmp/time_direct.py"], input=REMOTE, text=True, check=True)
direct = subprocess.run(["ssh", "server@100.64.0.10", "python3 /tmp/time_direct.py; /bin/rm -f /tmp/time_direct.py"], input=json.dumps({"q": q, "ids": [s["id"] for s in songs]}),
                        capture_output=True, text=True, timeout=600).stdout.splitlines()
for s, dl in zip(songs, direct):
    a, d = timed(PUB + "stream", dict(q, id=s["id"]), cookie), json.loads(dl)
    fmt = lambda x: x.get("err") or f"first byte {x['fb']:.2f}s, 512 KB {x['tot']:.2f}s"
    print(f"{s.get('suffix', '?'):4} {s.get('bitRate', '?'):>4}k | Cloudflare: {fmt(a)} | NUC->Pi direct: {fmt(d)}")
