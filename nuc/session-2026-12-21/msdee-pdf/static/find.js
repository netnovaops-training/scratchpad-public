// find.js (2026-12-21, ticket 1413): "Find my papers" for Print Dammit. Used on the home page (#find group) and on
// the full page /find. Live search (300 ms after typing stops; Enter = now), the X clears and leaves search, a tap
// outside an empty box leaves search. Cards show the page that matched, with its phone/address/hours in bold.
// Tap a card = viewer with big pages, Print (1-5 copies), Share, Download, then "Did it come out right?".
// All text from the server is escaped before it goes into the page.
(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const marked = s => esc(s).replace(/\x01/g, "<mark>").replace(/\x02/g, "</mark>");
  const post = (url, body) => fetch(url, {method: "POST", headers: {"Content-Type": "application/json",
    "X-Requested-With": "printdammit"}, body: JSON.stringify(body || {})}).then(r => r.json().catch(() => ({})));
  const ICON = {phone: "☎", email: "✉", website: "🌐", hours: "🕘", address: "📍", zip: "📮", name: "👤"};
  const box = $("#findq"); if (!box) return;
  const full = document.body.classList.contains("findpage");
  const out = $("#results"), stat = $("#fstatus"), like = $("#flike");
  let timer, last = "", lastQ = "";

  function detList(d) {
    if (!d || !d.length) return "";
    return `<ul class="det">${d.map(x => {
      const v = esc(x.value);
      const link = x.kind === "phone" ? `<a href="tel:${esc(x.value.replace(/[^0-9+]/g, ""))}">${v}</a>`
        : x.kind === "email" ? `<a href="mailto:${v}">${v}</a>` : v;
      return `<li>${ICON[x.kind] || "•"} ${link}</li>`;
    }).join("")}</ul>`;
  }

  function enter() { document.body.classList.add("searching"); }
  function leave() {
    clearTimeout(timer); box.value = ""; last = ""; out.innerHTML = ""; like.innerHTML = ""; stat.textContent = "";
    if (!full) document.body.classList.remove("searching");
    loadUsual();
  }

  async function search(q) {
    q = q.trim();
    if (q === last) return;
    last = q;
    if (q.length < 2) { out.innerHTML = ""; like.innerHTML = ""; stat.textContent = ""; return; }
    enter();
    stat.textContent = "Looking…";
    search.ctl?.abort();                  // she kept typing: drop the old request so the Pi does less work
    const ctl = search.ctl = new AbortController();
    const r = await fetch("/api/find?q=" + encodeURIComponent(q), {signal: ctl.signal}).then(r => r.json()).catch(() => null);
    if (q !== last) return;              // she kept typing
    if (!r) { stat.textContent = "Search isn't answering. Try again in a minute."; return; }
    lastQ = q;
    const n = r.results.length;
    stat.textContent = n ? `${n} page${n > 1 ? "s" : ""} found for “${q}”` : `Nothing found for “${q}”. Try a shorter word or a name.`;
    out.innerHTML = r.results.map(h => `
      <div class="hit" role="button" tabindex="0" data-id="${h.id}" data-page="${h.page}">
        <span class="pic"><img loading="lazy" decoding="async" width="600" height="776" alt="" src="/api/paper/${h.id}/p${h.page}.webp?v=2"><span>page ${h.page} of ${h.pages}</span></span>
        <span><h3>${esc(h.title)}</h3><span class="when">${esc(h.date || "")}</span>
        <p>${marked(h.snippet)}</p>${detList(h.details)}${h.note ? `<div class="why">${esc(h.note)}</div>` : ""}</span>
      </div>`).join("");
    let extra = "";
    if (r.like.length) extra += `<div class="like"><h3>Names like it</h3><div class="usual">${r.like.map(l =>
      `<button class="chip" data-q="${esc(l.word)}">${esc(l.word)}</button>`).join("")}</div></div>`;
    if (r.related.length) extra += `<div class="like"><h3>Papers that go with these</h3><div class="usual">${r.related.map(l =>
      `<button class="chip" data-id="${l.id}" data-page="1">${esc(l.title)}</button>`).join("")}</div></div>`;
    like.innerHTML = extra;
  }

  async function loadUsual() {
    const u = $("#usual"); if (!u) return;
    const list = await fetch("/api/find/usual").then(r => r.json()).catch(() => []);
    u.innerHTML = list.map(q => `<span class="chip"><button class="forget" aria-label="Forget ${esc(q)}" data-forget="${esc(q)}">✕</button><b data-q="${esc(q)}" role="button" tabindex="0">${esc(q)}</b></span>`).join("");
  }

  box.addEventListener("input", () => { clearTimeout(timer); if (box.value.trim().length >= 2) enter(); timer = setTimeout(() => search(box.value), 300); });
  box.addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); clearTimeout(timer); last = ""; search(box.value); } if (e.key === "Escape") leave(); });
  $("#findx").addEventListener("click", () => { leave(); box.focus(); });
  $("#findgo")?.addEventListener("click", () => { last = ""; search(box.value); });
  document.addEventListener("click", e => {
    const t = e.target;
    if (t.closest("a")) return;          // tap-to-call / mail links inside a card work on their own
    const q = t.closest("[data-q]"); if (q) { box.value = q.dataset.q; last = ""; search(q.dataset.q); return; }
    const f = t.closest("[data-forget]"); if (f) { post("/api/find/forget", {q: f.dataset.forget}).then(loadUsual); return; }
    const h = t.closest("[data-id]"); if (h) { open(+h.dataset.id, +h.dataset.page); return; }
    if (!full && !box.value.trim() && !t.closest("#find") && !t.closest("#viewer")) leave();
  });

  document.addEventListener("keydown", e => {
    const h = e.target.closest && e.target.closest('[role="button"][data-id]');
    if (h && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); open(+h.dataset.id, +h.dataset.page); }
  });

  // ---- viewer ----
  const dlg = document.createElement("dialog"); dlg.id = "viewer"; document.body.append(dlg);
  async function open(id, page) {
    if (lastQ) post("/api/find/opened", {q: lastQ});
    const p = await fetch(`/api/paper/${id}`).then(r => r.ok ? r.json() : null).catch(() => null);
    if (!p) return;
    const pages = Array.from({length: p.pages}, (_, i) => i + 1);
    dlg.innerHTML = `<div class="vbar"><h3>${esc(p.title)}</h3>
        <button class="back">⬅ Back</button><button class="print">🖨️ Print</button>
        <button class="share">📤 Share</button><a class="btn" href="/api/paper/${id}.pdf">⬇ Download</a></div>
      <div class="vmore"></div>
      <div class="vpages">${pages.map(n => `<div class="vpage" id="vp${n}"><div class="num">Page ${n} of ${p.pages}</div>
        <img loading="${Math.abs(n - page) < 2 ? "eager" : "lazy"}" decoding="async" width="1105" height="1430" alt="Page ${n}" src="/api/paper/${id}/big${n}.jpg">
        ${(p.details[n] || []).length ? `<div class="det">${detList(p.details[n])}</div>` : ""}</div>`).join("")}</div>`;
    dlg.showModal();
    setTimeout(() => $("#vp" + page, dlg)?.scrollIntoView(), 50);
    const more = $(".vmore", dlg);
    $(".back", dlg).onclick = () => dlg.close();
    $(".print", dlg).onclick = () => {
      more.innerHTML = `<div class="copies"><span style="align-self:center;font-size:18px">How many copies?</span>${[1, 2, 3, 4, 5].map(n => `<button data-n="${n}">${n}</button>`).join("")}</div>`;
      more.querySelectorAll("[data-n]").forEach(b => b.onclick = async () => {
        more.innerHTML = `<div class="came">Sending to the printer…</div>`;
        const r = await post(`/api/paper/${id}/print`, {copies: +b.dataset.n});
        if (!r.ok) { more.innerHTML = `<div class="came">${esc(r.error || "The printer didn't take it.")} Check the printer box on the home page.</div>`; return; }
        cameOut(more, id, page);
      });
    };
    $(".share", dlg).onclick = async () => {
      try {
        const blob = await fetch(`/api/paper/${id}.pdf`).then(r => r.blob());
        const file = new File([blob], (p.title || "paper").replace(/[^\w .-]/g, "") + ".pdf", {type: "application/pdf"});
        if (navigator.canShare && navigator.canShare({files: [file]})) await navigator.share({files: [file], title: p.title});
        else location.href = `/api/paper/${id}.pdf`;
      } catch (e) { /* she closed the share sheet */ }
    };
  }

  function cameOut(more, id, page) {
    more.innerHTML = `<div class="came"><strong>Did it come out right?</strong>
      <div class="row" style="margin-top:8px"><button class="yes">👍 Yes</button><button class="no">👎 Not quite</button></div></div>`;
    $(".yes", more).onclick = () => { post(`/api/paper/${id}/feedback`, {kind: "good", page}); more.innerHTML = `<div class="came">Good. Thanks!</div>`; };
    $(".no", more).onclick = () => {
      $(".came", more).innerHTML = `<strong>What was wrong?</strong><div class="whats">
        <button data-k="cut off">Cut off</button><button data-k="size">Too small or too big</button>
        <button data-k="wrong info">Wrong info</button><button data-k="missing">Missing something</button></div>
        <label style="margin-top:10px">Tell me what (if you want)<textarea rows="2" style="width:100%;font-size:17px"></textarea></label>
        <div class="fix" hidden style="margin-top:8px"><label>Fix or add a detail<select><option value="phone">Phone</option>
        <option value="address">Address</option><option value="name">Name</option><option value="hours">Hours</option>
        <option value="email">Email</option></select><input style="width:100%" placeholder="Type it here"></label></div>
        <div class="row" style="margin-top:8px"><button class="yes">Send</button></div>`;
      let kind = "other";
      more.querySelectorAll("[data-k]").forEach(b => b.onclick = () => {
        kind = b.dataset.k; more.querySelectorAll("[data-k]").forEach(x => x.style.outline = x === b ? "3px solid var(--bolt)" : "");
        $(".fix", more).hidden = !(kind === "wrong info" || kind === "missing");
      });
      $(".yes", more).onclick = () => {
        const v = $(".fix input", more).value.trim();
        post(`/api/paper/${id}/feedback`, {kind, page, text: $("textarea", more).value,
          fix: v ? {kind: $(".fix select", more).value, value: v} : null});
        more.innerHTML = `<div class="came">Thanks. Jason's helper will use this to do better next time.</div>`;
      };
    };
  }

  loadUsual();
  const q0 = new URLSearchParams(location.search).get("q");
  if (q0) { box.value = q0; search(q0); }
})();
