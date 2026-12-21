// Abyss trimmer (2026-11-24, to-do T0999). Cuts a video or sound IN THIS BROWSER, before anything is encrypted.
// Jason: "an in-browser trimmer; if something lightweight already exists, use it; save the output to the library so
// Synology puts it on my phone, or send it."
//
// LIBRARY: Mediabunny 1.65.2 (MPL-2.0, npm 2026-11-04; static/mediabunny.js = its dist/bundles/mediabunny.min.mjs
// byte for byte, licence in static/MEDIABUNNY-LICENSE.txt, sha256 pinned in test_trim.py). Vendored, served by Abyss
// itself (CSP script-src 'self'; no CDN), loaded only when the trimmer opens (import()). Chosen over mp4box.js
// (2026-11-24): mp4box.js reads and writes MP4 only, Mediabunny reads AND writes MP4, MOV, WebM/MKV, MP3, WAV, Ogg,
// FLAC and ADTS, and its Conversion has a trim range plus a "copy only" mode (no decoder, no encoder: packets are
// copied). The whole of ffmpeg.wasm (~30 MB) was ruled out in the plan.
// HOW THE CUT WORKS: Conversion({trim: {start, end}, copy: {mode: "forced"}}) copies the encoded packets from the
// key frame at or before `start` up to `end`, into the SAME container (MP4 in -> MP4 out, MOV -> MOV, WebM -> WebM,
// sounds likewise). Nothing is re-encoded, so it is fast and lossless, and the cut can begin up to one key-frame
// interval early (the page says so and shows the real length after the cut). If a track cannot be copied, or the
// container is not one of OUT_FORMATS, or the browser cannot play the file for the preview, the page says so and the
// ORIGINAL is kept.
// OUTPUTS: "Use the cut" hands the trimmed File back to the page, which encrypts and uploads it exactly like a picked
// file (send.js / album.js). "Save to library" POSTs the trimmed clip to /api/trim/save (trim.py, admin only).
//
// API (window.AbyssTrim): canTrim(file) -> bool; edit(file, {more}) -> Promise<File | null | "rest"> (null = keep
// the original, "rest" = keep this and every later one whole); offer(list) -> Promise<File[]> (asks for each video and
// sound in turn); cut(file, start, end) -> Promise<File> (used by the dialog and by test_trim_pw.py).
"use strict";
window.AbyssTrim = (() => {
  const MIN = 0.2;                                  // shortest selection, seconds
  let mbP = null;
  const mb = () => mbP || (mbP = import("/static/mediabunny.js"));
  const canTrim = f => !!f && /^(video|audio)\//.test(f.type || "");
  const fmt = t => {
    if (!isFinite(t)) return "-";
    const m = Math.floor(t / 60), s = t - m * 60;
    return m + ":" + (s < 10 ? "0" : "") + s.toFixed(1);
  };
  // "1:05.2", "65.2", "0:01:05" -> seconds, or NaN.
  const parse = s => {
    const p = String(s).trim().split(":");
    if (!p.length || p.length > 3 || p.some(x => !/^\d+(\.\d*)?$/.test(x))) return NaN;
    return p.reduce((a, x) => a * 60 + parseFloat(x), 0);
  };

  // Input container -> the same container out, and the extension trim.py accepts for it.
  async function outFormat(MB, input, file) {
    const f = await input.getFormat();
    const ext = ((file.name || "").match(/\.([A-Za-z0-9]{2,4})$/) || [, ""])[1].toLowerCase();
    if (f === MB.MP4) return [new MB.Mp4OutputFormat({fastStart: "in-memory"}), ext === "m4a" ? "m4a" : "mp4"];
    if (f === MB.QTFF) return [new MB.MovOutputFormat({fastStart: "in-memory"}), "mov"];
    if (f === MB.WEBM) return [new MB.WebMOutputFormat(), "webm"];
    if (f === MB.MATROSKA) return [new MB.MkvOutputFormat(), "mkv"];
    if (f === MB.MP3) return [new MB.Mp3OutputFormat(), "mp3"];
    if (f === MB.WAVE) return [new MB.WavOutputFormat(), "wav"];
    if (f === MB.OGG) return [new MB.OggOutputFormat(), "ogg"];
    if (f === MB.FLAC) return [new MB.FlacOutputFormat(), "flac"];
    if (f === MB.ADTS) return [new MB.AdtsOutputFormat(), "aac"];
    return [null, ""];
  }
  class Unsupported extends Error {}

  // The cut itself. Returns a File named <stem>-trim.<ext> with the original's MIME type (same container), and
  // .trimInfo {start, length} measured from the output. Throws Unsupported with plain words when it can't.
  async function cut(file, start, end) {
    const MB = await mb();
    const input = new MB.Input({source: new MB.BlobSource(file), formats: MB.ALL_FORMATS});
    try {
      let format, ext;
      try { [format, ext] = await outFormat(MB, input, file); } catch (e) { format = null; }
      if (!format) throw new Unsupported("This kind of file can't be trimmed here (MP4, MOV, WebM and common sound files only).");
      const output = new MB.Output({format, target: new MB.BufferTarget()});
      // WAV holds raw PCM samples: Mediabunny cuts those sample-exactly by rewriting PCM to PCM (lossless, no codec),
      // which its "forced" copy mode refuses (tried 2026-11-24: "cannot_copy"). Every other format: copy only.
      // shiftTolerance: MP3 (and other formats without per-packet timestamps) must start at 0, so the first copied
      // frame is moved to 0 (a few ms; tracks stay in sync). With the default 0 an MP3 cut was refused (2026-11-24).
      const pcm = format instanceof MB.WavOutputFormat;
      const conv = await MB.Conversion.init({input, output, trim: {start, end}, copy: pcm ? {} : {mode: "forced", shiftTolerance: Infinity}, showWarnings: false});
      const lost = conv.discardedTracks.filter(d => d.reason !== "discarded_by_user" && (d.track.type === "video" || d.track.type === "audio"));
      if (!conv.isValid || lost.length) throw new Unsupported("This file's " + (lost[0] ? lost[0].track.type : "media") + " can't be cut without re-encoding here.");
      await conv.execute();
      const buf = output.target.buffer;
      if (!buf || !buf.byteLength) throw new Unsupported("The cut came out empty.");
      const stem = (file.name || "clip").replace(/\.[A-Za-z0-9]{1,5}$/, "").replace(/-trim(-\d+)?$/i, "") || "clip";
      const out = new File([buf], stem + "-trim." + ext, {type: file.type || format.mimeType});
      let length = NaN;
      try {
        const back = new MB.Input({source: new MB.BlobSource(out), formats: MB.ALL_FORMATS});
        length = await back.computeDuration(); if (back.dispose) back.dispose();
      } catch (e) { /* length shown as "-" */ }
      out.trimInfo = {start, end, length};
      return out;
    } catch (e) {
      if (e instanceof Unsupported) throw e;
      throw new Unsupported("This browser can't cut this file (" + ((e && e.message) || "unknown error").slice(0, 80) + ").");
    } finally { if (input.dispose) input.dispose(); }
  }

  // ---------- the dialog (built once; the CSP forbids inline script and style attributes, so all of it is here)
  let D = null;
  function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; }
  function btn(text, cls, label) { const b = el("button", cls || "ghost", text); b.type = "button"; if (label) b.setAttribute("aria-label", label); return b; }
  function build() {
    const dlg = el("dialog", "trim"); dlg.setAttribute("aria-labelledby", "trimTitle");
    const h = el("h2", "", "Trim"); h.id = "trimTitle";
    const name = el("p", "dim trim-name");
    const vid = el("video", "trim-vid"); vid.playsInline = true; vid.preload = "auto"; vid.muted = false; vid.id = "trimVid";
    const tl = el("div", "trim-tl"); tl.id = "trimTl";
    const sel = el("div", "trim-sel"), ph = el("div", "trim-ph");
    const hs = el("div", "trim-h trim-hs"), he = el("div", "trim-h trim-he");
    for (const [x, lab] of [[hs, "Start"], [he, "End"]]) {
      x.tabIndex = 0; x.setAttribute("role", "slider"); x.setAttribute("aria-label", lab); x.setAttribute("aria-valuemin", "0");
    }
    hs.id = "trimHs"; he.id = "trimHe";
    tl.append(sel, ph, hs, he);
    const row = (lab, id) => {
      const r = el("div", "trim-row"), l = el("label", "", lab), minus = btn("−0.1", "ghost trim-n", lab + " 0.1 s earlier"),
        inp = el("input"), plus = btn("+0.1", "ghost trim-n", lab + " 0.1 s later"), now = btn("Here", "ghost trim-n", "Set " + lab.toLowerCase() + " to the play position");
      inp.id = id; inp.type = "text"; inp.inputMode = "decimal"; inp.autocomplete = "off"; inp.spellcheck = false; l.htmlFor = id;
      r.append(l, minus, inp, plus, now); return {r, minus, inp, plus, now};
    };
    const rs = row("Start", "trimStart"), re = row("End", "trimEnd");
    const len = el("p", "trim-len"); len.id = "trimLen"; len.setAttribute("aria-live", "polite");
    const play = btn("Play the selection", "ghost trim-play"); play.id = "trimPlay"; play.setAttribute("aria-pressed", "false");
    const note = el("p", "dim", "Cut at key frames without re-encoding: quick and lossless, but it can start up to a few seconds before your start.");
    const msg = el("p", "msg"); msg.id = "trimMsg"; msg.setAttribute("aria-live", "polite");
    const acts = el("div", "trim-acts");
    const keep = btn("Keep whole"), rest = btn("Keep the rest whole"), save = btn("Save to library"), use = btn("Use the cut", "copy");
    keep.id = "trimKeep"; rest.id = "trimRest"; save.id = "trimSave"; use.id = "trimUse";
    acts.append(keep, rest, save, use);
    dlg.append(h, name, vid, tl, rs.r, re.r, len, play, note, msg, acts);
    document.body.append(dlg);
    D = {dlg, name, vid, tl, sel, ph, hs, he, rs, re, len, play, msg, keep, rest, save, use};
  }

  function edit(file, opts) {
    opts = opts || {};
    if (!D) build();
    return new Promise(resolve => {
      const S = {start: 0, end: 0, dur: NaN, loop: false, out: null, busy: false, ok: false, raf: 0};
      const url = URL.createObjectURL(file);
      const {dlg, vid} = D;
      D.name.textContent = (file.name || "clip") + " · " + (file.size / 1048576).toFixed(1) + " MB";
      D.msg.textContent = ""; D.msg.classList.remove("err");
      D.rest.classList.toggle("hidden", !opts.more);
      D.save.classList.toggle("hidden", opts.save === false);
      vid.classList.toggle("trim-audio", /^audio\//.test(file.type));
      const say = (t, err) => { D.msg.textContent = t; D.msg.classList.toggle("err", !!err); };
      const enable = () => { D.use.disabled = D.save.disabled = !S.ok || S.busy; D.keep.disabled = D.rest.disabled = S.busy;
        for (const x of [D.rs, D.re]) for (const k of ["minus", "inp", "plus", "now"]) x[k].disabled = !S.ok || S.busy;
        D.play.disabled = !S.ok; };
      const draw = () => {
        const d = S.dur || 1, a = S.start / d * 100, b = S.end / d * 100;
        D.sel.style.left = a + "%"; D.sel.style.width = (b - a) + "%";
        D.hs.style.left = a + "%"; D.he.style.left = b + "%";
        D.ph.style.left = Math.min(100, (vid.currentTime || 0) / d * 100) + "%";
        D.hs.setAttribute("aria-valuemax", String(S.dur)); D.he.setAttribute("aria-valuemax", String(S.dur));
        D.hs.setAttribute("aria-valuenow", S.start.toFixed(1)); D.he.setAttribute("aria-valuenow", S.end.toFixed(1));
        D.hs.setAttribute("aria-valuetext", fmt(S.start)); D.he.setAttribute("aria-valuetext", fmt(S.end));
        if (document.activeElement !== D.rs.inp) D.rs.inp.value = fmt(S.start);
        if (document.activeElement !== D.re.inp) D.re.inp.value = fmt(S.end);
        D.len.textContent = S.ok ? "Selection " + fmt(S.end - S.start) + " of " + fmt(S.dur) : "";
      };
      const set = (which, t) => {
        if (!S.ok || !isFinite(t)) return;
        if (which === "start") S.start = Math.max(0, Math.min(t, S.end - MIN));
        else S.end = Math.min(S.dur, Math.max(t, S.start + MIN));
        S.out = null; draw();
      };
      const unsupported = t => { S.ok = false; say(t + " The original is kept.", true); enable(); draw(); };

      // the loop preview: while on, playback stays inside [start, end]
      const tick = () => {
        if (S.loop && (vid.currentTime >= S.end || vid.currentTime < S.start - 0.05)) vid.currentTime = S.start;
        draw();
        if (!vid.paused) S.raf = requestAnimationFrame(tick);
      };
      vid.onplay = () => { cancelAnimationFrame(S.raf); S.raf = requestAnimationFrame(tick); };
      vid.onpause = draw;
      D.play.onclick = () => {
        S.loop = !S.loop; D.play.setAttribute("aria-pressed", String(S.loop));
        D.play.textContent = S.loop ? "Stop" : "Play the selection";
        if (S.loop) { vid.currentTime = S.start; vid.play().catch(() => {}); } else vid.pause();
      };
      // dragging a handle, or tapping the bar to move the play position
      const tAt = x => { const r = D.tl.getBoundingClientRect(); return Math.max(0, Math.min(1, (x - r.left) / r.width)) * S.dur; };
      const drag = (h, which) => {
        h.onpointerdown = e => { if (!S.ok || S.busy) return; e.preventDefault(); e.stopPropagation(); h.setPointerCapture(e.pointerId); h.focus(); };
        h.onpointermove = e => { if (h.hasPointerCapture(e.pointerId)) { set(which, tAt(e.clientX)); vid.currentTime = which === "start" ? S.start : S.end; } };
        h.onpointerup = e => { if (h.hasPointerCapture(e.pointerId)) h.releasePointerCapture(e.pointerId); };
        h.onkeydown = e => {
          const v = which === "start" ? S.start : S.end, st = e.shiftKey ? 1 : 0.1;
          const nv = {ArrowLeft: v - st, ArrowDown: v - st, ArrowRight: v + st, ArrowUp: v + st, Home: 0, End: S.dur}[e.key];
          if (nv === undefined) return;
          e.preventDefault(); set(which, nv); vid.currentTime = which === "start" ? S.start : S.end;
        };
      };
      drag(D.hs, "start"); drag(D.he, "end");
      D.tl.onpointerdown = e => { if (S.ok && !S.busy && (e.target === D.tl || e.target === D.sel || e.target === D.ph)) { vid.currentTime = tAt(e.clientX); draw(); } };
      for (const [x, which] of [[D.rs, "start"], [D.re, "end"]]) {
        const cur = () => which === "start" ? S.start : S.end;
        x.minus.onclick = () => { set(which, cur() - 0.1); vid.currentTime = cur(); };
        x.plus.onclick = () => { set(which, cur() + 0.1); vid.currentTime = cur(); };
        x.now.onclick = () => set(which, vid.currentTime);
        x.inp.onchange = () => { const t = parse(x.inp.value); if (isFinite(t)) { set(which, t); vid.currentTime = cur(); say(""); } else say("Type a time like 0:05.0", true); draw(); };
        x.inp.onblur = draw;
      }

      const ensureCut = async () => {
        if (S.out) return S.out;
        S.busy = true; enable(); say("Cutting on this device...");
        try { S.out = await cut(file, S.start, S.end); }
        finally { S.busy = false; enable(); }
        const i = S.out.trimInfo;
        say("Cut: " + fmt(i.length) + " long, " + (S.out.size / 1048576).toFixed(1) + " MB.");
        return S.out;
      };
      const close = val => {
        S.loop = false; cancelAnimationFrame(S.raf); vid.pause(); vid.removeAttribute("src"); vid.load(); URL.revokeObjectURL(url);
        D.play.textContent = "Play the selection"; D.play.setAttribute("aria-pressed", "false");
        dlg.onclose = null; if (dlg.open) dlg.close(); resolve(val);
      };
      D.keep.onclick = () => close(null);
      D.rest.onclick = () => close("rest");
      dlg.oncancel = e => { e.preventDefault(); if (!S.busy) close(null); };
      D.use.onclick = async () => {
        try { close(await ensureCut()); } catch (e) { unsupported(e.message); }
      };
      D.save.onclick = async () => {
        let out;
        try { out = await ensureCut(); } catch (e) { return unsupported(e.message); }
        S.busy = true; enable(); say("Saving to the library...");
        try {
          const ext = out.name.split(".").pop();
          const r = await fetch("/api/trim/save", {method: "POST", body: out, headers: {"Content-Type": "application/octet-stream",
            "X-Abyss-Name": encodeURIComponent(file.name || "clip"), "X-Abyss-Ext": ext}});
          let j = {}; try { j = await r.json(); } catch (e) { /* plain words below */ }
          if (r.status === 201) say("Saved to " + j.saved + ". Synology Photos shows it once the library syncs. You can still send it.");
          else say(j.error || "Not saved.", true);
        } catch (e) { say("The connection dropped. Not saved.", true); }
        finally { S.busy = false; enable(); }
      };

      // load: the container check (Mediabunny) and the preview (this browser's player) must both work
      S.ok = false; enable(); say("Opening...");
      vid.onerror = () => unsupported("This browser can't play this file, so it can't be trimmed here.");
      vid.onloadedmetadata = async () => {
        if (!isFinite(vid.duration) || vid.duration <= MIN) return unsupported("This file has no length this browser can read.");
        try {
          const MB = await mb();
          const input = new MB.Input({source: new MB.BlobSource(file), formats: MB.ALL_FORMATS});
          const [f] = await outFormat(MB, input, file).catch(() => [null]); if (input.dispose) input.dispose();
          if (!f) return unsupported("This kind of file can't be trimmed here (MP4, MOV, WebM and common sound files only).");
        } catch (e) { return unsupported("The trimmer couldn't load."); }
        S.dur = vid.duration; S.start = 0; S.end = S.dur; S.ok = true; say(""); enable(); draw();
      };
      vid.src = url;
      dlg.showModal();
      draw();
    });
  }

  // For pages that lock files as soon as they are added (/album): ask about each video and sound in turn.
  async function offer(list) {
    const out = [], todo = list.filter(canTrim).length;
    let seen = 0, skip = false;
    for (const f of list) {
      if (skip || !canTrim(f)) { out.push(f); continue; }
      seen++;
      const r = await edit(f, {more: seen < todo});
      if (r === "rest") { skip = true; out.push(f); }
      else out.push(r || f);
    }
    return out;
  }

  return {canTrim, edit, offer, cut, fmt, parse};
})();
