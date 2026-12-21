/* screen-rec.js - "Record a video" for /screen (2026-12-18, Jason: "a video button where I can record what it looks
   like so she can see it. In full resolution").
   How: the browser's own screen capture of this tab (getDisplayMedia, asks first; tab audio too), recorded with
   MediaRecorder as MP4 where the browser can (Chrome/Edge 126+), else WebM, at a high bitrate, then saved as a file.
   While recording, the remote, Settings button and menu are hidden so the video is just the scene. Stop: tap or click
   anywhere, press any key, the browser's "Stop sharing", or after 2 minutes.
   Limits: screen capture exists on computers only (Chrome, Edge, Firefox); phones and TV browsers do not have it, so
   there the button says so. Resolution = this window's size times the screen's pixel ratio (full screen = full res). */
(() => {
  const $ = (id) => document.getElementById(id), MAX = 120000;
  let rec = null, stream = null, chunks = [], timer = 0;
  function pickType() {
    for (const t of ["video/mp4;codecs=avc1.640033,mp4a.40.2", "video/mp4", "video/webm;codecs=vp9,opus", "video/webm"])
      if (window.MediaRecorder && MediaRecorder.isTypeSupported(t)) return t;
    return "";
  }
  function stop() {
    clearTimeout(timer);
    removeEventListener("keydown", stop, true); removeEventListener("pointerdown", stop, true);
    if (rec && rec.state !== "inactive") rec.stop();
  }
  function save(type) {
    const blob = new Blob(chunks, { type: type.split(";")[0] || "video/webm" });
    const ext = blob.type.includes("mp4") ? "mp4" : "webm", d = new Date();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `outside-${d.toISOString().slice(0, 10)}-${String(d.getHours()).padStart(2, "0")}${String(d.getMinutes()).padStart(2, "0")}.${ext}`;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 60000);
    $("recInfo").textContent = `Saved ${a.download} (${(blob.size / 1048576).toFixed(1)} MB) to your Downloads.`;
  }
  async function start() {
    const b = $("recBtn");
    if (!navigator.mediaDevices || !navigator.mediaDevices.getDisplayMedia) {
      $("recInfo").textContent = "Recording works in Chrome or Edge on a computer. This browser cannot record the screen."; return;
    }
    const type = pickType();
    try {
      stream = await navigator.mediaDevices.getDisplayMedia({
        video: { width: { ideal: 3840 }, height: { ideal: 2160 }, frameRate: { ideal: 30 }, displaySurface: "browser" },
        audio: true, preferCurrentTab: true, selfBrowserSurface: "include", surfaceSwitching: "exclude" });
    } catch (e) { $("recInfo").textContent = "Recording was not started."; return; }
    window.ScreenApp?.openPanel(false);
    document.body.classList.add("rec");
    chunks = [];
    rec = new MediaRecorder(stream, { mimeType: type || undefined, videoBitsPerSecond: 20e6, audioBitsPerSecond: 192000 });
    rec.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
    rec.onstop = () => { stream.getTracks().forEach((t) => t.stop()); document.body.classList.remove("rec"); b.textContent = "Record a video"; save(rec.mimeType || type); };
    stream.getVideoTracks()[0].addEventListener("ended", stop);
    rec.start(1000);
    b.textContent = "Recording...";
    timer = setTimeout(stop, MAX);
    setTimeout(() => { addEventListener("keydown", stop, true); addEventListener("pointerdown", stop, true); }, 800);
  }
  addEventListener("DOMContentLoaded", () => { const b = $("recBtn"); if (b) b.onclick = start; });
})();
