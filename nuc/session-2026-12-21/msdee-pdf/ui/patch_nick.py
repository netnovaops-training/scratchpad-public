"""NICK-12-21 (Jason): show the names Mom, Jason, Casey everywhere (Zanetta stays the inside key: folders, logins,
colours, saved records). Display only, through window.pdNick()."""
import shutil, time
B = "/home/user/archive-pd/2026-12-21/"
NICK = "window.pdNick = n => ({Zanetta: 'Casey'})[n] || n;   /* NICK-12-21 */ "
R = {
 "static/index.html": [
  ("window.pdPage = {jason:'Jason'", NICK + "window.pdPage = {jason:'Jason'"),
  ('<option value="z">Zanetta</option>', '<option value="z">Casey</option>'),
  ("'zanetta@msdee.local':'Zanetta'}[d.who]", "'zanetta@msdee.local':'Casey'}[d.who]"),
  ("added by ${esc(it.by)}", "added by ${esc(pdNick(it.by))}"),
  ('value="${esc(n)}"> ${esc(n)}</label>', 'value="${esc(n)}"> ${esc(pdNick(n))}</label>'),
  ("&#128156; ${esc(x.from)} sent you", "&#128156; ${esc(pdNick(x.from))} sent you"),
  ("&#128587; ${esc(x.from)} asks you", "&#128587; ${esc(pdNick(x.from))} asks you"),
 ],
 "static/find.html": [("window.pdPage = localStorage.pdPage", NICK + "window.pdPage = localStorage.pdPage")],
 "static/find.js": [
  ('["zanetta", "Zanetta"]].filter(p => p[1] !== me)', '["zanetta", "Casey"]].filter(p => p[1] !== pdNick(me))'),
  ('[n] || "💜"} ${esc(n)}</label>', '[n] || "💜"} ${esc(pdNick(n))}</label>'),
 ],
}
for f, subs in R.items():
    p = "/home/user/print-dammit/" + f; s = open(p, encoding="utf-8").read()
    shutil.copy(p, B + f.split("/")[-1] + ".before-nick")
    for a, b in subs:
        assert s.count(a) == 1, (f, a, s.count(a)); s = s.replace(a, b)
    open(p, "w", encoding="utf-8").write(s); print("ok", f, len(subs))
