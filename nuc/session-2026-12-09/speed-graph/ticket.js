/* ticket.js - the ticket page of the one ticket app preview (P2-UI-one-ticket-app-beta part 2/8; round 3, 2026-12-07).
   Round 3 (Jason's phone shots): the ticket is a normal page in the document flow (WAS a fixed full-screen <dialog>:
   Brave on Android would not scroll it and drew it zoomed out / cut off). Every block is a section card with a + on the
   left that slides it open; long blocks show a peek with a small centered handle. Hero picture, simple pills, facts,
   page speed, linked tickets, the AI text. Loaded before app.js; uses its helpers (esc, ic, img, ...) at call time.
   Every ticket string goes through esc() before innerHTML.
   Round 4 (Jason 12-07 on 1080: "should be a summary of the issue, not all the goobly gop ... there is supposed to be a
   log ... more keywords"): real data from GET api/ticket/<No.> (beta_preview.py) when served by the NUC, the data.js
   sample otherwise. Summary = the brief (local AI, else the "short version" rules text); the raw Issue folds into
   "Full write-up"; a Facts log (opened, work, speed at open/close, closed, days open, keyword chips); Questions only
   when Claude asked some; a PDF button (api/ticket/<No.>/pdf); page speed at open (hollow dot) vs at close/latest. */
"use strict";

// ------------------------------------------------------------------ line art for the white cards (Jason 12-07: "no huge
// black banner at the bottom, that was an ad; maybe some line art for the white cards"). Thin code-drawn SVG in the card's
// bottom-right corner, faint, behind the text, Pure only (Nova keeps its stars). Same themes as the GPU art.
const ART = [
  '<path d="M60 14c12 10 16 26 14 46l-6 14H52l-6-14c-2-20 2-36 14-46z"/><circle cx="60" cy="40" r="6"/><path d="M46 58l-10 18 12-4M74 58l10 18-12-4M54 78l6 14 6-14M18 104h84M28 104V94h64v10"/>',  // rocket on a pad
  '<circle cx="60" cy="60" r="22"/><ellipse cx="60" cy="60" rx="46" ry="12" transform="rotate(-18 60 60)"/><path d="M16 20h8M20 16v8M94 94h8M98 90v8"/><circle cx="96" cy="26" r="1.6"/><circle cx="24" cy="94" r="1.6"/>',  // ringed planet
  '<rect x="50" y="50" width="20" height="20" rx="2"/><path d="M10 54h34v12H10zM76 54h34v12H76zM21 54v12M32 54v12M87 54v12M98 54v12M44 60h6M70 60h6M60 50V38"/><circle cx="60" cy="34" r="4"/><path d="M74 26a14 14 0 0 1 14 14M74 16a24 24 0 0 1 24 24"/>',  // satellite
  '<path d="M60 12L40 110M60 12l20 98M44 90h32M48 70h24M52 50h16M56 30h8M44 90l28-20M76 90L48 70M48 70l20-20M72 70L52 50M52 50l12-20M68 50L56 30M60 12V4"/><path d="M70 10a12 12 0 0 1 0 14M76 4a20 20 0 0 1 0 26"/>',  // radio tower
  '<path d="M30 110V22M40 110V22M30 30l10 10-10 10 10 10-10 10 10 10-10 10 10 10M18 22h92M40 22L26 10M18 22l8-12M100 22v34M88 56h24v8H88zM16 110h38"/>',  // crane lifting a beam
  '<circle cx="46" cy="66" r="22" stroke-dasharray="5 4.4" stroke-width="6"/><circle cx="46" cy="66" r="17"/><circle cx="46" cy="66" r="5"/><circle cx="86" cy="38" r="13" stroke-dasharray="4 3.6" stroke-width="5"/><circle cx="86" cy="38" r="9"/><circle cx="86" cy="38" r="3"/>',  // gears
  '<path d="M20 100h80M28 100V72a32 32 0 0 1 64 0v28M60 40v32M64 50l26-26M84 18l10 10M46 100V84h28v16"/><path d="M18 22h6M21 19v6M100 60h6M103 57v6"/>',  // observatory
  '<rect x="34" y="12" width="52" height="96" rx="3"/><path d="M34 30h52M34 48h52M34 66h52M34 84h52M42 21h18M42 39h18M42 57h18M42 75h18M42 93h18"/><circle cx="76" cy="21" r="2"/><circle cx="76" cy="39" r="2"/><circle cx="76" cy="57" r="2"/><circle cx="76" cy="75" r="2"/>',  // server rack
];
const lineArt = seed => { let h = 7; for (const ch of String(seed)) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return `<svg class="art" viewBox="0 0 120 120" aria-hidden="true" focusable="false">${ART[h % ART.length]}</svg>`; };

// ------------------------------------------------------------------ section card + expand
// sec(): header row = [+] icon title ... note. Body slides with grid-template-rows 0fr -> 1fr (CSS), inert when shut.
function sec(key, icon, title, body, o = {}){
  const id = "s-" + key, open = !!o.open;
  const inner = o.peek ? `<div class="peek">${body}</div><button type="button" class="peekb" aria-expanded="false" aria-controls="${id}" hidden>${ic("chev")}<span>Show more</span></button>` : body;
  return `<section class="sec${open ? " open" : ""}" data-sec="${key}">${lineArt(key)}
    <h2><button type="button" class="sh" aria-expanded="${open}" aria-controls="${id}"><span class="pm" aria-hidden="true"></span>${ic(icon)}<span class="t">${title}</span>${o.note != null && o.note !== "" ? `<em>${esc(o.note)}</em>` : ""}</button></h2>
    <div class="sb" id="${id}"${open ? "" : " inert"}><div class="sbi">${inner}</div></div></section>`;
}
const PEEK = 140;   // px shown before "Show more" (about 5 lines)
// Show the handle only where the content is taller than the peek. Called after the page is visible and when a section opens.
function fitPeeks(root){
  root.querySelectorAll(".peek").forEach(p => { const b = p.nextElementSibling, full = b.getAttribute("aria-expanded") === "true";
    const long = p.scrollHeight > PEEK + 28; b.hidden = !long; p.classList.toggle("short", !long);
    p.style.maxHeight = !long || full ? "none" : PEEK + "px"; });
}
function toggleSec(btn){
  const s = btn.closest(".sec"), open = !s.classList.contains("open");
  s.classList.toggle("open", open); btn.setAttribute("aria-expanded", open); s.querySelector(".sb").inert = !open;
  if (open) fitPeeks(s);
  const rm = s.dataset.sec === "six" && document.querySelector(".rmore");   // keep the top button in step
  if (rm) { rm.setAttribute("aria-expanded", open); rm.querySelector("span").textContent = open ? "Show less" : `Show all ${s.querySelectorAll(".six li").length}`; }
}
// The top results button: open / close the badge section under it (same toggle as its header), then bring it into view.
function toggleSix(b){
  const h = document.querySelector("[data-sec=six] .sh"); if (!h) return;
  toggleSec(h);
  if (b.getAttribute("aria-expanded") === "true") h.closest(".sec").scrollIntoView({block:"nearest", behavior: reduce ? "auto" : "smooth"});
}
// Peek handle: animate max-height between the peek and the real height (then "none", so later content can grow).
function togglePeek(b){
  const p = b.previousElementSibling, open = b.getAttribute("aria-expanded") !== "true";
  b.setAttribute("aria-expanded", open); b.querySelector("span").textContent = open ? "Show less" : "Show more"; p.classList.toggle("full", open);
  p.style.maxHeight = p.scrollHeight + "px";
  if (open) { if (reduce) p.style.maxHeight = "none"; else p.addEventListener("transitionend", () => { if (p.classList.contains("full")) p.style.maxHeight = "none"; }, {once:true}); }
  else { p.offsetHeight; p.style.maxHeight = PEEK + "px"; if (!reduce) b.closest(".sec").scrollIntoView({block:"nearest", behavior:"smooth"}); }
}

// ------------------------------------------------------------------ simple pills (the old progress page's, Jason 12-07)
// Domain glyph: ringed planet = web domain (a example.com page), satellite = machine, star = any other area.
// Numbered 1..n by ticket count, same rule as progress_page.py (numbers here come from the preview sample only).
const MACH = new Set(["PC", "NUC", "Pi", "NAS"]);
const domKey = a => a && a.length ? (a[0] === "example.com" && a[1] ? a[1] : a[0]) : "";
let DOMS = null;
function doms(){
  if (DOMS) return DOMS; const n = new Map(); for (const r of D.rows) { const k = domKey(r.address); if (k) n.set(k, (n.get(k) || 0) + 1); }
  DOMS = new Map([...n.entries()].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1)).map(([k, v], i) => [k, {n:i + 1, count:v}])); return DOMS;
}
function glyph(k, n, web){
  const c = `hsl(${(n * 47) % 360} 70% 50%)`;
  const g = web ? `<circle cx="10" cy="10" r="5.5" fill="${c}"/><ellipse cx="10" cy="10" rx="9" ry="3" fill="none" stroke="${c}" stroke-width="1.4" transform="rotate(-20 10 10)"/>`
    : MACH.has(k) ? `<rect x="7" y="7" width="6" height="6" rx="1" fill="${c}"/><rect x="1" y="8" width="5" height="4" fill="${c}" opacity=".7"/><rect x="14" y="8" width="5" height="4" fill="${c}" opacity=".7"/>`
    : `<path d="M10 1.5l2.3 5.6 6 .5-4.6 3.9 1.4 5.9L10 14.3l-5.1 3.1 1.4-5.9L1.7 7.6l6-.5z" fill="${c}"/>`;
  return `<svg class="g" viewBox="0 0 20 20" aria-hidden="true">${g}</svg>`;
}
const SIZEW = {quick:"Quick", break:"Break", planned:"Planned", project:"Project"};
const band = v => v >= 90 ? "good" : v >= 50 ? "mid" : "bad";
// r = a list row ({sec, pri, speed, address, block, tags}); perf = this page's Lighthouse score when known.
function pills(r, perf, max = 3){
  const d = doms().get(domKey(r.address)), k = domKey(r.address), web = r.address?.[0] === "example.com" && !!r.address[1];
  const sp = perf ?? r.speed;
  return `<span class="pills">
    <span class="pl c-sec" title="Security score"><span class="sr">Security</span>${ic("shield")}${r.sec ?? "-"}</span>
    <span class="pl c-pri" title="Priority"><span class="sr">Priority</span>${ic("bolt")}${r.pri ?? "-"}</span>
    ${sp != null ? `<span class="pl sp ${band(sp)}" title="Page speed (Lighthouse performance)"><span class="sr">Page speed</span>${ic("rocket")}${sp}</span>` : ""}
    ${d ? `<span class="pl c-area" title="Area ${d.n}: ${esc(k)} (${d.count} tickets)"><span class="sr">Area ${d.n}: ${esc(k)}</span>${glyph(k, d.n, web)}${d.n}</span>` : ""}
    ${r.block ? `<span class="pl sz">${ic("clock")}${SIZEW[r.block] || esc(r.block)}</span>` : ""}
    ${(r.tags || []).filter(t => !/^#(open|blocked|next|in-progress|verified|closed)$/.test(t)).slice(0, max).map(t => `<span class="pl tg" data-c="${tagTopic(t)}">${esc(t)}</span>`).join("")}</span>`;
}
// 12-08 Jason: "Can these have colors for each theme" (ticket topic). Topic = the ticket name's category (P2-SEC-...);
// app.css maps each to a colour (--tp-*). A tag that names a topic takes that colour; any other tag gets a stable one.
const TOPICS = ["sec", "ui", "ops", "bak", "doc", "net", "api", "db"];
const TAG_TOPIC = {"#security":"sec", "#ui":"ui", "#ops":"ops", "#backup":"bak", "#docs":"doc", "#network":"net", "#connectivity":"net", "#api":"api", "#db":"db", "#database":"db",
  "#critical":"net", "#high":"net", "#medium":"ops", "#low":"api", "#done":"api"};   // levels: red / orange / green, never by chance
function topicOf(name){ const m = /^p\d-([a-z]+)-/i.exec(String(name || "")); const t = m ? m[1].toLowerCase() : ""; return TOPICS.includes(t) ? t : ""; }
function tagTopic(t){
  const k = String(t).toLowerCase(); if (TAG_TOPIC[k]) return TAG_TOPIC[k];
  let h = 0; for (const ch of k) h = (h * 31 + ch.charCodeAt(0)) >>> 0;   // same tag, same colour, every page
  return TOPICS[h % TOPICS.length];
}

// ------------------------------------------------------------------ blocks
// The API payload for a ticket ({case, brief, speed, page, closed_on, ai_text}) once fetched, else undefined (sample mode).
const full = id => (D.full || {})[id];
function caseFor(id){
  const T = full(id); if (T) return T.case;
  const c = D.cases[id]; if (c) return c;
  const r = D.rows.find(x => x.id == id); if (!r) return null;
  return {id:r.id, name:r.name, title:r.title, closed:r.closed, fields:{Status:r.status, Issue:r.problem, "Effort / Need / Difficulty":r.effort, Address:(r.address || []).join(" > ")},
    badges:{sec:r.sec, pri:r.pri}, progress:r.progress, parts:[], questions:[], affects:null, related:[], work:null, ai:[], thin:true, started:r.time?.started};
}
// Part 5/8 (12-08): the six result badges. Real ones come from the ticket's "Result:" History lines (T.results,
// written by `tickets.py result`); colour = state (good / was bad / still wrong), decal = kind. Never invented: a
// ticket without Result lines shows no section. The labelled sample is only used by the preview without the API.
const RSTATE = {good:["good","Good"], "was-bad":["bad","Was bad, fixed"], bad:["bad","Was bad, fixed"], left:["left","Still wrong"]};
const RKIND = {security:["shield","Security"], speed:["bolt","Speed"], reliability:["ring","Reliability"], money:["coin","Money"], data:["box","Data"], ux:["page","Ease of use"]};
// 12-08 trophies (Jason): 90-100 gold, 80-89 silver, 70-79 bronze, 50-69 plain yellow, under 50 red. Score is measured
// when the badge was written (speed, ease of use, security) or typed; no score = the plain state colour.
const TIER = s => s == null ? null : s >= 90 ? "gold" : s >= 80 ? "silver" : s >= 70 ? "bronze" : s >= 50 ? "yellow" : "red";
const TIERW = {gold:"Gold", silver:"Silver", bronze:"Bronze", yellow:"Pass", red:"Failing"};
function six(id, T){
  const sample = !T?.results && (D.results || {})[id];
  const res = T?.results || (sample || []).map(x => ({state:x.k, kind:x.kind || "reliability", text:x.text}));
  if (!res.length) return "";
  return sec("six", "check", "What this ticket changed", `<ul class="six">${res.slice(0, 6).map((x, i) => { const w = RSTATE[x.state] || RSTATE.good, k = RKIND[x.kind] || RKIND.reliability;
    // 12-08 AI judge: source "judged" = scored by the local AI (ticket_judge.py) from the evidence; its reason shows under the text
    const src = x.source || (x.measured ? "measured" : "typed"), aj = src === "judged";
    const t = TIER(x.score), how = x.score == null ? "" : `${aj ? "AI judged" : src === "measured" ? "measured" : "scored"} ${x.score} of 100`;
    // 12-08 Jason: "a # for each trophy ... restored ... an arrow either way". x.prev = the AI score this one replaced
    // (Prev: History line); Re-judge only on AI-judged or unscored badges (measured / typed scores are facts).
    const n = i + 1, can = aj || x.score == null, up = x.prev != null && x.score != null ? (x.score > x.prev ? "up" : x.score < x.prev ? "down" : "same") : "";
    const arrow = up ? `<span class="arr ${up}">${up === "up" ? "↑" : up === "down" ? "↓" : "="} from ${x.prev}<span class="vh">, ${up === "up" ? "better than" : up === "down" ? "lower than" : "same as"} the earlier score</span></span>` : "";
    const tools = can ? `<span class="btools">${x.score == null && x.prev != null ? `<span class="judging" role="status">Judging, about a minute</span>`
      : `<button type="button" class="bt" data-rejudge="${n}" data-id="${id}">Re-judge #${n}</button>`}${
      x.prev != null ? `<button type="button" class="bt" data-restore="${n}" data-id="${id}">Restore ${x.prev}</button>` : ""}</span>` : "";
    return `<li class="${w[0]}${t ? " tr tr-" + t : ""}"${x.date || how ? ` title="${esc([how, x.date && "written " + x.date].filter(Boolean).join(", "))}"` : ""}><i class="bn" aria-label="Badge ${n}">#${n}</i>${ic(k[0])}<b>${w[1]}: ${k[1].toLowerCase()}</b>${
      t ? `<em class="cup">${ic("trophy")}${TIERW[t]} ${x.score}<span class="vh">, ${how}</span></em>${arrow}` : ""}${
      // 12-08 drafts: x.drafted = badge drafted by the local AI from the Resolved note (old closed tickets, ticket_draft_badges.py)
      aj || x.drafted ? `<small class="aj" aria-hidden="true">${x.drafted && aj ? "AI drafted + judged" : x.drafted ? "AI drafted" : "AI judged"}</small>` : ""}${
      x.drafted ? `<span class="vh">AI drafted badge. </span>` : ""}<span>${esc(x.text)}</span>${
      aj && x.why ? `<span class="why">Judge: ${esc(x.why)}</span>` : ""}${tools}</li>`; }).join("")}</ul>${
    sample && D.resultsSample ? `<p class="sample">Sample badges for the preview. Real ones come from Result lines.</p>` : ""}`,
    {open:false, note:`${res.length}`});
}
// 12-08 Jason: "just a small badge that goes at the top with a button to click to show more". One trophy pill (the
// average of the scored badges, same tiers) + one small icon per result, and a button that opens the badge section,
// which now sits right under it, closed by default.
function sixTop(id, T){
  // 12-08 Jason: "show it off and make it bigger", a few words saying what it is, and a drop-down that explains it.
  const sample = !T?.results && (D.results || {})[id];
  const res = (T?.results || (sample || []).map(x => ({state:x.k, kind:x.kind || "reliability", text:x.text}))).slice(0, 6);
  if (!res.length) return "";
  const sc = res.map(x => x.score).filter(s => s != null), avg = sc.length ? Math.round(sc.reduce((a, b) => a + b, 0) / sc.length) : null;
  const t = TIER(avg), n = res.length, src = k => res.filter(x => x.score != null && (x.source || (x.measured ? "measured" : "typed")) === k).length;
  const how = [[src("measured"), "measured by the page speed, ease-of-use and security checks"], [src("judged"), "scored by the local AI judge from the ticket's evidence"],
    [src("typed"), "scored by hand"], [n - sc.length, "not scored yet"]].filter(([c]) => c).map(([c, w]) => `<li><b>${c}</b> ${w}</li>`).join("");
  const dr = res.filter(x => x.drafted).length;
  const tiers = [["gold", "90 to 100", "done and proven"], ["silver", "80 to 89", "done, small gaps"], ["bronze", "70 to 79", "mostly done, a real gap"],
    ["yellow", "50 to 69", "partly done or unproven"], ["red", "under 50", "not done or no evidence"]];
  return `<div class="rsum${t ? " tr-" + t : ""}">
    <div class="rhead">${ic("trophy")}<div><p class="rscore">${t ? `${TIERW[t]} <b>${avg}</b>` : "No score yet"}</p>
      <p class="rline">Results trophy: how well the ${n} thing${n > 1 ? "s" : ""} this ticket changed held up</p></div></div>
    <div class="rrow">${decals(res.map(x => [x.state, x.kind, x.score, x.source, x.drafted]))}<button type="button" class="rmore" aria-expanded="false" aria-controls="s-six">${ic("chev")}<span>Show all ${n}</span></button></div>
    <details class="rwhy"><summary>${ic("chev")}What this trophy means</summary>
      <p>Each thing this ticket changed gets a result badge with a score out of 100. The trophy is the average of the ${sc.length || "0"} scored one${sc.length === 1 ? "" : "s"}.</p>
      <ul class="rtiers">${tiers.map(([k, r, w]) => `<li class="tr-${k}${k === t ? " me" : ""}">${ic("trophy")}<b>${TIERW[k]}</b><span>${r}: ${w}</span>${k === t ? `<em>this ticket</em>` : ""}</li>`).join("")}</ul>
      <p>Where this ticket's scores came from:</p><ul class="rhow">${how}</ul>
      ${dr ? `<p>${dr} of the ${n} badges were drafted by the local AI from the ticket's Resolved note, because the ticket closed before badges existed.</p>` : ""}
    </details></div>`;
}
// Part 6/8 (12-08) Ask Hermes: Jason asks about this ticket, Hermes (the house AI, local model) answers into the
// ticket History. Own section near the top (Jason 12-08), newest question first; one-off Q&A, ask again to follow up.
const qaItem = a => `<li><p class="qq"><b>You asked</b><time>${esc(a.date)}</time></p><p class="qt">${esc(a.q)}</p>${
  a.answer ? `<div class="qans"><b>Hermes</b><p>${esc(a.answer)}</p></div>`
  : `<p class="qans wait">${a.failed ? "Hermes could not answer yet (is the PC on?). It tries again within 30 minutes."
                                     : "Hermes is thinking. It takes about a minute while the PC is on."}</p>`}</li>`;
function askSec(id, T){
  const A = T?.asks || [];
  return sec("ask", "question", "Ask Hermes", `<p class="dim small askhelp">Hermes is the house AI. It reads this ticket and your saved documents, answers here, and the question and answer are saved in the ticket.</p>
    <div class="answer askbox"><label class="sr" for="ask-q">Your question for Hermes</label>
    <textarea id="ask-q" rows="2" maxlength="1000" placeholder="Ask about this ticket, e.g. what is still left to do?"></textarea><button type="button" class="btn" data-ask>Ask Hermes</button></div>
    <p class="askmsg" id="ask-msg" role="status" aria-live="polite"></p>
    <ol class="qa" id="qa">${A.slice().reverse().map(qaItem).join("")}</ol>`, {open:true, note: A.length ? `${A.length} asked` : ""});
}
// Small decal row for a card: one icon per result, coloured by state (part 5/8).
const decals = res => !res || !res.length ? "" : `<span class="deco" role="img" aria-label="${res.length} result${res.length>1?"s":""}: ${
  res.map(([s, k, sc, src, dr]) => `${(RSTATE[s] || RSTATE.good)[1]} ${(RKIND[k] || RKIND.reliability)[1]}${sc == null ? "" : ` ${TIERW[TIER(sc)]} ${sc}${src === "judged" ? " AI judged" : ""}`}${dr ? " AI drafted" : ""}`.toLowerCase()).join(", ")}">${
  res.slice(0, 6).map(([s, k, sc]) => `<i class="${(RSTATE[s] || RSTATE.good)[0]}${sc == null ? "" : " tr-" + TIER(sc)}">${ic((RKIND[k] || RKIND.reliability)[0])}</i>`).join("")}</span>`;
function facts(c, r, st){
  const f = c.fields || {};
  const rows = [["To", (r?.address || []).join(" › ") || f.Address], ["Status", stWord(st)], ["Priority", f["Priority / Category"]],
    ["Size", SIZEW[r?.block] && `${SIZEW[r.block]} (${(f["Effort / Need / Difficulty"] || "").split("/")[0].trim() || "no estimate"})`],
    ["Opened", c.created], ["Started", c.started || "Not started"], ["Device", f["Target Device / Env"]]].filter(x => x[1]);
  return `<dl class="kv">${rows.map(([k, v]) => `<dt>${k}</dt><dd>${esc(v)}</dd>`).join("")}</dl>`;
}
// Page speed: Lighthouse rows as dot bars (the 1060 report style). Scores sit at their value; times sit further right
// when faster. A hollow dot shows the check before, when there is one.
const SPEED = [["perf","Performance",null],["a11y","Accessibility",null],["bp","Best practices",null],["seo","SEO",null],
  ["lcp_ms","Largest paint",[2500,4000,6000]],["fcp_ms","First paint",[1800,3000,4500]],["tbt_ms","Blocking time",[200,600,1200]],["si_ms","Speed index",[3400,5800,8000]]];
const ms = v => v >= 1000 ? (v / 1000).toFixed(1) + " s" : Math.round(v) + " ms";
// Round 4: {open:{row,date,how}, close:{...}} from the API -> the flat shape speed() draws (before = at open).
const ymd = d => /^\d{8}$/.test(d || "") ? `${d.slice(0,4)}-${d.slice(4,6)}-${d.slice(6)}` : d || "";
const HOW = {"measured":"measured", "page check":"page check", "earliest page check":"earliest available"};
function speedOf(sp){
  if (!sp || !(sp.open || sp.close)) return null;
  const now = sp.close || sp.open, at = x => x && `${ymd(x.date)} (${HOW[x.how] || x.how})`;
  return {...now.row, measured: ymd(now.date), before: sp.close && sp.open ? sp.open.row : null,
    atOpen: at(sp.open), atClose: at(sp.close), closedSide: !!sp.close};
}
function speed(p){
  if (!p) return `<p class="dim">This page has no speed check yet. The nightly Lighthouse run adds one once the ticket names a page.</p>`;
  const pos = (k, t, v) => t ? Math.max(2, Math.min(98, 100 - 100 * v / t[2])) : v;
  const bnd = (t, v) => t ? (v <= t[0] ? "good" : v <= t[1] ? "mid" : "bad") : band(v);
  const li = SPEED.filter(([k]) => p[k] != null).map(([k, l, t]) => { const v = p[k], b = p.before?.[k];
    const ch = b == null ? "" : t ? (v < b ? `<span class="up">${ms(b - v)} faster</span>` : v > b ? `<span class="dn">${ms(v - b)} slower</span>` : "")
      : (v > b ? `<span class="up">+${v - b}</span>` : v < b ? `<span class="dn">${v - b}</span>` : "");
    return `<li><span class="l">${l}</span><span class="trk ${bnd(t, v)}">${b != null ? `<i class="was" style="left:${pos(k, t, b)}%"></i>` : ""}<i style="left:${pos(k, t, v)}%"></i></span><b>${t ? ms(v) : v}</b>${ch}</li>`; }).join("");
  const slow = (p.slowest || []).slice(0, 3);
  const when = p.atOpen ? `<p class="dim small">${p.before ? `Hollow dot: at open, ${esc(p.atOpen)}. Filled dot: ${p.closedSide ? "at close or latest" : "now"}, ${esc(p.atClose)}.` : `At open: ${esc(p.atOpen)}. The check at close adds a second dot.`}</p>` : "";
  return `<p class="dim small">Checked ${esc(p.measured || "")} on <span class="code">${esc(String(p.url || "").replace(/^https?:\/\//, ""))}</span>. Right is better.${p.before || p.atOpen ? "" : " One check so far: the next one adds a hollow dot for before."}${p.signed_out_redirect ? " Measured signed out (the sign-in page)." : ""}</p>${when}
    <ul class="spd">${li}</ul>${slow.length ? `<h3 class="mini">Slowest parts</h3><ul class="slow">${slow.map(s => `<li>${esc(s.title)}<b>${ms(s.saves_ms)}</b></li>`).join("")}</ul>` : ""}`;
}
function work(w){
  if (!w) return `<p class="dim">No work logged yet. Work shows here after the first session on this ticket.</p>`;
  const tiles = [["clock",fm(w.min),"working time"],["ring",ft(w.tokens),"tokens"],["coin","$"+w.cost.toFixed(2),"API price"],["file",w.files,"files changed"],["tool",ft(w.runs),"tool runs"]];
  const langs = Object.entries(w.lines || {}).sort((a,b) => b[1][0]-a[1][0]); const tot = langs.reduce((a,[,v]) => a+v[0], 0) || 1;
  const top = langs.slice(0,6), rest = langs.slice(6).reduce((a,[,v]) => [a[0]+v[0], a[1]+v[1]], [0,0]); if (rest[0]) top.push(["other", rest]);
  return `<div class="tiles">${tiles.map(([i,b,s]) => `<div class="tile">${ic(i)}<b>${esc(b)}</b><span>${s}</span></div>`).join("")}</div>
    <div class="langbar" role="img" aria-label="Lines added by language">${top.map(([k,v]) => `<i style="width:${100*v[0]/tot}%;background:${LANG[k]||LANG.other}"></i>`).join("")}</div>
    <ul class="legend">${top.map(([k,v]) => `<li><i style="background:${LANG[k]||LANG.other}"></i>${esc(k)} <span class="p">+${ft(v[0])}</span> <span class="m">-${ft(v[1])}</span></li>`).join("")}</ul>`;
}
function touches(a){
  if (!a) return `<p class="dim">Not worked out for this ticket yet.</p>`;
  const g = [["globe","Domain",a.domain?[a.domain]:[]],["page","Page",a.page?[a.page]:[]],["box","Container",a.containers||[]],["code","Code",a.files||[]],["link","Depends on",a.deps||[]]].filter(x => x[2].length);
  return g.length ? `<div class="touch">${g.map(([i,l,v]) => `<div>${ic(i)}<div><small>${l}</small><span class="tags">${v.map(x => `<span class="tag${i==="code"?" code":""}">${esc(x)}</span>`).join("")}</span></div></div>`).join("")}</div>`
    : `<p class="dim">Nothing found.</p>`;
}
// Split "stem a) one [good]; b) two [bad]" into {stem, opts:[{l, text, marks}]}. "recommended" with no mark = good.
function parseQ(q){
  const re = /(^|[\s(;])([a-h])\)\s+/g, hits = []; let m;
  while ((m = re.exec(q))) hits.push({l:m[2], at:m.index + m[1].length, body:m.index + m[0].length});
  if (hits.length < 2 || hits[0].l !== "a") return {stem:q, opts:[]};
  const opts = hits.map((h, i) => { let t = q.slice(h.body, i + 1 < hits.length ? hits[i+1].at : q.length).trim().replace(/[;,.]\s*$/, "");
    const marks = [...t.matchAll(/\[([a-z]+)\]/g)].map(x => x[1]).filter(k => MARK[k]); t = t.replace(/\s*\[[a-z]+\]/g, "").trim();
    if (!marks.length && /recommended/i.test(t)) marks.push("good");
    return {l:h.l, text:t, marks}; });
  return {stem:q.slice(0, hits[0].at).trim(), opts};
}
function questions(qs){
  const list = qs.length ? `<ol class="qs">${qs.map((q,i) => { const done = !!(q.a || q.answer || q.answered), p = parseQ(q.q);
    const pick = p.opts.length ? `<div class="opts" role="group" aria-label="Choices for question ${i+1}">${p.opts.map(o => `<button type="button" class="opt" data-pick="${i}" data-l="${o.l}">
        <span class="mks">${o.marks.length ? o.marks.map(k => `<span class="mk" style="--k:${MARK[k][1]}">${ic(k)}<span>${MARK[k][0]}</span></span>`).join("") : `<span class="mk none">${o.l})</span>`}</span>
        <span class="opt-text"><b>${o.l})</b> ${esc(o.text)}</span></button>`).join("")}</div>` : "";
    return `<li class="${done?"done":""}"><p>${esc(p.opts.length ? p.stem : q.q)}</p>${done ? `<span class="dim">Answered: ${esc(q.a||q.answer||"")}</span>` :
      `${pick}<div class="answer"><label class="sr" for="a${i}">Your answer to question ${i+1}</label><textarea id="a${i}" rows="1" placeholder="${p.opts.length ? "Or write your own answer" : "Your answer"}"></textarea><button type="button" class="btn solid" data-answer="${i}">Answer</button></div>`}</li>`; }).join("")}</ol>`
    : "";
  return list;
}
// Photo cards, stacked down (Jason 12-07: "stack the blocks down"; WAS a sideways rail with dots).
function cards(list, kind){
  return `<ul class="stack">${list.map(x => `<li><button type="button" class="card" ${kind==="link"?`data-id="${esc(x.id)}"`:`data-tag="${x.k}"`} style="background-image:url(${x.img});--c:${x.c}">
    <span class="badge"><i></i>${esc(x.badge)}</span><span class="bd"><span class="k">${esc(x.k2)}</span>${x.big?`<span class="big">${esc(x.big)}</span>`:""}<h4>${esc(x.title)}</h4>
    ${x.why ? `<p class="why">${esc(x.why)}</p>` : ""}${x.deco || ""}<span class="go">${kind==="link"?"Open ticket":"Open the full page"}</span></span></button></li>`).join("")}</ul>`;
}
function tagCards(id){
  const t = D.report.t1060; if (String(id) !== "1060") return "";
  const tot = TAGS.reduce((a,[k]) => a + t.segs[k].min, 0);
  const list = TAGS.map(([k,l,c,role]) => { const s = t.segs[k];
    return {k, img:img(id + k, role), c, badge:`${Math.round(100*s.min/tot)}% of the time`, k2:`#${k}, ${s.items.length} items`, big:fm(s.min), title:l, why:s.items.slice(0,2).map(x => x.title).join("; ")}; });
  return sec("tags", "clock", "Where the time went", cards(list, "tag") + `<p class="sample">Sample tags from the garden report.</p>`, {peek:true, note:fm(tot)});
}
function linked(rel){
  if (!rel || !rel.length) return "";
  const list = rel.map(x => { const role = ROLE_OF[x.closed ? "Verified" : x.status] || "sky";
    return {id:x.id, img:img(x.id, role), c:ROLE_C[role], badge:x.closed ? "Closed" : stWord(x.status), k2:`No. ${x.id}`, title:x.title, why:(x.why || []).join("; ")}; });
  return sec("link", "link", "Linked tickets", cards(list, "link"), {peek:true, note:`${rel.length}`});
}
// Summary first, then the log (Jason 12-07: "so I don't have to read through everything").
const clip = (s, n) => { s = String(s || "").replace(/\s+/g, " ").trim(); return s.length > n ? s.slice(0, s.lastIndexOf(" ", n) > n*.6 ? s.lastIndexOf(" ", n) : n) + "..." : s; };
// Summary (round 4): the brief (AI, or the "short version" made by rules when the PC GPU has not run yet), then how it
// ended (closed) or what is next and what waits on Jason (open). The raw Issue is under "Full write-up".
const unstamp = s => String(s || "").replace(/^\s*(autopilot|auto|claude|jason)?\s*\d{1,2}-\d{2}(\s+\d{1,2}:\d{2})?\s*:\s*/i, "");
function summary(c, f, T){
  const b = T?.brief, shut = (c.ai || []).filter(h => h.kind === "Closed").pop();
  const qn = (c.questions || []).filter(q => !(q.a || q.answer || q.answered)).length;
  const now = c.parts?.find(p => p.mark !== "x")?.text;
  const gist = b?.summary || clip(unstamp(f.Issue), 220) || "Not written yet.";
  const lines = [[shut ? "list" : "warn", shut ? "What it was" : "What it is about", gist],
    shut && ["check", "How it ended", clip(shut.text.replace(/^Closed:\s*(\([^)]*\)\s*)?/, ""), 260)],
    // round 6b (Jason 12-08: "in-depth like it was"): the AI brief also says what was done, what is left, how to test
    b?.done && ["check", "Done so far", b.done], b?.left && ["clock", "Still left", b.left], b?.test && ["tool", "How to check it", b.test],
    !shut && now && ["spark", "Now", clip(now, 140)], !shut && qn && ["question", "Waiting on you", `${qn} question${qn>1?"s":""}, below`]].filter(Boolean);
  const src = b ? (b.source === "ai" ? "AI summary" : "short version") : "";
  return sec("sum", "list", "Summary", `<ul class="sumu">${lines.map(([i,k,v]) => `<li>${ic(i)}<b>${k}</b><span>${esc(v)}</span></li>`).join("")}</ul>${
    depth(T?.draft)}${
    b && b.source !== "ai" ? `<p class="dim small">Short version made from the ticket text. The local AI writes a fuller one when the PC is on.</p>` : ""}`, {open:true, note:src});
}
// Resolved (round 8, Jason 12-08: "a resolved section ... what was resolved, what wasn't, links ... how this affects
// other tickets"): closed tickets only. Written by the local AI (ticket_resolved.py) from the close evidence + Result
// lines; the links come from rules (named numbers, same area, shared topics) and the AI only keeps or drops them.
function resolved(c, T){
  if (!c.closed || !T) return "";
  const R = T.resolved;
  if (!R) return sec("res", "check", "Resolved", `<p class="dim">No Resolved note yet. The local AI writes it within about 10 minutes of closing, when the PC is on.</p>`, {open:true, note:"not written yet"});
  const byId = Object.fromEntries((D.rows || []).map(x => [String(x.id), x]));
  const list = (R.links || []).map(l => { const x = byId[l.id] || {id:l.id, title:`Ticket ${l.id}`, status:""}; const role = ROLE_OF[x.closed ? "Verified" : x.status] || "sky";
    return {id:x.id, img:img(x.id, role), c:ROLE_C[role], badge:x.closed ? "Completed" : stWord(x.status), k2:`No. ${x.id}`, title:x.title, why:l.how}; });
  const lines = [["check", "Fixed", R.fixed], R.not_fixed && ["warn", "Not fixed", R.not_fixed]].filter(Boolean);
  return sec("res", "check", "Resolved", `<ul class="sumu">${lines.map(([i,k,v]) => `<li>${ic(i)}<b>${k}</b><span>${esc(v)}</span></li>`).join("")}</ul>${
    list.length ? `<h4 class="res-h">Affects ${list.length} other ticket${list.length>1?"s":""}</h4>${cards(list, "link")}` : `<p class="dim small">No other tickets affected.</p>`}${
    R.stale ? `<p class="dim small">The ticket changed after this was written; a new one follows within about 10 minutes.</p>` : ""}`,
    {open:true, note: R.not_fixed ? "partly" : "all done"});
}
// In depth (round 6b): the ticket's 12-06 "## Brief" written by the local model (scope, problem, steps, checks, files).
// It was in 994 ticket files but no page showed it. Labelled a draft: it was never checked by a person.
function depth(d){
  if (!d) return "";
  const row = (k, v) => v ? `<dt>${k}</dt><dd>${esc(v)}</dd>` : "";
  const steps = (d.steps || []).length ? `<dt>Steps</dt><dd><ol>${d.steps.map(s => `<li>${esc(s)}</li>`).join("")}</ol></dd>` : "";
  return `<div class="depth"><h4>In depth</h4><dl>${row("Scope", d.scope)}${row("Problem", d.problem)}${steps}${
    row("Checks", d.checks)}${row("Pages and code", d.pages)}</dl><p class="dim small">Draft by the local model; check before trusting.</p></div>`;
}
// Facts log (round 4, Jason 12-07: dates + days open, work done, speed before/after, keywords), newest first.
const days = (a, b) => { const t = d => Date.parse(d + "T12:00:00"); const n = Math.round((t(b) - t(a)) / 864e5); return isNaN(n) ? null : n; };
function factsLog(c, T){
  const today = new Date().toLocaleDateString("en-CA"), closedOn = T?.closed_on || (c.closed ? (c.ai || []).filter(h => h.kind === "Closed").pop()?.date : null);
  const e = [];   // [date, kind, text]
  if (c.created) e.push([c.created, "Opened", "Ticket created."]);
  if (c.started) e.push([c.started, "Started", "First work on it."]);
  for (const h of c.ai || []) if (!/^(Created|Closed)$/.test(h.kind)) e.push([h.date || "", h.kind || "Note", clip(unstamp(h.text.replace(/^[A-Za-z ]+:\s*(\([^)]*\)\s*)?/, "")), 220)]);
  // part 4/8 (12-08): Jason's own notes (case.jason) were never shown on the beta page; now "Your note" in the log
  for (const h of c.jason || []) e.push([h.date || "", "Your note", clip(unstamp(h.text.replace(/^[A-Za-z ]+:\s*(\([^)]*\)\s*)?/, "").replace(/^\((?:\d{4}-\d{2}-\d{2} )?Jason\)\s*/, "")), 300)]);
  for (const p of (c.parts || []).filter(p => p.mark === "x")) e.push([p.date || "", "Part done", clip(p.text, 160)]);
  const sp = T?.speed, sc = x => x && x.row ? `performance ${x.row.perf ?? "-"}, ${ymd(x.date)} (${HOW[x.how] || x.how})` : "";
  if (sp?.open) e.push([ymd(sp.open.date), "Speed at open", sc(sp.open)]);
  if (sp?.close) e.push([ymd(sp.close.date), closedOn ? "Speed at close" : "Speed now", sc(sp.close)]);
  if (c.work) e.push([c.work_asof || "", "Work", `${fm(c.work.min)} working, ${ft(c.work.tokens)} tokens, $${c.work.cost.toFixed(2)} API price, ${c.work.files} files.`]);
  if (closedOn) { const shut = (c.ai || []).filter(h => h.kind === "Closed").pop();
    e.push([closedOn, "Closed", clip(shut ? shut.text.replace(/^Closed:\s*(\([^)]*\)\s*)?/, "") : "Closed.", 220)]); }
  e.sort((a, b) => (b[0] || "0") < (a[0] || "0") ? -1 : (b[0] || "0") > (a[0] || "0") ? 1 : 0);
  const n = c.created ? days(c.created, closedOn || today) : null;
  const head = c.created ? `<p class="span"><b>${n === 0 ? (closedOn ? "Closed the same day" : "Opened today") : closedOn ? `Open ${n} day${n === 1 ? "" : "s"}` : `Open ${n} day${n === 1 ? "" : "s"} so far`}</b> <span class="dim">${esc(c.created)}${closedOn ? ` to ${esc(closedOn)}` : ", still open"}</span></p>` : "";
  const kws = T?.brief?.keywords || [];
  const kw = kws.length ? `<div class="kws" role="group" aria-label="Keywords: tap one to search the list">${kws.map(k => `<button type="button" class="chip kw" data-kw="${esc(k)}">${esc(k)}</button>`).join("")}</div>` : "";
  // part 4/8 (12-08): optional kind (tickets_lib.NOTE_KINDS) marks the note as scope added; one or none
  const NK = [["ui","Interface"],["feature","Feature"],["security","Security"],["design","Design"],["efficiency","Speed"],["problem","Problem"]];
  const note = `<div class="chips nks" role="group" aria-label="Kind of note, optional">${NK.map(([k,l]) => `<button type="button" class="chip" data-nk="${k}" aria-pressed="false">${l}</button>`).join("")}</div>
    <div class="answer note"><label class="sr" for="note">Add a note</label>
    <textarea id="note" rows="2" placeholder="Add a note to the log"></textarea><button type="button" class="btn" data-note>Add note</button></div>`;
  return sec("log", "clock", "Facts log", `${head}${kw}<div class="peek"><ol class="log">${e.map(([d,k,t]) => `<li><span class="when">${esc(d || "no date")}</span><b>${esc(k)}</b><span>${esc(t)}</span></li>`).join("")}</ol></div><button type="button" class="peekb" aria-expanded="false" aria-controls="s-log" hidden>${ic("chev")}<span>Show more</span></button>${note}`,
    {open:true, note:`${e.length} entr${e.length === 1 ? "y" : "ies"}, newest first`});
}
// Same text as tickets.py prompt NAME (tickets_lib.prompt), so a copy here works in any Claude Code chat.
function aiPrompt(c){
  const cat = String(c.name || "").split("-")[1], skill = {SEC:"/backend-design:audit", API:"/backend-design:audit", DB:"/backend-design:review-migration"}[cat] || "/backend-design:design";
  return `${skill} Check ${c.name} in TODO.md (file ~/nuc-homelab/tickets/${c.name}.md on the NUC, ssh server@100.64.0.10). Inspect the existing code, fix the issue, verify every checklist item against the Verification Gate, then close it with: ~/nuc-homelab/bin/tickets.py close ${c.name} "<evidence>". Guide me, don't solve it for me unless I ask. Never print secrets.`;
}

// ------------------------------------------------------------------ the page
function drawTicket(id){
  const c = caseFor(id); if (!c) return false; const T = full(id);
  const r = D.rows.find(x => x.id == c.id) || {sec:c.badges?.sec, pri:c.badges?.pri, address:[], tags:c.tags || []};
  const f = c.fields || {}, st = f.Status || (c.closed ? "Verified" : "Open"), pr = c.progress || {done:0,total:0,pct:0};
  const ex = (D.extra || {})[c.id] || {}, perf = speedOf(T?.speed) || (c.speed && c.speed.perf != null ? c.speed : ex.perf || null);
  const aiText = T?.ai_text || ex.ai_text, slug = String(c.name || c.title || "").toLowerCase().replace(/^p\d-[a-z]+-/, "").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 50);
  const role = ROLE_OF[c.closed ? "Verified" : st] || "sky", qn = (c.questions || []).filter(q => !(q.a||q.answer||q.answered)).length;
  const plan = ["Acceptance Criteria","Plan","Verification Gate","Reproduction Steps","Affected Files","Target Device / Env"].filter(k => f[k] && f[k] !== "Not recorded");
  $("#tk").dataset.topic = topicOf(c.name);   // 12-08: colours the top buttons and section headers (app.css)
  $("#tk").innerHTML = `
    <div class="bar-top"><div class="in"><button type="button" class="ib" data-close aria-label="Back to the list">${ic("back")}</button><span class="no">No. ${esc(c.id)}</span><span class="sp"></span>
      ${c.name ? `<button type="button" class="btn ai" data-copy="${c.id}" aria-label="Copy for AI">${ic("copy")}<span>Copy for AI</span></button>` : ""}
      <button type="button" class="btn ai" data-pdf="${c.id}" data-file="ticket-${c.id}${slug ? "-" + slug : ""}.pdf" aria-label="Download as PDF">${ic("file")}<span>PDF</span></button>
      <button type="button" class="btn ai" data-share="${c.id}" aria-label="Share PDF link">${ic("link")}<span>Share</span></button>
      <button type="button" class="ib" data-nova aria-label="Nova mode" aria-pressed="${document.documentElement.classList.contains("nova")}">${ic("moon")}</button></div></div>
    <div class="in">
    <header class="hero" style="--c:${ROLE_C[role]};background-image:url(${img(c.id + "hero", role)})">
      <span class="pill ${STATUS[st]||""}">${ic(stIcon(st))}${esc(stWord(st))}</span>
      <h1 id="tk-title">${esc(c.title)}</h1></header>
    <div class="under">${pills(r, perf?.perf, 4)}${sixTop(c.id, T)}
      <div class="big-prog"><span class="bar" role="img" aria-label="${pr.pct} percent done"><i style="width:${pr.pct}%"></i></span><b>${pr.done} of ${pr.total} part${pr.total===1?"":"s"}</b>
        <small>${c.parts?.length ? esc(c.parts.find(p => p.mark !== "x")?.text || "All parts finished") : c.closed ? "Closed" : "No parts yet"}</small></div></div>
    <div class="ttabs" role="tablist" aria-label="Ticket views">
      <button type="button" role="tab" id="tab-t" aria-selected="true" aria-controls="tp-t" data-ttab="t">${ic("list")}Ticket</button>
      <button type="button" role="tab" id="tab-s" aria-selected="false" aria-controls="tp-s" data-ttab="s" tabindex="-1">${ic("page")}Screenshots<em>${(T?.shots || []).length}</em></button></div>
    <div id="tp-t" role="tabpanel" aria-labelledby="tab-t">
    ${askSec(c.id, T)}
    ${six(c.id, T)}
    ${resolved(c, T)}
    ${summary(c, f, T)}
    ${(c.questions || []).length ? sec("q", "question", "Questions for you", questions(c.questions), {open:true, note: qn ? `${qn} open` : "all answered"}) : ""}
    ${factsLog(c, T)}
    ${sec("facts", "page", "Facts", facts(c, r, st), {open:!!c.thin, note:[stWord(st), SIZEW[r.block]].filter(Boolean).join(", ")})}
    ${sec("wrong", "warn", "Full write-up", `<p class="story">${esc(f.Issue || "Not written yet.")}</p>`, {peek:true})}
    ${sec("speed", "rocket", "Page speed", (T ? speedLine(T.history, c.created, T.closed_on) + speedBars(T.speed) : "") + speed(perf), {peek:true, open:!!(c.thin && perf) || !!(T?.history?.length > 1), note: perf ? `${perf.perf} performance` : "no check yet"})}
    ${T ? sec("secu", "shield", "Security", security(T.findings, c.id), {peek:true, open:!!T.findings?.total, note: T.findings ? (T.findings.total ? `${T.findings.now.open} open, ${T.findings.fought_off} fought off` : "nothing matched") : "not collected"}) : ""}
    ${c.thin ? "" : sec("work", "tool", "Work so far", work(c.work), {note: c.work ? fm(c.work.min) : "none yet"})}
    ${c.thin ? "" : sec("touch", "globe", "What it touches", touches(c.affects), {peek:true})}
    ${tagCards(c.id)}
    ${linked(c.related)}
    ${refs(c)}
    ${sec("plan", "check", "Plan and checks", plan.length ? `<dl class="kv plan">${plan.map(k => `<dt>${esc(k === "Acceptance Criteria" ? "Done when" : k === "Verification Gate" ? "Checked by" : k)}</dt><dd>${esc(f[k])}</dd>`).join("")}</dl>` : `<p class="dim">No plan written yet. The plan shows here once the ticket has one.</p>`, {peek:true, note: plan.length ? `${plan.length} part${plan.length>1?"s":""}` : "none yet"})}
    ${aiText ? sec("ai", "code", "Ticket file for AI", `<p class="dim small">The full ticket file, as Claude reads it. <button type="button" class="link" data-copy="${c.id}">Copy the prompt for AI</button></p><pre class="aitext">${esc(aiText)}</pre>`, {peek:true, note:`${aiText.split("\n").length} lines`}) : ""}
    ${c.thin && !D.live ? `<p class="sample">The preview has the full story for No. 1060, 1071 and 1080 only; other tickets show their list facts.</p>` : ""}
    </div>
    <div id="tp-s" role="tabpanel" aria-labelledby="tab-s" hidden>${shotsPanel(T?.shots)}</div>
    </div>`;
  return true;
}
