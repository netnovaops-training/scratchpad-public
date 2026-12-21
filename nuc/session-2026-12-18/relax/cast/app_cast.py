"""12-18 relax Cast + Audio only: edits the /screen app in place on the NUC (backups by the caller); idempotent."""
import pathlib
A = pathlib.Path("/mnt/vault/media/screensaver/app")
def sub(t, a, b):
    assert t.count(a) == 1, a[:70]; return t.replace(a, b)
f = A / "screen.js"; t = f.read_text()
if "audioOnly" not in t:
    t = sub(t, "    clearTimeout(picTimer); clearTimeout(artTimer);\n",
        "    clearTimeout(picTimer); clearTimeout(artTimer);\n"
        "    if (S.audioOnly) {   // 12-18 Jason \"audio only\": radio + sounds, no picture (also a Cast speaker)\n"
        "      outsideOff(); vids.forEach((x) => { x.classList.remove(\"on\"); x.pause(); }); arts.forEach((a) => a.classList.remove(\"on\"));\n"
        "      $(\"wx\").className = \"fx\"; $(\"now\").textContent = \"Audio only\"; return; }\n")
    t = sub(t, "  window.ScreenApp = { S, save, chips, THEMES, themeAvailable, get IDX() { return IDX; }, nextPicture, applyAll, setVol, nudge, openPanel };",
        "  // 12-18 screen-cast.js: refreshWeather (a Cast TV gets the sender's location), quiet (this page goes silent while casting)\n"
        "  const quiet = (on) => { if (ctx) (on ? ctx.suspend() : ctx.resume()).catch(() => {}); if (on) radio.pause(); else if (radio.src) radio.play().catch(() => {}); };\n"
        "  window.ScreenApp = { S, save, chips, THEMES, themeAvailable, get IDX() { return IDX; }, nextPicture, applyAll, setVol, nudge, openPanel, refreshWeather, quiet };")
    f.write_text(t)
f = A / "index.html"; t = f.read_text()
if "audOnly" not in t:
    t = sub(t, '      <label class="check"><input id="amb" type="checkbox"> Weather and background sounds</label>\n',
        '      <label class="check"><input id="amb" type="checkbox"> Weather and background sounds</label>\n'
        '      <label class="check"><input id="audOnly" type="checkbox"> Audio only (no picture)</label>\n')
    t = sub(t, '<script src="screen-tv.js?v=20261218w8" defer></script>\n',
        '<script src="screen-tv.js?v=20261218w8" defer></script>\n<script src="screen-cast.js?v=20261218w8" defer></script>\n')
    t = t.replace("20261218w8", "20261218w9")
    f.write_text(t)
f = A / "screen-tv.css"; t = f.read_text()
if "body.cast" not in t:
    t += ("\n/* 12-18 Cast: on the TV (relax /cast/) no menu, remote or Start; on senders a Cast button, hidden with no device */\n"
          "body.cast #remote, body.cast #menuBtn, body.cast #start, body.cast #panel, body.cast #chanTag { display: none !important; }\n"
          ".castBtn { display: inline-flex; align-items: center; justify-content: center; min-width: 44px; min-height: 44px; }\n"
          ".castBtn[hidden] { display: none; }\n"
          ".castBtn google-cast-launcher { display: block; width: 26px; height: 26px; cursor: pointer; --disconnected-color: currentColor; --connected-color: #9fd27a; }\n")
    f.write_text(t)
print("ok")
