"""12-20 Jason: the beta check boxes "need to be checked and unchecked so that i can add the features later and check
them later to check their own individual performance".

- ?off=a,b (beta URL) switches named features off; window.Living.off is the shared set. Hooks:
  living.js   captions (notes part not started), meteors (no shower boost), dragonfly-depth (flat size)
  living-sky  ravens, sun-cover, moon (no eclipses), reflect-sky, mirror-live, jet, catpaws (uniform PAWK)
  hang add-on fruit-storm (no ripeness colours, no storm drops)
  Add-ons (hang, lanterns, plants) are switched by leaving them out of ?add= as before.
- beta-perf.js (loads first): wraps requestAnimationFrame and adds up the script time each frame takes, so a
  feature's cost shows even when the screen is capped at 60 fps.
- beta-mount.js posts fps, slow frames (p95 ms) and script work per frame (median + p95 ms).
- Checklist: every line a real switch, all on by default (= live); "Measure each" times all-on vs all-on minus one
  feature, per feature, with that feature's rare event forced on (jet, eclipse, rainbow, meteors, storm drops).

Usage on the NUC: python3 patch_switches.py <ivy-beta dir>   (edits in place, r+ / truncate)
"""
import re, sys, pathlib

B = pathlib.Path(sys.argv[1]); A = B / "app"; LV = A / "living"


def patch(p, pairs):
    with open(p, "r+", encoding="utf-8") as f:
        s = f.read()
        for old, new in pairs:
            if new in s:
                continue
            assert s.count(old) == 1, (p.name, old[:70], s.count(old))
            s = s.replace(old, new)
        f.seek(0); f.write(s); f.truncate()
    print("patched", p)


def write(p, text):
    p.write_text(text, encoding="utf-8"); print("wrote", p)


OFFJS = 'const OFF = (window.Living && window.Living.off) || new Set();   // 12-20 beta switches (?off=)\n'

patch(LV / "living.js", [
    ("  const parts = {}, started = new Set();\n",
     "  const parts = {}, started = new Set();\n"
     "  // 12-20 beta switches: ?off=a,b turns named features off (parts read Living.off); captions = the notes part\n"
     "  const OFF = new Set((new URLSearchParams(location.search).get(\"off\") || \"\").split(\",\").filter(Boolean)), PART_OFF = { notes: \"captions\" };\n"),
    ("    if (!L || started.has(n)) return; started.add(n);",
     "    if (!L || started.has(n) || OFF.has(PART_OFF[n])) return; started.add(n);"),
    ("  window.Living = { part(n, fn) { parts[n] = fn; run(n); }, mount, get ctx() { return L; } };",
     "  window.Living = { part(n, fn) { parts[n] = fn; run(n); }, mount, get ctx() { return L; }, off: OFF };"),
    ("    const shower = (() => { if (/[?&]meteors=shower\\b/.test(location.search)) return SHOWERS[6];",
     "    const shower = (() => { if (OFF.has(\"meteors\")) return null; if (/[?&]meteors=shower\\b/.test(location.search)) return SHOWERS[6];"),
    ("const WT = sc.water_top ?? .26, depthS = gy =>",
     "const WT = sc.water_top ?? .26, depthS = OFF.has(\"dragonfly-depth\") ? () => 1 : gy =>"),
])

patch(LV / "living-sky.js", [
    ('Living.part("sky", LV => {\n', 'Living.part("sky", LV => {\n  ' + OFFJS),
    ("    let kind = Math.random();\n    if (kind >= .35 && flocks.some(f => f.raven))",
     "    let kind = OFF.has(\"ravens\") ? Math.random() * .35 : Math.random();\n    if (kind >= .35 && flocks.some(f => f.raven))"),
    ("  function sunCover(tr, L, H) {\n", "  function sunCover(tr, L, H) {\n    if (OFF.has(\"sun-cover\")) { sky.sunCover = 0; return 0; }\n"),
    ("  function eclipse(kind, L) {\n    let k = 0;\n", "  function eclipse(kind, L) {\n    let k = 0;\n    if (OFF.has(\"moon\")) return { k: 0, dir: 1 };\n"),
    ("const MIRROR = !/[?&]mirror=0\\b/.test(location.search),", "const MIRROR = !/[?&]mirror=0\\b/.test(location.search) && !OFF.has(\"mirror-live\"),"),
    ("    if (!calm && L.STORM < .5 && sky.rain < .6) { nextJet -= dt;", "    if (!calm && !OFF.has(\"jet\") && L.STORM < .5 && sky.rain < .6) { nextJet -= dt;"),
    ('"RB", "LUN", "MIR", "JET"])', '"RB", "LUN", "MIR", "JET", "PAWK"])'),
    ("gl.uniform4fv(U.RB, sky.bowG || [0, 0, 0, 1]); gl.uniform1f(U.LUN, sky.lunar || 0);",
     "gl.uniform4fv(U.RB, !OFF.has(\"reflect-sky\") && sky.bowG || [0, 0, 0, 1]); gl.uniform1f(U.LUN, OFF.has(\"reflect-sky\") ? 0 : sky.lunar || 0); gl.uniform1f(U.PAWK, OFF.has(\"catpaws\") ? 0 : 1);"),
])

patch(LV / "living-shader.js", [
    ("uniform vec4 MIR;", "uniform vec4 MIR;uniform float PAWK;   // 12-20 PAWK: cat's paws + swell on (1) / off (0, beta switch)\n"),
    (" return smoothstep(.62-.2*WIND,.78-.18*WIND,fbm(q*vec2(1.,.6)))*(.1+.9*WIND);}",
     " return smoothstep(.62-.2*WIND,.78-.18*WIND,fbm(q*vec2(1.,.6)))*(.1+.9*WIND)*PAWK;}"),
    ("c*=1.+wa*(1.-pd2)*(.018+.02*WIND)*sin(", "c*=1.+wa*(1.-pd2)*(.018+.02*WIND)*PAWK*sin("),
])

patch(A / "addons" / "hang" / "addon.js", [
    ('        if (im._kind === "fruit") ripen(im);\n',
     '        if (im._kind === "fruit" && !(window.Living.off || new Set()).has("fruit-storm")) ripen(im);   // 12-20 beta switch\n'),
    ("    storm(stage, box);\n", "    if (!(window.Living.off || new Set()).has(\"fruit-storm\")) storm(stage, box);\n"),
])

write(A / "beta-perf.js", '''/* beta-perf.js - 12-20 loads before the engine on the beta app: wraps requestAnimationFrame and adds up the script
   time each frame takes (window.__betaWork.frames, ms per frame, last 3000), so a feature's cost shows even when the
   screen is capped at 60 fps. Beta only. */
(() => {
  "use strict";
  const raf = window.requestAnimationFrame.bind(window), W = window.__betaWork = { frames: [], cur: 0, ts: null };
  window.requestAnimationFrame = cb => raf(ts => {
    if (ts !== W.ts) { if (W.ts !== null) { W.frames.push(W.cur); if (W.frames.length > 3000) W.frames.shift(); } W.cur = 0; W.ts = ts; }
    const t0 = performance.now(); try { cb(ts); } finally { W.cur += performance.now() - t0; }
  });
})();
''')

patch(A / "beta-mount.js", [
    ("      setTimeout(() => { const t = []; let last = performance.now(); const end = last + 6000;",
     "      setTimeout(() => { const t = []; let last = performance.now(); const end = last + 6000; const BW = window.__betaWork; if (BW) BW.frames.length = 0;"),
    ("            parent.postMessage({ beta: \"perf\", add: add.join(\",\") || \"none\", fps: +fps.toFixed(1), p95: +p95.toFixed(1) }, location.origin); } })(last); }, 4000);",
     "            const w = BW ? BW.frames.slice().sort((a, b) => a - b) : [], wq = r => w.length ? +w[Math.floor(w.length * r)].toFixed(2) : null;\n"
     "            parent.postMessage({ beta: \"perf\", add: add.join(\",\") || \"none\", off: q.get(\"off\") || \"\", fps: +fps.toFixed(1), p95: +p95.toFixed(1), work: wq(.5), workP95: wq(.95) }, location.origin); } })(last); }, 4000);"),
    ("s.src = `addons/${n}/addon.js?v=20261219d12`;", "s.src = `addons/${n}/addon.js?v=20261220d13`;"),
])

patch(A / "beta.html", [
    ('<script src="living/living.js?v=20261219d11" defer></script>',
     '<script src="beta-perf.js?v=20261220d1" defer></script>\n<script src="living/living.js?v=20261220d12" defer></script>'),
])
h = (A / "beta.html").read_text(encoding="utf-8")
h = re.sub(r"living-shader\.js\?v=\w+", "living-shader.js?v=20261220d18", h)
h = re.sub(r"living-sky\.js\?v=\w+", "living-sky.js?v=20261220d21", h)
h = re.sub(r"beta-mount\.js\?v=\w+", "beta-mount.js?v=20261220d20", h)
with open(A / "beta.html", "r+", encoding="utf-8") as f:
    f.write(h); f.truncate()

# ---- the checklist page ----
ADDONS = {"hang", "lanterns", "plants"}
KEYS = [("Ravens", "ravens"), ("hanging fruit, nuts", "hang"), ("Floating lanterns", "lanterns"), ("Garden plants", "plants"),
        ("Sun behind the trees", "sun-cover"), ("Meteor-shower", "meteors"), ("Real moon picture", "moon"), ("Captions for rare", "captions"),
        ("Hanging fruit ripeness", "fruit-storm"), ("Pond mirrors more", "reflect-sky"), ("Live pond mirror", "mirror-live"),
        ("A jet about every", "jet"), ("Wind on the water", "catpaws"), ("Frog cluster removed", "no-frogs")]
p = B / "index.html"; s = p.read_text(encoding="utf-8")
i, j = s.index('<fieldset id="adds">'), s.index("</fieldset>", s.index('<fieldset id="adds">'))
body = s[i:j]
labels = re.findall(r"  <label>.*?</label>\n", body, re.S)
out = []
for lab in labels:
    key = next((v for k, v in KEYS if k in lab), None)
    if key is None:
        out.append(lab); continue
    text = re.sub(r"^  <label><input[^>]*>\s*", "", lab)
    if key == "no-frogs":
        out.append(f'  <label><input type="checkbox" checked disabled> {text.replace("</label>", " (removed for good, no switch)</label>", 1)}'); continue
    out.append(f'  <label><input type="checkbox" name="{"add" if key in ADDONS else "feat"}" value="{key}" checked> {text}')
if "dragonfly-depth" not in body:
    out.append('  <label><input type="checkbox" name="feat" value="dragonfly-depth" checked> Dragonflies with depth: each one flies over a spot on the water at some height, '
               'small and slow over the far side, bigger close up, its reflection under that spot (Time: Day, Calm) <span class="tag">beta</span></label>\n')
legend = body[:body.index("\n") + 1]
s = s[:i] + legend + "".join(out) + s[j:]
s = s.replace('<p class="lede">The live scene plus add-ons. Each add-on stands alone: switch it on to look, switch it off and it is gone.</p>',
              '<p class="lede">Everything starts switched on, the same as live. Switch a line off to see the scene without it. '
              'Measure each times the scene with everything on, then with each line off in turn, and shows what each one costs.</p>')
s = s.replace('<p><button type="button" id="measure">Measure speed</button> <span id="perf" role="status"></span></p>',
              '<p><button type="button" id="measure">Measure this set</button> <button type="button" id="each">Measure each</button> <span id="perf" role="status"></span></p>\n'
              '<table id="costs" hidden><caption>Cost of each line (script work per frame; GPU time not included)</caption>'
              '<thead><tr><th scope="col">Line</th><th scope="col">On</th><th scope="col">Off</th><th scope="col">Costs</th></tr></thead><tbody></tbody></table>')
s = re.sub(r"beta\.js\?v=\w+", "beta.js?v=20261220d7", s)
with open(p, "r+", encoding="utf-8") as f:
    f.write(s); f.truncate()
print("checklist", len(out), "lines")

write(B / "beta.js", '''/* beta.js - 12-19 approval page, 12-20 switches. Builds the scene URL from the switches: add-ons go in ?add=, every
   other line that is switched off goes in ?off= (the engine skips it). "Measure this set" shows speed for the current
   switches; "Measure each" times all-on vs all-on minus one line, for every line, with that line's rare event forced
   on so it is really on screen (jet, eclipse, rainbow, meteors, storm drops). Script work = ms of JavaScript per frame
   (beta-perf.js); fps is capped by the screen, so work is the number that shows a feature's own cost. */
(() => {
  "use strict";
  const f = document.getElementById("app"), out = document.getElementById("perf"), btn = document.getElementById("measure"), each = document.getElementById("each");
  const table = document.getElementById("costs"), tbody = table.querySelector("tbody");
  const boxes = () => [...document.querySelectorAll("input[name=add], input[name=feat]")];
  const DEMO = { lanterns: { time: "night" }, "sun-cover": { time: "evening" }, meteors: { time: "night", meteors: "shower" },
    moon: { time: "night", eclipse: "lunar" }, captions: { time: "night", eclipse: "lunar" }, "fruit-storm": { fruit: "1", fall: "1", wx: "wind" },
    "reflect-sky": { time: "day", bow: "1" }, jet: { time: "night", plane: "1" }, catpaws: { wx: "wind" }, "dragonfly-depth": { time: "day", wx: "clear" } };
  const url = (onSet, extra = {}) => {
    const add = boxes().filter(b => b.name === "add" && onSet.has(b.value)).map(b => b.value);
    const off = boxes().filter(b => b.name === "feat" && !onSet.has(b.value)).map(b => b.value);
    const qs = new URLSearchParams({ add: add.join(","), off: off.join(","), time: document.getElementById("time").value, wx: document.getElementById("wx").value, ...extra });
    return "app/beta.html?" + qs.toString();
  };
  const current = () => new Set(boxes().filter(b => b.checked).map(b => b.value)), all = () => new Set(boxes().map(b => b.value));
  let waiting = null;
  const show = () => { f.src = url(current()); };
  document.querySelectorAll("input, select").forEach(e => e.addEventListener("change", show));
  addEventListener("message", e => { if (e.origin !== location.origin || !e.data || e.data.beta !== "perf" || !waiting) return; const w = waiting; waiting = null; w(e.data); });
  const run = src => new Promise(ok => { waiting = ok; f.src = src; });
  const fmt = r => `${r.fps} fps, slow frames ${r.p95} ms, script ${r.work} ms per frame`;
  const name = v => { const b = boxes().find(x => x.value === v); return b ? b.parentElement.textContent.replace(/\\s+/g, " ").trim().split(/[:.(]/)[0].slice(0, 60) : v; };
  const busy = on => { btn.disabled = each.disabled = on; };
  btn.addEventListener("click", async () => {
    busy(true); out.textContent = "Measuring this set (about 10 s)…";
    const r = await run(url(current())); busy(false); out.textContent = "This set: " + fmt(r) + ".";
  });
  each.addEventListener("click", async () => {
    busy(true); tbody.textContent = ""; table.hidden = false;
    const list = boxes().map(b => b.value);
    for (const [i, v] of list.entries()) {
      out.textContent = `Measuring ${i + 1} of ${list.length}: ${name(v)} (about 20 s each)…`;
      const demo = DEMO[v] || {}, on = await run(url(all(), demo)), offSet = all(); offSet.delete(v);
      const off = await run(url(offSet, demo));
      const tr = document.createElement("tr"), cost = (on.work - off.work).toFixed(2);
      for (const t of [name(v), `${on.work} ms (${on.fps} fps)`, `${off.work} ms (${off.fps} fps)`, `${cost} ms`]) { const td = document.createElement("td"); td.textContent = t; tr.append(td); }
      tbody.append(tr);
    }
    busy(false); out.textContent = "Done. Costs = script time with the line on minus with it off (small differences are noise)."; show();
  });
  show();
})();
''')
