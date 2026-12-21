"""patch_card.py - evidence card (P2-UI-one-ticket-app-beta part 13, 2026-12-09).

Jason 12-09: pictures must show information relevant to the ticket and its changes. 196 of 221 closed tickets have
no web page, so their picture is an evidence card built from the ticket itself: the problem it had, what changed
(files / settings), the proof (close evidence + judged results), and security / speed before vs after. Shown first
in the Pictures tab; print.js now prints the tab when it has a card OR a screenshot (WAS screenshots only).
Run on the NUC: python3 patch_card.py (backups *.bak-card-20261209).
"""
import pathlib
import shutil

D = pathlib.Path.home() / "nuc-homelab/tickets-app/preview"


def edit(name, pairs):
    p = D / name
    shutil.copy2(p, p.with_name(p.name + ".bak-card-20261209"))
    s = p.read_text()
    for old, new in pairs:
        assert s.count(old) == 1, (name, old[:70])
        s = s.replace(old, new)
    p.write_text(s)
    print("patched", name)


CARD = r'''// ------------------------------------------------------------------ evidence card (12-09, part 13)
// Jason 12-09: "I need ones that show information relevant to the ticket and the changes." A closed (or Closing)
// ticket gets a card made from its own record: the problem, what changed, the proof, and before vs after numbers.
// Tickets with a page get it too, above their start / close pictures.
function evidenceCard(c, T){
  if (!T || !(c.closed || c.fields?.Status === "Closing")) return "";
  const f = c.fields || {}, R = T.resolved || {}, dr = T.draft || {};
  const proof = [...(T.ai_text || "").matchAll(/Closed: \((\d{4}-\d{2}-\d{2}) [\d:]+\) (.+)/g)].pop()
    || [...(T.ai_text || "").matchAll(/Closing: \((\d{4}-\d{2}-\d{2}) [\d:]+\) until [\d: -]+ \| (.+)/g)].pop();
  const was = dr.problem || f.Issue, now = R.fixed, where = f["Affected Files"];
  const res = (T.results || []).slice(0, 4);
  const fo = T.findings, sp = T.speed || {};
  const nums = [];
  if (fo?.total) nums.push(["Security findings open", fo.at_open?.open, fo.now?.open]);
  if (sp.open?.row?.perf != null || sp.close?.row?.perf != null) nums.push(["Page performance", sp.open?.row?.perf, sp.close?.row?.perf]);
  const row = ([k, a, b]) => `<tr><th scope="row">${esc(k)}</th><td>${a ?? "–"}</td><td>${b ?? "–"}</td></tr>`;
  const st = {good: "Good", "was-bad": "Was bad, fixed", left: "Still wrong"};
  return `<figure class="evcard" aria-label="Evidence card for ticket ${esc(c.id)}">
    <figcaption><b>No. ${esc(c.id)}</b> ${esc(c.title || f.Title || "")}<span class="dim">${c.closed ? `closed ${esc(T.closed_on || "")}` : "closing"}</span></figcaption>
    <dl class="kv">
      ${was ? `<dt>The problem</dt><dd>${esc(was)}</dd>` : ""}
      ${now ? `<dt>What changed</dt><dd>${esc(now)}</dd>` : ""}
      ${where ? `<dt>Where</dt><dd>${esc(where)}</dd>` : ""}
      ${proof ? `<dt>Proof</dt><dd>${esc(proof[2])} <span class="dim">(${esc(proof[1])})</span></dd>` : ""}
    </dl>
    ${res.length ? `<ul class="evres">${res.map(r => `<li class="${esc(r.state)}"><b>${esc(st[r.state] || r.state)}</b>${r.score != null ? ` <span class="dim">${esc(r.score)}/100</span>` : ""}: ${esc(r.text)}</li>`).join("")}</ul>` : ""}
    ${nums.length ? `<table class="evnums"><thead><tr><th scope="col"></th><th scope="col">At start</th><th scope="col">At close</th></tr></thead><tbody>${nums.map(row).join("")}</tbody></table>` : ""}
  </figure>`;
}

'''

edit("graphs.js", [
    ("// ------------------------------------------------------------------ screenshots tab + references",
     CARD + "// ------------------------------------------------------------------ screenshots tab + references"),
])
edit("ticket.js", [
    ('''<div id="tp-s" role="tabpanel" aria-labelledby="tab-s" hidden>${shotsPanel(T?.shots)}</div>''',
     '''<div id="tp-s" role="tabpanel" aria-labelledby="tab-s" hidden>${evidenceCard(c, T)}${shotsPanel(T?.shots)}</div>'''),
])
edit("print.js", [
    ('''if (ts && ts.querySelector("img")) { ts.hidden = false; ts.insertAdjacentHTML("afterbegin", `<h2 class="print-h">Screenshots</h2>`); }''',
     '''if (ts && ts.querySelector("img, .evcard")) { ts.hidden = false; ts.insertAdjacentHTML("afterbegin", `<h2 class="print-h">Pictures and evidence</h2>`); }'''),
])
edit("app.css", [
    (".shots{list-style:none;",
     ".evcard{margin:0 0 18px;padding:14px 16px;border:1px solid var(--line);border-left:4px solid var(--accent);border-radius:var(--radius);background:var(--card)}\n"
     ".evcard figcaption{display:flex;flex-wrap:wrap;gap:4px 10px;align-items:baseline;margin-bottom:8px}.evcard figcaption .dim{margin-left:auto}\n"
     ".evcard dl{margin:0 0 8px}.evres{list-style:none;margin:0 0 8px;padding:0;display:grid;gap:4px}"
     ".evres li{padding-left:10px;border-left:3px solid var(--line)}.evres li.good,.evres li.was-bad{border-color:var(--good)}.evres li.left{border-color:var(--bad)}\n"
     ".evnums{border-collapse:collapse;font-variant-numeric:tabular-nums}.evnums th,.evnums td{padding:2px 12px 2px 0;text-align:left}.evnums td{text-align:right}\n"
     "html.print .evcard{break-inside:avoid}\n"
     ".shots{list-style:none;"),
])
