"""How-to PDF (G9, 12-21 AFK): the same steps as the video, as pictures + big words, one step per row.
Reads out/<who>-steps.json + out/<who>-steps/*.png (made by walkthrough.py); writes out/print-dammit-how-to-<who>.pdf.
DRAFT for Jason's OK.   python make_pdf.py mom|casey|jason
"""
import base64
import html
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

WHO = sys.argv[1] if len(sys.argv) > 1 else "mom"
OUT = Path(__file__).with_name("out")
NAME = {"mom": "Mom", "casey": "Zanetta", "jason": "Jason"}[WHO]
COL = {"mom": ("#6a3fb0", "#f3ecfb"), "casey": ("#b03a73", "#fdeef5"), "jason": ("#c62f28", "#fbeceb")}[WHO]
steps = json.loads((OUT / f"{WHO}-steps.json").read_text())
rows = []
def mmss(t): return f"{int(t) // 60}:{int(t) % 60:02d}"
script = []   # 12-21 Jason: "the video is very fast ... a transcript ... the times and where to click"
for pic, words, *ts in steps:
    tm = mmss(ts[0]) if ts else ""
    tag = f'<span class="tm">&#9201; {tm}</span>' if tm else ""
    if not pic:
        if words.startswith("Part "):
            rows.append(f"<h2>{html.escape(words)} <small>(video {tm})</small></h2>" if tm else f"<h2>{html.escape(words)}</h2>")
            script.append(f"\n{tm}  {words.upper()}")
        elif tm and not words.startswith("That's it"):
            rows.append(f'<p class="say">{tag} {html.escape(words)}</p>'); script.append(f"{tm}  {words}")
        continue
    b64 = base64.b64encode((OUT / f"{WHO}-steps" / pic).read_bytes()).decode()
    rows.append(f'<div class="step"><img src="data:image/png;base64,{b64}" alt=""><p>{tag}{html.escape(words)}</p></div>')
    script.append(f"{tm}  {words}")
(OUT / f"{WHO}-transcript.txt").write_text(f"Print Dammit how-to video, {NAME}: what is said and where to tap, with the time in the video\n" + "\n".join(script).replace("\u2026", "...") + "\n", encoding="utf-8")
parts = [(mmss(t[0]), w.split(": ", 1)[1]) for _, w, *t in steps if w.startswith("Part ") and t]
(OUT / f"{WHO}-parts.json").write_text(json.dumps(parts))
page = f"""<!doctype html><meta charset="utf-8"><style>
@page {{ size: Letter; margin: 0.55in 0.6in; }}
body {{ font: 17pt/1.35 Arial, sans-serif; color: #1e1a24; }}
h1 {{ font-size: 30pt; margin: 0 0 4pt; color: {COL[0]}; }}
.lead {{ font-size: 15pt; margin: 0 0 14pt; background: {COL[1]}; padding: 10pt 14pt; border-radius: 10pt; }}
h2 {{ font-size: 21pt; color: #fff; background: {COL[0]}; padding: 6pt 12pt; border-radius: 8pt; margin: 18pt 0 8pt;
      break-after: avoid; }}
.step {{ display: flex; gap: 16pt; align-items: center; margin: 0 0 12pt; break-inside: avoid; }}
.step img {{ width: 2.05in; border: 1.5pt solid #bbb; border-radius: 10pt; flex: none; }}
.step p {{ margin: 0; font-weight: 700; }}
.two {{ display: flex; gap: 14pt; margin: 0 0 10pt; }}
.two div {{ flex: 1; border: 2pt solid {COL[0]}; border-radius: 10pt; padding: 10pt 12pt; font-size: 15pt; }}
.note {{ font-size: 14pt; margin: 0 0 8pt; }}
.tm {{ display: inline-block; background: {COL[0]}; color: #fff; border-radius: 6pt; padding: 1pt 7pt; margin-right: 8pt; font-size: 14pt; }}
.say {{ font-weight: 700; margin: 0 0 10pt; }}
h2 small {{ font-size: 14pt; font-weight: 600; }}
.sorry {{ font-size: 15pt; border: 2pt dashed {COL[0]}; border-radius: 10pt; padding: 8pt 12pt; margin: 0 0 12pt; }}
.end {{ font-size: 20pt; font-weight: 700; margin-top: 18pt; color: {COL[0]}; }}
</style>
<h1>Print Dammit: how it works</h1>
<p class="lead">For {NAME}. One step at a time. The pictures are from a phone; on a computer it looks the same, just wider.
The video of these same steps is linked in your email.</p>
<p class="sorry"><b>Follow along at your own speed.</b> Pause the video any time (tap it once). Every step below shows the
time it happens in the video (like &#9201; 1:23) and exactly where to tap, so you always know where you are.</p>
<h2>Your two links</h2>
<div class="two"><div><b>&#128241; Android link: for your phone</b><br>Tap it in the email ON your phone. Print Dammit opens,
already signed in. Then in Chrome tap <b>&#8942;</b> (top right) &gt; <b>Install app</b>. Now it is an app on your home screen.</div>
<div><b>&#128187; PC link: for your computer</b><br>Click it in the email ON your computer (Chrome or Edge). Print Dammit opens,
already signed in. Then click the <b>install icon</b> at the right end of the address bar &gt; <b>Install</b>.
Now it opens like a program.</div></div>
<p class="note">Both open the same Print Dammit: the Android one is set up for the phone screen, the PC one for the
computer screen. Use each one on its own device. Keep them private, like a key. Cleared your browser? Just open the
link again. Lost it? Go to msdee.example.com/link and Jason sends a new one.</p>
{''.join(rows)}
<p class="end">That's it! Questions? Ask Jason.</p>"""
(OUT / f"{WHO}-howto.html").write_text(page, encoding="utf-8")
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page()
    pg.goto((OUT / f"{WHO}-howto.html").as_uri()); pg.pdf(path=str(OUT / f"print-dammit-how-to-{WHO}.pdf"), format="Letter",
                                                          print_background=True, prefer_css_page_size=True)
    b.close()
print("pdf:", OUT / f"print-dammit-how-to-{WHO}.pdf", "steps:", sum(1 for s in steps if s[0]))
