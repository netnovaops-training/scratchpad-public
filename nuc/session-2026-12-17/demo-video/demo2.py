"""12-18 two-minute demo of the /screen TV for Jason's sister (she cannot sign in, so she gets a video):
spring morning -> summer day (ducks, turtle, breeze, rain) -> autumn sunset -> winter nights (moon phases) ->
Christmas Eve snow + "Merry Christmas". Music, animal sounds and the TV remote/volume/brightness on screen.
Headed Chrome (tab capture with sound needs a real window), clock faked per season (Date shift in every frame,
the sky and moon follow it), recorded by the page's MediaRecorder at 1920x1080, 16 Mbps. Winter is only allowed
because the page URL has demo=1 (living.js; normal viewers never get winter without real snow).
Run: pass-cli run --env-file .../crawl.refs -- python demo2.py OUTDIR"""
import os, sys, base64
from playwright.sync_api import sync_playwright
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in

OUT = sys.argv[1]
SHIFT = """(() => { const R = Date, real = R.now(); window.__off = 0;
  const now = () => R.now() + window.__off;
  class D extends R { constructor(...a) { a.length ? super(...a) : super(now()); } static now() { return now(); } }
  window.Date = D; window.__setClock = (ms) => { window.__off = ms - R.now(); }; })();"""
REC = """async () => {
  const s = await navigator.mediaDevices.getDisplayMedia({ video: { width: 1920, height: 1080, frameRate: 30 }, audio: true,
    preferCurrentTab: true, selfBrowserSurface: "include" });
  const t = ["video/mp4;codecs=avc1.640033,mp4a.40.2", "video/mp4", "video/webm;codecs=vp9,opus"].find(x => MediaRecorder.isTypeSupported(x));
  window.__chunks = []; window.__type = t;
  window.__rec = new MediaRecorder(s, { mimeType: t, videoBitsPerSecond: 16e6, audioBitsPerSecond: 192000 });
  window.__rec.ondataavailable = e => window.__chunks.push(e.data); window.__rec.start(1000);
  return t + " audio tracks " + s.getAudioTracks().length; }"""
STOP = """() => new Promise(ok => { window.__rec.onstop = () => { const r = new FileReader();
  r.onload = () => ok(r.result.split(",")[1]); r.readAsDataURL(new Blob(window.__chunks)); }; window.__rec.stop(); })"""
VEIL = """(on) => { let v = document.getElementById("demoVeil"); if (!v) { v = document.createElement("div"); v.id = "demoVeil";
  Object.assign(v.style, { position: "fixed", inset: "0", background: "#000", opacity: "0", transition: "opacity 1.2s ease",
  zIndex: "9999", pointerEvents: "none" }); document.body.appendChild(v); } v.style.opacity = on ? "1" : "0"; }"""
CARD = """(t) => { let c = document.getElementById("demoCard"); if (!c) { c = document.createElement("div"); c.id = "demoCard";
  Object.assign(c.style, { position: "fixed", left: "0", right: "0", top: "34%", textAlign: "center", zIndex: "9998",
  color: "#fff7e0", font: "600 92px Georgia, serif", textShadow: "0 0 24px rgba(255,200,120,.75), 0 4px 18px rgba(0,0,0,.8)",
  opacity: "0", transition: "opacity 2.5s ease", pointerEvents: "none" }); document.body.appendChild(c); }
  c.textContent = t; requestAnimationFrame(() => { c.style.opacity = t ? "1" : "0"; }); }"""
LABEL = """(t) => { let c = document.getElementById("demoLabel"); if (!c) { c = document.createElement("div"); c.id = "demoLabel";
  Object.assign(c.style, { position: "fixed", left: "48px", top: "40px", zIndex: "9997", color: "#fff", font: "500 34px system-ui, sans-serif",
  textShadow: "0 2px 10px rgba(0,0,0,.85)", opacity: "0", transition: "opacity 1s ease", pointerEvents: "none" }); document.body.appendChild(c); }
  c.textContent = t; c.style.opacity = t ? "1" : "0"; }"""

def utc(y, mo, d, h, mi=0):   # Las Vegas local time -> epoch ms (PDT -7 in summer, PST -8 otherwise; close enough)
    import calendar
    off = 7 if 3 < mo < 11 else 8
    return (calendar.timegm((y, mo, d, h + off, mi, 0)) * 1000)

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=False, args=["--auto-accept-this-tab-capture", "--autoplay-policy=no-user-gesture-required",
                                                  "--window-size=1940,1200", "--window-position=0,0"])
    ctx = b.new_context(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
    pg = ctx.new_page()
    if not sign_in(pg): sys.exit("sign-in failed")
    pg.add_init_script(SHIFT)
    pg.add_init_script("try { localStorage.setItem('screen.v1', JSON.stringify({ wall: 'live', chan: 'outside:ivy-pond', tv: 'modern', fit: 'fill', res: 'high', mVol: 40, aVol: 80, amb: true, bri: 100, loc: null })); } catch (e) {}")
    def clock(ms):
        for f in pg.frames:
            try: f.evaluate(f"window.__setClock && window.__setClock({ms})")
            except Exception: pass
    def lake():
        return next((f for f in pg.frames if "living.html" in f.url), None)
    def gset(k, v):
        f = lake()
        if f: f.evaluate(f"window.gardenSet && window.gardenSet('{k}', '{v}')")
    def season(name, ms, wx="sun", tod="day"):
        pg.evaluate(VEIL, True); pg.wait_for_timeout(1300)
        clock(ms); gset("season", name); gset("weather", wx); gset("time", tod)
        pg.wait_for_timeout(1500); pg.evaluate(VEIL, False)
    w = pg.wait_for_timeout
    pg.goto("https://gallery.example.com/screen/?demo=1")
    w(1500); clock(utc(2027, 4, 18, 7, 40))
    pg.click("#start"); w(5000); gset("season", "spring"); gset("weather", "sun"); gset("time", "morning")
    pg.evaluate("document.getElementById('corner').style.display = 'none'"); w(2500)
    print("rec", pg.evaluate(REC))
    # 0:00 spring morning
    pg.evaluate(LABEL, "Spring morning"); w(7000); pg.evaluate(LABEL, "")
    pg.mouse.move(1700, 900); w(600); pg.click("[data-vol='all:5']"); w(700); pg.click("[data-vol='all:5']"); w(3500)
    pg.click("[data-bri='10']"); w(3000); pg.click("[data-bri='-10']"); w(4500)
    # 0:25 summer day
    season("summer", utc(2027, 7, 10, 11, 30)); pg.evaluate(LABEL, "Summer afternoon"); w(6000); pg.evaluate(LABEL, "")
    f = lake(); f and f.evaluate("window.gardenMoment && window.gardenMoment('turtle')"); w(7000)
    gset("weather", "breeze"); pg.evaluate(LABEL, "A breeze"); w(5000); gset("weather", "wind"); pg.evaluate(LABEL, "Wind"); w(5000)
    gset("weather", "rain"); pg.evaluate(LABEL, "Summer rain"); w(8000); pg.evaluate(LABEL, "")
    # 0:55 autumn sunset into dusk
    season("autumn", utc(2027, 10, 14, 17, 50), "partly", "evening"); pg.evaluate(LABEL, "Autumn sunset"); w(6000); pg.evaluate(LABEL, "")
    pg.mouse.move(1700, 900); pg.click("[data-mute='sfx']"); w(3000); pg.click("[data-mute='sfx']"); w(3000)
    clock(utc(2027, 10, 14, 19, 30)); gset("weather", "cloudy"); gset("time", "night"); pg.evaluate(LABEL, "Cloudy autumn night"); w(8000); pg.evaluate(LABEL, "")
    # 1:20 winter nights: moon phases a week apart
    season("winter", utc(2027, 12, 3, 22, 0), "sun", "night"); pg.evaluate(LABEL, "Winter nights, the moon through December"); w(6000)
    for d in (10, 17):
        clock(utc(2027, 12, d, 22, 0)); w(5500)
    pg.evaluate(LABEL, "")
    # 1:42 Christmas Eve, snow
    season("winter", utc(2027, 12, 24, 22, 30), "snow", "night"); pg.evaluate(LABEL, "Christmas Eve snow"); w(4000); pg.evaluate(LABEL, ""); w(4000)
    pg.evaluate(CARD, "Merry Christmas"); w(12000)
    pg.evaluate(VEIL, True); w(2000)
    data = pg.evaluate(STOP); t = pg.evaluate("window.__type")
    p = os.path.join(OUT, "lake-demo-raw." + ("mp4" if "mp4" in t else "webm")); open(p, "wb").write(base64.b64decode(data))
    print("saved", p, os.path.getsize(p) // 1048576, "MB")
    b.close()
