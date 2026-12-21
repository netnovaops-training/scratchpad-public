/* living-notes.js - 12-19 Jason: "wording to note when events are happening at the bottom like the eclipse or weather
   or the train ... things that occur at longer intervals" (not birds or wind). White, "like a movie subtle intro that
   fades in and out", on relax and /home, for every rare event and any new one.
   Living.note(text, key, gapMs) shows one caption at the bottom of the scene; any part or add-on can call it once per
   event (key = which event, gap = how long before that event may caption again; default 30 min). Captions queue, never
   overlap. This part also watches the shared sky once a second: eclipses, rainbow, first lightning of a storm,
   meteor-shower night, weather changes from the live feed (skipped where the old-TV weather notice #osd exists), first
   snow of the winter. Relax's train (screen.js, outer page) calls Living.note in the frame. Opacity fade only, no movement, so nothing changes under reduced motion. */
Living.part("notes", LV => {
  const st = LV.stage; if (!st || st.querySelector(".lnote")) return;
  const el = document.createElement("div"); el.className = "lnote";
  el.setAttribute("role", "status"); el.setAttribute("aria-live", "polite");
  st.appendChild(el);
  const q = [], seen = new Map(); let busy = false;
  function show() {
    if (busy || !q.length) return; busy = true;
    el.textContent = q.shift(); place(); el.classList.add("on");
    setTimeout(() => { el.classList.remove("on"); setTimeout(() => { busy = false; show(); }, 3000); }, 7000);   // 2.4 s in, ~4.6 s held, 2.4 s out
  }
  // /home crops the bottom of the stage inside its hero: sit 7 % above the bottom you can actually see
  function place() {
    const r = st.getBoundingClientRect(); let bot = r.bottom;
    for (let a = st.parentElement; a && a !== document.body; a = a.parentElement)
      if (getComputedStyle(a).overflow !== "visible") bot = Math.min(bot, a.getBoundingClientRect().bottom);
    el.style.bottom = Math.round(r.bottom - bot + .07 * (bot - r.top)) + "px";
  }
  const note = (text, key, gap) => {
    const now = Date.now(), k = key || text;
    if (seen.has(k) && now - seen.get(k) < (gap == null ? 30 * 60e3 : gap)) return;
    seen.set(k, now); if (q.length < 3 && !q.includes(text)) { q.push(text); show(); }
  };
  window.Living.note = note;

  // weather changes that arrive from the live feed (sky.setWeather -> LV.set); a button press is the viewer's own choice
  // relax runs the scene in an iframe; its old-TV weather notice (#osd) is on the outer page
  const osd = () => { try { return !!(document.getElementById("osd") || (top !== self && top.document.getElementById("osd"))); } catch (e) { return false; } };
  const WX = { rain: "Rain moving in", snow: "Snow falling", sun: "Skies clearing", partly: "Clouds breaking up",
    cloudy: "Clouds rolling in", wind: "The wind picking up", breeze: "A light breeze", calm: "The air going still" };
  const set0 = LV.set; let wxWas = null;
  LV.set = (k, v, ...r) => {
    if (k === "weather") {
      if (wxWas !== null && v !== wxWas && WX[v]) {
        let first = false;
        if (v === "snow") { const d = new Date(), w = d.getMonth() >= 6 ? d.getFullYear() : d.getFullYear() - 1;   // winter = Jul-Jun
          try { first = localStorage.getItem("living-first-snow") !== String(w); if (first) localStorage.setItem("living-first-snow", String(w)); } catch (e) { /* private window */ } }
        if (first) note("First snow of the winter", "snow1", 0);
        else if (!osd()) note(WX[v], "wx", 10 * 60e3);
      }
      wxWas = v;
    }
    return set0(k, v, ...r);
  };

  let lun = 0, sol = 0, bow = 0, flashT = 0;
  setInterval(() => {
    const s = window.gardenSky; if (!s || document.hidden) return;
    const l = s.lunar || 0, so = s.solar || 0, b = s.bow || 0, now = Date.now();
    if (l > .02 && lun <= .02) note("A lunar eclipse begins", "lun0", 20 * 60e3);
    if (l > .99 && lun <= .99) note("Total lunar eclipse", "lun1", 20 * 60e3);
    if (so > .02 && sol <= .02) note("A solar eclipse begins", "sol0", 20 * 60e3);
    if (so > .99 && sol <= .99) note("Total solar eclipse", "sol1", 20 * 60e3);
    if (b > .25 && bow <= .25) note("A rainbow", "bow", 60 * 60e3);
    lun = l; sol = so; bow = b;
    if ((LV.flash || 0) > .4) { if (now - flashT > 30 * 60e3) note("A thunderstorm", "storm", 30 * 60e3); flashT = now; }
    const h = new Date().getHours();
    if (st._shower && (h >= 20 || h < 5)) note("Meteor shower tonight: the " + st._shower, "shower", 8 * 3600e3);
  }, 1000);
});
