"""12-18 demo video of the live lake for Jason's sister (she does not sign in): summer, daytime first (the busiest),
then breeze, wind, rain, sun again, a slow sunset into night. Signs in as Jason (pass-cli env), opens
/screen/living.html full screen, fakes the clock (Date shifted to 2027-07-10 in Las Vegas time; the sky follows it)
and records the tab with the page's own MediaRecorder (tab capture auto-accepted), 1920x1080 at 20 Mbps.
Run: pass-cli run --env-file .../crawl.refs -- python demo.py OUTDIR"""
import os, sys, base64, time
from playwright.sync_api import sync_playwright
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in

OUT = sys.argv[1]
SHIFT = """(() => { const R = Date, real = R.now(); const T0 = Date.UTC(2027, 6, 10, 20, 0, 0);  // 13:00 in Vegas (UTC-7)
  window.__off = T0 - real; window.__rate = 1;
  const now = () => real + window.__off + (R.now() - real) * window.__rate;
  class D extends R { constructor(...a) { a.length ? super(...a) : super(now()); } static now() { return now(); } }
  window.Date = D; })();"""
REC = """async () => {
  const s = await navigator.mediaDevices.getDisplayMedia({ video: { width: 1920, height: 1080, frameRate: 30 }, audio: false,
    preferCurrentTab: true, selfBrowserSurface: "include" });
  const t = ["video/mp4;codecs=avc1.640033", "video/mp4", "video/webm;codecs=vp9"].find(x => MediaRecorder.isTypeSupported(x));
  window.__chunks = []; window.__type = t;
  window.__rec = new MediaRecorder(s, { mimeType: t, videoBitsPerSecond: 20e6 });
  window.__rec.ondataavailable = e => window.__chunks.push(e.data); window.__rec.start(1000); return t; }"""
STOP = """() => new Promise(ok => { window.__rec.onstop = async () => { const b = new Blob(window.__chunks);
  const r = new FileReader(); r.onload = () => ok(r.result.split(",")[1]); r.readAsDataURL(b); }; window.__rec.stop(); })"""

with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--auto-accept-this-tab-capture", "--auto-select-desktop-capture-source=lake",
                                 "--use-fake-ui-for-media-stream", "--enable-gpu"])
    ctx = b.new_context(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
    pg = ctx.new_page()
    if not sign_in(pg): sys.exit("sign-in failed")
    pg.add_init_script(SHIFT)
    pg.goto("https://gallery.example.com/screen/living.html?scene=ivy-pond&fit=fill")
    pg.wait_for_timeout(6000)
    print("type", pg.evaluate(REC))
    def go(js, secs): 
        if js: pg.evaluate(js)
        pg.wait_for_timeout(int(secs * 1000))
    S = lambda k, v: f"window.gardenSet && window.gardenSet('{k}','{v}')"
    go(S("season", "summer") + ";" + S("weather", "sun"), 22)     # calm summer day: ducks, frogs, bugs
    go("window.gardenMoment && window.gardenMoment('turtle')", 10)
    go(S("weather", "breeze"), 10)
    go(S("weather", "wind"), 8)
    go(S("weather", "rain"), 14)
    go(S("weather", "sun"), 8)
    go("window.__off += 4*3600e3", 6)                               # 17:00
    go("window.__off += 2.5*3600e3", 12)                            # 19:30 sunset
    go("window.__off += 1.5*3600e3", 14)                            # 21:00 dusk, fireflies
    go("window.__off += 2*3600e3", 14)                              # 23:00 night, moon
    data = pg.evaluate(STOP); t = pg.evaluate("window.__type")
    ext = "mp4" if "mp4" in t else "webm"
    p = os.path.join(OUT, f"lake-demo-raw.{ext}"); open(p, "wb").write(base64.b64decode(data))
    print("saved", p, os.path.getsize(p) // 1048576, "MB")
    b.close()
