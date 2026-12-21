// pending.js - /pending page (pending.py). Jason 12-17: hold a file to select it, then tap more; Allow / Erase.
// Tap (not selecting) opens the details; Open shows the file, Download saves it. The "To" list only offers places
// every selected file's sender may use (server: allowed_for, checked again on Allow). No innerHTML with data.
"use strict";
const $ = id => document.getElementById(id);
const H = {"X-Novashare": "1", "Content-Type": "application/json"};
let items = [], choices = [], sel = new Set(), selecting = false;

function say(t) { $("status").textContent = t; }
function mb(n) { return n < 1048576 ? (n / 1024).toFixed(0) + " KB" : (n / 1048576).toFixed(1) + " MB"; }
function url(id, dl) { return "/pending/api/file?id=" + encodeURIComponent(id) + (dl ? "&dl=1" : ""); }
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }

async function load() {
  const r = await fetch("/pending/api/list", {headers: H, cache: "no-store"});
  if (!r.ok) { say("Could not load the list (" + r.status + ")."); return; }
  const d = await r.json();
  items = d.items; choices = d.choices;
  sel = new Set([...sel].filter(id => items.some(i => i.id === id)));
  $("quar").textContent = d.quarantined ? d.quarantined + " suspected file(s) are in quarantine. They have no actions here." : "";
  render();
}

function render() {
  const ul = $("list"); ul.replaceChildren();
  if (!items.length) { ul.append(el("li", "empty", "Nothing waiting. Novashare knew what to do with everything.")); }
  for (const it of items) {
    const li = el("li", "item" + (sel.has(it.id) ? " on" : ""));
    li.dataset.id = it.id; li.tabIndex = 0;
    li.setAttribute("aria-selected", sel.has(it.id) ? "true" : "false");
    const box = el("input"); box.type = "checkbox"; box.checked = sel.has(it.id);
    box.setAttribute("aria-label", "Select " + it.name);
    box.addEventListener("click", e => { e.stopPropagation(); toggle(it.id); });
    const thumb = el("div", "thumb");
    if (it.image) { const im = el("img"); im.loading = "lazy"; im.alt = ""; im.src = url(it.id); thumb.append(im); }
    else thumb.textContent = (it.name.split(".").pop() || "?").slice(0, 4).toUpperCase();
    const info = el("div", "info");
    info.append(el("strong", "name", it.name),
      el("span", "meta", "From " + it.from + " · " + mb(it.size) + " · " + it.at),
      el("span", "why", it.why));
    const acts = el("div", "acts");
    const open = el("a", "btn", "Open"); open.href = url(it.id); open.target = "_blank"; open.rel = "noopener";
    if (!it.show) { open.textContent = "Download"; open.href = url(it.id, 1); open.removeAttribute("target"); }
    const dl = el("a", "btn ghost", "Download"); dl.href = url(it.id, 1);
    [open, dl].forEach(a => a.addEventListener("click", e => e.stopPropagation()));
    acts.append(open); if (it.show) acts.append(dl);
    li.append(box, thumb, info, acts);
    hold(li, it.id);
    ul.append(li);
  }
  bar();
}

// Hold 450 ms = start selecting; while selecting, a tap adds or removes. Keyboard: Space toggles.
function hold(li, id) {
  let t = null, held = false;
  const stop = () => { clearTimeout(t); t = null; };
  li.addEventListener("pointerdown", e => {
    if (e.button) return; held = false;
    t = setTimeout(() => { held = true; selecting = true; if (!sel.has(id)) toggle(id); if (navigator.vibrate) navigator.vibrate(15); }, 450);
  });
  ["pointerup", "pointerleave", "pointercancel"].forEach(ev => li.addEventListener(ev, stop));
  li.addEventListener("contextmenu", e => e.preventDefault());
  li.addEventListener("click", () => { if (held) return; if (selecting) toggle(id); });
  li.addEventListener("keydown", e => { if (e.key === " ") { e.preventDefault(); selecting = true; toggle(id); } });
}

function toggle(id) {
  sel.has(id) ? sel.delete(id) : sel.add(id);
  if (!sel.size) selecting = false;
  render();
}

function bar() {
  $("bar").hidden = !sel.size;
  $("count").textContent = sel.size + " selected";
  const picked = items.filter(i => sel.has(i.id));
  const ok = choices.filter(c => picked.every(i => i.allowed.includes(c.key)));
  const to = $("to"), keep = to.value; to.replaceChildren();
  for (const c of ok) { const o = el("option", null, c.label); o.value = c.key; to.append(o); }
  if (ok.some(c => c.key === keep)) to.value = keep;
  $("allow").disabled = !ok.length;
  if (sel.size && !ok.length) say("No place every selected sender may use. Select fewer files.");
}

async function act(path, body, verb) {
  $("allow").disabled = $("erase").disabled = true;
  try {
    const r = await fetch(path, {method: "POST", headers: H, body: JSON.stringify(body)});
    const d = await r.json().catch(() => ({}));
    if (!r.ok) { say(d.error || ("Failed (" + r.status + ").")); return; }
    const skipped = (d.skipped || []).map(s => s.id + ": " + s.why).join("; ");
    say(verb + " " + d.done.length + " file(s)." + (skipped ? " Not moved: " + skipped : ""));
    sel.clear(); selecting = false;
  } finally { $("erase").disabled = false; await load(); }
}

$("allow").addEventListener("click", () => act("/pending/api/allow", {ids: [...sel], to: $("to").value, folder: $("folder").value.trim()}, "Allowed"));
$("erase").addEventListener("click", () => act("/pending/api/erase", {ids: [...sel]}, "Erased (gone for good in 3 days)"));
$("clear").addEventListener("click", () => { sel.clear(); selecting = false; render(); });
load();
