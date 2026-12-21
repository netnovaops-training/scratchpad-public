/* theme-boot.js (2026-12-17): runs in <head> before the page paints. Sets the saved theme at once (no flash of the
   default colours) and, only when Garden is saved or nothing is saved yet (first-visit picker), starts fetching
   garden.js early. home.js loads garden.js itself when Garden is chosen later. Retired themes read as Deep Space. */
(function () {
  var t = null, old = { harbor: 1, ember: 1, horizon: 1, aurora: 1, grove: 1 };
  try { t = localStorage.getItem("home-theme"); } catch (e) { /* private mode */ }
  if (old[t]) t = "deep-space";
  if (t === "garden" || t === "deep-space") document.documentElement.setAttribute("data-theme", t);
  if (t !== "deep-space") {
    var m = document.querySelector('meta[name="garden-src"]');
    if (m) { var l = document.createElement("link"); l.rel = "preload"; l.as = "script"; l.href = m.content; document.head.appendChild(l); }
  }
})();
