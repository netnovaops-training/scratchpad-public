"""Mom's page refresh (12-21, Jason): light lavender floral look, even buttons, setup check at the top, Ask box.
Run in a folder holding index.html, find.html, find.css, find.js (copies); idempotent (marker LAVENDER-12-21)."""
from pathlib import Path

MARK = "LAVENDER-12-21"
ROOT_OLD = ":root{--bg:#14161c;--card:#1f232c;--ink:#f4f4f6;--soft:#b8bcc8;--bolt:#ffc928;--ok:#3ccf7a;--bad:#ff5a5a;--line:#2e3442}"
# Contrast (WCAG, computed 12-21): ink #2b2233 on bg 14.6:1, on --btn #e4d8f7 11.3:1; soft #5e5470 on white 7.0:1;
# --bolt #6f4fb3 on white 6.6:1 (links, h1 accent, focus ring); white on --ok #2f7d4f 5.2:1; bad #b3261e 6.4:1.
ROOT_NEW = (":root{--bg:#faf7fd;--card:#ffffff;--ink:#2b2233;--soft:#5e5470;--bolt:#6f4fb3;--ok:#2f7d4f;"
            "--bad:#b3261e;--line:#e4dcef;--btn:#e4d8f7;--btn-edge:#b9a2e3;--field:#ffffff;--lilac:#f3edfb}"
            f"/* {MARK}: light lavender floral theme for Mom (was dark + yellow) */")
FLOWERS = ("url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='180' height='180' viewBox='0 0 180 180'%3E"
           "%3Cg fill='%23b9a2e3' fill-opacity='.13'%3E%3Cg transform='translate(40 40)'%3E"
           "%3Ccircle cx='0' cy='-9' r='7'/%3E%3Ccircle cx='9' cy='0' r='7'/%3E%3Ccircle cx='0' cy='9' r='7'/%3E"
           "%3Ccircle cx='-9' cy='0' r='7'/%3E%3C/g%3E%3Cg transform='translate(130 125) scale(.7)'%3E"
           "%3Ccircle cx='0' cy='-9' r='7'/%3E%3Ccircle cx='9' cy='0' r='7'/%3E%3Ccircle cx='0' cy='9' r='7'/%3E"
           "%3Ccircle cx='-9' cy='0' r='7'/%3E%3C/g%3E%3C/g%3E%3Cg fill='%23e8b4c8' fill-opacity='.22'%3E"
           "%3Ccircle cx='40' cy='40' r='4'/%3E%3Ccircle cx='130' cy='125' r='3'/%3E%3C/g%3E%3C/svg%3E\")")
EXTRA_CSS = f"""
/* {MARK}: shared look for Mom's pages */
body{{background:var(--bg) {FLOWERS};background-attachment:fixed}}
button.go,.add,.chip,.copies button,.vbar .print,.came .yes{{background:var(--btn);color:var(--ink);border:2px solid var(--btn-edge)}}
button.go:hover,.add:hover,.chip:hover{{background:#d8c8f2}}
button:focus-visible,a:focus-visible,input:focus-visible,.chip:focus-visible{{outline:3px solid var(--bolt);outline-offset:2px}}
input,select,textarea,#skills textarea,#compose textarea{{background:var(--field)!important;color:var(--ink)!important;border:1px solid #cbbde3!important}}
.banner,.item,.hit,.sk,.came,.vpage .det,.copies{{box-shadow:0 1px 3px rgba(60,40,90,.08)}}
.sk{{background:var(--lilac)}}
.pill.printing{{background:#efe7fb;color:#4f3590}}.pill.printed{{background:#e2f2e8;color:#1f5f3a}}
.pill.failed{{background:#fbe4e2;color:#8f1d17}}.pill.converting{{background:#e6eefb;color:#24477d}}
.toner i{{background:var(--bolt)}}
.chip.on{{border-color:var(--bolt);color:var(--bolt)}}
/* even buttons: Make choices and scan buttons share equal columns */
.chips{{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}}
.chips .chip{{min-height:56px;text-align:center}}
#scanbox .row{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;align-items:stretch}}
#scanbox .row .go{{min-height:52px;text-align:center;display:flex;align-items:center;justify-content:center;text-decoration:none}}
/* setup check at the top: hidden once installed + alerts on (both cards hidden) */
#setupcheck{{margin-bottom:14px}}
#setupcheck:not(:has(.banner:not([hidden]))){{display:none}}
#setupcheck h2{{font-size:20px;margin:0 2px 8px}}
#setupcheck ol{{margin:6px 0 0;padding-left:22px}}
#setupcheck li{{margin:4px 0}}
"""
FIND_CSS_FIX = {
    ".sbox{display:flex;align-items:center;gap:6px;background:#0f1116;border:3px solid var(--bolt);":
        ".sbox{display:flex;align-items:center;gap:6px;background:var(--field);border:3px solid var(--btn-edge);",
    ".sbox:focus-within{box-shadow:0 0 0 4px rgba(255,201,40,.25)}": ".sbox:focus-within{border-color:var(--bolt);box-shadow:0 0 0 4px rgba(111,79,179,.2)}",
    "mark{background:var(--bolt);color:#14161c;": "mark{background:#eadcff;color:var(--ink);",
    ".why{margin-top:6px;font-size:15px;color:#cfe3ff}": ".why{margin-top:6px;font-size:15px;color:#4f3590;font-style:italic}",
    ".hit .pic img{width:100%;height:auto;aspect-ratio:600/776;border-radius:6px;background:#fff;display:block}":
        ".hit .pic img{width:100%;height:auto;aspect-ratio:600/776;border-radius:6px;background:#fff;display:block;border:1px solid var(--line)}",
}
ASK_CSS = f"""
/* {MARK}: Ask about my papers */
.ask{{margin:16px 0 0;background:var(--lilac);border:1px solid var(--line);border-radius:16px;padding:12px}}
.ask label{{font-size:18px;color:var(--ink);font-weight:700;margin:0 2px 8px;display:block}}
.ask .sbox{{border-width:2px}}
.ask .sbox input{{font-size:19px}}
.askout{{margin-top:10px;font-size:18px}}
.askout .answer{{background:var(--card);border-radius:12px;padding:12px 14px;border-left:5px solid var(--bolt)}}
.askout .usual{{margin-top:8px}}
"""
ASK_HTML = """  <div class="ask" id="askwrap"><label for="askq">💬 Ask about my papers</label>
    <div class="sbox"><input id="askq" type="text" enterkeyhint="send" autocomplete="off" placeholder="Example: When is my VA appointment?">
    <button class="go" id="askgo">Ask</button></div>
    <div class="askout" id="askout" role="status" aria-live="polite"></div></div>
"""
ASK_JS = """
  // LAVENDER-12-21: Ask about my papers. The question is saved on the Pi; Hermes on the home PC answers it (pull
  // bridge), using only the pages her own search found. PC off = the question waits and she is told so plainly.
  const askq = $("#askq"), askout = $("#askout");
  async function ask() {
    const q = askq.value.trim(); if (q.length < 3) { askq.focus(); return; }
    askout.innerHTML = `<div class="answer">Thinking about “${esc(q)}”… this takes about 15 seconds.</div>`;
    const r = await post("/api/ask", {q});
    if (!r.id) { askout.innerHTML = `<div class="answer">${esc(r.error || "That didn't go through. Try again.")}</div>`; return; }
    const cards = r.cards || [];
    const chips = list => list.length ? `<div class="usual">${list.map(c =>
      `<button class="chip" data-id="${c.id}" data-page="${c.page}">📄 ${esc(c.title)} · page ${c.page}</button>`).join("")}</div>` : "";
    for (let i = 0; i < 60; i++) {
      await new Promise(ok => setTimeout(ok, 2000));
      const a = await fetch("/api/ask/" + r.id).then(x => x.json()).catch(() => ({}));
      if (a.status === "answered") {
        const used = (a.cites || []).map(n => cards[n - 1]).filter(Boolean);
        askout.innerHTML = `<div class="answer">${esc(a.answer)}</div>${chips(used.length ? used : cards.slice(0, 3))}`;
        return;
      }
      if (a.status === "failed") { askout.innerHTML = `<div class="answer">I couldn't answer that one. Try the search box above.</div>${chips(cards.slice(0, 3))}`; return; }
      if (i === 12 && a.status === "pending")
        askout.innerHTML = `<div class="answer">The home computer is asleep right now. Here are the papers that look closest:</div>${chips(cards.slice(0, 3))}`;
    }
  }
  if (askq) { $("#askgo").addEventListener("click", ask); askq.addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); ask(); } }); }
"""
SETUP_TOP = """<section id="setupcheck" aria-label="Set up this phone or computer"><h2>Finish setting up</h2>
<div id="install" class="banner" hidden>
  <strong>1. Put Print Dammit on this phone or computer</strong>
  <div class="meta">Then it opens like an app, and on a phone it shows up when you tap <b>Share</b>.</div>
  <button class="go" id="installbtn" style="margin-top:10px" hidden>Install</button>
  <div class="meta" id="installhow" hidden><ol>
    <li><b>Android phone:</b> tap the <b>⋮</b> menu at the top right, then <b>Install app</b> (or <b>Add to Home screen</b>).</li>
    <li><b>Computer (Chrome or Edge):</b> click the small <b>install</b> icon at the right end of the address bar, then <b>Install</b>.</li></ol></div>
</div>
<div id="alerts" class="banner" hidden>
  <strong>2. Get a note when paper or toner runs out</strong>
  <div class="meta">Tap the button, then tap <b>Allow</b>.</div>
  <button class="go" id="alertsbtn" style="margin-top:10px">&#128276; Turn on printer alerts</button>
</div>
</section>
"""


def rep(s, a, b, name):
    assert a in s, f"{name}: not found: {a[:70]}"
    return s.replace(a, b, 1)


d = Path(".")
idx = (d / "index.html").read_text(encoding="utf-8")
if MARK not in idx:
    idx = rep(idx, ROOT_OLD, ROOT_NEW, "index root")
    idx = rep(idx, '<meta name="theme-color" content="#14161c">', '<meta name="theme-color" content="#faf7fd">', "index theme") \
        if '<meta name="theme-color" content="#14161c">' in idx else idx
    idx = rep(idx, "</style>\n<link rel=\"stylesheet\" href=\"/find.css\">", EXTRA_CSS + "</style>\n<link rel=\"stylesheet\" href=\"/find.css\">", "index css") \
        if "</style>\n<link rel=\"stylesheet\" href=\"/find.css\">" in idx else rep(idx, "</style>", EXTRA_CSS + "</style>", "index css")
    # move install + alerts out of the folded Phone setup to a setup check at the top
    a = idx.index('<div id="install" class="banner" hidden>')
    b = idx.index('<div id="fwcard"')
    idx = idx[:a] + idx[b:]
    idx = rep(idx, '<section id="printer" class="banner">', SETUP_TOP + '<section id="printer" class="banner">', "setup top")
    idx = rep(idx, '<summary>⚙️ Phone setup</summary>', '<summary>⚙️ Printer settings</summary>', "summary")
    idx = rep(idx, """  <div id="flike"></div>
  <p style="margin:10px 2px 0">""", """  <div id="flike"></div>
""" + ASK_HTML + """  <p style="margin:10px 2px 0">""", "ask home")
    (d / "index.html").write_text(idx, encoding="utf-8", newline="\n")

fh = (d / "find.html").read_text(encoding="utf-8")
if MARK not in fh:
    fh = rep(fh, ROOT_OLD, ROOT_NEW, "find root")
    fh = rep(fh, '<meta name="theme-color" content="#14161c">', '<meta name="theme-color" content="#faf7fd">', "find theme")
    fh = rep(fh, "input,select,textarea{font-size:18px;padding:10px;border-radius:10px;border:1px solid var(--line);background:#11141a;color:var(--ink)}",
             "input,select,textarea{font-size:18px;padding:10px;border-radius:10px;border:1px solid #cbbde3;background:var(--field);color:var(--ink)}", "find input")
    fh = rep(fh, "</style>", EXTRA_CSS + "</style>", "find css")
    fh = rep(fh, """  <div id="flike"></div>
</section>""", """  <div id="flike"></div>
""" + ASK_HTML + """</section>""", "ask find")
    (d / "find.html").write_text(fh, encoding="utf-8", newline="\n")

fc = (d / "find.css").read_text(encoding="utf-8")
if MARK not in fc:
    for a, b in FIND_CSS_FIX.items():
        fc = rep(fc, a, b, "find.css")
    fc = fc.replace(".vbar .print{background:var(--ok);color:#06210f}", ".vbar .print{font-weight:700}")
    fc = fc.replace(".came .yes{background:var(--ok);color:#06210f;font-weight:700}", ".came .yes{font-weight:700}")
    fc = fc.replace(".copies button{min-width:56px;min-height:56px;font-size:22px;font-weight:700;border-radius:12px;border:0;background:var(--bolt);color:#14161c;cursor:pointer}",
                    ".copies button{min-width:56px;min-height:56px;font-size:22px;font-weight:700;border-radius:12px;cursor:pointer}")
    fc += ASK_CSS
    (d / "find.css").write_text(fc, encoding="utf-8", newline="\n")

fj = (d / "find.js").read_text(encoding="utf-8")
if MARK not in fj:
    fj = rep(fj, """  loadUsual();
  const q0 = new URLSearchParams""", ASK_JS + """
  loadUsual();
  const q0 = new URLSearchParams""", "find.js")
    (d / "find.js").write_text(fj, encoding="utf-8", newline="\n")
print("patched")
