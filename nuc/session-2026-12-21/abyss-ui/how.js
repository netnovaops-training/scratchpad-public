// how.js - the "How" choice on Abyss /new and the Sent list on /sent (2026-12-21, P1-UI-abyss-novashare-simplify-memory-send).
// Loads AFTER send.js and reuses its engine (classic scripts share one global scope: files, linkType, addFiles,
// drawFiles, drawType, ready, say, zipFiles, setEndDays, loadNotes, loadShares). Jason 12-21: sharing = pick a file,
// tap Share, copy the link. Three ways, one choice:
//   direct  Encrypted direct share, NOT saved: abyss-direct (RAM only, 128 MB per account, gone after 1 download or 1 h).
//           Any file. Several files are zipped here first (zip.js), so the link is still one download.
//   view    Disappearing view: look only, no download. 1 view = the classic one-time item (/api/items); more views =
//           a shareable link with max_views and download:false (share.py / album.py, same date).
//   album   The existing "Add to an album" handoff (send.js #toAlbum).
// /sent shows only the lists: direct shares waiting (GET /api/dsend), shareable links (loadShares) and one-time links
// (loadNotes). The older named items keep their page (/shares), linked from the bottom of Sent.
"use strict";
(() => {
  const DIRECT_MAX = 128 * 1048576, MAX_VIEWS = 10;   // Jason 12-21: 128 MB per account
  const SENT = location.pathname === "/sent";
  const HOWS = [
    ["direct", "Direct", "Encrypted, not saved. They download it once, within 1 hour. Any file, up to 128 MB."],
    ["view", "Disappearing view", "They can only look, no download. One view, or set a few more."],
    ["album", "Album", "Add it to one of your albums."]];
  const q = new URLSearchParams(location.search);
  let how = HOWS.some((h) => h[0] === q.get("how")) ? q.get("how") : "direct", views = 1;
  // Novashare's "Share only -> Encrypted direct" (portal_v2_share.py) opens /new?from=novashare&how=direct&auto=1:
  // send as soon as the handed-over files arrive, so the next thing Jason sees is the copied link. Once only.
  let auto = q.get("auto") === "1" && q.get("from") === "novashare" && how === "direct";

  window.AbyssHow = {                                 // read by send.js makeShare / makeLink
    shareNew: () => how === "view" ? {download: false} : {},
    grant: () => how === "view" && views > 1 ? {max_views: views} : {},
  };
  LABEL.file = "File";                                // send.js maps: a non-media file in Direct mode
  VIEWS.file = VIEWS.document;

  // ---- Direct accepts any file, up to 128 MB; the view modes keep send.js's own rules (media, 200 MB).
  const addMedia = addFiles;
  addFiles = (picked) => {                            // eslint-disable-line no-global-assign
    if (how !== "direct") return addMedia(picked);
    let added = 0, over = false, big = false;
    for (const f of picked) {
      if (files.length >= MAX_FILES) { over = true; break; }
      if (total() + f.size > DIRECT_MAX) { big = true; break; }
      const type = kindOf(f) || "file";
      files.push({file: f, type, thumb: type === "image" ? URL.createObjectURL(f) : ""});
      added++;
    }
    say(over ? "20 files at most." : big ? "That's over 128 MB in all." : "", over || big);
    drawFiles();
    if (auto && added && !over && !big) { auto = false; setTimeout(() => $("go").click(), 0); }
    return added;
  };
  const drawFilesBase = drawFiles;
  drawFiles = () => {                                 // eslint-disable-line no-global-assign
    drawFilesBase();
    if (!files.length) $("dropText").firstChild.textContent = how === "direct" ? "Choose any file" : "Choose a photo, video, sound or PDF";
    else if (how === "direct" && files.length > 1) $("dropText").firstChild.textContent = files.length + " files, sent as one .zip";
  };
  const readyBase = ready;
  ready = () => { readyBase(); $("toAlbum").classList.add("hidden"); if (how !== "view") $("zipBox").classList.add("hidden"); };   // eslint-disable-line no-global-assign
  const drawTypeBase = drawType;
  drawType = () => { drawTypeBase(); label(); };      // eslint-disable-line no-global-assign

  function label() {
    const go = $("go");
    if (how === "direct") go.textContent = "Share";
    else if (how === "album") go.textContent = "Choose an album";
    else go.textContent = views === 1 ? "Make the link (1 view)" : "Make the link (" + views + " views)";
    $("lede").textContent = "Pick a file, choose how, then tap Share.";
    const hint = document.querySelector('label[for="file"] small');
    if (hint) hint.textContent = how === "direct" ? "Any file. Several files go as one .zip. 128 MB in all."
      : how === "album" ? "Photos, videos, sounds or PDFs, up to 20." : "One file, or up to 20 as an album. 200 MB in all.";
  }
  function drawHow() {
    const box = $("how"); box.textContent = "";
    for (const [v, title, help] of HOWS) {
      const b = document.createElement("button");
      b.type = "button"; b.className = "howb"; b.setAttribute("role", "radio"); b.setAttribute("aria-checked", String(v === how));
      b.tabIndex = v === how ? 0 : -1;
      const t = document.createElement("span"); t.className = "howt"; t.textContent = title;
      const s = document.createElement("small"); s.textContent = help;
      b.append(t, s);
      b.onclick = () => pick(v);
      b.onkeydown = (e) => {                          // radio group: arrows move and choose (WAI-ARIA radio pattern)
        const i = HOWS.findIndex((h) => h[0] === how), d = {ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1}[e.key];
        if (!d) return;
        e.preventDefault(); pick(HOWS[(i + d + HOWS.length) % HOWS.length][0]);
      };
      box.append(b);
    }
  }
  function pick(v) {
    const had = $("how").contains(document.activeElement);   // a11y 2.4.3: keep focus on the group after the rebuild
    how = v; say("");
    if (how !== "direct") {                           // the view modes and albums take media only
      const keep = files.filter((f) => f.type !== "file");
      if (keep.length < files.length) say((files.length - keep.length) + " file(s) can't be shown as a view, so they were taken off. Direct sends any file.", true);
      files = keep;
    }
    apply();
    if (had) $("how").querySelector("[aria-checked=true]").focus();
  }
  function apply() {
    document.body.dataset.how = how;
    for (const e of document.querySelectorAll(".only-view")) e.classList.toggle("hidden", how !== "view");
    $("file").accept = how === "direct" ? "" : "image/*,video/*,audio/*,application/pdf";
    $("viewsBox").classList.toggle("hidden", how !== "view");
    $("vCount").textContent = String(views);
    $("vMinus").disabled = views <= 1; $("vPlus").disabled = views >= MAX_VIEWS;
    const want = how === "view" && views > 1 ? "share" : "once";
    if (linkType !== want) { linkType = want; if (want === "share") setEndDays(1); }
    drawHow(); drawType(); drawFiles();
  }
  // At a limit the pressed button turns disabled; move focus to the other one so it isn't lost (a11y).
  $("vMinus").onclick = () => { views = Math.max(1, views - 1); apply(); if (views <= 1) $("vPlus").focus(); };
  $("vPlus").onclick = () => { views = Math.min(MAX_VIEWS, views + 1); apply(); if (views >= MAX_VIEWS) $("vMinus").focus(); };

  // ---- Share
  const goBase = $("go").onclick;
  $("go").onclick = async () => {
    if (how === "album") { if (!files.length) return say("Pick a file first.", true); return $("toAlbum").onclick(); }
    if (how === "view") {
      await goBase();
      if (!$("done").classList.contains("hidden")) viewDone();
      return;
    }
    return direct();
  };
  // The done card after a Disappearing view: its own plain words (send.js's lists talk about "as often as they like").
  function viewDone() {
    $("doneKind").textContent = "Disappearing link";
    for (const e of document.querySelectorAll("#done .how")) e.classList.add("hidden");
    let ul = $("viewHow");
    if (!ul) { ul = document.createElement("ul"); ul.id = "viewHow"; ul.className = "how"; $("note").after(ul); }
    ul.textContent = "";
    for (const t of [
      "It opens " + (views === 1 ? "one time" : views + " times") + ", then it's gone. There is no Download button.",
      "The server can't see it: the key is only in the link, after the #.",
      "Screenshots and screen recordings can't be blocked in a browser. Stream only (More options) is the strongest: they get a moving picture, never the file."]) {
      const li = document.createElement("li"); li.textContent = t; ul.append(li);
    }
  }
  async function direct() {
    if (!files.length) return say("Pick a file first.", true);
    if (!window.AbyssDirect) return say("Direct share didn't load. Reload the page.", true);
    const go = $("go"); go.disabled = true;
    try {
      let f = files[0].file;
      if (files.length > 1) { say("Zipping " + files.length + " files on this device…"); f = new File([await zipFiles(files.map((x) => x.file))], ZIP_NAME, {type: "application/zip"}); }
      if (f.size > DIRECT_MAX) throw new Error("That's over 128 MB.");
      say("Locking it on this device and sending…");
      $("bar").classList.remove("hidden");
      const r = await AbyssDirect.send(f, (p) => { $("fill").style.width = Math.round(p * 100) + "%"; });
      $("out").value = r.url; $("doneKind").textContent = "Encrypted direct share"; $("toName").textContent = "anyone with the link";
      for (const e of document.querySelectorAll("#done .how")) e.classList.add("hidden");
      let copied = false;
      try { await navigator.clipboard.writeText(r.url); copied = true; } catch (e) { /* the Copy button still works */ }
      $("note").textContent = (copied ? "Copied. " : "") + "It downloads once, within 1 hour, then it's wiped. It is never saved: it waits in memory only, locked.";
      $("make").classList.add("hidden"); $("done").classList.remove("hidden"); $("out").select();
      for (const x of files) if (x.thumb) URL.revokeObjectURL(x.thumb);
      files = [];
    } catch (e) {
      go.disabled = false; $("bar").classList.add("hidden");
      say((e && e.message) || "That didn't send. Try again.", true);
    }
  }

  // ---- Sent: direct shares waiting (their links can't be shown again: the key was only in the link)
  async function loadDirects() {
    const list = $("directsList"), msg = $("directsMsg");
    let j;
    try { const r = await fetch("/api/dsend", {cache: "no-store"}); j = await r.json(); if (!r.ok) throw new Error(j.error); }
    catch (e) { msg.textContent = "Couldn't load direct shares."; return; }
    list.textContent = "";
    const live = j.items.filter((i) => i.state === "ready");
    msg.textContent = live.length ? sizeText(j.reserved) + " of your " + (j.cap / 1048576) + " MB in use." : "None waiting.";
    for (const it of live) {
      const li = document.createElement("li");
      const t = document.createElement("span");
      t.textContent = sizeText(it.total) + " · wiped in " + Math.max(1, Math.round(it.expires_in / 60)) + " min unless it's downloaded first";
      const x = document.createElement("button"); x.type = "button"; x.className = "ghost small"; x.textContent = "Wipe now";
      x.setAttribute("aria-label", "Wipe the " + sizeText(it.total) + " direct share now");
      x.onclick = async () => { x.disabled = true; await fetch("/api/dsend/" + it.id + "/cancel", {method: "POST"}).catch(() => {}); loadDirects(); };
      li.append(t, " ", x); list.append(li);
    }
  }

  if (SENT) {
    document.title = "Abyss · Sent";
    $("make").classList.add("hidden");
    for (const e of document.querySelectorAll(".only-new")) e.classList.add("hidden");
    for (const e of document.querySelectorAll(".only-sent")) e.classList.remove("hidden");
    loadDirects();
  } else {
    for (const e of document.querySelectorAll(".only-sent")) e.classList.add("hidden");
    apply();
  }
})();
