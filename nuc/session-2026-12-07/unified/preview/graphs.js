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
function speedLine(h, opened, closed){
  if (!h || h.length < 2) return `<p class="dim small">The trend line appears after the second daily check of this page${h && h.length ? ` (one so far, ${esc(h[0].date)})` : ""}.</p>`;
  const W = 320, Hh = 150, L = 30, R = 8, T = 10, B = 26, t0 = day(h[0].date), t1 = Math.max(day(h[h.length - 1].date), t0 + 864e5);
  // several checks a day: spread them by their HHMM so the line does not stack on one x
  const tx = p => day(p.date) + (p.stamp ? (+p.stamp.slice(9, 11) * 60 + +p.stamp.slice(11, 13)) * 6e4 : 0);
  const span = Math.max(tx(h[h.length - 1]) - tx(h[0]), 1);
  const x = p => L + (W - L - R) * (tx(p) - tx(h[0])) / span, y = v => T + (Hh - T - B) * (1 - v / 100);
  const xd = d => L + (W - L - R) * Math.min(1, Math.max(0, (day(d) - tx(h[0])) / span));
  const grid = [0, 50, 90, 100].map(v => `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" class="gl"/><text x="${L - 4}" y="${y(v) + 3}" class="ax" text-anchor="end">${v}</text>`).join("");
  const mark = (d, lab) => d && day(d) >= t0 - 864e5 && day(d) <= t1 + 864e5 ? `<line x1="${xd(d)}" x2="${xd(d)}" y1="${T}" y2="${Hh - B}" class="mk"/><text x="${xd(d)}" y="${Hh - 8}" class="ax" text-anchor="middle">${lab}</text>` : "";
  const lines = SCORES.map(([k, , col]) => { const pts = h.filter(p => p[k] != null);
    return `<polyline fill="none" stroke="${col}" stroke-width="2" points="${pts.map(p => `${x(p).toFixed(1)},${y(p[k]).toFixed(1)}`).join(" ")}"/>${pts.map(p => `<circle cx="${x(p).toFixed(1)}" cy="${y(p[k]).toFixed(1)}" r="2.6" fill="${col}" class="pt"/>`).join("")}`; }).join("");
  const last = h[h.length - 1];
  return `<figure class="gfig"><svg class="gline" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Lighthouse scores over ${h.length} checks, ${esc(h[0].date)} to ${esc(last.date)}">${grid}${mark(opened, "opened")}${mark(closed, "closed")}${lines}
    <text x="${L}" y="${Hh - 8}" class="ax">${esc(h[0].date.slice(5))}</text><text x="${W - R}" y="${Hh - 8}" class="ax" text-anchor="end">${esc(last.date.slice(5))}</text></svg>
    <figcaption><ul class="glegend">${SCORES.map(([k, l, col]) => `<li><i style="background:${col}"></i>${l} <b>${last[k] ?? "-"}</b></li>`).join("")}</ul>
    <span class="dim small">${h.length} checks of this page. Higher is better; 90 or more is good.</span></figcaption></figure>`;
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
// radar(axes, sides): axes [[key, label]], sides [{vals:{key:0..100}, cls, label}]; outer edge = 100 = clean.
function radar(axes, sides, title){
  const S = 220, c = S / 2, r = 72, n = axes.length, ang = i => -Math.PI / 2 + 2 * Math.PI * i / n;
  const pt = (i, v) => [c + r * v / 100 * Math.cos(ang(i)), c + r * v / 100 * Math.sin(ang(i))];
  const ring = v => `<polygon class="ring" points="${axes.map((_, i) => pt(i, v).map(z => z.toFixed(1)).join(",")).join(" ")}"/>`;
  const spokes = axes.map((_, i) => `<line class="spoke" x1="${c}" y1="${c}" x2="${pt(i, 100)[0].toFixed(1)}" y2="${pt(i, 100)[1].toFixed(1)}"/>`).join("");
  const labels = axes.map(([k, l], i) => { const [lx, ly] = pt(i, 128), a = Math.abs(lx - c) < 8 ? "middle" : lx > c ? "start" : "end";
    const v = sides[sides.length - 1].vals[k];
    return `<text x="${lx.toFixed(1)}" y="${(ly + 3).toFixed(1)}" text-anchor="${a}" class="rl">${esc(l)}${v == null ? `<tspan x="${lx.toFixed(1)}" dy="11" class="rv nc">not checked</tspan>` : `<tspan class="rv"> ${v}</tspan>`}</text>`; }).join("");
  // 12-08: a corner no scan covered (null) is left out of the shape and marked with a hollow grey ring (WAS drawn at 100)
  const shapes = sides.map(s => `<polygon class="shape ${s.cls}" points="${axes.map(([k], i) => s.vals[k] == null ? null : pt(i, Math.max(4, s.vals[k])).map(z => z.toFixed(1)).join(",")).filter(Boolean).join(" ")}"/>`).join("");
  const nc = axes.map(([k], i) => sides[sides.length - 1].vals[k] == null ? `<circle class="ncdot" cx="${pt(i, 100)[0].toFixed(1)}" cy="${pt(i, 100)[1].toFixed(1)}" r="5"/>` : "").join("");
  const desc = axes.map(([k, l]) => `${l} ${sides.map(s => s.vals[k] ?? "not checked").join(" to ")}`).join("; ");
  return `<figure class="gfig radar"><svg viewBox="-60 -6 ${S + 120} ${S + 12}" role="img" aria-label="${esc(title)}: ${esc(desc)}">${[25, 50, 75, 100].map(ring).join("")}${spokes}${shapes}${nc}${labels}</svg>
    <figcaption>${esc(title)}</figcaption></figure>`;
}
const SEVW = {CRITICAL:"Critical", HIGH:"High", MEDIUM:"Medium", LOW:"Low", INFO:"Info"};
const safeUrl = u => /^https?:\/\//i.test(String(u || "")) ? String(u) : "";
function security(f){
  if (!f) return `<p class="dim">The security collector has not run for this ticket yet.</p>`;
  const o = f.at_open, n = f.now, same = o.date === n.date;
  const pick = k => same ? [{vals:n[k], cls:"now"}] : [{vals:o[k], cls:"open"}, {vals:n[k], cls:"now"}];
  const key = `<p class="glkey"><span class="k now"></span>${f.closed ? "At close" : "Now"}, ${esc(n.date)}${same ? "" : `<span class="k open"></span>At open, ${esc(o.date)}`}</p>`;
  const graphs = `<div class="radars">${radar(f.corners, pick("corners"), "Where it stands (5 corners)")}${radar(f.severities.map(s => [s, SEVW[s]]), pick("severity"), "By severity")}</div>${key}`;
  const head = f.total ? `<p class="span"><b>${f.fought_off ? `Fought off ${f.fought_off}` : "Nothing fixed yet"}</b> <span class="dim">${n.open} still open of ${f.total} matched finding${f.total === 1 ? "" : "s"}${n.grade ? `, page grade ${esc(n.grade.grade)} (Mozilla Observatory)` : ""}</span></p>`
    : `<p class="span"><b>No findings matched this ticket yet</b>${n.grade ? ` <span class="dim">Page grade ${esc(n.grade.grade)} (Mozilla Observatory, ${esc(n.grade.date)})</span>` : ""}</p>`;
  const list = (f.items || []).length ? `<h3 class="mini">Matched findings</h3><ul class="finds">${f.items.map(r => { const u = safeUrl(r.link);
    return `<li class="${r.fixed_at ? "fixed" : ""}"><span class="sv ${esc((r.severity || "MEDIUM").toLowerCase())}">${esc(SEVW[r.severity] || "Unrated")}</span>
      <span class="ft">${u ? `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(r.rule)}</a>` : esc(r.rule)} ${esc(r.pkg ? `in ${r.pkg} ${r.version || ""}` : r.file ? `in ${r.file}` : "")}</span>
      <span class="dim small">${esc(r.title)}</span>
      <span class="dim small">${esc(r.why)}${r.where?.length > 1 ? `, ${r.where.length} places` : ""}. Found ${esc(r.first_seen)}${r.fixed_at ? `, fixed ${esc(r.fixed_at)}` : r.fixed_version ? `, fix: update to ${esc(r.fixed_version)}` : ", still open"}.</span></li>`; }).join("")}</ul>` : "";
  const cc = f.code_check, list2 = a => a.slice(0, 4).map(esc).join(", ") + (a.length > 4 ? ` and ${a.length - 4} more` : "");
  const code = !cc ? "" : !cc.files.length ? `<p class="span"><b>Code faults: not checked.</b> <span class="dim">This ticket names no files or folders, so no code scan can be tied to it.</span></p>`
    : !cc.covered.length ? `<p class="span"><b>Code faults: not checked.</b> <span class="dim">No scan has covered ${list2(cc.missing)} yet.</span></p>`
    : `<p class="span"><b>Code faults: checked ${cc.covered.length} of ${cc.files.length}</b> <span class="dim">named file${cc.files.length === 1 ? "" : "s"} or folders with semgrep (${esc(cc.how.join(", "))}, ${esc(cc.last)}${cc.repos.length ? `, in ${list2(cc.repos)}` : ""}).${cc.missing.length ? ` Not checked: ${list2(cc.missing)}.` : ""}</span></p>`;
  return `${head}${code}${graphs}<p class="dim small">${esc(f.formula)} Scans so far since ${esc(f.first_scan)}${same ? "; the at-open shape appears once a later scan differs" : ""}.</p>${list}`;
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
