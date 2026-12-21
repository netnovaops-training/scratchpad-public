# 12-09 Jason (in Vegas): "give me a locate me and remember me". The last located place is kept in this browser
# (localStorage, rounded ~11 km, never sent anywhere but /wx) and used until "Locate me" again or "Forget".
import pathlib, shutil
p = pathlib.Path.home() / "nuc-homelab/web/public/wall/home.js"
s = p.read_text()

def sub(old, new):
    global s
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new)

sub('''  const wx = { home: null, data: null, at: 0, busy: false, ask: false, askable: false };''',
'''  const wx = { home: null, data: null, at: 0, busy: false, ask: false, askable: false, saved: false };
  const WX_KEY = "home-wx-at";   // 12-09 "remember me": the last located place, this browser only
  function wxSaved() { try { const v = localStorage.getItem(WX_KEY); return /^-?[\d.]+,-?[\d.]+$/.test(v || "") ? v : null; } catch (e) { return null; } }
  function wxSave(at) { try { at ? localStorage.setItem(WX_KEY, at) : localStorage.removeItem(WX_KEY); } catch (e) { /* private window */ } }''')
sub('''    if (wx.data) return [{ ...dayFrom(wx.home, wx.data), askable: wx.askable }];''',
    '''    if (wx.data) return [{ ...dayFrom(wx.home, wx.data), askable: wx.askable, saved: wx.saved }];''')
sub('''      const perm = await wxPerm();
      const at = tapped || perm === "granted" ? await wxWhere() : null;''',
'''      const perm = await wxPerm();
      let at = tapped || perm === "granted" ? await wxWhere() : null;
      if (at) wxSave(at);
      wx.saved = !at && !!wxSaved();
      at = at || wxSaved();''')
sub('''        wx.askable = !at && perm !== "denied" && !!navigator.geolocation;''',
    '''        wx.askable = perm !== "denied" && !!navigator.geolocation;''')
sub('''      if (c.ask || c.askable) {   // 12-09: the browser's location prompt only ever follows this tap
        const b = el("button", c.ask ? "btn" : "linkish", c.ask ? "Use my location" : "Use my exact location");
        b.type = "button";
        b.addEventListener("click", () => { b.disabled = true; wxRefresh(true, true); });
        card.append(b);
      }''', '''      if (c.ask || c.askable || c.saved) {   // 12-09: the browser's location prompt only ever follows a tap
        const row = el("p", "line");
        if (c.saved) row.append("Using your saved location. ");
        if (c.ask || c.askable) {
          const b = el("button", c.ask ? "btn" : "linkish", "Locate me"); b.type = "button";
          b.addEventListener("click", () => { b.disabled = true; wxRefresh(true, true); });
          row.append(b);
        }
        if (c.saved) {
          const f = el("button", "linkish", "Forget"); f.type = "button";
          f.addEventListener("click", () => { wxSave(null); wx.data = null; wxRefresh(true); });
          row.append(" ", f);
        }
        card.append(row);
      }''')
shutil.copy2(p, str(p) + ".bak-wxremember-20261209")
p.write_text(s)
print("patched")
