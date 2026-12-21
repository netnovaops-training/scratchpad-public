/* beta.js - 12-19 approval page: builds the scene URL from the switches; Measure loads the scene without and then
   with the switched-on add-ons and shows frames per second and the slow-frame time (95th percentile) for both. */
(() => {
  "use strict";
  const f = document.getElementById("app"), out = document.getElementById("perf"), btn = document.getElementById("measure");
  const on = () => [...document.querySelectorAll("input[name=add]:checked")].map(i => i.value).join(",");
  const url = add => `app/beta.html?add=${add}&time=${document.getElementById("time").value}&wx=${document.getElementById("wx").value}`;
  let waiting = null;
  const show = () => { f.src = url(on()); };
  document.querySelectorAll("input, select").forEach(e => e.addEventListener("change", show));
  addEventListener("message", e => { if (e.origin !== location.origin || !e.data || e.data.beta !== "perf" || !waiting) return; waiting(e.data); });
  const run = add => new Promise(ok => { waiting = ok; f.src = url(add); });
  btn.addEventListener("click", async () => {
    btn.disabled = true; out.textContent = "Measuring without add-ons (about 10 s)…";
    const a = await run(""); out.textContent = "Measuring with add-ons (about 10 s)…";
    const b = await run(on()); waiting = null; btn.disabled = false;
    out.textContent = `Without: ${a.fps} fps, slow frames ${a.p95} ms. With ${b.add}: ${b.fps} fps, slow frames ${b.p95} ms.`;
  });
  show();
})();
