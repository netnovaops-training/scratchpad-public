"""patch_empty.py - one-off (2026-11-28): the page works with no weekly events yet (Capital District go-live before
its feeds exist): the machine, picks, browse and calendar hide; a note says the weekly list is coming."""
from pathlib import Path

p = Path(__file__).with_name("city.tpl.html")
s = p.read_text(encoding="utf-8")
if 'id="weekly"' in s:
    raise SystemExit("already patched")


def rep(old, new):
    global s
    assert old in s, old[:70]
    s = s.replace(old, new, 1)


rep('<section class="machine" aria-labelledby="m-h">',
    '<p class="soon" id="noweek" hidden style="margin-top:22px"><b>Coming soon:</b> the weekly list of events. '
    'Until then, see places to go and the always-on lists below.</p>\n<div id="weekly">\n<section class="machine" aria-labelledby="m-h">')
rep('</details>\n', '</details>\n</div>\n')
rep('<h2 id="cal">Add to your calendar</h2>', '<div id="calsec">\n<h2 id="cal">Add to your calendar</h2>')
rep('<p class="note" id="foot"></p>', '</div>\n<p class="note" id="foot"></p>')
rep('$("range").textContent = `${dayLong(s)} to ${dayLong(e).split(", ")[1]}. ${ev.length} things to do.`;',
    '''const hasWeek = ev.length > 0;
$("weekly").hidden = $("calsec").hidden = !hasWeek; $("noweek").hidden = hasWeek;
$("range").textContent = hasWeek ? `${dayLong(s)} to ${dayLong(e).split(", ")[1]}. ${ev.length} things to do.` : T.kicker;''')
rep('const FILL = [ORDER.filter(c => c !== "Other").map(label), ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],\n  Array.from({length: 14}, () => short(draw().title))];',
    'const FILL = [ORDER.filter(c => c !== "Other").map(label), ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],\n  hasWeek ? Array.from({length: 14}, () => short(draw().title)) : ["Coming soon"]];')
p.write_text(s, encoding="utf-8")
print("patched")
