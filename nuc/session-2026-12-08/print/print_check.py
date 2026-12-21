"""Cut-off check for the Letter ticket PDFs (12-08 batch 3, part 1/4).

Jason: "not have the information cut off and allow the page of an 8x11 to be formatted neatly".
The print page (print.js + the html.print block in app.css) must fit Letter's 7.5 in content width (720 CSS px).
This loads the exact print page for 40 tickets in Chromium at 720 px and fails if any visible element's right
edge passes 720 px, or if any element scrolls sideways (scrollWidth > clientWidth, text hidden off its box).

Two halves, one file:
  NUC:  python3 print_check.py --dump        -> JSON {id: ticket-data.js text} for 40 tickets on stdout
        (closed, in progress, open, the longest; always 1060, 1117, 1169).
  PC:   <venv with playwright>/python print_check.py <asset dir>   (asset dir = an extracted ~/print-assets/<ver>)
        runs the dump over ssh, then checks each ticket. Exit 0 = all fit, 1 = something sticks out.

Outcome 2026-12-08: see the README in this folder for the run result.
"""
import json
import subprocess
import sys

NUC = ["ssh", "-o", "BatchMode=yes", "server@100.64.0.10"]
WIDTH = 720  # 7.5 in at 96 px/in: Letter 8.5 in minus two 0.5 in margins


def dump():
    """NUC side: pick 40 tickets and print their print data (share=False: the full copy is the longest)."""
    sys.path[:0] = ["/home/user/learning-src", "/home/user/nuc-homelab/bin"]
    import print_pdf
    import tickets_lib as tl
    rows = []
    for t in tl.all_tickets(closed=True):
        try:
            st = "Closed" if t["closed"] else t["fields"].get("Status", "")
            rows.append((int(t["fields"]["ID"]), st, len(t["text"])))
        except (KeyError, ValueError):
            continue
    rows.sort(key=lambda r: -r[0])   # newest first
    ids = {1060, 1117, 1169}
    for status in ("Closed", "In Progress", "Open"):
        ids.update(i for i, s, _ in [r for r in rows if r[1] == status][:9])
    ids.update(i for i, _, _ in sorted(rows, key=lambda r: -r[2])[:40 - len(ids)])
    out = {}
    for i in sorted(ids)[:40]:
        try:
            out[i] = print_pdf.ticket_data(i, False).decode()
        except Exception as e:  # noqa: BLE001  a ticket that cannot be built is reported, not skipped silently
            out[i] = f"ERROR {type(e).__name__}"
    json.dump(out, sys.stdout)


JS = """(w) => {
  const bad = [];
  for (const e of document.querySelectorAll('#tk *')) {
    const r = e.getBoundingClientRect(); if (r.width <= 2 || r.height <= 2) continue;   // screen-reader-only labels (.sr/.vh) are 1 px boxes on purpose
    const cs = getComputedStyle(e); if (cs.visibility === 'hidden' || cs.display === 'none') continue;
    if (r.right > w + 1) bad.push(`past edge ${Math.round(r.right)}px: <${e.tagName.toLowerCase()} class="${e.className}">`);
    else if (e.scrollWidth > e.clientWidth + 1 && cs.overflowX !== 'visible')
      bad.push(`scrolls ${e.scrollWidth}>${e.clientWidth}: <${e.tagName.toLowerCase()} class="${e.className}">`);
  }
  return bad.slice(0, 5);
}"""


def check(assets):
    """PC side: load each ticket's print page at 720 px and list what sticks out."""
    import pathlib
    from playwright.sync_api import sync_playwright
    data = json.loads(subprocess.run(NUC + ["cd ~/learning-src && python3 - --dump"], input=pathlib.Path(__file__).read_bytes(),
                                     capture_output=True, timeout=600, check=True).stdout)
    a = pathlib.Path(assets)
    fails = 0
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": WIDTH, "height": 1000})
        for tid, js in data.items():
            if js.startswith("ERROR"):
                print(tid, js); fails += 1; continue
            (a / "ticket-data.js").write_text(js, encoding="utf-8")
            pg.goto((a / "index.html").as_uri())
            pg.wait_for_function("window.status === 'ready'", timeout=30000)
            bad = pg.evaluate(JS, WIDTH)
            print(tid, "OK" if not bad else "STICKS OUT", *bad, sep="\n  " if bad else " ")
            fails += bool(bad)
        b.close()
    print(f"{len(data) - fails}/{len(data)} fit Letter")
    return 1 if fails else 0


if __name__ == "__main__":
    if "--dump" in sys.argv:
        dump()
    else:
        sys.exit(check(sys.argv[1]))
