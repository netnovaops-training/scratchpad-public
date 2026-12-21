/* screen-sleep.js - sleep timer + lock-screen controls for /screen and relax (2026-12-20 afk).
   Sleep timer (Settings > Sound and music): Off, 30 min, 1 hour, 2 hours. It counts from Start (or from the pick,
   if sound is already on), fades the music and sounds out over the last minute, then stops them; the picture keeps
   going. The choice is saved, the countdown is not (each Start begins a fresh one). Picking a time again, or Off,
   brings the sound back. Lock screen (Media Session): the station name, Play / Pause and Next station, so a phone
   listener can change station or stop without unlocking. Uses only window.ScreenApp (screen.js) and the page's
   own buttons; nothing here runs before Start. */
(() => {
  const $ = (id) => document.getElementById(id), FADE = 60e3;
  const OPTS = [[0, "Off"], [30, "30 min"], [60, "1 hour"], [120, "2 hours"]];
  let started = false, endAt = 0, timer = 0, fadeT = 0, slept = false;
  const A = () => window.ScreenApp, radio = $("radio");
  const clock = (t) => new Date(t).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  function info(text) { const p = $("sleepInfo"); if (p) p.textContent = text; }
  function idle() { info("Fades the music and sounds out, then stops them. The picture keeps going."); }
  function arm() {
    clearTimeout(timer); clearInterval(fadeT);
    const S = A().S, min = +S.sleep || 0;
    if (slept) { slept = false; A().quiet(false); A().restoreVol(); if ("mediaSession" in navigator) navigator.mediaSession.playbackState = "playing"; }
    if (!min) { endAt = 0; return idle(); }
    if (!started) return info(`Sound stops ${OPTS.find((o) => o[0] === min)[1]} after you tap Start.`);
    endAt = Date.now() + min * 60e3;
    info(`Sound stops at ${clock(endAt)}.`);
    timer = setTimeout(fadeOut, Math.max(0, endAt - Date.now() - FADE));
  }
  function fadeOut() {   // music: radio.volume down to 0; sounds: the mixer's master gain ramps down; then both stop
    const v0 = radio.volume, t0 = Date.now(), au = A().audio();
    if (au.master && au.ctx) { const g = au.master.gain; g.setValueAtTime(g.value, au.ctx.currentTime); g.linearRampToValueAtTime(0, au.ctx.currentTime + FADE / 1000); }
    fadeT = setInterval(() => {
      const k = Math.max(0, 1 - (Date.now() - t0) / FADE); radio.volume = v0 * k;
      if (k > 0) return;
      clearInterval(fadeT); slept = true; A().quiet(true); A().restoreVol();   // stopped; volumes back for next time
      if ("mediaSession" in navigator) navigator.mediaSession.playbackState = "paused";
      info(`Sound stopped at ${clock(Date.now())} (sleep timer). Pick a time or Off to bring it back.`);
      window.ScreenOSD?.show([{ kind: "wx", label: "SLEEP", value: 0, text: "sound off" }]);
    }, 250);
  }
  function lockScreen() {
    if (!("mediaSession" in navigator)) return;
    const ms = navigator.mediaSession, name = ($("station")?.textContent || "").replace(/^Playing /, "");
    ms.metadata = new MediaMetadata({ title: name || "Relax", artist: "Relax", album: "Outside",
      artwork: [{ src: new URL("living/ivy-pond/base.webp", location.href).href, sizes: "1536x832", type: "image/webp" }] });
    ms.playbackState = "playing";
  }
  function handlers() {
    if (!("mediaSession" in navigator)) return;
    const ms = navigator.mediaSession, set = (a, f) => { try { ms.setActionHandler(a, f); } catch (e) { /* action not supported here */ } };
    set("play", () => { if (slept) { A().S.sleep = 0; A().save(); build(); arm(); } else A().quiet(false); ms.playbackState = "playing"; });
    set("pause", () => { A().quiet(true); ms.playbackState = "paused"; });
    set("nexttrack", () => $("nextSt")?.click());
  }
  function build() { const el = $("sleep"); A().S.sleep = +A().S.sleep || 0; if (el) A().chips(el, OPTS, "sleep", arm); }
  if (A() && A().IDX) { build(); arm(); } else document.addEventListener("screen:ready", () => { build(); arm(); });
  $("start")?.addEventListener("click", () => { started = true; handlers(); arm(); });
  radio.addEventListener("playing", lockScreen);
})();
