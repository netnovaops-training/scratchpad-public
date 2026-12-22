"""patch_askideas.py (2026-12-21, Jason: "can the questions box change over time based on context of the material
going in on the person"): GET /api/ask/ideas -> up to 3 example questions built from YOUR newest papers (your own
folder only, never someone else's): appointment -> "When is my appointment…", phone -> "What number do I call…",
address -> "Where do I go…", else "What does … say I need to do?". The Ask box shows the first as its example
and all three as tap-to-ask chips. Changes by itself as new papers come in."""
import pathlib


def edit(fn, a, b):
    p = pathlib.Path(fn)
    s = p.read_text()
    assert s.count(a) == 1, (fn, a[:50])
    p.write_text(s.replace(a, b))


edit("bridge.py", '''def get(h, path, email):
    """GET /api/ask/<id>: only the asker sees it."""
''', '''def ideas(email):
    """Example questions from the person's own newest papers (ASKIDEAS-12-21)."""
    me = find.folders_of(email)[0] if len(find.folders_of(email)) == 1 else "mom"
    c = find.db()
    rows = c.execute("select f.id, f.title from files f left join folders d on d.file_id=f.id "
                     "where coalesce(d.folder,'mom')=? order by f.created desc, f.id desc limit 40", (me,)).fetchall()
    out, seen = [], set()
    for r in rows:
        t = re.sub(r"^VA claim: |\\.(pdf|jpe?g|png|txt)$", "", r["title"] or "", flags=re.I).strip()
        t = (t[:38] + "…") if len(t) > 40 else t
        if len(t) < 3:
            continue
        kinds = {k for (k,) in c.execute("select distinct kind from details where file_id=?", (r["id"],))}
        if "appointment" in kinds and "appt" not in seen:
            q, s = f"When is my appointment in “{t}”?", "appt"
        elif "phone" in kinds and "phone" not in seen:
            q, s = f"What number do I call for “{t}”?", "phone"
        elif "address" in kinds and "addr" not in seen:
            q, s = f"Where do I go for “{t}”?", "addr"
        elif "todo" not in seen:
            q, s = f"What does “{t}” say I need to do?", "todo"
        else:
            continue
        seen.add(s)
        out.append(q)
        if len(out) == 3:
            break
    return out


def get(h, path, email):
    """GET /api/ask/ideas (your own papers only), GET /api/ask/<id>: only the asker sees it."""
    if path == "/api/ask/ideas":
        h.send(200, {"ideas": ideas(email)})
        return True
''')
edit("static/find.js", '''  if (askq) { $("#askgo").addEventListener("click", ask);''',
     '''  if (askq) {   // ASKIDEAS-12-21: examples from this person's own newest papers, change as papers come in
    fetch("/api/ask/ideas").then(r => r.ok ? r.json() : {}).then(d => {
      const l = (d && d.ideas) || []; if (!l.length) return;
      askq.placeholder = "Example: " + l[0];
      askout.insertAdjacentHTML("beforebegin", `<div class="usual askideas">${l.map(q =>
        `<button type="button" class="chip" data-askidea="${esc(q)}">${esc(q)}</button>`).join("")}</div>`);
      document.querySelectorAll("[data-askidea]").forEach(b => b.onclick = () => { askq.value = b.dataset.askidea; askq.dispatchEvent(new Event("input", {bubbles: true})); ask(); });
    }).catch(() => {});
  }
  if (askq) { $("#askgo").addEventListener("click", ask);''')
p = pathlib.Path("static/find.css")
p.write_text(p.read_text() + ".askideas{margin:8px 0 0}.askideas .chip{text-align:left;font-size:16px;line-height:1.3}   /* ASKIDEAS-12-21 */\n")
print("ok")
