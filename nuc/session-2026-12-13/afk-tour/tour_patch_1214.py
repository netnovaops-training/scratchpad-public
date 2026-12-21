#!/usr/bin/env python3
"""2026-12-14 tour pages, Jason: "Schools yes", "Ticketmaster did not give an api", "Add to my calendar" on every card.
Usage: tour_patch_1214.py FILE [vegas]. Keeps CRLF. Fails loudly when a target is not found exactly once.
- THEME.schoolsOnAsk (Vegas only): schools leave "Any place" and the Museums and learning count; the Schools pill
  still shows them. Capital has no flag, so it is unchanged.
- Vegas THEME.pending.shows removed (Ticketmaster gave no API).
- Every event card in the list gets "Add to my calendar" (same addCal as the spin result).
"""
import sys

p = sys.argv[1]; vegas = len(sys.argv) > 2
raw = open(p, "rb").read().decode("utf-8"); crlf = "\r\n" in raw; s = raw.replace("\r\n", "\n")
R = [
 ('const LEARN = {any: ["Any place", () => true],', 'const LEARN = {any: ["Any place", q => !T.schoolsOnAsk || q.k !== "school"],'),
 ('PL.filter(q => f(q) && (k !== "food" || es.chains || !q.chain)).length',
  'PL.filter(q => f(q) && (k !== "food" || es.chains || !q.chain) && (k !== "learn" || !T.schoolsOnAsk || q.k !== "school")).length'),
 ('''  <div class="src">Source: ${esc(x.source)}</div></div>`; }
function list() {''', '''  <div class="src">Source: ${esc(x.source)}</div>
  <div class="calbtns"><button class="more" type="button" data-cal="${ev.indexOf(x)}">Add to my calendar</button></div></div>`; }
function list() {'''),
 ('$("list").addEventListener("click", x => { const b = x.target.closest("button.more"); if (!b) return;',
  '$("list").addEventListener("click", x => { const c = x.target.closest("[data-cal]"); if (c) { addCal(ev[+c.dataset.cal]); return; }\n  const b = x.target.closest("button.more"); if (!b) return;'),
]
if vegas:
    R += [('"pending": {"shows": "Showtimes and the cheapest seats for these shows, pulled every Wednesday once Ticketmaster approves our free key.", "deals":',
           '"pending": {"deals":'),
          ('"title": "This Week in Vegas",', '"title": "This Week in Vegas", "schoolsOnAsk": true,')]
for a, b in R:
    n = s.count(a)
    if n != 1:
        sys.exit(f"target found {n} times: {a[:70]!r}")
    s = s.replace(a, b)
open(p, "wb").write((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("patched", p, len(R), "edits")
