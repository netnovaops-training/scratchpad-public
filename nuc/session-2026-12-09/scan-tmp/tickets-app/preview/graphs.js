/* graphs.js - round 5 of the ticket app preview (P2-UI-one-ticket-app-beta, 2026-12-07).
   Jason 12-07: "I don't see the snapshots or references in the tickets. There is supposed to be a lighthouse graph in
   speed ... show trends ... a spider graph ... the vuln it fought off". Plain inline SVG, no library (CSP script-src
   'self'). Loaded after ticket.js and before app.js; uses its helpers (esc, ic, sec, ymd) at call time.
   - speedLine(history, opened, closed): the 4 Lighthouse scores per page check, open / close days marked
   - speedBars(sp): the 4 scores at open vs at close / now, change written beside each
   - security(f): two spider graphs (5 corners; 5 severities), dashed = at open, solid = now / at close, + findings
   - shotsPanel(shots), refs(c): the Screenshots tab and the References section
   Every value from the API goes through esc(); links are kept only when they are http(s). */
"use strict";

const SCORES = [["perf", "Performance", "var(--g1)"], ["a11y", "Accessibility", "var(--g2)"],
  ["bp", "Best practices", "var(--g3)"], ["seo", "SEO", "var(--g4)"]];
const day = s => Date.parse(String(s).slice(0, 10) + "T12:00:00");

// ------------------------------------------------------------------ speed: line over time
/* Redrawn 2026-12-09 (Jason: "the speed graph with the lines makes little sense ... Can it have an x and y axis over
   time?"). Now: a named y axis (Score, zoomed to the data but always showing 90-100), a shaded 90-100 "good" band,
   a named x axis (Check date) with a tick per check day, each line named with its latest score at its right end
   (labels nudged apart so overlapping lines stay readable), and a hover tooltip per check. Under 3 checks there is
   no trend to draw, so it says so and the before/after table (speedBars) carries the numbers.
   Colors --g1..--g4 checked with the dataviz validate_palette.js: light and dark both pass (dark re-stepped 12-09). */
function speedLine(h, opened, closed){
  if (!h || h.length < 3) return `<p class="dim small">The trend graph appears after the third check of this page${h && h.length ? ` (${h.length} so far, last ${esc(h[h.length - 1].date)})` : ""}. The table below has the scores.</p>`;
  const W = 360, Hh = 196, L = 40, R = 104, T = 10, B = 40, pw = W - L - R, ph = Hh - T - B;
  // several checks a day: spread them by their HHMM so the line does not stack on one x
  const tx = p => day(p.date) + (p.stamp ? (+p.stamp.slice(9, 11) * 60 + +p.stamp.slice(11, 13)) * 6e4 : 0);
  const t0 = tx(h[0]), t1 = tx(h[h.length - 1]), span = Math.max(t1 - t0, 1);
  const vals = h.flatMap(p => SCORES.map(([k]) => p[k]).filter(v => v != null));
  const lo = Math.min(80, Math.max(0, Math.floor((Math.min(...vals) - 5) / 10) * 10));
  const x = t => L + pw * (t - t0) / span, y = v => T + ph * (1 - (v - lo) / (100 - lo));
  const step = 100 - lo > 40 ? 20 : 10;
  const ticks = [...new Set([...Array.from({length: Math.floor((100 - lo) / step) + 1}, (_, i) => lo + i * step), 90, 100])].filter(v => v >= lo && v <= 100);
  const band = `<rect x="${L}" y="${y(100)}" width="${pw}" height="${(y(90) - y(100)).toFixed(1)}" class="gband"/><text x="${L + 4}" y="${y(100) + 10}" class="ax">good (90+)</text>`;
  const grid = ticks.map(v => `<line x1="${L}" x2="${L + pw}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}" class="gl"/><text x="${L - 5}" y="${(y(v) + 3).toFixed(1)}" class="ax" text-anchor="end">${v}</text>`).join("");
  // one x tick per check day, thinned to at most 6 so the dates never collide
  const days = [...new Set(h.map(p => p.date.slice(0, 10)))], every = Math.ceil(days.length / 6);
  const xt = days.filter((d, i) => i % every === 0 || i === days.length - 1).map(d => { const xx = Math.min(L + pw, Math.max(L, x(day(d))));
    return `<line x1="${xx}" x2="${xx}" y1="${T + ph}" y2="${T + ph + 4}" class="gtick"/><text x="${xx}" y="${T + ph + 15}" class="ax" text-anchor="middle">${esc(d.slice(5))}</text>`; }).join("");
  const axes = `<line x1="${L}" x2="${L}" y1="${T}" y2="${T + ph}" class="gaxis"/><line x1="${L}" x2="${L + pw}" y1="${T + ph}" y2="${T + ph}" class="gaxis"/>
    <text transform="translate(11 ${T + ph / 2}) rotate(-90)" class="gat" text-anchor="middle">Score (0-100)</text>
    <text x="${L + pw / 2}" y="${Hh - 4}" class="gat" text-anchor="middle">Check date</text>`;
  const mark = (d, lab) => d && day(d) >= t0 - 864e5 && day(d) <= t1 + 864e5 ? (xx => `<line x1="${xx}" x2="${xx}" y1="${T}" y2="${T + ph}" class="mk"/><text x="${xx + 3}" y="${T + ph - 4}" class="ax">${lab}</text>`)(Math.min(L + pw, Math.max(L, x(day(d))))) : "";
  const lines = SCORES.map(([k, , col]) => { const pts = h.filter(p => p[k] != null);
    return `<polyline fill="none" stroke="${col}" stroke-width="2" stroke-linejoin="round" points="${pts.map(p => `${x(tx(p)).toFixed(1)},${y(p[k]).toFixed(1)}`).join(" ")}"/>${pts.map(p => `<circle cx="${x(tx(p)).toFixed(1)}" cy="${y(p[k]).toFixed(1)}" r="4" fill="${col}" class="pt"/>`).join("")}`; }).join("");
  // direct labels at the right end: sorted by height, pushed at least 12px apart, kept inside the plot
  const last = h[h.length - 1];
  const ends = SCORES.filter(([k]) => last[k] != null).map(([k, l, col]) => ({l, col, v: last[k], y0: y(last[k]), yy: y(last[k])})).sort((a, b) => a.yy - b.yy);
  ends.forEach((e, i) => { if (i && e.yy - ends[i - 1].yy < 12) e.yy = ends[i - 1].yy + 12; });
  const over = ends.length ? ends[ends.length - 1].yy - (T + ph) : 0; if (over > 0) ends.forEach(e => e.yy -= over);
  const labs = ends.map(e => `<line x1="${L + pw + 4}" x2="${L + pw + 12}" y1="${e.y0.toFixed(1)}" y2="${e.yy.toFixed(1)}" stroke="${e.col}" stroke-width="2"/><text x="${L + pw + 15}" y="${(e.yy + 3).toFixed(1)}" class="glab">${e.l} <tspan class="glv">${e.v}</tspan></text>`).join("");
  // hover: one invisible column per check, its tooltip lists the four scores
  const hit = h.map(p => `<rect x="${(x(tx(p)) - 7).toFixed(1)}" y="${T}" width="14" height="${ph}" class="ghit"><title>${esc(p.date.slice(0, 10))}: ${SCORES.map(([k, l]) => `${l} ${p[k] ?? "-"}`).join(", ")}</title></rect>`).join("");
  return `<figure class="gfig"><svg class="gline" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Lighthouse scores over ${h.length} checks, ${esc(h[0].date)} to ${esc(last.date)}. Latest: ${SCORES.map(([k, l]) => `${l} ${last[k] ?? "none"}`).join(", ")}">${band}${grid}${axes}${xt}${mark(opened, "opened")}${mark(closed, "closed")}${lines}${labs}${hit}</svg>
    <figcaption><ul class="glegend">${SCORES.map(([k, l, col]) => `<li><i style="background:${col}"></i>${l} <b>${last[k] ?? "-"}</b></li>`).join("")}</ul>
    <span class="dim small">${h.length} checks of this page, ${esc(h[0].date.slice(0, 10))} to ${esc(last.date.slice(0, 10))}. Each line is one Lighthouse score; higher is better, 90 or more is good. Hover a check for its numbers.</span></figcaption></figure>`;
}

// ------------------------------------------------------------------ speed: before / after bars
function speedBars(sp){
  if (!sp || !sp.open) return "";
  const a = sp.open.row, b = (sp.close || sp.open).row, two = !!sp.close;
  return `<div class="gbars" role="table" aria-label="Scores at open${two ? " and at close or now" : ""}">
    <div class="gbh" role="row"><span role="columnheader">Score</span><span role="columnheader">At open, ${esc(ymd(sp.open.date))}</span>${two ? `<span role="columnheader">${esc(ymd(sp.close.date))}</span>` : ""}</div>
    ${SCORES.map(([k, l, col]) => { const d = two && a[k] != null && b[k] != null ? b[k] - a[k] : null;
      return `<div class="gbr" role="row"><span role="rowheader">${l}</span>
        <span role="cell" class="gb"><i class="was" style="width:${a[k] ?? 0}%"></i><b>${a[k] ?? "-"}</b></span>
        ${two ? `<span role="cell" class="gb"><i style="width:${b[k] ?? 0}%;background:${col}"></i><b>${b[k] ?? "-"}</b>${d ? `<em class="${d > 0 ? "up" : "dn"}">${d > 0 ? "+" : ""}${d}</em>` : ""}</span>` : ""}</div>`; }).join("")}</div>`;
}

// ------------------------------------------------------------------ security: spider graphs
// radar(axes, sides): axes [[key, label]], sides [{vals:{key:0..100}, cls, label}]; values are RISK since 12-09: centre 0 = clean.
/* 2026-12-09 (Jason: "label the spider graph and show changes before and after"): the rings are numbered
   (25/50/75/100) with "centre = most findings, edge = clean", each corner shows "at open -> now (change)", each
   point has a dot and a hover note, and a before/after table sits under each graph. */
function radar(axes, sides, title, head = "Corner"){
  const S = 220, c = S / 2, r = 72, n = axes.length, ang = i => -Math.PI / 2 + 2 * Math.PI * i / n;
  const pt = (i, v) => [c + r * v / 100 * Math.cos(ang(i)), c + r * v / 100 * Math.sin(ang(i))];
  const two = sides.length > 1, a0 = sides[0].vals, a1 = sides[sides.length - 1].vals;
  const dif = k => two && a0[k] != null && a1[k] != null ? a1[k] - a0[k] : null;
  const sg = d => d == null ? "" : d > 0 ? `+${d}` : d < 0 ? `${d}` : "no change";  // risk: down is better
  const ring = v => `<polygon class="ring" points="${axes.map((_, i) => pt(i, v).map(z => z.toFixed(1)).join(",")).join(" ")}"/>`;
  // ring numbers in the gap between the first two spokes, clear of the corner labels
  const ga = -Math.PI / 2 + Math.PI / n, rnum = [25, 50, 75, 100].map(v => `<text x="${(c + r * v / 100 * Math.cos(ga)).toFixed(1)}" y="${(c + r * v / 100 * Math.sin(ga) + 3).toFixed(1)}" class="rn" text-anchor="middle">${v}</text>`).join("");
  const spokes = axes.map((_, i) => `<line class="spoke" x1="${c}" y1="${c}" x2="${pt(i, 100)[0].toFixed(1)}" y2="${pt(i, 100)[1].toFixed(1)}"/>`).join("");
  const labels = axes.map(([k, l], i) => { const [lx, ly] = pt(i, 128), a = Math.abs(lx - c) < 8 ? "middle" : lx > c ? "start" : "end";
    const v = a1[k], d = dif(k), was = two && a0[k] != null && d !== 0 ? `${a0[k]} to ` : "";
    return `<text x="${lx.toFixed(1)}" y="${(ly + 3).toFixed(1)}" text-anchor="${a}" class="rl">${esc(l)}${v == null ? `<tspan x="${lx.toFixed(1)}" dy="11" class="rv nc">not checked</tspan>`
      : `<tspan x="${lx.toFixed(1)}" dy="11" class="rv">${was}${v}</tspan>${d ? `<tspan class="rd"> (${sg(d)})</tspan>` : ""}`}</text>`; }).join("");
  // 12-08: a corner no scan covered (null) is left out of the shape and marked with a hollow grey ring (WAS drawn at 100)
  const shapes = sides.map(s => `<polygon class="shape ${s.cls}" points="${axes.map(([k], i) => s.vals[k] == null ? null : pt(i, Math.max(3, s.vals[k])).map(z => z.toFixed(1)).join(",")).filter(Boolean).join(" ")}"/>`).join("");
  const dots = sides.map(s => axes.map(([k, l], i) => s.vals[k] == null ? "" : (([x, y]) => `<circle class="rdot ${s.cls}" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="3.5"/>`)(pt(i, Math.max(3, s.vals[k])))).join("")).join("");
  const hit = axes.map(([k, l], i) => a1[k] == null ? "" : (([x, y]) => `<circle class="rhit" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="10"><title>${esc(l)}: ${two ? `at open ${a0[k] ?? "not checked"}, ` : ""}now ${a1[k]}${dif(k) != null ? ` (${sg(dif(k))})` : ""}</title></circle>`)(pt(i, Math.max(3, a1[k])))).join("");
  // afk 12-09: since the risk flip the outer edge means worst, so a ring there read as "worst"; a not-checked corner
  // is now its whole spoke dashed (same .ncdot style), with "not checked" in the label and the table
  const nc = axes.map(([k], i) => a1[k] == null ? `<line class="ncdot" x1="${c}" y1="${c}" x2="${pt(i, 100)[0].toFixed(1)}" y2="${pt(i, 100)[1].toFixed(1)}"/>` : "").join("");
  const desc = axes.map(([k, l]) => `${l} ${sides.map(s => s.vals[k] ?? "not checked").join(" to ")}`).join("; ");
  // before/after table: one row per corner
  const word = d => d == null ? "" : d < 0 ? `${sg(d)} better` : d > 0 ? `${sg(d)} worse` : "no change";
  const tbl = `<table class="rtab"><thead><tr><th scope="col">${head}</th>${two ? `<th scope="col">At open</th>` : ""}<th scope="col">${two ? "Now" : "Score"}</th>${two ? `<th scope="col">Change</th>` : ""}</tr></thead><tbody>${axes.map(([k, l]) =>
    `<tr><th scope="row">${esc(l)}</th>${two ? `<td>${a0[k] ?? "-"}</td>` : ""}<td>${a1[k] ?? "not checked"}</td>${two ? `<td class="${dif(k) < 0 ? "dn good" : dif(k) > 0 ? "up bad" : ""}">${word(dif(k)) || "-"}</td>` : ""}</tr>`).join("")}</tbody></table>`;
  return `<figure class="gfig radar"><svg viewBox="-60 -6 ${S + 120} ${S + 18}" role="img" aria-label="${esc(title)}: ${esc(desc)}">${[25, 50, 75, 100].map(ring).join("")}${spokes}${rnum}${shapes}${dots}${nc}${labels}${hit}</svg>
    <figcaption>${esc(title)}<span class="dim small rsub">Risk 0-100, lower is better: 0 at the centre = nothing found, out toward 100 = more open findings. A smaller shape is safer.</span>${tbl}</figcaption></figure>`;
}
const SEVW = {CRITICAL:"Critical", HIGH:"High", MEDIUM:"Medium", LOW:"Low", INFO:"Info"};
const safeUrl = u => /^https?:\/\//i.test(String(u || "")) ? String(u) : "";
function security(f, id){
  if (!f) return `<p class="dim">The security collector has not run for this ticket yet.</p>`;
  const o = f.at_open, n = f.now, same = o.date === n.date;
  // 12-09 (Jason: "reverse the scores so that the graph shows only bad scores"): drawn as risk = 100 - score,
  // so 0 = nothing found sits at the centre and open findings push the shape outward
  const risk = v => Object.fromEntries(Object.entries(v || {}).map(([k, x]) => [k, x == null ? null : 100 - x]));
  const pick = k => same ? [{vals:risk(n[k]), cls:"now"}] : [{vals:risk(o[k]), cls:"open"}, {vals:risk(n[k]), cls:"now"}];
  const key = `<p class="glkey"><span class="k now"></span>${f.closed ? "At close" : "Now"}, ${esc(n.date)}${same ? "" : `<span class="k open"></span>At open, ${esc(o.date)}`}</p>`;
  const graphs = `<div class="radars">${radar(f.corners, pick("corners"), "Where it stands (5 corners)")}${radar(f.severities.map(s => [s, SEVW[s]]), pick("severity"), "By severity", "Severity")}</div>${key}`;
  const head = f.total ? `<p class="span"><b>${f.fought_off ? `Fought off ${f.fought_off}` : "Nothing fixed yet"}</b> <span class="dim">${n.open} still open of ${f.total} matched finding${f.total === 1 ? "" : "s"}${n.grade ? `, page grade ${esc(n.grade.grade)} (Mozilla Observatory)` : ""}</span></p>`
    : `<p class="span"><b>No findings matched this ticket yet</b>${n.grade ? ` <span class="dim">Page grade ${esc(n.grade.grade)} (Mozilla Observatory, ${esc(n.grade.date)})</span>` : ""}</p>`;
  const list = (f.items || []).length ? `<h3 class="mini">Matched findings</h3><ul class="finds">${f.items.map(r => { const u = safeUrl(r.link);
    return `<li class="${r.fixed_at ? "fixed" : ""}"><span class="sv ${esc((r.severity || "MEDIUM").toLowerCase())}">${esc(SEVW[r.severity] || "Unrated")}</span>
      <span class="ft">${u ? `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(r.rule)}</a>` : esc(r.rule)} ${esc(r.pkg ? `in ${r.pkg} ${r.version || ""}` : r.file ? `in ${r.file}` : "")}</span>
      <span class="dim small">${esc(r.title)}</span>
      <span class="dim small">${esc(r.why)}${r.where?.length > 1 ? `, ${r.where.length} places` : ""}. Found ${esc(r.first_seen)}${r.fixed_at ? `, fixed ${esc(r.fixed_at)}` : r.fixed_version ? `, fix: update to ${esc(r.fixed_version)}` : ", still open"}.</span></li>`; }).join("")}</ul>` : "";
  const cc = f.code_check, list2 = a => a.slice(0, 4).map(esc).join(", ") + (a.length > 4 ? ` and ${a.length - 4} more` : "");
  const code = !cc ? "" : !cc.files.length ? `<p class="span"><b>Code faults: not checked.</b> <span class="dim">This ticket names no files or folders, so no code scan can be tied to it. To get it checked, add the files or folders (with their folder path, e.g. ai-stack/rust/auth or rust/auth/main.rs) to the Affected Files field of the ticket. The nightly code scan (04:40) then runs semgrep on them.</span></p>`
    : !cc.covered.length ? `<p class="span"><b>Code faults: not checked.</b> <span class="dim">No scan has covered ${list2(cc.missing)} yet. The nightly code scan (04:40) checks them if they are in a Gitea repo. To check now, on the NUC run <code>~/nuc-homelab/bin/ticket_code_scan.py --ticket ${esc(id ?? "N")}</code>.</span></p>`
    : `<p class="span"><b>Code faults: checked ${cc.covered.length} of ${cc.files.length}</b> <span class="dim">named file${cc.files.length === 1 ? "" : "s"} or folders with semgrep (${esc(cc.how.join(", "))}, ${esc(cc.last)}${cc.repos.length ? `, in ${list2(cc.repos)}` : ""}).${cc.missing.length ? ` Not checked: ${list2(cc.missing)}.` : ""}</span></p>`;
  return `${head}${code}${graphs}<p class="dim small">${esc(f.formula)} The graphs draw risk = 100 minus that score. Scans so far since ${esc(f.first_scan)}${same ? "; the at-open shape appears once a later scan differs" : ""}.</p>${list}`;
}

// ------------------------------------------------------------------ screenshots tab + references
function shotsPanel(shots){
  if (!shots || !shots.length) return `<p class="dim">No screenshots for this ticket yet. They come with the Lighthouse checks once the ticket names a page.</p>`;
  const own = shots.filter(s => s.own), page = shots.filter(s => !s.own).reverse();
  const fig = s => `<li><button type="button" class="shot" data-shot="${esc(s.src)}" data-cap="${esc(`${s.stage === "daily" ? "Daily check" : s.stage}, ${s.date}${s.perf != null ? `, performance ${s.perf}` : ""}`)}">
      <img src="${esc(s.src)}" alt="${esc(`Page screenshot, ${s.stage}, ${s.date}`)}" loading="lazy" width="206" height="412"><span>${esc(s.stage === "daily" ? s.date : `${s.stage}, ${s.date}`)}${s.perf != null ? ` <b>${s.perf}</b>` : ""}</span></button></li>`;
  return `${own.length ? `<h3 class="mini">This ticket</h3><ul class="shots">${own.map(fig).join("")}</ul>` : ""}
    ${page.length ? `<h3 class="mini">The page, newest first</h3><ul class="shots">${page.map(fig).join("")}</ul>` : ""}`;
}
function refs(c){
  // links Claude used while working the ticket. Left out (12-07, 1080 had ~200 such links): Claude session links,
  // IP addresses and one-word hosts (test commands), example / test / evil domains, links with $ { [ placeholders
  const junk = u => { let h; try { h = new URL(u).hostname; } catch { return true; }
    return /^(\d{1,3}\.){3}\d{1,3}$/.test(h) || !h.includes(".") || /(^|\.)(example\.(com|org|net)|test|invalid|localhost)$/.test(h)
      || /(^|\.)evil\./.test(h) || /claude\.ai$/.test(h) || h.endsWith(".ts.net") || /[$\[\]{}]|%7B/i.test(u); };
  const links = [...new Set((c.sources_used || []).map(safeUrl).filter(u => u && !junk(u)))];
  const d = c.docs || {}, docs = [["Code file", d.code_file], ["Where it lives", d.affected]].filter(x => x[1] && x[1] !== "Not recorded");
  if (!links.length && !docs.length) return "";
  return sec("refs", "link", "References", `${links.length ? `<ul class="refs">${links.map(u => `<li><a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(u.replace(/^https?:\/\//, "").replace(/\/$/, ""))}</a></li>`).join("")}</ul>` : ""}
    ${docs.length ? `<dl class="kv">${docs.map(([k, v]) => `<dt>${k}</dt><dd>${esc(v)}</dd>`).join("")}</dl>` : ""}`, {peek:true, note:`${links.length} link${links.length === 1 ? "" : "s"}`});
}
