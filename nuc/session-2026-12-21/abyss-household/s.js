// Household direct send page /d/send (2026-12-21). Any household (SSO) account: pick -> Share -> Copy.
// Uses window.AbyssDirect.send (dsend.js) and AbyssZip.make (Abyss /static/zip.js) for several files.
// Novashare handoff: opened as /d/send?from=novashare by Novashare's window.open; we post {type:"abyss-ready"}
// to the opener until it answers {type:"abyss-files", files:[{name,type,buffer}]}, checked against the exact
// Novashare origin (meta abyss-handoff) AND e.source === window.opener; then confirm and send at once.
// No innerHTML anywhere (the page CSP requires Trusted Types).
(() => {
  "use strict";
  const MAX = 128 * 1048576;
  const $ = (id) => document.getElementById(id);
  let files = [];
  const say = (t, bad) => { $("msg").textContent = t; $("msg").classList.toggle("err", !!bad); };
  const mb = (n) => n < 1048576 ? Math.max(1, Math.round(n / 1024)) + " KB" : (n / 1048576).toFixed(n < 10485760 ? 1 : 0) + " MB";
  function show() {
    const total = files.reduce((a, f) => a + f.size, 0);
    $("picked").textContent = files.length ? (files.length === 1 ? files[0].name : files.length + " files") + ", " + mb(total) : "";
  }
  $("file").addEventListener("change", () => { files = [...$("file").files]; say(""); show(); });

  async function share() {
    if (!files.length) return say("Pick a file first.", true);
    const go = $("go"); go.disabled = true;
    try {
      let f = files[0];
      if (files.length > 1) {
        say("Zipping " + files.length + " files on this device…");
        f = new File([await AbyssZip.make(files)], "files.zip", {type: "application/zip"});
      }
      if (f.size > MAX) throw new Error("That's over 128 MB.");
      say("Locking it on this device and sending…");
      $("progWrap").classList.remove("hidden");
      const r = await AbyssDirect.send(f, (p) => { $("prog").value = Math.round(p * 100); });
      $("out").value = r.url;
      let copied = false;
      try { await navigator.clipboard.writeText(r.url); copied = true; } catch (e) { /* Copy button still works */ }
      $("note").textContent = (copied ? "Copied. " : "") + "It downloads once, within 1 hour, then it's wiped.";
      $("make").classList.add("hidden"); $("done").classList.remove("hidden");
      $("out").focus(); $("out").select();
      files = [];
    } catch (e) {
      say((e && e.message) || "That didn't send. Try again.", true);
    } finally {
      go.disabled = false; $("progWrap").classList.add("hidden"); $("prog").value = 0;
    }
  }
  $("go").addEventListener("click", share);
  $("copy").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText($("out").value); $("note").textContent = "Copied."; }
    catch (e) { $("out").select(); $("note").textContent = "Select the link and copy it."; }
  });
  $("again").addEventListener("click", () => {
    $("out").value = ""; $("file").value = ""; files = []; show(); say("");
    $("done").classList.add("hidden"); $("make").classList.remove("hidden"); $("file").focus();
  });

  const HANDOFF = (document.querySelector('meta[name="abyss-handoff"]') || {}).content || "";
  if (new URLSearchParams(location.search).get("from") === "novashare" && window.opener && /^https:\/\//.test(HANDOFF)) {
    let got = false;
    addEventListener("message", (e) => {
      if (got || e.origin !== HANDOFF || e.source !== window.opener) return;
      const d = e.data;
      if (!d || d.type !== "abyss-files" || !Array.isArray(d.files)) return;
      got = true;
      files = d.files.filter((x) => x && x.buffer instanceof ArrayBuffer && typeof x.name === "string")
        .slice(0, 50).map((x) => new File([x.buffer], x.name.slice(0, 200),
          {type: /^[a-z]+\/[a-z0-9.+-]+$/i.test(x.type || "") ? x.type : "application/octet-stream"}));
      window.opener.postMessage({type: "abyss-received", count: files.length}, HANDOFF);
      show();
      if (files.length) share();
    });
    const ping = () => { if (!got && window.opener) window.opener.postMessage({type: "abyss-ready"}, HANDOFF); };
    ping(); const t = setInterval(() => { if (got) clearInterval(t); else ping(); }, 400);
    setTimeout(() => clearInterval(t), 20000);
  }
})();
