// photos.js - /photos page (photos.py, 2026-12-18). Jason: who sent it (tag), delete, move to a project.
// Tap a photo = open it; the tick box selects. Filters by sender and month. No innerHTML with data.
"use strict";
const $ = id => document.getElementById(id);
const H = {"X-Novashare": "1", "Content-Type": "application/json"};
const PAGE = 120;
let items = [], sel = new Set(), shown = PAGE;

function say(t) { $("status").textContent = t; }
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
function q(path, id, dl) { return path + "?id=" + encodeURIComponent(id) + (dl ? "&dl=1" : ""); }
function mb(n) { return n < 1048576 ? (n / 1024).toFixed(0) + " KB" : (n / 1048576).toFixed(1) + " MB"; }
function view() { const w = $("who").value, m = $("month").value;
  return items.filter(i => (!w || i.from === w) && (!m || i.at.startsWith(m))); }

function fill(select, pairs, keep) {
  const first = select.firstElementChild; select.replaceChildren(first);
  for (const [v, t] of pairs) { const o = el("option", null, t); o.value = v; select.append(o); }
  if (pairs.some(p => p[0] === keep)) select.value = keep;
}

async function load() {
  say("Loading...");
  const r = await fetch("/photos/api/list", {headers: H, cache: "no-store"});
  if (!r.ok) { say("Could not load the photos (" + r.status + ")."); return; }
  const d = await r.json();
  items = d.items;
  sel = new Set([...sel].filter(id => items.some(i => i.id === id)));
  fill($("who"), d.senders.map(s => [s.id, s.name]), $("who").value);
  const months = [...new Set(items.map(i => i.at.slice(0, 7)))].sort().reverse();
  fill($("month"), months.map(m => [m, m]), $("month").value);
  const dl = $("projects"); dl.replaceChildren(...d.projects.map(p => { const o = el("option"); o.value = p; return o; }));
  say(d.busy ? "Unpacking or converting new photos... this list refreshes in a moment." : items.length ? "" : "No photos yet. Photos sent through Novashare land here.");
  if (d.busy) setTimeout(load, 8000);
  render();
}

function render() {
  const g = $("grid"), list = view(); g.replaceChildren();
  for (const it of list.slice(0, shown)) {
    const li = el("li", "card" + (sel.has(it.id) ? " on" : ""));
    const a = el("a", "pic"); a.href = q("/photos/api/file", it.id, !it.show); a.target = it.show ? "_blank" : ""; a.rel = "noopener";
    a.setAttribute("aria-label", "Open " + it.name);
    const im = el("img"); im.loading = "lazy"; im.alt = ""; im.src = q("/photos/api/thumb", it.id);
    im.addEventListener("error", () => { im.remove(); a.textContent = (it.name.split(".").pop() || "?").toUpperCase(); });
    a.append(im);
    const lab = el("label", "tick");
    const box = el("input"); box.type = "checkbox"; box.checked = sel.has(it.id);
    box.setAttribute("aria-label", "Select " + it.name);
    box.addEventListener("change", () => { box.checked ? sel.add(it.id) : sel.delete(it.id); li.classList.toggle("on", box.checked); bar(); });
    lab.append(box);
    const meta = el("p", "meta"); meta.append(el("span", "tag", it.fromName), el("span", null, it.at + " · " + mb(it.size)));
    li.append(a, lab, meta);
    g.append(li);
  }
  $("more").hidden = list.length <= shown;
  bar();
}

function bar() {
  $("bar").hidden = !sel.size;
  $("count").textContent = sel.size + " selected";
}

async function act(path, body, verb) {
  $("move").disabled = $("delete").disabled = true;
  try {
    const r = await fetch(path, {method: "POST", headers: H, body: JSON.stringify(body)});
    const d = await r.json().catch(() => ({}));
    if (!r.ok) { say(d.error || ("Failed (" + r.status + ").")); return; }
    say(verb.replace("N", d.done.length));
    sel.clear();
  } finally { $("move").disabled = $("delete").disabled = false; await load(); }
}

$("who").addEventListener("change", () => { shown = PAGE; render(); });
$("month").addEventListener("change", () => { shown = PAGE; render(); });
$("more").addEventListener("click", () => { shown += PAGE; render(); });
$("all").addEventListener("click", () => { view().slice(0, shown).forEach(i => sel.add(i.id)); render(); });
$("clear").addEventListener("click", () => { sel.clear(); render(); });
$("move").addEventListener("click", () => {
  const p = $("project").value.trim();
  if (!p) { say("Type or pick a project name first."); $("project").focus(); return; }
  act("/photos/api/move", {ids: [...sel], project: p}, "Moved N photo(s) to " + p + ".");
});
$("delete").addEventListener("click", () => act("/photos/api/delete", {ids: [...sel]}, "Deleted N photo(s). They can be got back for 30 days."));
load();
