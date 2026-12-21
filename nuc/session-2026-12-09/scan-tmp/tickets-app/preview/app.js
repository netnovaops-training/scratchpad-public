/* app.js - the one ticket app, preview (P2-UI-one-ticket-app-beta part 2/8, 2026-12-07; fine-tune round 1 same day:
   Nova default, Summary then Log, Copy for AI, answer pills with icons, List | Cards switch, GPU pictures per colour;
   round 3: the ticket page moved to ticket.js and is a normal page (#t/<No.> swaps the view), cards stack down,
   list rows carry the old page's simple pills).
   Reads window.DATA (data.js, real rows + 3 real tickets dumped from the NUC, secret-scanned) and draws the list and
   the ticket page (ticket.js). Writes are faked here (a toast says so); part 4/7 wires them to POST /api/answer and /note.
   Every ticket string goes through esc() before innerHTML. Design: UNIFIED-DESIGN.md.
   Round 4 (12-07): served by the NUC, rows come from ../api/progress (all tickets, counts worked out here) and each
   ticket from api/ticket/<No.>; anywhere else (file, test server without the API) the data.js sample is used. */
"use strict";
const D = window.DATA, $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
const P = {
  trophy:'<path d="M8 4h8v5a4 4 0 0 1-8 0zM8 6H5v1a3 3 0 0 0 3 3M16 6h3v1a3 3 0 0 1-3 3M12 13v4M8.5 20h7M10 17h4v3h-4z"/>',
  shield:'<path d="M12 3l7 3v5c0 5-3.5 8.5-7 10-3.5-1.5-7-5-7-10V6z"/>', bolt:'<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
  clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>', coin:'<circle cx="12" cy="12" r="9"/><path d="M14.5 9h-3.5a1.5 1.5 0 0 0 0 3h2a1.5 1.5 0 0 1 0 3H9.5M12 7.5v1.5M12 15v1.5"/>',
  ring:'<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="3.5"/>', file:'<path d="M6 3h8l4 4v14H6zM14 3v4h4"/>',
  tool:'<path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.5 2.5-2.4-.6-.6-2.4z"/>',
  globe:'<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>',
  page:'<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 8h8M8 12h8M8 16h5"/>', box:'<path d="M3 7l9-4 9 4v10l-9 4-9-4zM3 7l9 4 9-4M12 11v10"/>',
  code:'<path d="M8 8l-4 4 4 4M16 8l4 4-4 4M14 5l-4 14"/>', link:'<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
  question:'<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.3-1 .9-1 1.7M12 17h.01"/>', check:'<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.5 2.5L16 9.5"/>',
  warn:'<path d="M12 3l10 18H2zM12 10v4M12 17h.01"/>', filter:'<path d="M4 6h16M7 12h10M10 18h4"/>', plus:'<path d="M12 5v14M5 12h14"/>',
  back:'<path d="M15 5l-7 7 7 7"/>', moon:'<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>', search:'<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>',
  x:'<path d="M6 6l12 12M18 6L6 18"/>', chev:'<path d="M6 9l6 6 6-6"/>', list:'<path d="M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01"/>',
  spark:'<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5L18 18M6 18l2.5-2.5M15.5 8.5L18 6"/>',
  // answer icons (Jason 12-07): simple line SVG, take the pill colour (currentColor)
  good:'<path d="M7 11v9H4v-9zM7 11l4-8a2 2 0 0 1 2 2v4h5.5a2 2 0 0 1 2 2.3l-1.2 7A2 2 0 0 1 17.3 20H7"/>',
  bad:'<g transform="rotate(180 12 12)"><path d="M7 11v9H4v-9zM7 11l4-8a2 2 0 0 1 2 2v4h5.5a2 2 0 0 1 2 2.3l-1.2 7A2 2 0 0 1 17.3 20H7"/></g>',
  meh:'<circle cx="12" cy="12" r="9"/><path d="M8 15h8M9 9.5h.01M15 9.5h.01"/>',
  nist:'<path d="M12 3l7 3v5c0 5-3.5 8.5-7 10-3.5-1.5-7-5-7-10V6z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>',
  clown:'<circle cx="12" cy="13" r="7"/><circle cx="12" cy="14" r="1.8"/><path d="M9 17.2c1.8 1.3 4.2 1.3 6 0M9.5 11h.01M14.5 11h.01M5 8.5a2.5 2.5 0 1 1 3-3.5M19 8.5a2.5 2.5 0 1 0-3-3.5"/>',
  risk:'<path d="M12 3l10 18H2zM12 10v4M12 17h.01"/>',
  // topic icons for choices (12-07 round 2: more so they don't get stale)
  fast:'<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>', slow:'<path d="M7 3h10M7 21h10M8 3c0 5 8 6 8 9s-8 4-8 9M16 3c0 5-8 6-8 9"/>',
  cost:'<circle cx="12" cy="12" r="9"/><path d="M14.5 9h-3.5a1.5 1.5 0 0 0 0 3h2a1.5 1.5 0 0 1 0 3H9.5M12 7.5v1.5M12 15v1.5"/>',
  free:'<path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="8.5" r="1.3"/>', undo:'<path d="M9 14L4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-3"/>',
  oneway:'<path d="M4 12h14M13 6l6 6-6 6"/><path d="M4 7v10"/>', auto:'<rect x="5" y="8" width="14" height="11" rx="3"/><path d="M12 4v4M9 13h.01M15 13h.01M10 16.5h4"/>',
  hand:'<path d="M8 13V6a1.5 1.5 0 0 1 3 0v5M11 11V4.5a1.5 1.5 0 0 1 3 0V11M14 11V6a1.5 1.5 0 0 1 3 0v8a7 7 0 0 1-7 7 6 6 0 0 1-5-3l-2.5-4a1.5 1.5 0 0 1 2.5-1.6L8 15"/>',
  ask:'<path d="M4 5h16v11H9l-5 4z"/><path d="M8 9.5h8M8 12.5h5"/>', later:'<rect x="3.5" y="5" width="17" height="15" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
  lock:'<rect x="5" y="10.5" width="14" height="10" rx="2"/><path d="M8 10.5V7a4 4 0 0 1 8 0v3.5"/>', backup:'<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v12c0 1.7 3.1 3 7 3s7-1.3 7-3V6M5 12c0 1.7 3.1 3 7 3s7-1.3 7-3"/>',
  copy:'<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/>',
  rocket:'<path d="M12 2.5c3 2 4.5 5.5 4.5 9.5l-1.5 4h-6L7.5 12c0-4 1.5-7.5 4.5-9.5z"/><circle cx="12" cy="9.5" r="1.6"/><path d="M9 16l-2.5 4.5L9.5 19M15 16l2.5 4.5-3-1.5M12 18v3"/>',
  cards:'<rect x="3" y="5" width="8" height="14" rx="2"/><rect x="13" y="5" width="8" height="14" rx="2"/>',
};
// What each answer mark means; the word is shown next to the icon so meaning never rests on colour alone.
// Six main marks + topic marks. [word, pill colour]. Parsed from "[name]" in a choice; unknown names are ignored.
const MARK = {good:["Good","#2f9a5c"], bad:["Bad","#e5384a"], meh:["Either way","#8a90a6"], nist:["Keeps NIST + clean code","#3d7bff"],
  risk:["Risky","#f08a24"], clown:["Clown option","#e0457b"],
  fast:["Fastest","#e8b200"], slow:["Takes a while","#a07a3c"], cost:["Costs money","#c9a75e"], free:["Free","#2fa89a"], undo:["Easy to undo","#4aa3d8"],
  oneway:["Can't undo","#c0392b"], auto:["Automatic","#7a5cff"], hand:["You do it by hand","#b06a3b"], ask:["Ask someone","#2d9cdb"],
  later:["Later","#7f8c8d"], lock:["Private","#8a8ff0"], backup:["Keeps a backup","#3c9d5d"]};
const ic = n => `<svg class="i" viewBox="0 0 24 24" aria-hidden="true">${P[n]}</svg>`;
const fm = m => m == null ? "not logged" : m >= 60 ? `${Math.floor(m/60)} h ${Math.round(m%60)} min` : `${Math.max(1, Math.round(m))} min`;
const ft = n => n >= 1e9 ? (n/1e9).toFixed(1)+"B" : n >= 1e6 ? (n/1e6).toFixed(1)+"M" : n >= 1e3 ? (n/1e3).toFixed(n >= 1e4 ? 0 : 1)+"k" : String(n);
const toast = msg => { const t = $("#toast"); t.textContent = msg; t.hidden = false; clearTimeout(toast.t); toast.t = setTimeout(() => t.hidden = true, 2600); };
const STATUS = {"Open":"open", "In Progress":"going", "Blocked":"blocked", "Verified":"done", "Next":"going"};
const stWord = s => s === "Verified" ? "Closed" : s === "In Progress" ? "In progress" : s;
const stIcon = s => s === "Blocked" ? "warn" : s === "Verified" ? "check" : s === "In Progress" ? "spark" : "clock";
const SIZES = [["quick","Quick, 15 min or less"],["break","Break, 30 min or less"],["planned","Planned, 2 h or less"],["project","Project, over 2 h"]];
const SORTS = [["left","Time left, shortest first"],["sec","Security score, highest first"],["pri","Priority, highest first"],["id","Newest first"],
  ["upd","Recently updated first"],["made","Newest made first"],["old","Oldest made first"]];   // 12-09 time sorts
// 12-09 (Jason: "sort/filter by time"): "Last updated" chips, one at a time; age in days from row.upd (YYYY-MM-DD).
const WHEN = [["today","Today"],["week","Last 7 days"],["month","Last 30 days"],["older","Older"]];
const ageDays = s => s ? Math.floor((Date.now() - new Date(s + "T12:00:00")) / 864e5) : 1e9;
const whenOk = (x, w) => { const d = ageDays(x.upd); return w === "today" ? d <= 0 : w === "week" ? d <= 7 : w === "month" ? d <= 30 : d > 30; };
const TAGS = [["troubleshoot","Troubleshooting","var(--t-troubleshoot)","down"],["fix","Programming","var(--t-fix)","up"],["security","Security","var(--t-security)","work"],["speed","Speed","var(--t-speed)","finish"],["brainstorm","Brainstorming","var(--t-brainstorm)","sky"]];
const LANG = {py:"#3572A5",js:"#e8cf3a",md:"#2b5fb3",bash:"#5aa83a",html:"#e34c26",css:"#7a4fbf",txt:"#9a9a9a",powershell:"#4d8ef7",yaml:"#cb171e",json:"#8a8a8a",docker:"#2f6f84",caddy:"#1f88c0",cmd:"#9bbf20",rust:"#dea584",other:"#777"};
// Round 8 (Jason 12-08: "have each device as a sub section that filters just for that device"): device chips under the
// tabs. Row "dev" = the Target Device / Env field as a list (tickets_v2.device); "" = every ticket.
const DEVS = ["NUC","PC","Pi 5","NAS","All machines","Other"];
// Round 8b (Jason 12-08): each device chip has its own solid colour, always (Pi red-orange, NUC purple, PC blue, NAS green).
// 12-08 later: every chip is filled (Jason: "fill the rest of the chips"); All devices = black on Pure, gold on Nova.
const DEVC = {"":"any", "NUC":"nuc", "PC":"pc", "Pi 5":"pi", "NAS":"nas", "All machines":"all", "Other":"other"};
const devOf = x => x.dev && x.dev.length ? x.dev : ["Other"];
const S = { tab:"Open", dev:"", size:new Set(), hasQ:false, sort:"left", when:"", q:"", more:40 };   // 12-08: cards only (WAS view: list|cards in localStorage); `more` = how many cards are shown
// Part 4/8 (12-08): tab, size chips, "has questions" and sort are remembered (search is not). Unknown values are dropped.
try { const f = JSON.parse(localStorage.getItem("tickets-filters") || "{}");
  if (["Open","Closed","In Progress","Blocked","All"].includes(f.tab)) S.tab = f.tab;
  if (Array.isArray(f.size)) f.size.filter(k => ["quick","break","planned","project"].includes(k)).forEach(k => S.size.add(k));
  S.hasQ = f.hasQ === true; if (["left","sec","pri","id","upd","made","old"].includes(f.sort)) S.sort = f.sort;
  if (WHEN.some(([k]) => k === f.when)) S.when = f.when;
  if (DEVS.includes(f.dev)) S.dev = f.dev; } catch {}
const saveFilters = () => { try { localStorage.setItem("tickets-filters", JSON.stringify({tab:S.tab, dev:S.dev, size:[...S.size], hasQ:S.hasQ, sort:S.sort, when:S.when})); } catch {} };
// A picture for a seed from one colour's pool (old garden set + GPU set), stable per seed.
const ROLE_OF = {"Blocked":"down", "In Progress":"work", "Next":"up", "Open":"sky", "Verified":"finish"};
const ROLE_C = {down:"var(--t-troubleshoot)", up:"var(--t-fix)", work:"var(--t-security)", finish:"var(--t-speed)", sky:"var(--t-brainstorm)"};
const img = (seed, role = "sky") => { const c = (D.pool || {})[role] || []; let h = 7; for (const ch of String(seed)) h = (h*31 + ch.charCodeAt(0)) >>> 0; return c.length ? c[h % c.length] : ""; };


// ------------------------------------------------------------------ list
// afk 12-09: a "Next" ticket (tickets.py status, also settable from the phone with ticket_write) matched no tab but All
// and was left out of every count; it now belongs to In progress, like the "Now (Next and In Progress)" block of TODO.md
const tabOf = s => s === "Next" ? "In Progress" : s;
const inTab = x => S.tab === "All" || (S.tab === "Closed" ? x.closed : !x.closed && tabOf(x.status) === S.tab);
function rowsNow(){
  let r = D.rows.filter(inTab);
  if (S.dev) r = r.filter(x => devOf(x).includes(S.dev));
  if (S.size.size) r = r.filter(x => S.size.has(x.block));
  if (S.hasQ) r = r.filter(x => x.qopen > 0);
  if (S.when) r = r.filter(x => whenOk(x, S.when));
  if (S.q) { const w = S.q.toLowerCase().split(/\s+/); r = r.filter(x => w.every(t => (x.id+" "+x.title+" "+x.tags.join(" ")+" "+(x.problem||"")+" "+(x.name||"")).toLowerCase().includes(t))); }
  const k = {left: x => x.left || 1e9,   // 12-09: 0 = no time set (Effort "?") or all parts done: sort last, not first
    sec: x => -(x.sec||0), pri: x => -(x.pri||0), id: x => -x.id,
    upd: x => ageDays(x.upd), made: x => ageDays(x.made), old: x => x.made ? -ageDays(x.made) : 1e9}[S.sort];
  return r.sort((a, b) => k(a) - k(b));
}
// 12-09: the date the current time sort/filter is about, on the card (nothing when no date sort/filter is on).
const dateNote = x => { const made = S.sort === "made" || S.sort === "old", d = made ? x.made : x.upd;
  return (made || S.sort === "upd" || S.when) && d ? `, ${made ? "made" : "updated"} ${when(d + "T12:00:00")}` : ""; };
const parts = x => `${x.progress.done} of ${x.progress.total} part${x.progress.total===1?"":"s"}`;
function drawList(){
  const c = D.counts; saveFilters();
  // afk 12-09: this counts every ticket not closed (Open + Next + In progress + Blocked), so "963 open" contradicted the
  // Open tab (532); "to do" names what it counts
  $("#facts").innerHTML = `<li>${ic("list")}<b>${c.open}</b> to do</li><li>${ic("check")}<b>${c.status.Verified}</b> completed</li><li>${ic("shield")}<b>${c.sec8}</b> security 8 or more</li><li>${ic("warn")}<b>${c.status.Blocked}</b> blocked</li>${c.qwait ? `<li><button type="button" class="link" data-waitq>${c.qwait} need your answer</button></li>` : ""}`;
  // 12-08 (Jason: "Put completed next to open"): Completed is the 2nd tab (WAS 4th, named Closed)
  const tabs = [["Open",c.status.Open],["Closed",c.status.Verified],["In Progress",c.status["In Progress"]],["Blocked",c.status.Blocked],["All",c.open+c.status.Verified]];
  $("#tabs").innerHTML = tabs.map(([k,n]) => `<button type="button" data-tab="${k}" aria-pressed="${S.tab===k}">${k === "Closed" ? "Completed" : stWord(k)}<em>${n}</em></button>`).join("");
  const inT = D.rows.filter(inTab), dn = d => inT.filter(x => devOf(x).includes(d)).length;
  $("#devs").innerHTML = [["", "All devices", inT.length], ...DEVS.map(d => [d, d === "All machines" ? "Every machine" : d, dn(d)])]
    .filter(([k,,n]) => !k || n || S.dev === k).map(([k,l,n]) => `<button type="button" class="chip dev-${DEVC[k]}" data-dev="${k}" aria-pressed="${S.dev===k}">${l}<em>${n}</em></button>`).join("");
  const n = S.size.size + (S.hasQ ? 1 : 0) + (S.sort !== "left" ? 1 : 0) + (S.when ? 1 : 0);
  $("#filterb").innerHTML = `${ic("filter")}Filter${n ? `<span class="n">${n}</span>` : ""}`;
  const r = rowsNow();
  $("#count").textContent = `${r.length} shown${D.live ? "" : " from the preview sample"}`;
  // Cards are the only view (Jason 12-08: "Let cards be the only way people enjoy the ticket main page and turn off
  // list"). WAS a List/Cards switch with list rows by default. 40 at a time; "Show 40 more" adds the next 40.
  if (!r.length) { $("#rows").innerHTML = `<li class="empty">Nothing matches. Clear the search or a filter.</li>`; return; }
  const list = r.slice(0, S.more).map(x => { const role = ROLE_OF[x.closed ? "Verified" : x.status] || "sky";
    return {id:x.id, img:img(x.id, role), c:ROLE_C[role], badge: x.closed ? "Completed" : stWord(x.status), k2:`No. ${x.id}, security ${x.sec ?? "-"}${dateNote(x)}`,
      big: x.closed ? "" : x.left ? `${fm(x.left)} left` : x.budget ? "All parts done" : "Time not set",   // 12-09 Jason: "Why do these report 1 min" (fm shows 0 as 1 min)
      title:x.title, deco: x.closed ? decals(x.res) : "", why: x.closed && x.fixed ? x.fixed : `${parts(x)}${x.qopen ? `, ${x.qopen} question${x.qopen>1?"s":""} for you` : ""}`}; });
  const left = r.length - list.length;
  $("#rows").innerHTML = `<li class="deck">${cards(list, "link")}${left > 0 ? `<button type="button" class="btn more" data-more>Show ${Math.min(40, left)} more <span class="dim">(${left} not shown)</span></button>` : ""}</li>`;
}

// ------------------------------------------------------------------ live data (round 4)
// Counts the list header needs, from the rows (the API sends rows only).
function countRows(rows){
  // afk 12-09: qwait = blocked tickets with an open question (380 of 424 that day): they wait on Jason, not on work
  const st = {Blocked:0, Open:0, "In Progress":0, Verified:0}; let open = 0, sec8 = 0, qwait = 0;
  for (const r of rows) { if (r.closed) st.Verified++; else { open++; if (st[tabOf(r.status)] != null) st[tabOf(r.status)]++; if ((r.sec || 0) >= 8) sec8++; if (r.status === "Blocked" && r.qopen > 0) qwait++; } }
  return {open, sec8, qwait, status:st};
}
async function loadRows(){
  try { const r = await fetch("api/progress", {credentials:"same-origin", headers:{Accept:"application/json"}});
    const j = r.ok ? await r.json() : null; if (!Array.isArray(j?.rows) || !j.rows.length) return;
    D.rows = j.rows; D.counts = countRows(j.rows); D.live = true; DOMS = null; drawList();
  } catch { /* no API here (file or plain test server): keep the sample */ }
}
// One ticket from the API, kept for the session; false when there is no API or no such ticket (the sample is used).
async function loadTicket(id){
  if ((D.full ||= {})[id]) return true;
  try { const r = await fetch(`api/ticket/${id}`, {credentials:"same-origin", headers:{Accept:"application/json"}});
    if (!r.ok || !(r.headers.get("content-type") || "").includes("json")) return false; const j = await r.json();
    if (!j.case) return false; D.full[id] = j; return true;
  } catch { return false; }
}
// PDF (round 4, download only): fetch so the button can say "Making PDF..." (the first build takes a few seconds on the Pi).
async function getPdf(b){
  const id = b.dataset.pdf, span = b.querySelector("span"), was = span.textContent; b.disabled = true; span.textContent = "Making PDF..."; toast("Making the PDF. This takes a few seconds the first time.");
  try { const r = await fetch(`api/ticket/${id}/pdf`, {credentials:"same-origin"});
    if (!r.ok || !(r.headers.get("content-type") || "").includes("pdf")) throw new Error(r.status);
    const u = URL.createObjectURL(await r.blob()), a = document.createElement("a"); a.href = u; a.download = b.dataset.file; document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(u), 60000); toast("PDF downloaded.");
  } catch { toast("Could not make the PDF. Try again in a minute."); }
  b.disabled = false; span.textContent = was;
}

// Share links (part 4/5, 12-08, Jason: "Expiring link"): a 7-day public PDF copy without "Your notes" and "Asked
// Hermes". The server keeps only a hash of each link, so the full link is shown once, right after it is made.
const when = s => new Date(s).toLocaleDateString(undefined, {month:"short", day:"numeric"});
async function drawShares(id){
  const ul = $("#s-list"); ul.innerHTML = `<li class="dim">Loading...</li>`;
  try { const r = await fetch(`api/ticket/${id}/shares`, {credentials:"same-origin", headers:{Accept:"application/json"}}); if (!r.ok) throw 0; const a = await r.json();
    ul.innerHTML = a.length ? a.map(x => `<li><span>Made ${when(x.created)}, ends ${when(x.expires)}</span><button type="button" class="btn" data-unshare="${esc(x.id)}">Stop sharing</button></li>`).join("")
      : `<li class="dim">No live links. Make one above.</li>`;
  } catch { ul.innerHTML = `<li class="dim">Could not load the links.</li>`; }
}
function openShare(id){ const d = $("#share"); d.dataset.id = id; $("#s-new").hidden = true; $("#s-url").value = ""; d.showModal(); drawShares(id); }
async function makeLink(b){
  const id = $("#share").dataset.id, was = b.textContent; b.disabled = true; b.textContent = "Making the PDF...";
  try { const j = await post(`api/ticket/${id}/share`, {}); $("#s-url").value = j.url; $("#s-new").hidden = false; $("#s-url").select(); toast(`Link made. It ends ${when(j.expires)}.`); drawShares(id); }
  catch (e) { toast(`Could not make the link: ${e.message}.`); }
  b.disabled = false; b.textContent = was;
}
function copyLink(){ const v = $("#s-url").value; (navigator.clipboard?.writeText(v) || Promise.reject()).then(() => toast("Link copied."), () => { $("#s-url").select(); toast("Select the link and copy it."); }); }
async function stopLink(b){
  const id = $("#share").dataset.id; b.disabled = true;
  try { await post(`api/ticket/${id}/unshare`, {id: b.dataset.unshare}); $("#s-new").hidden = true; toast("Stopped. That link no longer opens."); }
  catch (e) { toast(`Could not stop it: ${e.message}.`); }
  drawShares(id);
}

// ------------------------------------------------------------------ writes (part 4/8, 12-08)
// Real when the page runs on the NUC (D.live = rows came from the API); anywhere else the old "preview: not sent"
// toast. The server checks owner, same-origin and JSON (todo_api.do_POST) and every field (beta_preview.handle_post).
async function post(url, body){
  const r = await fetch(url, {method:"POST", credentials:"same-origin", headers:{"Content-Type":"application/json", Accept:"application/json"}, body:JSON.stringify(body)});
  let j = {}; try { j = await r.json(); } catch {}
  if (!r.ok) throw new Error(j.error || `the server answered ${r.status}`);
  return j;
}
// Re-read one ticket after a write and redraw it where it is (the saved answer / note shows from the file, not a guess).
async function refreshTicket(id){
  delete (D.full || {})[id]; await loadTicket(id);
  if ($("#tk").dataset.id == id) { const y = scrollY; drawTicket(id); fitPeeks($("#tk")); scrollTo(0, y); }
}
// Busy state for a write button: disabled + label while waiting; give it back on failure.
const busy = (b, on, label) => { if (!b) return; if (on) { b.dataset.was = b.innerHTML; b.textContent = label; } else if (b.dataset.was) b.innerHTML = b.dataset.was; b.disabled = on; };
async function sendAnswer(i, text, btn, li){
  const id = $("#tk").dataset.id, q = D.full?.[id]?.case?.questions?.[i];
  if (!D.live || !q) {   // sample data: show it, send nothing
    li.classList.add("done"); li.querySelector(".opts")?.remove(); li.querySelector(".answer").outerHTML = `<span class="dim">Answered: ${esc(text)}</span>`;
    toast("Answered (preview: not sent)."); return; }
  busy(btn, true, "Saving");
  try { await post(`api/ticket/${id}/answer`, {q:+i, text, stem:String(q.q || "").slice(0, 60)}); await refreshTicket(id); toast("Answer saved to the ticket."); }
  catch (e) { busy(btn, false); li.querySelectorAll(".opt").forEach(b => { b.disabled = false; b.classList.remove("on"); }); toast(`Not saved: ${e.message}.`); }
}
async function sendNote(btn){
  const ta = $("#note"), text = ta.value.trim(), kind = document.querySelector("[data-nk][aria-pressed=true]")?.dataset.nk || "";
  if (!text) { ta.focus(); toast("Write the note first."); return; }
  const id = $("#tk").dataset.id;
  if (!D.live || !D.full?.[id]) { ta.value = ""; toast("Note added (preview: not sent)."); return; }
  busy(btn, true, "Saving");
  try { await post(`api/ticket/${id}/note`, {text, kind}); await refreshTicket(id); toast("Note added to the ticket."); }
  catch (e) { busy(btn, false); toast(`Not saved: ${e.message}.`); }
}
// Part 6/8 Ask Hermes: write the question, then poll the light /asks endpoint every 5 s (up to 5 min) and redraw
// only the Q&A list (the textarea and scroll stay put). The answer is written by ticket_ask.py on the NUC.
let askPoll = 0;
async function sendAsk(btn){
  const ta = $("#ask-q"), text = ta.value.trim(), id = $("#tk").dataset.id;
  if (!text) { ta.focus(); toast("Write a question first."); return; }
  if (!D.live || !D.full?.[id]) { ta.value = ""; toast("Asked (preview: not sent)."); return; }
  busy(btn, true, "Asking");
  try { await post(`api/ticket/${id}/ask`, {text}); busy(btn, false); ta.value = "";
    await pollAsks(id, true); $("#ask-msg").textContent = "Asked. Hermes is thinking; the answer shows below in about a minute."; }
  catch (e) { busy(btn, false); toast(`Not asked: ${e.message}.`); }
}
async function pollAsks(id, now){
  clearInterval(askPoll); const t0 = Date.now();
  const tick = async () => {
    if ($("#tk").hidden || $("#tk").dataset.id != id || !$("#qa")) return clearInterval(askPoll);
    let a; try { const r = await fetch(`api/ticket/${id}/asks`, {credentials:"same-origin", headers:{Accept:"application/json"}}); if (!r.ok) return; a = await r.json(); } catch { return; }
    if (D.full?.[id]) D.full[id].asks = a;
    const html = a.slice().reverse().map(qaItem).join("");
    if ($("#qa").innerHTML !== html) $("#qa").innerHTML = html;
    const waiting = a.some(x => !x.answer && !x.failed);
    if (!waiting || Date.now() - t0 > 300000) { clearInterval(askPoll);
      if (!now) $("#ask-msg").textContent = waiting ? "Still thinking. The answer is saved to the ticket when it comes; check back later."
        : a.at(-1)?.answer ? "Hermes answered." : "Hermes could not answer yet. It tries again within 30 minutes."; }
    now = false;
  };
  await tick(); if ((D.full?.[id]?.asks || []).some(x => !x.answer && !x.failed)) askPoll = setInterval(tick, 5000);
}
// 12-08 trophy Re-judge / Restore (Jason: "a # for each trophy ... restored ... an arrow either way"). Re-judge keeps
// the old AI score on the server (Prev line) and starts the judge for that badge; the page re-reads the ticket every
// 5 s for up to 3 min until the badge has a score, then shows it with an arrow against the old one.
let judgePoll = 0;
async function sendJudge(btn, kind){
  const id = btn.dataset.id, n = +btn.dataset[kind];
  if (!D.live || !D.full?.[id]) { toast("Preview: not sent."); return; }
  busy(btn, true, kind === "rejudge" ? "Judging" : "Restoring");
  // keep the badge section open after the redraw (12-08 r7: it folded shut after Re-judge)
  const openSix = () => { const b = $("#tk .rmore"); if (b && b.getAttribute("aria-expanded") !== "true") toggleSix(b); };
  try { const j = await post(`api/ticket/${id}/${kind}`, {n}); await refreshTicket(id); openSix();
    if (kind === "restore") { toast(`Badge #${n} is back to ${j.score}.`); return; }
    toast(`Badge #${n} is being judged again. About a minute.`); clearInterval(judgePoll); const t0 = Date.now();
    judgePoll = setInterval(async () => {
      if ($("#tk").hidden || $("#tk").dataset.id != id || Date.now() - t0 > 180000) return clearInterval(judgePoll);
      delete D.full[id]; await loadTicket(id); const r = D.full?.[id]?.results?.[n - 1];
      if (r && r.score != null) { clearInterval(judgePoll); await refreshTicket(id); openSix();
        toast(`Badge #${n}: ${r.score}${r.prev != null ? (r.score > r.prev ? `, up from ${r.prev}` : r.score < r.prev ? `, down from ${r.prev}` : ", same as before") : ""}.`); }
    }, 5000); }
  catch (e) { busy(btn, false); toast(`Not done: ${e.message}.`); }
}
async function sendNew(btn){
  const title = $("#n-title").value.trim(); if (!title) { $("#n-title").focus(); toast("Give the ticket a title first."); return; }
  const body = {title, pri:$("#n-pri").value.slice(0, 2), cat:$("#n-cat").value, issue:$("#n-issue").value.trim()};
  if (!D.live) { $("#new").close(); toast(`Created "${title}" (preview: not saved).`); return; }
  busy(btn, true, "Creating");
  try { const j = await post("api/new", body); busy(btn, false); $("#new").close();
    ["#n-title", "#n-issue"].forEach(s => $(s).value = ""); toast(`Created No. ${j.id}.`);
    await loadRows(); location.hash = "t/" + j.id; }
  catch (e) { busy(btn, false); toast(`Not created: ${e.message}.`); }
}

// Ticket | Screenshots tabs (round 5): ARIA tabs, arrow keys move between them.
function showTab(k, focus){
  document.querySelectorAll("[data-ttab]").forEach(b => { const on = b.dataset.ttab === k; b.setAttribute("aria-selected", on); b.tabIndex = on ? 0 : -1; if (on && focus) b.focus(); });
  $("#tp-t").hidden = k !== "t"; $("#tp-s").hidden = k !== "s"; if (k === "t") fitPeeks($("#tk"));
}

// ------------------------------------------------------------------ ticket view (a normal page, round 3)
let listY = 0, want = null;
async function openTicket(id){
  const tk = $("#tk"); if (!tk.hidden && tk.dataset.id == id) return;
  want = id; await loadTicket(id); if (want !== id) return;   // a later tap won while this one loaded
  if (!caseFor(id)) { toast(`No. ${id} is not in the preview sample.`);   // stay where we were (WAS: hash "" closed the open ticket)
    history.replaceState(null, "", tk.hidden ? location.pathname + location.search : "#t/" + tk.dataset.id); return; }
  if (tk.hidden) listY = scrollY;
  drawTicket(id); tk.dataset.id = id; $(".app").hidden = true; tk.hidden = false;
  document.title = `No. ${id}: Tickets`; scrollTo(0, 0); fitPeeks(tk);
  tk.querySelector("[data-close]").focus({preventScroll:true});
  if (D.live && (D.full?.[id]?.asks || []).some(x => !x.answer && !x.failed)) pollAsks(id);   // part 6/8: an answer is on its way
}
function closeTicket(){
  const tk = $("#tk"); if (tk.hidden) return;
  tk.hidden = true; $(".app").hidden = false; document.title = "Tickets"; scrollTo(0, listY);
  const r = document.querySelector(`#rows [data-id="${tk.dataset.id}"]`); r && r.focus({preventScroll:true});
}
function route(){ const m = location.hash.match(/^#t\/(\d+)$/); if (m) openTicket(+m[1]); else { want = null; closeTicket(); } }

// ------------------------------------------------------------------ sheets
function drawFilter(){
  const byPage = {}; for (const r of D.rows) { const k = r.address?.[0] || "No page"; (byPage[k] ||= {n:0, open:0}).n++; if (!r.closed) byPage[k].open++; }
  const pages = Object.entries(byPage).sort((a,b) => b[1].n - a[1].n).slice(0,8), mx = pages[0]?.[1].n || 1;
  $("#filter .body").innerHTML = `
    <h3>Size</h3><div class="chips">${SIZES.map(([k,l]) => `<button type="button" class="chip" data-size="${k}" aria-pressed="${S.size.has(k)}">${l}</button>`).join("")}</div>
    <h3>Questions</h3><div class="chips"><button type="button" class="chip" data-hasq aria-pressed="${S.hasQ}">${ic("question")}Has questions for me</button></div>
    <h3>Last updated</h3><div class="chips">${WHEN.map(([k,l]) => `<button type="button" class="chip" data-when="${k}" aria-pressed="${S.when===k}">${l}</button>`).join("")}</div>
    <label class="field"><span>Sort</span><select id="sort">${SORTS.map(([k,l]) => `<option value="${k}"${S.sort===k?" selected":""}>${l}</option>`).join("")}</select></label>
    <h3>Work by page</h3><ul class="pages">${pages.map(([k,v]) => `<li><span>${esc(k)}</span><span class="dim">${v.open} open of ${v.n}</span><span class="bar"><i style="width:${100*v.n/mx}%"></i></span></li>`).join("")}</ul>
    <div class="sheet-act"><button type="button" class="btn" data-clear>Clear filters</button><button type="button" class="btn solid" data-done>Show tickets</button></div>`;
}

// ------------------------------------------------------------------ events
function copyAI(id){
  const txt = aiPrompt(caseFor(id)), done = () => toast("Copied. Paste it into Claude Code.");
  (navigator.clipboard?.writeText(txt) || Promise.reject()).then(done, () => { const a = document.createElement("textarea"); a.value = txt; document.body.append(a); a.select();
    try { document.execCommand("copy"); done(); } catch { toast("Copy failed. Select the text by hand."); } a.remove(); });
}
document.addEventListener("click", e => {
  const t = e.target.closest("button,a"); if (!t) return;
  if (t.classList.contains("sh")) toggleSec(t);
  else if (t.classList.contains("peekb")) togglePeek(t);
  else if (t.classList.contains("rmore")) toggleSix(t);
  else if (t.dataset.tab) { S.tab = t.dataset.tab; S.more = 40; drawList(); }
  else if ("waitq" in t.dataset) { S.tab = "Blocked"; S.hasQ = true; S.more = 40; drawList(); const tb = $("#tabs [aria-pressed=true]"); tb?.focus(); tb?.scrollIntoView({block:"nearest", inline:"nearest"}); }
  else if (t.dataset.dev != null && t.closest("#devs")) { S.dev = t.dataset.dev; S.more = 40; drawList(); }
  else if (t.classList.contains("row") || (t.classList.contains("card") && t.dataset.id)) location.hash = "t/" + t.dataset.id;
  else if (t.dataset.tag) location.href = "../../theme-builds/mag4/index.html?cards=1";
  else if (t.id === "filterb") { drawFilter(); $("#filter").showModal(); }
  else if (t.dataset.size) { S.size.has(t.dataset.size) ? S.size.delete(t.dataset.size) : S.size.add(t.dataset.size); t.setAttribute("aria-pressed", S.size.has(t.dataset.size)); drawList(); }
  else if (t.dataset.when) { S.when = S.when === t.dataset.when ? "" : t.dataset.when; S.more = 40; drawFilter(); drawList(); }
  else if ("hasq" in t.dataset) { S.hasQ = !S.hasQ; t.setAttribute("aria-pressed", S.hasQ); drawList(); }
  else if ("clear" in t.dataset) { S.size.clear(); S.hasQ = false; S.sort = "left"; S.when = ""; drawFilter(); drawList(); }
  else if ("done" in t.dataset || "shut" in t.dataset) t.closest("dialog").close();
  else if (t.id === "newb") $("#new").showModal();
  else if ("create" in t.dataset) sendNew(t);
  else if ("nova" in t.dataset || t.id === "novab") setNova(!document.documentElement.classList.contains("nova"));
  else if ("close" in t.dataset) { history.pushState(null, "", location.pathname + location.search); route(); }   // always the list (WAS history.back(): from a linked ticket it went to the previous ticket)
  else if (t.dataset.answer != null) { const ta = $("#a" + t.dataset.answer); if (!ta.value.trim()) { ta.focus(); toast("Write an answer first."); return; }
    sendAnswer(+t.dataset.answer, ta.value.trim(), t, t.closest("li")); }
  else if (t.dataset.copy) copyAI(t.dataset.copy);
  else if (t.dataset.pdf) getPdf(t);
  else if (t.dataset.share) openShare(t.dataset.share);   // part 4/5 share links
  else if ("mklink" in t.dataset) makeLink(t);
  else if ("copylink" in t.dataset) copyLink();
  else if (t.dataset.unshare) stopLink(t);
  else if (t.dataset.ttab) showTab(t.dataset.ttab, true);
  else if (t.dataset.shot) { const d = $("#shotd"); d.querySelector("img").src = t.dataset.shot; d.querySelector("img").alt = t.dataset.cap; d.querySelector("p").textContent = t.dataset.cap; d.showModal(); }
  else if (t.dataset.kw) { S.q = t.dataset.kw; $("#q").value = S.q; S.tab = "All"; history.pushState(null, "", location.pathname + location.search); route(); drawList(); scrollTo(0, 0); }
  else if (t.dataset.pick != null) { const li = t.closest("li"), txt = t.querySelector(".opt-text").textContent.replace(/\s+/g, " ").trim();
    li.querySelectorAll(".opt").forEach(b => b.disabled = true); t.classList.add("on"); sendAnswer(+t.dataset.pick, txt, null, li); }
  else if (t.dataset.nk) { const on = t.getAttribute("aria-pressed") !== "true";   // note kind: one or none
    document.querySelectorAll("[data-nk]").forEach(b => b.setAttribute("aria-pressed", "false")); t.setAttribute("aria-pressed", on); }
  else if ("more" in t.dataset) { S.more += 40; drawList(); }
  else if ("note" in t.dataset) sendNote(t);
  else if ("ask" in t.dataset) sendAsk(t);
  else if ("rejudge" in t.dataset) sendJudge(t, "rejudge");   // 12-08 trophy re-judge
  else if ("restore" in t.dataset) sendJudge(t, "restore");
});
document.addEventListener("change", e => { if (e.target.id === "sort") { S.sort = e.target.value; drawList(); } });
document.addEventListener("keydown", e => { if (/^Arrow(Left|Right)$/.test(e.key) && e.target.dataset?.ttab) { showTab(e.target.dataset.ttab === "t" ? "s" : "t", true); e.preventDefault(); } });
document.addEventListener("keydown", e => { if (e.key === "Escape" && !$("#tk").hidden && !document.querySelector("dialog[open]")) $("[data-close]").click(); });
$("#q").addEventListener("input", e => { S.q = e.target.value.trim(); S.more = 40; drawList(); });
addEventListener("hashchange", route);

function setNova(on){ document.documentElement.classList.toggle("nova", on); try { localStorage.setItem("tickets-nova", on ? "1" : "0"); } catch {}
  document.querySelectorAll("[data-nova],#novab").forEach(b => b.setAttribute("aria-pressed", on)); }
function stars(seed, n, gold, size){ const c = document.createElement("canvas"); c.width = c.height = size; const g = c.getContext("2d"); let h = 2166136261;
  for (const ch of seed) h = Math.imul(h ^ ch.charCodeAt(0), 16777619); const r = () => ((h = Math.imul(h ^ h >>> 15, 2246822507) ^ Math.imul(h ^ h >>> 13, 3266489909)) >>> 0) / 4294967296;
  for (let k = 0; k < n; k++) { g.fillStyle = r() < gold ? `rgba(214,180,98,${.5+r()*.4})` : `rgba(236,232,255,${.3+r()*.5})`; g.beginPath(); g.arc(r()*size, r()*size, .4+r()*.8, 0, 7); g.fill(); }
  return `url(${c.toDataURL()})`; }
document.documentElement.style.setProperty("--stars", stars("nova", 230, .16, 720));
document.documentElement.style.setProperty("--stars-pure", stars("pure", 18, 1, 640));
const q0 = new URLSearchParams(location.search);
setNova(q0.has("nova") ? q0.get("nova") === "1" : (() => { try { return localStorage.getItem("tickets-nova") !== "0"; } catch { return true; } })());
drawList(); route(); loadRows();
