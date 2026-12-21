"""Novashare share-queue fix, steps 1-3 (Jason 12-17, audit top 1-3). Run in ~/nuc-homelab/intake.
Cause (server log 12-17 05:35): a 424 MB video was cut at piece 73 when the page was left; its record stayed in the
phone's queue, /sending sends EVERY record oldest first, so each later share (a link) showed the old videos first and
the count grew by one per share. Fix: the share just made goes first; waiting shares get Remove; the one sending gets
"Stop and remove"; Done is hidden while sending; the crash text no longer says "share again" (that re-sent the queue)."""
import pathlib
p = pathlib.Path("atomic_ui.py"); s = p.read_text()
R = []
# 1. order: the share that opened this page first, then the rest oldest first
R.append(("  recs.sort((a, b) => a.created - b.created);\n",
          "  recs.sort((a, b) => a.created - b.created);\n"
          "  // 12-17 (Jason: 'the wrong item comes up'): the share that opened this page goes FIRST; older ones wait behind it.\n"
          "  if (k) recs.sort((a, b) => (b.key === k) - (a.key === k));\n"))
# 2. waiting rows with Remove, and a Stop-and-remove for the current one
R.append(("  let anyBad = false;\n  if (recs.some(",
          "  let anyBad = false;\n"
          "  // 12-17: every share that waits gets its own row with Remove (drops it from the phone, nothing is sent).\n"
          "  const recBytes = rec => rec.files.reduce((m, f) => m + f.blob.size, 0);\n"
          "  const label = rec => rec.files.length ? rec.files.map(f => f.name).join(', ') : (rec.url || (rec.text || '').slice(0, 80) || 'shared text');\n"
          "  const gone = new Set(), waitRows = new Map();\n"
          "  const count = () => { const n = recs.filter(r => !gone.has(r.key)).length; $('title').textContent = n > 1 ? 'Sending ' + n + ' shares' : 'Sending'; };\n"
          "  for (const rec of recs.slice(1)) {\n"
          "    const w = row(label(rec)); w.bar.remove(); w.s.textContent = 'Waiting. ';\n"
          "    const b = document.createElement('button'); b.type = 'button'; b.className = 'rm'; b.textContent = 'Remove';\n"
          "    b.onclick = async () => { b.disabled = true; try { await del(rec.key); } catch { b.disabled = false; return; }\n"
          "      gone.add(rec.key); w.li.remove(); waitRows.delete(rec.key); total -= recBytes(rec); paint(); count(); };\n"
          "    w.s.append(b); waitRows.set(rec.key, w);\n"
          "  }\n"
          "  let cur = null;\n"
          "  const stop = $('stop');\n"
          "  if (stop) stop.onclick = async () => {   // the one sending now: drop it and start the page again\n"
          "    if (!cur) return; stop.disabled = true; try { await del(cur.key); } catch { /* still there: the reload resends it */ }\n"
          "    working = false; location.replace('sending'); };\n"
          "  if (recs.some("))
R.append(("  for (const rec of recs) {\n    if (rec.files.length) for",
          "  for (const rec of recs) {\n"
          "    if (gone.has(rec.key)) continue;\n"
          "    const w = waitRows.get(rec.key); if (w) { w.li.remove(); waitRows.delete(rec.key); }\n"
          "    cur = rec; if (stop) stop.hidden = false;\n"
          "    if (rec.files.length) for"))
R.append(("    await del(rec.key);\n  }\n",
          "    await del(rec.key); cur = null; if (stop) stop.hidden = true;\n  }\n"))
# 3. crash text
R.append(("say('Something went wrong on this page. Tap Done and share again: files already sent are safe.');",
          "say('Something went wrong on this page. Reload it to carry on: files already sent are safe.');"))
# page: Stop button + keep-open note; Done hidden while sending (CSS)
R.append(('<div class=row><button id=again hidden>Try again now</button>',
          '<div class=row><button id=again hidden>Try again now</button><button id=stop type=button hidden>Stop and remove this share</button>'
          '<p id=keep>Keep this page open until it says All filed.</p>'))
R.append(("a.done{display:flex;",
          "body:not(.done):not(.bad) a.done{display:none}body.done #keep,body.bad #keep{display:none}#keep{margin:0;opacity:.75;font-size:.9em}"
          "button.rm{margin-left:8px;min-height:32px;padding:0 10px}   /* 12-17 queue fix */\n"
          "a.done{display:flex;"))
for a, b in R:
    assert s.count(a) == 1, ("not unique", a[:60], s.count(a))
    s = s.replace(a, b)
p.write_text(s); print("patched", len(R))
