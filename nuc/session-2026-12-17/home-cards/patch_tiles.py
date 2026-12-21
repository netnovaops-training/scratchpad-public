"""12-17 part 1/3 (Jason: "cards the same size ... like the Novashare card with numbers and the logo near and a log
under ... fade out anything more than 3 lines ... for both themes"). Every app tile is one square: the round star logo
beside the name, a number when the app reports one (stat {n, label}; part 3 adds them per app), then the log (the app's
own lines: log[], else its ctx line, else the description) at most 3 lines, fading only when it runs over, status last.
Edits the LIVE home.js / home.css in place."""
W = "/home/user/nuc-homelab/web/public/wall/"
def rw(p, f):
    s = open(W + p, encoding="utf-8").read(); n = f(s); assert n != s, p
    with open(W + p, "r+", encoding="utf-8") as h: h.seek(0); h.write(n); h.truncate()

def js(s):
    a = '''    a.append(g, name, el("span", "l", c.line || ""), s);
    if (typeof c.ctx === "string" && c.ctx) a.append(el("span", "ctx", c.ctx));   // v2.2: one line from the app itself
'''
    assert s.count(a) == 1
    s = s.replace(a, '''    // 12-17 square tile: logo beside the name, the number (if the app reports one), the log, then the status
    const head = el("span", "th"); head.append(g, name); a.append(head);
    const n = c.stat && Number.isFinite(c.stat.n) ? c.stat : null;
    if (n) { const r = el("span", "num"); r.append(el("strong", null, n.n.toLocaleString()), el("span", null, val(n.label || ""))); a.append(r); }
    const lines = (Array.isArray(c.log) ? c.log.filter((x) => typeof x === "string" && x) : []).slice(0, 6);
    if (!lines.length && typeof c.ctx === "string" && c.ctx) lines.push(c.ctx);   // v2.2: one line from the app itself
    const log = el("span", lines.length ? "log" : "log l");                        // nothing from the app: its description
    (lines.length ? lines : [c.line || ""]).forEach((t) => log.append(el("span", null, t)));
    a.append(log, s);
''')
    a = '    shelves.replaceChildren(f2);\n'
    assert s.count(a) == 1
    s = s.replace(a, a + '''    fadeLogs();
''')
    a = '  function appTile(c) {\n'
    s = s.replace(a, '''  // 12-17: a tile's log fades at the bottom only when it has more than fits (3 lines at most)
  function fadeLogs() { requestAnimationFrame(() => document.querySelectorAll(".app .log").forEach((x) =>
    x.classList.toggle("more", x.scrollHeight > x.clientHeight + 1))); }
  addEventListener("resize", () => { clearTimeout(fadeLogs.t); fadeLogs.t = setTimeout(fadeLogs, 200); });
''' + a, 1)
    return s
rw("home.js", js)

def css(s):
    return s + '''
/* ---------- 12-17 square tiles (Jason): every app tile the same square, laid out like the Novashare card ----------
   Logo (the round star, glow kept) beside the name; a number when the app reports one; the app's log (3 lines at
   most, fading only when it runs over); the status pinned to the bottom. Same in both themes; the old staggered rows
   and centred upright cards are retired so the squares line up. */
.apps { grid-template-columns: repeat(auto-fill, minmax(12.5rem, 1fr)); gap: 12px; }
.apps > li:nth-child(n) { margin-top: 0; min-width: 0; }
.app, .app.big { display: flex; flex-direction: column; align-items: stretch; gap: 8px; aspect-ratio: 1; height: auto;
  padding: 14px; text-align: start; overflow: hidden; }
.app .th { display: flex; align-items: center; gap: 12px; min-width: 0; }
.app .glyph, .app.big .glyph { flex: none; width: 2.75rem; height: 2.75rem; margin: 0; grid-row: auto; }
.app .glyph::before, .app.big .glyph::before { inset: -30%; }
.app .th b { min-width: 0; font-size: 1.0625rem; line-height: 1.25; text-wrap: balance;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.app .num { display: flex; align-items: baseline; gap: .45rem; min-width: 0; }
.app .num strong { font: 600 1.875rem/1 "Chakra Petch", sans-serif; font-variant-numeric: tabular-nums; color: var(--ink);
  letter-spacing: -.01em; }
.app .num span { font-size: .8125rem; color: var(--ink-2); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.app .log { display: block; flex: 0 1 auto; min-height: 0; max-height: calc(3 * 1.4em); overflow: hidden;
  padding-left: .6rem; border-left: 1px solid color-mix(in oklab, var(--c) 60%, transparent);
  font-size: .875rem; line-height: 1.4; color: var(--ink); overflow-wrap: anywhere; }
.app .log > span { display: block; }
.app .log.l { color: var(--ink-2); border-left-color: var(--line); }
.app .log.more { -webkit-mask-image: linear-gradient(#000 calc(100% - 1.4em), transparent);
  mask-image: linear-gradient(#000 calc(100% - 1.4em), transparent); }
.app .s { margin-top: auto; flex-wrap: nowrap; justify-content: flex-start; align-items: center; min-width: 0; }
.app .s .dot { margin-top: 0; flex: none; }
.app .s > span:not(.mood):not(.dot) { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
@media (min-width: 900px) { .app, .app.big { padding: 16px; } .app .ctx { border-top: 0; } }
@media (max-width: 520px) {
  .apps { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
  .app, .app.big { padding: 11px; gap: 6px; }
  .app .glyph, .app.big .glyph { width: 2.25rem; height: 2.25rem; }
  .app .th { gap: 9px; } .app .th b { font-size: .9375rem; }
  .app .num strong { font-size: 1.375rem; }
  .app .log { font-size: .8125rem; padding-left: .5rem; }
  .app .log.l { display: block; }
  .app .s { font-size: .75rem; gap: .35rem; }
}
'''
rw("home.css", css)
import re
def idx(s):
    s = re.sub(r"home\.js\?v=\w+", "home.js?v=20261217g", s); return re.sub(r"home\.css\?v=\w+", "home.css?v=20261217b", s)
rw("index.html", idx)
print("ok")
