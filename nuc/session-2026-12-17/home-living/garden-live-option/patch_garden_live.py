"""12-18 Jason: Garden theme, "I don't want the stitched background, I want the new live background ... and fix the sub
menus so they are even and neatly compact". Run on the NUC from ~/nuc-homelab/web/public/wall (backups
*.before-live-1218 / home.css.before-menu-1218 made first). Edits in place (same inode).

garden.js: "Garden picture" = Pre-rendered | Live. Live mounts the Living engine (living/, the same lake as /screen's
Outside channel) as the garden picture, loaded only when chosen, mounted once (the engine allows one mount per
page); leaving Live reloads the page so the engine stops. Saved "layers" (old Stitched) now reads as Pre-rendered.
garden.css: the Live layer (cover-fit), and the three menu rows made even (one label width, one control height).
"""
def ed(fn, pairs):
    s = open(fn, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (fn, a[:70], s.count(a))
        s = s.replace(a, b)
    with open(fn, "r+", encoding="utf-8") as f:
        f.seek(0); f.write(s); f.truncate()

ed("garden.js", [
 ('''    const q = Q.get("g-mode"); if (q === "scene" || q === "layers") return q;
    let v = null; try { v = localStorage.getItem(STYLE_KEY); } catch (e) { /* private mode */ }
    return v === "layers" ? v : "scene";   // 12-17: Pre-rendered by default; Stitched is a test choice''',
  '''    const q = Q.get("g-mode"); if (q === "scene" || q === "live") return q;
    let v = null; try { v = localStorage.getItem(STYLE_KEY); } catch (e) { /* private mode */ }
    return v === "live" ? v : "scene";   // 12-18 Jason: Stitched retired, Live (the lake) instead; Pre-rendered by default'''),
 ('''      for (const [v, name] of [["scene", "Pre-rendered"], ["layers", "Stitched (test)"]]) {''',
  '''      for (const [v, name] of [["scene", "Pre-rendered"], ["live", "Live"]]) {'''),
 ('''          try { localStorage.setItem(STYLE_KEY, v); } catch (e) { /* private mode */ }
          g.built = ""; scene();''',
  '''          const was = styleNow();
          try { localStorage.setItem(STYLE_KEY, v); } catch (e) { /* private mode */ }
          if (was === "live" && v !== "live") { location.reload(); return; }   // stops the Live engine cleanly
          g.built = ""; scene();'''),
 ('''    const rootEl = document.documentElement;
    rootEl.dataset.gseason = s; rootEl.dataset.gtime = h < 6 || h >= 20 ? "night" : h >= 17 ? "evening" : "day";
''',
  '''    const rootEl = document.documentElement;
    rootEl.dataset.gseason = s; rootEl.dataset.gtime = h < 6 || h >= 20 ? "night" : h >= 17 ? "evening" : "day";
    if (styleNow() === "live") { liveScene(top, s); return; }   // 12-18: the Living lake is the garden picture
'''),
 ('''  function pool() {''',
  '''  // 12-18 Jason: "Live" garden picture = a Living Scene (living/ engine + scene packs, the lake for now; the list is
  // living/rotation.json, one per day when there are more). Real sun and the /home/wx weather drive it. Scripts load
  // on first use, in order; the engine is mounted once and its layer is moved, never rebuilt, when the page re-lays.
  const LIVE = { started: false };
  function liveScene(top, s) {
    const root = document.documentElement, full = FULL();
    root.classList.toggle("gfull", full); root.classList.remove("gsnowing");
    if (g.scene && !g.scene.classList.contains("live")) { g.scene.remove(); g.scene = null; }
    if (!g.scene) { g.scene = document.createElement("div"); g.scene.className = "gscene live"; g.scene.setAttribute("aria-hidden", "true"); }
    const box = g.scene;
    if (full) { if (box.parentNode !== document.body) document.body.prepend(box); } else if (box.parentNode !== top) top.prepend(box);
    g.built = "live";
    if (LIVE.started) return; LIVE.started = true;
    const V = "?v=20261218c";
    const css = document.createElement("link"); css.rel = "stylesheet"; css.href = "living/living.css" + V; document.head.append(css);
    const js = (f) => new Promise((ok, no) => { const sc = document.createElement("script"); sc.src = "living/" + f + V; sc.onload = ok; sc.onerror = no; document.head.append(sc); });
    ["living.js", "living-clouds.js", "living-shader.js", "living-sky.js", "living-story.js"]
      .reduce((p, f) => p.then(() => js(f)), Promise.resolve())
      .then(() => fetch("living/rotation.json", { cache: "no-cache" })).then((r) => r.json())
      .then((rot) => {
        const ids = Array.isArray(rot.scenes) && rot.scenes.length ? rot.scenes : ["ivy-pond"];
        const now = NOW(), day = Math.floor((now - new Date(now.getFullYear(), 0, 0)) / 864e5);
        const el = document.createElement("div"); el.className = "glive"; el.dataset.season = s; box.append(el);
        return window.Living.mount(el, { manifest: "living/manifest.json", scene: ids[day % ids.length], controls: null })
          .then((L) => { el.style.setProperty("--ar", String(L.scene.w / L.scene.h));
            root.style.setProperty("--gpage", `url("living/${L.scene.id}/base.webp")`); box.classList.add("on"); });
      })
      .catch(() => { /* no lake: the garden colours alone still work */ });
  }

  function pool() {'''),
])

ed("themes/garden.css", [
 ('''/* ---------- garden picture style: Pre-rendered or Stitched (Jason 12-17), next to the Theme buttons ---------- */
.gstyle { display: flex; flex-wrap: wrap; gap: .5rem; align-items: center; margin: .75rem 0 0; padding: .4rem .6rem; border: 0;
  width: fit-content; max-width: 100%; border-radius: 14px; background: color-mix(in oklab, var(--surface) 78%, transparent); }''',
  '''/* ---------- garden picture style: Pre-rendered or Live (Jason 12-17; Live replaced Stitched 12-18) ----------
   12-18 Jason "fix the sub menus so they are even and neatly compact": Theme, Garden picture and Garden place are
   three rows with the same label width, the same control height (2.75rem) and the same pill shape. */
.gstyle { display: flex; flex-wrap: wrap; gap: .5rem; align-items: center; margin: 0; padding: 0; border: 0;
  width: fit-content; max-width: 100%; }
.themes legend, .gstyle legend { width: 8.5rem; margin-right: .5rem; }
@media (max-width: 560px) { .themes legend, .gstyle legend { width: 100%; margin: 0 0 .25rem; } }

/* 12-18 Live garden picture: the Living lake fills the garden layer (cover, centred) and fades in when ready */
.gscene.live .glive { position: absolute; inset: 0; overflow: hidden; container-type: size; opacity: 0; transition: opacity 1.4s ease-out; }
.gscene.live.on .glive { opacity: 1; }
.gscene.live .glive .stage { position: absolute; left: 50%; top: 50%; translate: -50% -50%;
  width: max(100cqw, calc(100cqh * var(--ar, 1.846))); }
@media (prefers-reduced-motion: reduce) { .gscene.live .glive { transition: none; } }'''),
 ('''.gstyle-opt { display: inline-flex; align-items: center; gap: .55rem; min-height: 2.75rem; padding: .3rem .8rem .3rem .3rem; cursor: pointer;
  border: 1px solid var(--line); border-radius: 12px;''',
  '''.gstyle-opt { display: inline-flex; align-items: center; gap: .55rem; min-height: 2.75rem; padding: .3rem .9rem .3rem .3rem; cursor: pointer;
  border: 1px solid var(--line); border-radius: 999px;'''),
 ('''.gstyle-opt img { width: 5.5rem; height: auto; aspect-ratio: 12 / 5; object-fit: cover; border-radius: 8px; display: block; }''',
  '''.gstyle-opt img { width: 3.5rem; height: auto; aspect-ratio: 16 / 9; object-fit: cover; border-radius: 999px; display: block; }'''),
 ("  border-radius: 10px; padding: 8px 10px; min-height: 44px; max-width: 100%; }",
  "  border-radius: 999px; padding: 0 2.2rem 0 .9rem; min-height: 2.75rem; max-width: 100%; }"),
])
print("ok")
