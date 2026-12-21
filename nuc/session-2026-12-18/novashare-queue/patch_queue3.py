"""12-18 Novashare queue fix part 3 (Jason: a 2nd share cancels/resets the 1st; wants queue A then B + resume on return).
Run in ~/nuc-homelab/intake on a COPY first (sandbox), then live. Asserts each anchor exists once.
Changes in atomic_ui.py (the /sending page):
  1. Order = oldest first (the half-sent share resumes first); the share just made is marked "Just shared, sends next"
     (12-17 had put the new one first; Jason 12-18 chose A then B).
  2. "Waiting" text was commented out by the 12-17 patch (row looked blank = cancelled): restored, with position.
  3. Live queue: after each share, the page re-reads the phone's store and appends any share added meanwhile.
  4. One sender per phone: Web Locks 'novashare-send'; a 2nd window waits and says so instead of double-sending.
portal.py (start page): if shares are waiting on this phone, go to /sending once per app open (resume on return),
  plus a "Resume" bar so it never traps the person on the sending page.
"""
import pathlib

def patch(path, pairs):
    p = pathlib.Path(path); s = p.read_text()
    for a, b in pairs:
        assert s.count(a) == 1, (path, a[:70], s.count(a))
        s = s.replace(a, b)
    p.write_text(s); print("patched", path)

patch("atomic_ui.py", [
 ("  if (k) recs.sort((a, b) => (b.key === k) - (a.key === k));\n",
  "  // 12-18 (Jason chose A then B): oldest first, so a half-sent share resumes before the new one; the new one is\n"
  "  // marked 'Just shared' below. (12-17 put the new share first; that pushed the half-sent one back.)\n"),
 ("  for (const rec of recs.slice(1)) {\n"
  "    const w = row(label(rec)); w.li.className = 'wait'; $('list').appendChild(w.li); w.bar.remove();   // keep oldest-first order w.s.textContent = 'Waiting. ';\n",
  "  const seen = new Set(recs.map(r => r.key));\n"
  "  const ORD = ['next', '2nd', '3rd'];\n"
  "  const renum = () => { let i = 0; for (const [key, w] of waitRows) {\n"
  "    w.t.textContent = (key === k ? 'Just shared. ' : '') + 'Waiting, ' + (ORD[i] || (i + 1) + 'th') + '. '; i++; } };\n"
  "  const addWait = rec => {\n"
  "    const w = row(label(rec)); w.li.className = 'wait'; $('list').appendChild(w.li); w.bar.remove();   // keep oldest-first order\n"
  "    w.t = document.createElement('span'); w.s.append(w.t);   // 12-18: 'Waiting' text was commented out on 12-17\n"),
 ("  let cur = null;\n",
  ";   // ends addWait (its closing brace is the old loop's)\n"
  "  for (const rec of recs.slice(1)) addWait(rec);\n"
  "  renum();\n"
  "  // 12-18: shares added while this page sends (another window, or the phone's share sheet) join the end of the queue.\n"
  "  async function more() { let all = []; try { all = await getAll(); } catch { return; }\n"
  "    all.sort((a, b) => a.created - b.created);\n"
  "    for (const r of all) if (!seen.has(r.key)) { seen.add(r.key); recs.push(r); total += recBytes(r); addWait(r); }\n"
  "    renum(); count(); paint(); }\n"
  "  let cur = null;\n"),
 ("  for (const rec of recs) {\n    if (gone.has(rec.key)) continue;\n",
  "  for (let i = 0; i < recs.length; i++) {\n    const rec = recs[i];\n    if (gone.has(rec.key)) continue;\n"),
 ("    await del(rec.key); cur = null; if (stop) stop.hidden = true; done_recs.push(rec);\n",
  "    await del(rec.key); cur = null; if (stop) stop.hidden = true; done_recs.push(rec);\n"
  "    waitRows.delete(rec.key); renum(); await more();\n"),
 ("main().catch(() => { working = false;",
  "// 12-18: one sender per phone. A second window waits for the first instead of sending the same files twice.\n"
  "function run() {\n"
  "  if (!(navigator.locks && navigator.locks.request)) return main();\n"
  "  let got = false;\n"
  "  setTimeout(() => { if (!got) { mode('wait'); say('Another Novashare window is sending. This share is in its queue.'); } }, 400);\n"
  "  return navigator.locks.request('novashare-send', () => { got = true; return main(); });\n"
  "}\n"
  "run().catch(() => { working = false;"),
])

# Remove button inside a waiting row: it was appended after the (now restored) text span; keep it working.
s = pathlib.Path("atomic_ui.py").read_text()
assert "w.s.append(b); waitRows.set(rec.key, w);" in s
s = s.replace("w.li.remove(); waitRows.delete(rec.key); total -= recBytes(rec); paint(); count(); };",
              "w.li.remove(); waitRows.delete(rec.key); total -= recBytes(rec); renum(); paint(); count(); };")
s = s.replace("    const w = waitRows.get(rec.key); if (w) { w.li.remove(); waitRows.delete(rec.key); }",
              "    const w = waitRows.get(rec.key); if (w) { w.li.remove(); waitRows.delete(rec.key); renum(); }")
pathlib.Path("atomic_ui.py").write_text(s)

patch("portal.py", [
 ("  : '/sw.js');\n\"\"\"\n",
  "  : '/sw.js');\n"
  "// 12-18 (Jason: resume when I come back to the app): shares still waiting on this phone -> a Resume bar, and the\n"
  "// first open of the app this session goes straight to /sending. Once per session, so it never traps the start page.\n"
  "(() => { try {\n"
  "  const r = indexedDB.open('atomic-share', 1);\n"
  "  r.onupgradeneeded = () => r.result.createObjectStore('pending', {keyPath: 'key'});\n"
  "  r.onsuccess = () => { const q = r.result.transaction('pending', 'readonly').objectStore('pending').count();\n"
  "    q.onsuccess = () => { const n = q.result; if (!n) return;\n"
  "      if (!sessionStorage.getItem('ns-resumed')) { sessionStorage.setItem('ns-resumed', '1'); location.replace('sending'); return; }\n"
  "      const a = document.createElement('a'); a.href = 'sending'; a.className = 'resume';\n"
  "      a.textContent = n + (n > 1 ? ' shares are' : ' share is') + ' waiting to finish. Resume';\n"
  "      document.body.prepend(a); }; };\n"
  "} catch { /* no storage: nothing waiting */ } })();\n"
  "\"\"\"\n"),
 ("    return CSS + _theme_css() + \"\\n\"",
  "    return CSS + _theme_css() + \"\\na.resume{display:block;margin:12px;padding:14px 16px;border-radius:12px;background:#ff9b3d;color:#111;font-weight:600;text-align:center;text-decoration:none}\\n\""),
])
