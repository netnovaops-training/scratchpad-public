# 12-09 Jason: "Don't just show Clifton park I don't live there anymore". Answers: phone location only; no fixed town
# (no phone location -> the IP guess; an address that says nothing -> no weather, never a home town).
import pathlib, shutil
H = pathlib.Path.home()
F = {"cal": H / "learning-src/home_cal.py", "v2": H / "learning-src/home_v2.py",
     "js": H / "nuc-homelab/web/public/wall/home.js", "space": H / "nuc-homelab/web/public/wall/scenes/space/home.js",
     "test": H / "learning-src/test_home_cal.py"}
src = {k: p.read_text() for k, p in F.items()}

def sub(k, old, new):
    assert src[k].count(old) == 1, (k, old[:70])
    src[k] = src[k].replace(old, new)

# ---- home_cal.py: /wx?at=LAT,LON from the phone; no home fallback -------------------------------------------
sub("cal", "non-global addresses get the home weather.",
    "non-global addresses used to get the home weather (Clifton Park).\n"
    "12-09 (Jason: \"I don't live there anymore\"): no home town. GET /wx?at=LAT,LON (the phone's location, rounded by the\n"
    "page to 1 decimal, about 11 km) wins; else the address's city; else {\"none\": true} and the page offers the button.\n"
    "The coordinates are used for that one forecast and dropped like the address (the cache key is the rounded pair).")
sub("cal", '''def wx_for(ip):
    """Weather for the city of ip (home when the address says nothing). ip is not kept past the lookup."""
    import home_geo   # local imports: the calendar part keeps working if either file is missing
    import home_v2
    place = home_geo.city(ip)
    ip = None
    if place is None:
        lat, lon, tz, name = home_v2.home_place()
        key, us, home = "home", True, True
    else:
        lat, lon, tz = place["lat"], place["lon"], "auto"
        name = (place.get("city") or place.get("region") or place.get("country") or "Your area").split(" (")[0]
        if place.get("region") and place.get("country") == "US":
            name = f"{name}, {place['region']}"
        elif place.get("country") and place.get("country") != "US":
            name = f"{name}, {place['country']}"
        key, us, home = f"{lat:.2f},{lon:.2f}", place.get("country") in FAHRENHEIT, False
''', '''AT_RE = re.compile(r"^-?\\d{1,2}(\\.\\d{1,4})?,-?\\d{1,3}(\\.\\d{1,4})?$")


def parse_at(raw):
    """'LAT,LON' from the page -> (lat, lon) rounded to 1 decimal (about 11 km), or None when absent; Refuse when bad."""
    if raw is None:
        return None
    if not AT_RE.match(raw):
        raise Refuse(400, "Bad location.")
    lat, lon = (round(float(x), 1) for x in raw.split(","))
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise Refuse(400, "Bad location.")
    return lat, lon


def _label(place):
    """'City, NY' in the US, 'City, GB' elsewhere (from a home_geo record)."""
    name = (place.get("city") or place.get("region") or place.get("country") or "Your area").split(" (")[0]
    if place.get("region") and place.get("country") == "US":
        return f"{name}, {place['region']}"
    if place.get("country") and place.get("country") != "US":
        return f"{name}, {place['country']}"
    return name


def _km(a, b):
    """Rough distance in km between two (lat, lon) pairs (equirectangular; fine for 'is it the same area')."""
    import math
    x = math.radians(b[1] - a[1]) * math.cos(math.radians((a[0] + b[0]) / 2))
    return 6371 * math.hypot(x, math.radians(b[0] - a[0]))


def wx_for(ip, at=None):
    """Weather at the phone's location (at), else the city of ip; {"none": True} when neither says anything.
    12-09: no home town any more (WAS: LAN / Tailscale / CGNAT got Clifton Park). ip and at are not kept."""
    import home_geo   # local imports: the calendar part keeps working if either file is missing
    import home_v2
    place = home_geo.city(ip)
    ip = None
    if at:
        lat, lon, tz = at[0], at[1], "auto"
        near = place and _km((place["lat"], place["lon"]), at) < 50   # name it after the address's city only if close
        name = _label(place) if near else "Near you"
        us = place.get("country") in FAHRENHEIT if near else True
        key, home = f"{lat:.1f},{lon:.1f}", False
    elif place is None:
        return {"none": True}
    else:
        lat, lon, tz = place["lat"], place["lon"], "auto"
        name = _label(place)
        key, us, home = f"{lat:.2f},{lon:.2f}", place.get("country") in FAHRENHEIT, False
''')
sub("cal", '''        if self.path != "/wx":
            return self.reply(405, {"error": "Use POST."})''', '''        u = urllib.parse.urlsplit(self.path)
        if u.path != "/wx":
            return self.reply(405, {"error": "Use POST."})''')
sub("cal", '''            self.reply(200, wx_for(self.headers.get("X-Home-IP") or ""))''',
    '''            at = parse_at(urllib.parse.parse_qs(u.query).get("at", [None])[0])
            self.reply(200, wx_for(self.headers.get("X-Home-IP") or "", at))''')

# ---- home_v2.py: the generated day card no longer carries the home town's weather --------------------------
sub("v2", '''    wx = cached("weather", 900, weather)
''', '''    wx = None   # 12-09 Jason: "I don't live there anymore": no home-town weather; the page asks /wx (phone, then IP)
''')

# ---- home.js: phone location first, then the IP guess, then a button --------------------------------------
sub("js", '''  const wx = { home: null, data: null, at: 0, busy: false };''',
'''  // 12-09 Jason: "Don't just show Clifton Park, I don't live there anymore": no home town. The phone's location
  // (rounded to 1 decimal, about 11 km) when the browser allows it, else the address's city, else a button.
  const wx = { home: null, data: null, at: 0, busy: false, ask: false, askable: false };
  async function wxPerm() {
    try { return (await navigator.permissions.query({ name: "geolocation" })).state; } catch (e) { return "prompt"; }
  }
  function wxWhere() {   // only call when allowed or after a tap: the browser shows its own prompt
    return new Promise((ok) => {
      if (!navigator.geolocation) return ok(null);
      navigator.geolocation.getCurrentPosition(
        (p) => ok(`${p.coords.latitude.toFixed(1)},${p.coords.longitude.toFixed(1)}`), () => ok(null),
        { enableHighAccuracy: false, maximumAge: 30 * 60000, timeout: 10000 });
    });
  }''')
sub("js", '''  function wxList() {   // 12-09 Jason: "the weather needs to be in your IP address too": home, plus where you are
    if (!wx.home) return [];
    if (!wx.data) return [wx.home];
    const here = dayFrom(wx.home, wx.data);
    if (here.home || !wx.data.place || wx.data.place === wx.home.title) return [here];   // at home: one card
    return [{ ...wx.home, home: true, id: "day-home" }, { ...here, id: "day-here" }];
  }
  async function wxRefresh(force) {
    if (!wx.home || wx.busy || paused || document.hidden || (!force && Date.now() - wx.at < WX_EVERY)) return;
    wx.busy = true; wx.at = Date.now();
    try {
      const r = await fetch("wx", { cache: "no-store", credentials: "same-origin", headers: { "X-Home": "1" } });
      if (r.ok) {
        const d = await r.json();
        if (d && typeof d.temp === "number") { wx.data = d; cards($("bento"), wxList()); rocks.all(); }
      }
    } catch (e) { /* keep the home weather from me.json */ }
    wx.busy = false;
  }''', '''  function wxList() {   // 12-09: one card, where you are (WAS home + where you are; home was Clifton Park)
    if (!wx.home) return [];
    if (wx.data) return [{ ...dayFrom(wx.home, wx.data), askable: wx.askable }];
    return [{ ...wx.home, title: "Weather", home: false, status: "unknown", now: null, hours: [], items: [],
              ask: wx.ask, wait: !wx.ask }];
  }
  async function wxRefresh(force, tapped) {
    if (!wx.home || wx.busy || paused || document.hidden || (!force && Date.now() - wx.at < WX_EVERY)) return;
    wx.busy = true; wx.at = Date.now();
    try {
      const perm = await wxPerm();
      const at = tapped || perm === "granted" ? await wxWhere() : null;
      const r = await fetch(at ? `wx?at=${encodeURIComponent(at)}` : "wx",
                            { cache: "no-store", credentials: "same-origin", headers: { "X-Home": "1" } });
      if (r.ok) {
        const d = await r.json();
        wx.askable = !at && perm !== "denied" && !!navigator.geolocation;
        if (d && typeof d.temp === "number") { wx.data = d; wx.ask = false; }
        else if (d && d.none) { wx.data = null; wx.ask = true; }
        cards($("bento"), wxList()); rocks.all();
      }
    } catch (e) { /* keep what is shown */ }
    wx.busy = false;
  }''')
sub("js", '''      } else {
        card.append(el("p", "line", "The forecast is not available right now."));
      }''', '''      } else if (c.wait) {
        card.append(el("p", "line", "Finding the weather where you are…"));
      } else if (c.ask) {
        card.append(el("p", "line", "Allow location to see the weather where you are."));
      } else {
        card.append(el("p", "line", "The forecast is not available right now."));
      }
      if (c.ask || c.askable) {   // 12-09: the browser's location prompt only ever follows this tap
        const b = el("button", c.ask ? "btn" : "linkish", c.ask ? "Use my location" : "Use my exact location");
        b.type = "button";
        b.addEventListener("click", () => { b.disabled = true; wxRefresh(true, true); });
        card.append(b);
      }''')

# ---- space scene: no "Today in Today" when the day card has no weather -------------------------------------
sub("space", '''    head.textContent = d ? `Today in ${d.title}` : "Today";''',
    '''    head.textContent = d?.now ? `Today in ${d.title}` : "Today";   // 12-09: the day card may carry no weather now''')

# ---- tests ---------------------------------------------------------------------------------------------------
sub("test", '''    def get(self, ip, headers=None):''', '''    def get(self, ip, headers=None, query=""):''')
sub("test", '''        c.request("GET", "/wx", headers=h)''', '''        c.request("GET", "/wx" + query, headers=h)''')
sub("test", '''    def test_private_tailscale_cgnat_get_home(self):
        for ip in ("192.168.1.100", "100.64.0.13", "100.64.0.14", "127.0.0.1", ""):
            st, d, _ = self.get(ip)
            self.assertEqual((st, d["place"], d["home"], d["unit"]), (200, "Clifton Park", True, "F"), ip)
        self.assertEqual(len(self.calls), 1)                      # one home entry in the cache
''', '''    def test_private_tailscale_cgnat_get_none(self):
        # 12-09: no home town any more (WAS: these got Clifton Park); the page then offers "Use my location"
        for ip in ("192.168.1.100", "100.64.0.13", "100.64.0.14", "127.0.0.1", ""):
            st, d, raw = self.get(ip)
            self.assertEqual((st, d), (200, {"none": True}), ip)
            self.assertNotIn("Clifton", raw)
        self.assertEqual(self.calls, [])

    def test_phone_location_wins_and_is_rounded(self):
        st, d, raw = self.get("192.168.1.100", query="?at=43.0812,-73.7845")
        self.assertEqual((st, d["place"], d["home"], d["unit"]), (200, "Near you", False, "F"))
        self.assertEqual(self.calls[0][:3], (43.1, -73.8, "auto"))
        self.assertNotIn("43.08", raw)
        st, d, _ = self.get("81.2.69.142", query="?at=51.55,-0.12")      # near the address's city: named after it
        self.assertEqual((d["place"], d["unit"]), ("London, GB", "C"))

    def test_bad_location_refused(self):
        for q in ("?at=91,0", "?at=abc", "?at=1,2,3", "?at=12.345678,1"):
            self.assertEqual(self.get("8.8.8.8", query=q)[0], 400, q)
''')

for k, p in F.items():
    shutil.copy2(p, str(p) + ".bak-wxhere-20261209")
    p.write_text(src[k])
print("patched", len(F))
