// Phototag page. Pick crops, type a name, "Name selected": the rest of the library re-scores and auto-tags.
// Every list is plain DOM built with textContent (no innerHTML), so names can never inject markup.
"use strict";
const S = { kind: "face", view: "groups", sel: new Set(), ctx: null, names: [] };
const $ = (id) => document.getElementById(id);

async function api(path, body) {
  const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body) } : {});
  if (!r.ok) {
    let msg = `Request failed (${r.status}).`;
    try { const j = await r.json(); if (j.detail) msg = typeof j.detail === "string" ? j.detail : msg; } catch {}
    throw new Error(msg);
  }
  return r.json();
}

function toast(t) { $("toast").textContent = t; clearTimeout(toast.t); toast.t = setTimeout(() => $("toast").textContent = "", 5000); }
function el(tag, props = {}, kids = []) {
  const e = document.createElement(tag);
  Object.entries(props).forEach(([k, v]) => k === "text" ? e.textContent = v : k.startsWith("on") ? e.addEventListener(k.slice(2), v) : e.setAttribute(k, v));
  kids.forEach((k) => k && e.append(k));
  return e;
}
const img = (id) => el("img", { src: `/crop/${id}`, alt: "", loading: "lazy", width: "112", height: "112" });

function crop(id, extra = {}) {
  const b = el("button", { type: "button", class: "crop", "aria-pressed": S.sel.has(id) ? "true" : "false",
    "aria-label": `${extra.who ? extra.who + ", " : ""}face ${id}${extra.score != null ? ", score " + extra.score : ""}`,
    onclick: () => { S.sel.has(id) ? S.sel.delete(id) : S.sel.add(id); b.setAttribute("aria-pressed", S.sel.has(id)); bar(); } },
    [img(id)]);
  if (extra.score != null) b.append(el("span", { class: "score", text: extra.score.toFixed(2) }));
  if (extra.who) b.append(el("span", { class: "who", text: extra.who }));
  b.dataset.id = id;
  return b;
}

function bar() {
  const n = S.sel.size;
  $("bar").hidden = !S.ctx;
  $("selcount").textContent = `${n} selected`;
  const named = S.ctx && S.ctx.type === "name";
  const hid = S.ctx && S.ctx.type === "hidden";
  $("b-reject").hidden = !named; $("b-undo").hidden = !(named || hid); $("b-hide").hidden = hid;
  $("b-undo").textContent = hid ? "Bring back" : "Unname";
  const uns = S.ctx && S.ctx.type === "unsure";
  $("b-yes").hidden = !uns;
  $("b-accept").textContent = named ? ($("nameinput").value.trim() ? "Move selected to name" : "Make selected yours") : "Name selected";
  if (named && !$("nameinput").value) $("nameinput").placeholder = `Other name (now ${S.ctx.name})`;
}

async function status() {
  const s = await api("/api/status");
  $("status").textContent = `${s.photos} photos, ${s.videos} videos · ${s.faces} faces, ${s.pets} pets · ` +
    `${s.named} names, ${s.accepted} accepted, ${s.auto} auto · writing ${s.pending_writes}` +
    (s.parked_writes ? `, ${s.parked_writes} stuck` : "") + ` · NSFW ${s.nsfw_flagged}, locked ${s.quarantined}, not screened ${s.not_screened}`;
}

async function loadNames() {
  S.names = await api(`/api/names?kind=${S.kind}`);
  const dl = $("namelist"); dl.replaceChildren(...S.names.map((n) => el("option", { value: n.name })));
}

function setMain(title, nodes, ctx) {
  S.sel.clear(); S.ctx = ctx || null;
  $("main").replaceChildren(el("h2", { text: title }), ...nodes);
  $("main").focus({ preventScroll: true });
  bar();
}

async function showGroups() {
  const gs = await api(`/api/groups?kind=${S.kind}`);
  const cards = gs.map((g) => el("button", { type: "button", class: "card", onclick: () => openGroup(g.cluster, g.count) },
    [el("div", { class: "mini" }, g.samples.slice(0, 8).map(img)), el("span", { text: `${g.count} look-alikes` })]));
  const loose = el("button", { type: "button", onclick: openLoose, text: "Faces that fit no group" });
  const redo = el("button", { type: "button", text: "Regroup now", onclick: async (e) => {
    e.target.disabled = true; e.target.textContent = "Regrouping…";
    const r = await act("/api/regroup", {});
    if (r) toast(`Regrouped: ${r.groups} groups`); showGroups(); } });
  setMain(gs.length ? "Unnamed groups, biggest first" : "No unnamed groups", [el("div", { class: "row" }, [redo]), el("div", { class: "cards" }, cards), el("div", { class: "row" }, [loose])]);
}

async function openGroup(cid, count) {
  const ids = await api(`/api/group/${cid}?kind=${S.kind}`);
  setMain(`Group of ${count}: untick any that are someone else, then type the name`, [el("div", { class: "grid" }, ids.map((i) => crop(i)))], { type: "group" });
  ids.forEach((i) => S.sel.add(i)); document.querySelectorAll(".crop").forEach((b) => b.setAttribute("aria-pressed", "true")); bar();
}

async function openLoose() {
  const ids = await api(`/api/ungrouped?kind=${S.kind}`);
  setMain("No group: pick and name", [el("div", { class: "grid" }, ids.map((i) => crop(i)))], { type: "group" });
}

async function showUnsure() {
  const rows = await api(`/api/unsure?kind=${S.kind}`);
  S.unsure = new Map(rows.map((r) => [r.detection_id, r.name]));
  const grid = el("div", { class: "grid" }, rows.map((r) => {
    const c = crop(r.detection_id, { score: r.score, who: r.name });
    const yes = el("button", { type: "button", text: `Yes, ${r.name}`, onclick: async () => { await act("/api/accept", { detection_ids: [r.detection_id], name: r.name, kind: S.kind }); showUnsure(); } });
    const no = el("button", { type: "button", text: "No", onclick: async () => { await act(`/api/reject/${r.identity_id}`, { detection_ids: [r.detection_id] }); showUnsure(); } });
    return el("div", {}, [c, el("div", { class: "row" }, [yes, no])]);
  }));
  setMain(rows.length ? "Not sure: set aside, never written to files until you say yes" : "Nothing unsure right now", [grid], { type: "unsure" });
}

async function showHidden() {
  const ids = await api(`/api/hidden?kind=${S.kind}`);
  setMain(ids.length ? "Marked not a face, newest first: pick, then Bring back or type a name" : "Nothing marked not a face",
    [el("div", { class: "grid" }, ids.map((i) => crop(i)))], { type: "hidden" });
}

async function showNames() {
  await loadNames();
  const cards = S.names.map((n) => el("button", { type: "button", class: "card", onclick: () => openName(n) },
    [n.face ? img(n.face) : el("span"), el("strong", { text: n.name }), el("span", { class: "muted", text: ` ${n.accepted || 0} yours, ${n.auto || 0} auto` })]));
  setMain(S.names.length ? "Names" : "No names yet: start with Groups", [el("div", { class: "cards" }, cards)]);
}

async function openName(n) {
  const [auto, acc] = await Promise.all([api(`/api/name/${n.id}?which=auto`), api(`/api/name/${n.id}?which=accepted`)]);
  const ren = el("input", { "aria-label": "New name", value: n.name, maxlength: "80" });
  const tools = el("div", { class: "row" }, [ren,
    el("button", { type: "button", text: "Rename", onclick: async () => { const r = await act(`/api/name/${n.id}/rename`, { name: ren.value }); if (r) toast(`Renamed; ${r.files_to_update} files will update`); } }),
    el("span", { class: "muted", text: `Auto-tag cut-off ${(n.threshold ?? (S.kind === "face" ? 0.55 : 0.6)).toFixed(2)}` }),
    el("button", { type: "button", text: "Stricter", onclick: () => thr(n, +0.03) }),
    el("button", { type: "button", text: "Looser", onclick: () => thr(n, -0.03) })]);
  setMain(n.name, [tools, el("h2", { text: `Auto-tagged (${auto.length}), least sure first` }),
    el("div", { class: "grid" }, auto.map((a) => crop(a.id, { score: a.score }))),
    el("h2", { text: `Yours (${acc.length})` }), el("div", { class: "grid" }, acc.map((a) => crop(a.id)))], { type: "name", id: n.id, name: n.name });
}

async function thr(n, d) {
  const v = Math.min(0.95, Math.max(0.3, (n.threshold ?? (S.kind === "face" ? 0.55 : 0.6)) + d));
  const r = await act(`/api/name/${n.id}/threshold`, { value: +v.toFixed(2) });
  if (r) { n.threshold = v; toast(`Cut-off ${v.toFixed(2)}; ${r.photos_changed} photos changed`); openName(n); }
}

async function act(path, body) {
  try { const r = await api(path, body); status(); return r; } catch (e) { toast(e.message); return null; }
}

function ids() { return [...S.sel]; }
// 12-22 Jason "Can I bulk accept": Unsure = each selected face gets its own suggested name; on a name page an empty
// box means "make the selected auto-tags yours" (same name).
$("b-yes").addEventListener("click", async () => {
  if (!S.sel.size) return toast("Select at least one picture first.");
  const by = new Map();
  ids().forEach((d) => { const n = S.unsure.get(d); if (n) by.set(n, [...(by.get(n) || []), d]); });
  let done = 0;
  for (const [name, dids] of by) { const r = await act("/api/accept", { detection_ids: dids, name, kind: S.kind }); if (r) done += r.accepted; }
  toast(`${done} named`); loadNames(); showUnsure();
});
$("nameinput").addEventListener("input", bar);
$("b-accept").addEventListener("click", async () => {
  const name = $("nameinput").value.trim() || (S.ctx && S.ctx.type === "name" ? S.ctx.name : "");
  if (!S.sel.size) return toast("Select at least one picture first.");
  if (!name) { $("nameinput").focus(); return toast("Type a name first."); }
  const r = await act("/api/accept", { detection_ids: ids(), name, kind: S.kind });
  if (r) { toast(`${name}: ${r.accepted} named, ${r.photos_changed_by_auto} more photos auto-tagged`); $("nameinput").value = ""; S.ctx && S.ctx.type === "name" ? refreshName() : (loadNames(), render()); }
});
$("b-reject").addEventListener("click", async () => { if (S.sel.size && await act(`/api/reject/${S.ctx.id}`, { detection_ids: ids() })) { toast("Removed from this name"); refreshName(); } });
$("b-undo").addEventListener("click", async () => {
  const hid = S.ctx && S.ctx.type === "hidden";
  if (S.sel.size && await act("/api/undo", { detection_ids: ids() })) { toast(hid ? "Back in the unnamed pile" : "Unnamed"); hid ? showHidden() : refreshName(); } });
$("b-hide").addEventListener("click", async () => { if (S.sel.size && await act("/api/not-a-face", { detection_ids: ids() })) { toast("Hidden"); render(); } });
$("b-all").addEventListener("click", () => { document.querySelectorAll(".crop").forEach((b) => { S.sel.add(+b.dataset.id); b.setAttribute("aria-pressed", "true"); }); bar(); });
$("b-none").addEventListener("click", () => { S.sel.clear(); document.querySelectorAll(".crop").forEach((b) => b.setAttribute("aria-pressed", "false")); bar(); });
async function refreshName() { await loadNames(); const n = S.names.find((x) => x.id === S.ctx.id); n ? openName(n) : showNames(); }

function render() { return ({ groups: showGroups, unsure: showUnsure, hidden: showHidden, names: showNames })[S.view]().catch((e) => toast(e.message)); }
document.querySelectorAll("button.kind").forEach((b) => b.addEventListener("click", () => {
  S.kind = b.dataset.kind; document.querySelectorAll("button.kind").forEach((x) => x.setAttribute("aria-pressed", x === b)); loadNames(); render(); }));
document.querySelectorAll("button.view").forEach((b) => b.addEventListener("click", () => {
  S.view = b.dataset.view; document.querySelectorAll("button.view").forEach((x) => x.setAttribute("aria-pressed", x === b)); render(); }));
status().catch(() => {}); loadNames(); render(); setInterval(() => status().catch(() => {}), 15000);
