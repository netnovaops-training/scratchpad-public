"""patch_receipts.py - apply the P2-BAK-receipt-matcher-saves-memory-very-end change to a COPY of receipts.mjs.

Usage: python3 patch_receipts.py IN.mjs OUT.mjs   (never writes IN; asserts every anchor exists exactly once)
"""
import sys

src, dst = sys.argv[1], sys.argv[2]
s = open(src).read()


def once(old, new):
    """Replace old with new; stop if old is not in the file exactly once."""
    global s
    n = s.count(old)
    assert n == 1, f"anchor found {n} times: {old[:60]!r}"
    s = s.replace(old, new)


# 1. Paperless URL overridable, for the sandbox only.
once('const PL = "http://localhost:8000", PUBLIC',
     '// RECEIPTS_PL_URL (2026-12-10 autopilot): ONLY the sandbox sets it (~/sandbox/receipts-persist/, a fake Paperless\n'
     '// on loopback); cron and receipts.sh never do, so live runs still use localhost:8000.\n'
     'const PL = process.env.RECEIPTS_PL_URL || "http://localhost:8000", PUBLIC')

# 2. persist() helper after msgs.
once('const msgs = [];\ntry {',
     'const msgs = [];\n'
     '// persist() (P2-BAK-receipt-matcher-saves-memory-very-end, 2026-12-10 autopilot). WAS: state + messages written\n'
     '// once, after the loop. receipts.sh runs node under `timeout 300`, which kills it without running `finally`, so a\n'
     '// slow Paperless/Actual or a crash half-way left notes in the budget that the state file did not know about; the\n'
     '// next run then skipped those charges ("Receipt #" already in notes) and could pin the receipt on a different\n'
     '// same-amount charge or call it "no bank charge". NOW: saved after every document (atomic writeJson), messages\n'
     '// appended once each (flushed counter). Dry runs still write nothing.\n'
     'let flushed = 0;\n'
     'function persist() {\n'
     '  if (!APPLY) return;\n'
     '  writeJson(STATE_F, state);\n'
     '  if (msgs.length > flushed) {\n'
     '    const old = readJson(MSG_F, []);\n'
     '    writeJson(MSG_F, [...old, ...msgs.slice(flushed)]);\n'
     '    flushed = msgs.length;\n'
     '  }\n'
     '}\n'
     'try {')

# 3. lastId advances per handled document, not up front (else a mid-run kill skips unhandled new documents forever).
once('    for (const d of fresh.results) state.lastId = Math.max(state.lastId, d.id);\n',
     '    // WAS: lastId jumped to the newest id here, before any document was handled. Harmless while state was saved only\n'
     '    // at the end; with per-document saves it would make a killed run skip the unhandled ones forever. Now it\n'
     '    // advances in the loop below, after each fresh document is handled (fresh is sorted by id).\n'
     '    for (const d of fresh.results) freshIds.add(d.id);\n')
once('  let docs = [];\n', '  let docs = [];\n  const freshIds = new Set();\n')

# 4. Loop body becomes a function so every exit path (was `continue`) then advances lastId and persists.
start = '  for (const d of docs) {\n    const prev = state.receipts[d.id];\n'
end = '    state.receipts[d.id] = rec;\n  }\n\n  // return windows'
i, j = s.index(start), s.index(end)
assert s.count(start) == 1 and s.count(end) == 1
body = s[i + len(start):j]
body = body.replace('continue;', 'return;')
assert 'continue' not in body
new = ('  const handle = async d => {\n    const prev = state.receipts[d.id];\n' + body +
       '    state.receipts[d.id] = rec;\n  };\n'
       '  for (const d of docs) {\n'
       '    await handle(d);\n'
       '    if (freshIds.has(d.id)) state.lastId = Math.max(state.lastId, d.id);\n'
       '    persist();   // saved after EVERY document: a kill now loses at most the one in progress\n'
       '  }\n\n  // return windows')
s = s[:i] + new + s[j + len(end):]

# 5. Natural-key guard: a charge whose notes already name THIS receipt means it was matched by an earlier run whose
#    state was lost; mark it matched instead of hunting for another same-amount charge.
once('    const want = -Math.round(r.total * 100), cands = [];\n'
     '    for (const a of accts) for (const t of await api.getTransactions(a.id, days(r.date, -2), days(r.date, 5)))\n'
     '      if (t.amount === want',
     '    const want = -Math.round(r.total * 100), cands = [];\n'
     '    // Already-noted guard (2026-12-10 autopilot, from the 12-07 review): the Paperless id is a natural key. If a charge\n'
     '    // in the window already says "Receipt #<this id>" (not #<this id>5...), an earlier run wrote it and its state was\n'
     '    // lost: record it as matched, never attach the receipt to a second charge.\n'
     '    const mine = new RegExp(`Receipt #${d.id}(?!\\\\d)`);\n'
     '    let done = null;\n'
     '    for (const a of accts) for (const t of await api.getTransactions(a.id, days(r.date, -2), days(r.date, 5))) {\n'
     '      if (mine.test(t.notes || "")) done = done || t;\n'
     '      if (t.amount === want')
once('acct: a.name, who: payees[t.payee] || t.imported_payee || "" });\n',
     'acct: a.name, who: payees[t.payee] || t.imported_payee || "" });\n'
     '    }\n'
     '    if (done) {\n'
     '      console.log(`  already noted on ${done.date} charge ${done.id} (state was lost earlier): marking matched`);\n'
     '      if (APPLY) { rec.status = "matched"; rec.txn = done.id; rec.matchedOn = rec.matchedOn || today; }\n'
     '      state.receipts[d.id] = rec; return;\n'
     '    }\n')

# 6. End block: one final persist (return-window reminders).
once('if (APPLY) {\n  // 2026-12-04: was fs.writeFileSync onto the live file while /receipts reads it; now temp file + rename.\n'
     '  writeJson(STATE_F, state);\n  if (msgs.length) {\n    const old = readJson(MSG_F, []);\n'
     '    writeJson(MSG_F, [...old, ...msgs]);\n  }\n} else console.log',
     '// 2026-12-04: was fs.writeFileSync onto the live file while /receipts reads it; now temp file + rename (persist).\n'
     'if (APPLY) persist();   // final save: return-window reminders and anything after the last document\n'
     'else console.log')

open(dst, 'w').write(s)
print("patched OK")
