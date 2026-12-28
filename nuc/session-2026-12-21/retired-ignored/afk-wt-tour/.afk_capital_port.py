#!/usr/bin/env python3
"""afk 2026-12-13: port the Vegas page fixes to tour/capital/index.html, one step per run, then rebuild the six
part pages (always, cal, forms, help, places, support) from it: each copy = index.html with its own <title> and
<body data-part> (the only two lines they differed by on 12-13). Run in ~/afk-wt-tour:  capital_port.py STEP
Fails loudly when a target text is not found exactly once.
"""
import re, sys
from pathlib import Path

C = Path("web/public/tour/capital")
STEPS = {
 "price": [
  ('<fieldset class="foodonly"><legend>Price</legend><div class="pills three" id="e-price"></div><p class="hint">Prices and star ratings are being added a few places a day.</p></fieldset>',
   '<fieldset class="foodonly" id="e-pricebox"><legend>Price</legend><div class="pills three" id="e-price"></div><p class="hint">Not every place has a price yet.</p></fieldset>'),
  ('  for (const f of document.querySelectorAll("#eat ~ .foodonly")) f.hidden = es.kind !== "food";\n',
   '  for (const f of document.querySelectorAll("#eat ~ .foodonly")) f.hidden = es.kind !== "food";\n'
   '  $("e-pricebox").hidden = es.kind !== "food" || !PL.some(q => q.p);\n'),
  ('pill("chains", "Include chains", es.chains, pc.filter(q => q.chain).length)',
   'pill("chains", "Also show chains", es.chains, "+" + pc.filter(q => q.chain).length)'),
  ('${esc(food[0].toUpperCase() + food.slice(1))}',
   '${esc(food.split(", ").map(w => w[0].toUpperCase() + w.slice(1)).join(", "))}'),
  ('${KNAME[q.k] ? "" : `<div class="src">${q.p || q.r ? esc(stars.trim()) : "Price and rating: coming soon"}</div>`}',
   '${KNAME[q.k] || !(q.p || q.r) ? "" : `<div class="src">${esc(stars.trim())}</div>`}')],
 "more": [
  ('scene: "any", group: "day"};', 'scene: "any", group: "day", open: new Set()};'),
  ('const l = g.get(k); return `<h3 class="group">${esc(k)} (${l.length})</h3>` + l.slice(0, 4).map(card).join("")\n    + (l.length > 4 ? `<button class="more" type="button">Show ${l.length - 4} more</button>` : "");',
   'const l = g.get(k), m = st.open.has(k) ? l.length : 4; return `<h3 class="group">${esc(k)} (${l.length})</h3>` + l.slice(0, m).map(card).join("")\n    + (l.length > m ? `<button class="more" type="button" data-g="${esc(k)}">Show ${l.length - m} more</button>` : "");'),
  ('$("see").addEventListener("click", () => { $("list")',
   '$("list").addEventListener("click", x => { const b = x.target.closest("button.more"); if (b) { st.open.add(b.dataset.g); list(); } });\n$("see").addEventListener("click", () => { $("list")')],
 "ahead": [
  ('const s = new Date(DATA.start), e = new Date(new Date(DATA.end) - 1);',
   'const s = new Date(Math.max(new Date(DATA.start), Date.now())), e = new Date(new Date(DATA.end) - 1);'),
  ('${ev.length} things to do.` : T.kicker;',
   '${ev.length} things to do${ev.length < DATA.events.length ? " still ahead" : ""}.` : T.kicker;')],
 "near": [
  ('''$("near").addEventListener("click", () => {
  const m = $("gpsmsg");
  if (!navigator.geolocation) { m.textContent = "This phone can't share its location here."; return; }
  m.textContent = "Finding you…";
  navigator.geolocation.getCurrentPosition(pos => {
    st.me = [pos.coords.latitude, pos.coords.longitude]; st.group = "dist";
    document.querySelector('#sortby [data-g="dist"]').hidden = false; m.textContent = "Sorted by distance from you.";
    list(); if (typeof eat === "function") eat();
  }, () => { m.textContent = "Location is off. Sort by Part of town instead."; }, {timeout: 15000, maximumAge: 600000});
});''', '''function nearMe(m, off) {
  if (!navigator.geolocation) { m.textContent = "This phone can't share its location here."; return; }
  m.textContent = "Finding you…";
  navigator.geolocation.getCurrentPosition(pos => {
    st.me = [pos.coords.latitude, pos.coords.longitude]; st.group = "dist";
    document.querySelector('#sortby [data-g="dist"]').hidden = false;
    $("gpsmsg").textContent = $("egpsmsg").textContent = "Sorted by distance from you.";
    list(); if (typeof eat === "function") eat();
  }, () => { m.textContent = off; }, {timeout: 15000, maximumAge: 600000});
}
$("near").addEventListener("click", () => nearMe($("gpsmsg"), "Location is off. Sort by Part of town instead."));
$("enear").addEventListener("click", () => nearMe($("egpsmsg"), `Location is off. Search a part of town instead, like ${T.areaEg}.`));'''),
  ('<input id="eq" class="q" type="search" placeholder="Try: pho, tacos, breakfast" autocomplete="off">\n',
   '<input id="eq" class="q" type="search" placeholder="Try: pho, tacos, breakfast" autocomplete="off">\n'
   '<div class="tools"><button type="button" id="enear">Near me</button><span id="egpsmsg" class="hint" aria-live="polite"></span></div>\n'),
  ('around ${T.place}. Tap "Near me" above to see the closest first.`;', 'around ${T.place}. Tap "Near me" to see the closest first.`;')],
 "kind": [
  ('pill(k, l, es.kind === k, PL.filter(f).length)).join("");',
   'pill(k, l, es.kind === k, PL.filter(q => f(q) && (k !== "food" || es.chains || !q.chain)).length)).join("");')],
 "icon": [
  ('<meta name="theme-color" content="#2B1A0E">\n',
   '<meta name="theme-color" content="#2B1A0E">\n<link rel="manifest" href="/capital/manifest.webmanifest">\n'
   '<link rel="icon" href="/capital/icon-192.png" type="image/png">\n<link rel="apple-touch-icon" href="/capital/icon-180.png">\n')],
 "cal": [
  ('''${x.free ? ". Free" : ""}.</div>`; };
  reduce ? done() : setTimeout(done, 2100);
}
''', '''${x.free ? ". Free" : ""}.</div>
    <div class="calbtns"><button class="more" type="button" id="addcal">Add to my calendar</button></div>`; won = x; };
  reduce ? done() : setTimeout(done, 2100);
}
// One spun event as a calendar file: iPhone opens "Add to Calendar", Android hands it to the calendar app.
let won = null;
function addCal(x) {
  const z = t => new Date(t).toISOString().replace(/[-:]/g, "").replace(/\\.\\d+/, "");
  const f = s => String(s || "").replace(/[\\\\;,]/g, c => "\\\\" + c).replace(/\\n/g, "\\\\n");
  const end = x.end && new Date(x.end) > new Date(x.when) ? x.end : new Date(new Date(x.when).getTime() + 2 * 36e5).toISOString();
  const ics = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//tour.example.com//EN", "BEGIN:VEVENT",
    `UID:${z(x.when)}-${encodeURIComponent(x.title).slice(0, 40)}@tour.example.com`, `DTSTAMP:${z(Date.now())}`,
    `DTSTART:${z(x.when)}`, `DTEND:${z(end)}`, `SUMMARY:${f(x.title)}`, `LOCATION:${f(x.place)}`, `URL:${x.url}`,
    `DESCRIPTION:${f(x.url)}`, "END:VEVENT", "END:VCALENDAR"].join("\\r\\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([ics], {type: "text/calendar"})); a.download = "event.ics";
  document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 1e4);
}
$("win").addEventListener("click", x => { if (x.target.id === "addcal" && won) addCal(won); });
''')],
 "promise": [
  ('<li>Open it from the new icon. It can then send you a note when something new is near you.</li>',
   "<li>Open it from the new icon. It shows this week's list each time.</li>")],
}

def main(step):
    idx = C / "index.html"
    raw = idx.read_bytes().decode("utf-8")
    CR, LF = "\r\n", "\n"
    crlf = CR in raw
    s = raw.replace(CR, LF)
    for a, b in STEPS[step]:
        n = s.count(a)
        if n != 1:
            sys.exit(f"{step}: target found {n} times: {a[:70]!r}")
        s = s.replace(a, b)
    out = lambda f, t: f.write_bytes((t.replace(LF, CR) if crlf else t).encode("utf-8"))
    out(idx, s)
    for part in ("always", "cal", "forms", "help", "places", "support"):
        f = C / part / "index.html"
        title = re.search(r"<title>.*?</title>", f.read_bytes().decode("utf-8")).group(0)
        t = re.sub(r"<title>.*?</title>", lambda _: title, s, count=1)
        t = t.replace('<body data-part="week">', f'<body data-part="{part}">', 1)
        out(f, t)
    print(step, "ok:", len(STEPS[step]), "edits, 6 part pages rebuilt")

if __name__ == "__main__":
    main(sys.argv[1])
