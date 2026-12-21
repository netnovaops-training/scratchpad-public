/* screen-cast.js - 12-18 Jason: "Cast" for the public relax screensaver, own Google Cast receiver (App 66DA2DBC,
   registered on Jason's account; receiver URL https://relax.example.com/cast/ = this same app, Caddy strips
   /cast). Two roles, one file:
   - Receiver (page opened by a Chromecast at /cast/): no menus or remote, starts by itself (no tap on a TV),
     takes the sender's settings (station group, volumes, mutes, scene, brightness, audio only and - only if the
     visitor turned it on - their location for weather) over the custom channel below. A device with no screen
     (speaker) plays audio only.
   - Sender (anyone's Chrome page): a Cast button (Google's google-cast-launcher) on the remote and in Settings,
     hidden when no Cast device is on the network. While casting, this page goes quiet and sends every change.
   Also wires the "Audio only" switch (S.audioOnly: radio + sounds, no picture) for the page itself. */
(() => {
  "use strict";
  const APP = "66DA2DBC", NS = "urn:x-cast:com.example.relax";
  const KEYS = ["group", "mVol", "aVol", "mMute", "aMute", "amb", "chan", "bri", "mode", "season", "time", "wx", "audioOnly", "loc", "fit"];
  const $ = (id) => document.getElementById(id);
  const RX = /^\/cast(\/|$)/.test(location.pathname);
  // 12-18 audit: was a 200 ms poll with no end (ran forever if index.json failed); now screen.js's "screen:ready" event
  const ready = (fn) => { const A = window.ScreenApp; if (A && A.IDX) fn(A); else document.addEventListener("screen:ready", () => fn(window.ScreenApp), { once: true }); };
  const load = (src) => { const s = document.createElement("script"); s.src = src; document.head.append(s); };

  ready((A) => {   // "Audio only" switch, both roles
    const b = $("audOnly"); if (!b) return;
    b.checked = !!A.S.audioOnly;
    b.onchange = () => { A.S.audioOnly = b.checked; A.save(); A.nextPicture(); };
  });

  if (RX) {
    document.body.classList.add("cast"); document.body.dataset.tv = "modern";
    ready((A) => {
      A.S.res = "auto"; if (A.S.wall === "still") A.S.wall = "live";
      $("start")?.click();                              // a TV has nobody to tap Start; Cast devices may play sound unasked
      const go = () => {
        const ctx = cast.framework.CastReceiverContext.getInstance(), o = new cast.framework.CastReceiverOptions();
        o.customNamespaces = { [NS]: cast.framework.system.MessageType.JSON };
        o.disableIdleTimeout = true;                    // no media element plays, so without this the receiver closes
        o.skipPlayersLoad = true;                       // no video player libraries needed
        ctx.addCustomMessageListener(NS, async (e) => {
          const d = e.data || {}, S = A.S, before = JSON.stringify(S.loc), grp = S.group;
          for (const k of KEYS) if (k in d) S[k] = d[k];
          A.save();
          if (JSON.stringify(S.loc) !== before) await A.refreshWeather();
          A.setVol("mus", S.mVol); A.setVol("sfx", S.aVol);
          document.documentElement.style.setProperty("--bri", String((S.bri || 100) / 100)); document.body.dataset.fit = S.fit;
          A.applyAll(S.group !== grp ? "music" : undefined);
        });
        ctx.start(o);
        try {   // a speaker (no screen): sound only
          const cap = ctx.getDeviceCapabilities();
          if (cap && cap[cast.framework.system.DeviceCapabilities.DISPLAY_SUPPORTED] === false) { A.S.audioOnly = true; A.nextPicture(); }
        } catch (e) { /* older firmware: keep the picture */ }
      };
      window.cast && window.cast.framework ? go() : (load("https://www.gstatic.com/cast/sdk/libs/caf_receiver/v3/cast_receiver_framework.js"),
        (function wait() { window.cast && window.cast.framework ? go() : setTimeout(wait, 100); })());
    });
    return;
  }

  // ---- sender ----
  // 12-18 Jason: "put the cast button on the relax page". Was Google's launcher, hidden until Chrome found a Cast
  // device, so it never showed without one. Now our own button is always there: in Chrome it opens the device
  // picker (requestSession; Chrome itself says "no devices found"); elsewhere it explains what casting needs.
  const boxes = []; let cc = null;
  const NOTE = "Casting needs Chrome (computer or Android) and a Chromecast or Google TV on the same Wi-Fi.";
  function icon() {
    const n = "http://www.w3.org/2000/svg", svg = document.createElementNS(n, "svg");
    svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("aria-hidden", "true");
    const p = document.createElementNS(n, "path");
    p.setAttribute("d", "M1 18v3h3a3 3 0 0 0-3-3zm0-4v2a5 5 0 0 1 5 5h2a7 7 0 0 0-7-7zm0-4v2a9 9 0 0 1 9 9h2A11 11 0 0 0 1 10zm20-7H3a2 2 0 0 0-2 2v3h2V5h18v14h-7v2h7a2 2 0 0 0 2-2V5a2 2 0 0 0-2-2z");
    p.setAttribute("fill", "currentColor"); svg.appendChild(p); return svg;
  }
  function button(where) {
    if (!where) return;
    const b = document.createElement("button"); b.type = "button"; b.className = "castBtn";
    b.title = "Cast to a TV or speaker"; b.setAttribute("aria-label", "Cast to a TV or speaker");
    const note = document.createElement("span"); note.className = "castNote"; note.setAttribute("role", "status");
    b.append(icon(), document.createTextNode("Cast"));
    b.addEventListener("click", (e) => {
      e.stopPropagation();
      if (cc) { cc.requestSession().catch(() => {}); return; }
      note.textContent = NOTE; clearTimeout(note.t); note.t = setTimeout(() => { note.textContent = ""; }, 7000);
    });
    where.append(b, note); boxes.push(b);
  }
  ready(() => { button(document.querySelector("#remote .r-mute")); button(document.querySelector("#panel .row.end")); });
  window.__onGCastApiAvailable = (ok) => {
    if (!ok) return;
    ready((A) => {
      cc = cast.framework.CastContext.getInstance();
      cc.setOptions({ receiverApplicationId: APP, autoJoinPolicy: chrome.cast.AutoJoinPolicy.ORIGIN_SCOPED });
      const send = () => { const s = cc.getCurrentSession(); if (!s) return;
        const d = {}; for (const k of KEYS) d[k] = A.S[k]; s.sendMessage(NS, d).catch(() => {}); };
      let t = 0; const later = () => { clearTimeout(t); t = setTimeout(send, 400); };
      for (const ev of ["click", "change", "input", "screen:vol"]) document.addEventListener(ev, later);
      cc.addEventListener(cast.framework.CastContextEventType.SESSION_STATE_CHANGED, (e) => {
        const S = cast.framework.SessionState, on = e.sessionState === S.SESSION_STARTED || e.sessionState === S.SESSION_RESUMED;
        boxes.forEach((b) => b.classList.toggle("on", on));
        if (on) { A.quiet(true); setTimeout(send, 800); }   // the TV plays it now; this page stays silent
        else if (e.sessionState === S.SESSION_ENDED) A.quiet(false);
      });
    });
  };
  load("https://www.gstatic.com/cv/js/sender/v1/cast_sender.js?loadCastFramework=1");
})();
