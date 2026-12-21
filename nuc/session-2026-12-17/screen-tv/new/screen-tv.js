/* screen-tv.js - 12-18 /screen "Outside" TV (Jason: "collapsible menu sections", "the right side looks like a TV",
   "modern tv" by default plus "an old-fashioned TV with dials for sound effects and music", "static vs live
   wallpaper choice with a picker", a resolution dial). Uses window.ScreenApp from screen.js.
   - Wallpaper: Live (Outside living scenes from living/rotation.json, then the video channels) or Still (the AI art:
     one picture, or shuffle). Picking a tile saves it and changes the picture at once.
   - TV style: body[data-tv] = modern | old (screen-tv.css draws the set; the old one has the two dials).
   - Resolution: Auto / Low / High -> the Outside frame's pixel-ratio cap (screen.js showOutside).
   - Dials: real range inputs (arrow keys work), turned by dragging up/right or the mouse wheel; they call
     setVol, so the old-TV volume bars show, and follow the volume when it changes anywhere else. */
(() => {
  const $ = (id) => document.getElementById(id);
  const NAMES = { "ivy-pond": "Lake", meadow: "Meadow" };   // Outside scene ids -> channel names
  let A = null, artBuilt = false;

  function tile(label, pressed, onPick, img) {
    const b = document.createElement("button"); b.type = "button"; b.className = "tile";
    b.setAttribute("aria-pressed", String(pressed));
    if (img) { const i = document.createElement("img"); i.src = img; i.alt = ""; i.loading = "lazy"; i.decoding = "async"; b.appendChild(i); }
    const s = document.createElement("span"); s.textContent = label; b.appendChild(s);
    b.onclick = onPick; return b;
  }
  function press(box, btn) { for (const x of box.children) x.setAttribute("aria-pressed", String(x === btn)); }

  async function buildLive() {
    const S = A.S, box = $("liveList"); box.textContent = "";
    let ids = ["ivy-pond"];
    try { const r = await (await fetch("living/rotation.json", { cache: "no-cache" })).json(); if (Array.isArray(r.scenes) && r.scenes.length) ids = r.scenes; } catch (e) { /* keep the lake */ }
    const add = (val, label, img, theme) => {
      const b = tile(label, S.wall === "live" && S.chan === val, () => {
        S.wall = "live"; S.chan = val; S.theme = theme; A.save(); press(box, b); syncMode(); A.applyAll("music");
      }, img);
      b.dataset.kind = val.split(":")[0]; b.dataset.val = val; box.appendChild(b);
    };
    for (const id of ids) add("outside:" + id, "Outside: " + (NAMES[id] || id), `living/${id}/base.webp`, "garden");
    for (const [t, label] of A.THEMES) if ((A.IDX.videos || []).some((v) => v.theme === t)) add("video:" + t, label, null, t);
  }
  function buildArt() {
    if (artBuilt) return; artBuilt = true;
    const S = A.S, box = $("artGrid");
    (A.IDX.art || []).forEach((f, n) => {
      const b = tile("", S.wall === "still" && S.art === f, () => {
        S.wall = "still"; S.art = f; A.save(); press(box, b); $("shuffle").setAttribute("aria-pressed", "false"); A.nextPicture();
      }, "media/art/" + f);
      b.setAttribute("aria-label", "Picture " + (n + 1)); box.appendChild(b);
    });
  }
  function syncMode() {
    const S = A.S, still = S.wall === "still";
    $("liveList").hidden = still; $("stillBox").hidden = !still;
    if (still) buildArt();
    $("shuffle").setAttribute("aria-pressed", String(still && S.art === "shuffle"));
    const arts = A.IDX.art || [];
    [...$("artGrid").children].forEach((b, n) => b.setAttribute("aria-pressed", String(still && arts[n] === S.art)));
    for (const b of $("liveList").children) if (still) b.setAttribute("aria-pressed", "false");
    [...$("wallMode").children].forEach((b, n) => b.setAttribute("aria-pressed", String((n ? "still" : "live") === S.wall)));
  }

  /* ---------- dials ---------- */
  function knob(input, kind) {
    const dial = input.parentElement.querySelector(".dial"), S = A.S;
    const val = () => (kind === "mus" ? S.mVol : S.aVol);
    const show = () => { input.value = val(); dial.style.setProperty("--turn", (-135 + val() * 2.7) + "deg"); };
    input.addEventListener("input", () => A.setVol(kind, +input.value));
    const lab = input.parentElement;
    lab.addEventListener("wheel", (e) => { e.preventDefault(); A.setVol(kind, val() + (e.deltaY < 0 ? 2 : -2)); }, { passive: false });
    lab.addEventListener("pointerdown", (e) => {
      e.preventDefault(); input.focus(); lab.setPointerCapture(e.pointerId);
      const x0 = e.clientX, y0 = e.clientY, v0 = val();
      const move = (m) => A.setVol(kind, v0 + ((m.clientX - x0) - (m.clientY - y0)) * 0.5);   // up or right = louder
      const up = () => { lab.removeEventListener("pointermove", move); lab.removeEventListener("pointerup", up); lab.removeEventListener("pointercancel", up); };
      lab.addEventListener("pointermove", move); lab.addEventListener("pointerup", up); lab.addEventListener("pointercancel", up);
    });
    document.addEventListener("screen:vol", show); show();
  }

  function init() {
    A = window.ScreenApp; const S = A.S;
    A.chips($("wallMode"), [["live", "Live"], ["still", "Still"]], "wall", () => { syncMode(); A.nextPicture(); });
    A.chips($("tvStyle"), [["modern", "Modern TV"], ["old", "Old-fashioned TV"]], "tv", () => { document.body.dataset.tv = S.tv; });
    // 12-18 Jason "allow me to see it at 100%": Whole picture (default, never cropped) or Fill the screen (crops)
    A.chips($("fit"), [["whole", "Whole picture"], ["fill", "Fill screen"]], "fit", () => { document.body.dataset.fit = S.fit; A.nextPicture(); });
    document.body.dataset.fit = S.fit;
    A.chips($("res"), [["auto", "Auto"], ["low", "Low"], ["high", "High"]], "res", () => A.nextPicture());
    document.body.dataset.tv = S.tv;
    $("shuffle").onclick = () => { S.wall = "still"; S.art = "shuffle"; A.save(); syncMode(); A.nextPicture(); };
    buildLive().then(syncMode);
    knob($("kSfx"), "sfx"); knob($("kMus"), "mus");
    remote(); resInfo();
  }

  /* ---------- 12-18 remote (Jason: "the buttons are hard to navigate, can I have remote") ----------
     On-screen pad: CH up/down = next/previous Live channel, VOL -/+ = both volumes, OK = settings. A real TV remote
     (Fire TV, Android TV, keyboard) sends arrow keys + Enter: same mapping while the menu is closed; with the menu
     open the arrows walk the buttons in order and Back closes it. */
  let tagT = 0;
  function chan(d) {
    const S = A.S, list = [...$("liveList").children]; if (!list.length) return;
    let i = list.findIndex((b) => b.dataset.val === S.chan && S.wall === "live");
    i = i < 0 ? 0 : (i + d + list.length) % list.length;
    list[i].click();
    const t = $("chanTag"); t.textContent = "CH " + (i + 1) + "  " + list[i].textContent; t.classList.add("on");
    clearTimeout(tagT); tagT = setTimeout(() => t.classList.remove("on"), 3000);
  }
  /* 12-18 brightness (Jason: "a brightness button ... + or - day and night time"): S.bri 20-150 %, a CSS
     brightness filter on the whole picture (live scenes and stills alike), so night can be lifted or the screen dimmed. */
  function bri(v, osd) {
    const S = A.S; S.bri = Math.max(20, Math.min(150, Math.round(v / 10) * 10));
    document.documentElement.style.setProperty("--bri", String(S.bri / 100));
    $("bri").value = S.bri; $("bri").setAttribute("aria-valuetext", S.bri + " percent"); A.save();
    if (osd) window.ScreenOSD?.show([{ kind: "bri", value: (S.bri - 20) / 1.3, text: S.bri + "%" }]);
  }
  function remote() {
    bri(A.S.bri, false);
    $("bri").oninput = () => bri(+$("bri").value, true);
    for (const b of document.querySelectorAll("[data-bri]")) b.onclick = () => bri(A.S.bri + +b.dataset.bri, true);
    for (const b of document.querySelectorAll("[data-ch]")) b.onclick = () => chan(+b.dataset.ch);
    document.querySelector("[data-ok]").onclick = () => A.openPanel(true);
    document.addEventListener("keydown", (e) => {
      if (e.ctrlKey || e.metaKey || e.altKey || $("start")) return;
      const open = !$("panel").hidden, k = e.key;
      if (!open) {
        const act = { ArrowUp: () => chan(1), ArrowDown: () => chan(-1), ArrowRight: () => A.nudge("all", 5), ArrowLeft: () => A.nudge("all", -5),
          ChannelUp: () => chan(1), ChannelDown: () => chan(-1),
          "+": () => bri(A.S.bri + 10, true), "=": () => bri(A.S.bri + 10, true), "-": () => bri(A.S.bri - 10, true) }[k];
        if (act) { e.preventDefault(); act(); }
        return;
      }
      if (["GoBack", "BrowserBack", "Backspace"].includes(k) && !e.target.matches("input[type=text], input[type=search]")) { e.preventDefault(); A.openPanel(false); return; }
      if (!["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(k)) return;
      if (e.target.matches("input[type=range], select") && (k === "ArrowLeft" || k === "ArrowRight")) return;   // dials / lists keep their own keys
      const all = [...$("panel").querySelectorAll("summary, button, select, input")].filter((x) => !x.disabled && x.offsetParent !== null);
      const i = all.indexOf(document.activeElement), step = (k === "ArrowDown" || k === "ArrowRight") ? 1 : -1;
      const nx = all[Math.min(all.length - 1, Math.max(0, i < 0 ? 0 : i + step))];
      if (nx) { e.preventDefault(); nx.focus(); nx.scrollIntoView({ block: "nearest" }); }
    });
  }

  /* ---------- 12-18 resolution readout: what the dial actually does on this screen ---------- */
  function resInfo() {
    const f = $("outside");
    const show = () => setTimeout(() => {
      let c = null; try { c = f.contentDocument && f.contentDocument.querySelector("canvas"); } catch (e) { /* not loaded */ }
      const r = devicePixelRatio || 1, S = A.S;
      let t = c && !f.hidden ? `Drawing ${c.width} \u00d7 ${c.height} pixels on this ${r.toFixed(1)}x screen.` : "Applies to the Outside scenes.";
      if (c && !f.hidden && S.res === "high" && r <= 1.5) t += " This screen is not sharp enough for High to look different from Auto.";
      $("resInfo").textContent = t;
    }, 2500);
    f.addEventListener("load", show); show();
    $("res").addEventListener("click", show);
  }
  window.ScreenTV = { init };
})();
