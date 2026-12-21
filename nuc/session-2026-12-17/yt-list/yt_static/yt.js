// /yt song list (2026-12-17). textContent/createElement only: the page requires Trusted Types.
const H = { "Content-Type": "application/json", "X-Novashare": "1" };
const $ = (id) => document.getElementById(id);
let songs = [], found = {};

async function call(path, body) {
  const r = await fetch(path, body ? { method: "POST", headers: H, body: JSON.stringify(body) } : { headers: H });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || "The list did not answer. Reload the page.");
  return j;
}

function row(s) {
  const li = document.createElement("li");
  li.dataset.key = s.key;
  const box = document.createElement("input");
  box.type = "checkbox"; box.id = "s-" + s.key.replace(/[^A-Za-z0-9_-]/g, "_");
  box.checked = !!found[s.key];
  box.setAttribute("aria-label", "Found " + s.title);
  box.addEventListener("change", async () => {
    try {
      await call("/yt/api/found", { key: s.key, found: box.checked });
      if (box.checked) found[s.key] = Date.now() / 1000; else delete found[s.key];
      li.classList.toggle("done", box.checked); count(); filter();
    } catch (e) { box.checked = !box.checked; say(e.message); }
  });
  const text = document.createElement("div");
  const a = document.createElement("a");
  a.href = s.link; a.target = "_blank"; a.rel = "noopener noreferrer"; a.textContent = s.title;
  const sub = document.createElement("p");
  sub.className = "dim";
  sub.textContent = [s.artists.join(", "), s.album].filter(Boolean).join(", from ") || (s.from === "added" ? "Added by you" : "");
  text.append(a, sub);
  li.append(box, text);
  li.classList.toggle("done", box.checked);
  return li;
}

function say(t) { $("count").textContent = t; }
function count() {
  const n = songs.filter((s) => found[s.key]).length;
  say(`${songs.length - n} to find, ${n} found`);
}
function filter() {
  const q = $("q").value.trim().toLowerCase(), hide = $("hide").checked;
  for (const li of $("list").children) {
    const s = li._s;
    const hit = !q || (s.title + " " + s.artists.join(" ") + " " + s.album).toLowerCase().includes(q);
    li.hidden = !hit || (hide && !!found[s.key]);
  }
}

async function load() {
  const j = await call("/yt/api/list");
  songs = j.songs; found = j.found || {};
  const ol = $("list"); ol.replaceChildren();
  for (const s of songs) { const li = row(s); li._s = s; ol.append(li); }
  count(); filter();
}

$("q").addEventListener("input", filter);
$("hide").addEventListener("change", filter);
$("add").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const t = $("addtext");
  try { const j = await call("/yt/api/add", { text: t.value }); t.value = ""; await load(); if (j.kept) say("Already on the list."); }
  catch (e) { say(e.message); }
});
load().catch((e) => say(e.message));
