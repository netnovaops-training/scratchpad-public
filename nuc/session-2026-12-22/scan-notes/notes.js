// 12-22 "My notes" (P1-UI-print-dammit-scan-to-notes): scan a page, get back a note with links to tap, phone numbers,
// dates and every word. Each person sees only their own. Camera = cam.js in notes mode; it calls window.pdNotes.save(job).
(() => {
  const box = document.getElementById("notes");
  if (!box) return;
  const H = {"X-Requested-With": "printdammit"}, J = {...H, "Content-Type": "application/json"};
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const list = box.querySelector(".ntl"), more = box.querySelector(".ntmore"), say = box.querySelector(".ntsay"), q = box.querySelector(".ntq");
  let rows = [], limit = 3, open = "", full = {}, timer = 0;
  const get = p => fetch(p, {headers: H}).then(r => r.ok ? r.json() : null).catch(() => null);
  const post = async (act, b) => { const r = await fetch("/api/notes/" + act, {method: "POST", headers: J, body: JSON.stringify(b)}).catch(() => null);
    const j = r ? await r.json().catch(() => ({})) : {}; return r && r.ok ? j : {error: j.error || "That did not work. Check your internet and try again."}; };
  const day = t => new Date(t * 1000).toLocaleDateString([], {month: "short", day: "numeric", year: "numeric"});
  const many = (n, w) => n ? `${n} ${w}${n > 1 ? "s" : ""}` : "";
  const taps = (head, a, ext) => a.length ? `<h4>${head}</h4><ul class="nttap">${a.map(x => `<li><a href="${esc(x.href)}"${ext ? ' target="_blank" rel="noopener noreferrer"' : ""}>${esc(x.text)}</a>${x.qr ? ' <span class="meta">from the QR code</span>' : ""}</li>`).join("")}</ul>` : "";
  const plain = (head, a) => a.length ? `<h4>${head}</h4><ul>${a.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : "";
  function body(n) {
    if (n.state === "reading") return `<p role="status">${n.pages > 1 ? `Reading page ${Math.min(n.done + 1, n.pages)} of ${n.pages}. You can leave; it keeps going.` : "Reading the words. This takes about 20 seconds a page."}</p>`;
    if (n.state === "failed") return `<p>No words could be read. Try again, or take the picture closer and in better light.</p><div class="ntbtns"><button class="go" type="button" data-do="again">Read it again</button><button class="go" type="button" data-do="delete">Delete</button></div>`;
    return `${n.short.length ? `<h4>Short version</h4><ul>${n.short.map(x => `<li>${esc(x)}</li>`).join("")}</ul><p class="meta">Written by the computer. Check it against the page.</p>` : ""}
      ${taps("Links", n.links, true)}${taps("Phone numbers", n.phones)}${taps("Email", n.emails)}${plain("Dates and times", n.dates)}${taps("Addresses", n.addresses, true)}${plain("Amounts", n.money)}${plain("Other codes on the page", n.codes)}
      <details class="ntall"><summary>The document</summary>${n.differ.length ? `<p class="meta">Check these on the page; two readers saw them differently: ${esc(n.differ.join(", "))}</p>` : ""}<pre>${esc(n.doc)}</pre></details>
      <details class="ntall"><summary>${n.pages > 1 ? "Pictures of the pages" : "Picture of the page"}</summary>${n.pics.map((p, i) => `<img loading="lazy" src="/api/notes/${esc(n.id)}/${esc(p)}" alt="Page ${i + 1} as scanned">`).join("")}</details>
      <div class="ntbtns"><button class="go" type="button" data-do="copy">Copy</button>${navigator.share ? `<button class="go" type="button" data-do="share">Share</button>` : ""}<a class="go" href="/api/notes/${esc(n.id)}.md" download>Download .md</a><a class="go" href="/api/notes/${esc(n.id)}.pdf" download>PDF, cleaned up</a>${n.like ? `<a class="go" href="/api/notes/${esc(n.id)}.pdf?look=like" download>PDF, like the original</a>` : ""}
      <button class="go" type="button" data-do="fix">Fix the words</button><button class="go" type="button" data-do="delete">Delete</button></div>`;
  }
  const fixForm = n => `<form class="ntfix"><label>Title<input name="title" maxlength="100" value="${esc(n.title)}"></label><label>The document (# makes a heading, - makes a list)<textarea name="text" rows="12">${esc(n.doc)}</textarea></label>
      <div class="ntbtns"><button class="go">Save changes</button><button class="go" type="button" data-do="cancel">Cancel</button></div></form>`;
  function draw() {
    list.innerHTML = rows.slice(0, limit).map(r => `<article class="nt" data-id="${esc(r.id)}"><button class="nthead" type="button" aria-expanded="${open === r.id}" data-do="open"><b>${esc(r.title)}</b>
      <span class="meta">${[day(r.at), many(r.has.links, "link"), many(r.has.phones, "phone number"), many(r.has.dates, "date")].filter(Boolean).join(", ")}</span></button>
      ${open === r.id ? `<div class="ntbody">${full[r.id] ? body(full[r.id]) : `<p role="status">Opening…</p>`}</div>` : ""}</article>`).join("")
      || `<p class="meta">${q.value.trim() ? "No note has those words." : "No notes yet. Tap Scan to notes and hold your phone over a page."}</p>`;
    more.hidden = rows.length <= limit; more.textContent = `Show ${rows.length - limit} more`;
  }
  async function load() {
    const d = await get("/api/notes" + (q.value.trim() ? "?q=" + encodeURIComponent(q.value.trim()) : ""));
    if (!d) return false;
    rows = d.notes; box.hidden = false; q.hidden = !q.value && d.total < 4; draw(); return true;
  }
  async function show(id) { open = id; draw(); const n = await get("/api/notes/" + id); if (open !== id) return; if (!n) { say.textContent = "That note is gone."; open = ""; return load(); } full[id] = n; draw(); if (n.state === "reading") wait(id); }
  function wait(id, tries = 0) {   // until the words are in, then once more for the short version
    clearTimeout(timer);
    timer = setTimeout(async () => {
      if (list.querySelector("form.ntfix, details[open]")) return wait(id, tries + 1);   // never redraw under someone reading or typing
      const n = await get("/api/notes/" + id), was = full[id]?.state;
      if (n && open === id) { const grew = n.short.length && !full[id]?.short?.length; full[id] = n; if (was === "reading" && n.state === "reading") draw(); if (was !== n.state || grew) { await load(); if (was === "reading" && n.state === "done") say.textContent = "Your note is ready."; } }
      if (open === id && n && (n.state === "reading" || (n.state === "done" && !n.short.length)) && tries < 400) wait(id, tries + 1);
    }, tries < 40 ? 2000 : 6000);
  }
  async function mdOf(id) { const r = await fetch(`/api/notes/${id}.md`, {headers: H}); if (!r.ok) throw 0; return r.text(); }
  list.addEventListener("click", async e => {
    const b = e.target.closest("[data-do]"); if (!b) return;
    const id = b.closest(".nt").dataset.id, n = full[id], act = b.dataset.do;
    if (act === "open") { if (open === id) { open = ""; draw(); } else await show(id); list.querySelector(`[data-id="${id}"] .nthead`)?.focus(); }
    else if (act === "copy") { try { await navigator.clipboard.writeText(await mdOf(id)); b.textContent = "✓ Copied"; } catch { say.textContent = "That did not copy. Use Download .md instead."; } }
    else if (act === "share") { try { await navigator.share({title: n.title, text: await mdOf(id)}); } catch (x) { if (x?.name !== "AbortError") say.textContent = "That did not share. Use Copy instead."; } }
    else if (act === "fix") { b.closest(".ntbody").innerHTML = fixForm(n); list.querySelector(".ntfix input").focus(); }
    else if (act === "cancel") draw();
    else if (act === "again") { const r = await post("again", {id}); if (r.error) say.textContent = r.error; else show(id); }
    else if (act === "delete") { if (!confirm(`Delete the note "${n?.title || "this one"}" and its picture? This can't be undone.`)) return;
      const r = await post("delete", {id}); say.textContent = r.error || "Deleted."; if (!r.error) { open = ""; delete full[id]; load(); } }
  });
  list.addEventListener("submit", async e => {
    e.preventDefault(); const f = e.target, id = f.closest(".nt").dataset.id, b = f.querySelector("button"); b.disabled = true;
    const r = await post("edit", {id, title: f.elements.title.value, text: f.elements.text.value}); b.disabled = false;
    if (r.error) { say.textContent = r.error; return; }
    full[id] = r; f.remove(); await load(); say.textContent = "Saved. Links and dates were found again."; wait(id);
  });
  more.onclick = () => { limit += 10; draw(); };
  let typing = 0; q.addEventListener("input", () => { clearTimeout(typing); typing = setTimeout(load, 250); });
  box.querySelector(".ntscan").onclick = () => window.pdCam?.notes ? window.pdCam.notes() : (say.textContent = "The camera is still loading. Tap it again.");
  const pick = box.querySelector(".ntfile");   // 12-22: PDFs and photos you already have; each file becomes its own note
  box.querySelector(".ntadd").onclick = () => pick.click();
  pick.onchange = async () => {
    const files = [...pick.files]; pick.value = ""; let last = "", bad = [];
    for (const [i, f] of files.entries()) {
      say.textContent = `Adding ${i + 1} of ${files.length}: ${f.name}`;
      const r = f.size > 40 * 1048576 ? null : await fetch("/api/notes/file", {method: "PUT", headers: {...H, "X-Filename": encodeURIComponent(f.name).slice(0, 300)}, body: f}).catch(() => null), j = r ? await r.json().catch(() => ({})) : {error: f.size > 40 * 1048576 ? "too big (40 MB at most)" : "did not send"};
      if (r?.ok) last = j.id; else bad.push(`${f.name}: ${j.error || "did not send"}`);
    }
    if (last) { q.value = ""; await load(); await show(last); }
    say.textContent = bad.length ? "Not added. " + bad.join(" ") : files.length > 1 ? `Added ${files.length} files. They are read one at a time.` : "";
  };
  window.pdNotes = {async save(job) { const r = await post("save", {job}); if (r.error) return r.error; q.value = ""; open = r.id; delete full[r.id]; await load(); await show(r.id); box.scrollIntoView({block: "start"}); return ""; }};
  load();
})();
