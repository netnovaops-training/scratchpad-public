export const meta = {
  name: 'site-area-audit-fix',
  description: 'Snapshot, audit, verify, fix non-destructively and test NUC site areas (static app + backend scripts), then critique the run',
  whenToUse: 'AFK/overnight hardening of /home, the screensaver, a beta or any NUC-served area. Args: {stamp, areas:[{name,urls,roots,backends,notes}], lenses?, motionPolicy?, allowCaddy?, busyMinutes?, renderRecipe}',
  phases: [
    { title: 'Snapshot', detail: 'tar backup + busy-file list; stop if it fails' },
    { title: 'Audit', detail: 'chosen lenses per non-busy area, read-only, evidence required' },
    { title: 'Verify', detail: 'one adversarial verifier per lens, dedup across areas' },
    { title: 'Fix', detail: 'one fixer per area: backup, edit in place, prove or roll back' },
    { title: 'Caddy', detail: 'optional: confirmed Caddy findings via the nuc-caddy-change steps' },
    { title: 'Test', detail: 'independent tester per area that changed' },
    { title: 'Retro', detail: 'critique this workflow' },
  ],
}
// v2 (2026-12-19), built from the first run (wf_bb34bf78-a15: 64 found, 39 real, 6 fixable, 2 fixed) and its retro:
// - busy files are found BEFORE the audit and areas that are mostly busy are audited report-only (4 of 6 fixes were
//   wasted last time because another session edited the same files mid-run);
// - lenses are chosen per request (args.lenses), perf must bring profile numbers, findings are deduped across areas;
// - the motion policy is passed to EVERY stage (Jason 12-18: never reduce/slow/gate motion, only make it cheaper);
// - skipped fixes come back as `deferred` with their exact patch so a later run (or a resume) can apply them;
// - Caddy findings can be applied in their own stage (allowCaddy) with the tested ?Cache-Control ordering lesson;
// - the tester is skipped for areas with no change and greps the diff for motion gating.

const A = args
const BUSY_MIN = A.busyMinutes || 60
const MOTION = A.motionPolicy || `MOTION POLICY (Jason 2026-12-18): never reduce, remove, slow, pause or newly gate any animation, slideshow or scene, and add no new prefers-reduced-motion rules; existing Motion button / reduced-motion handling stays as is. Motion findings are PERFORMANCE work only: same look, cheaper (compositor-only transform/opacity, pre-baked images instead of CSS filters, fewer layout/paint triggers and timers, smaller assets). Pausing work while the tab is hidden or the element is fully off-screen is allowed but must be listed in the fix report.`
const RULES = `
House rules (hard):
- Never print secrets: config values as key names/lengths only. Never cat .env or pass-cli output.
- Non-destructive: no rm of anything you did not create this run; literal paths only.
- Never edit BUSY files (another session works on them) — report only.
- Never edit the Caddyfile outside the Caddy stage. Never plain "docker compose" (NUC: ~/bin/dc). Never restart containers.
- NUC web/public is served to anyone by a catch-all: never add files there outside an already-gated folder.
- Avoid pkill -f (matches your own ssh). Changed CSS/JS referenced with ?v= gets its version bumped in the same edit.
NUC: ssh server@100.64.0.10 (Tailscale). Local: Windows + Git Bash, python + playwright.
${MOTION}`

const ALL_LENSES = {
  debug: { skill: 'superpowers:systematic-debugging', focus: 'Real breakage: console errors, failed requests (404/500), broken JS paths, races, stale ?v= versions, dead links, silent failures. Render at 412 px phone and 1400 px desktop and read the console.' },
  ui: { skill: 'ui-ux-pro-max:ui-ux-pro-max (+ better-accessibility)', focus: 'Visual/UX defects at phone and desktop: overflow, squeezed or clipped text, contrast below WCAG AA, missing focus states, tap targets < 44px, spacing off the existing tokens. Do not propose redesigns or motion cuts.' },
  perf: { skill: 'backend-design:hunt-n-plus-one + backend-design:performance-and-scaling', focus: 'REQUIRED evidence: for each page, frames in 5 s, long-task total and worst gap at 412 and 1400 px (median of 3 runs, launch chromium with --enable-gpu-rasterization --ignore-gpu-blocklist), plus bytes per cold load. Then N+1 and waste: per-item calls/queries/subprocesses in loops, files re-read every tick, duplicate fetches, oversized images, uncompressed responses, polling while hidden. Rank by measured cost.' },
  security: { skill: 'security-review (+ soundcheck skills as relevant)', focus: 'Signed-out exposure (curl each URL and asset path: gated = 303/401/403), injection/traversal in backend scripts, secrets in served files, unsafe innerHTML with server data, missing Cache-Control private on gated assets, CSP gaps. curl status checks only, no exploits.' },
}
const LENS_KEYS = (A.lenses && A.lenses.length ? A.lenses : Object.keys(ALL_LENSES)).filter(k => ALL_LENSES[k])
const CAP = A.findingCap || 10
const AREAS = A.areas

phase('Snapshot')
const snap = await agent(`${RULES}
Make a restorable snapshot before any work. On the NUC, for each area, tar its roots (exclude *.mp4, *.webm, shots/; log anything else you skip) into ~/backups/afk-${A.stamp}/<area>.tgz and copy each backend script into ~/backups/afk-${A.stamp}/backend/.
List BUSY files: code files (html/css/js/py/json config) under the roots or backends modified in the last ${BUSY_MIN} minutes. Ignore cron-generated data (net.json, data.json, uptime.json, machines.json, logs.json, me/*.json, cards/*.json, index.json written by a job).
For each area also say whether it is mostlyBusy (its main entry files are busy).
Areas: ${JSON.stringify(AREAS)}`, {
  label: 'snapshot',
  schema: { type: 'object', required: ['ok', 'busy', 'mostlyBusy'], properties: {
    ok: { type: 'boolean' }, snapshots: { type: 'array', items: { type: 'string' } }, skipped: { type: 'array', items: { type: 'string' } },
    busy: { type: 'object', additionalProperties: { type: 'array', items: { type: 'string' } } },
    mostlyBusy: { type: 'object', additionalProperties: { type: 'boolean' } } } },
})
if (!snap || !snap.ok) { log('Snapshot failed: stopping before any change.'); return { stopped: 'snapshot failed', snap } }
log(`Snapshot ok. Busy: ${Object.entries(snap.busy).map(([k, v]) => `${k}=${v.length}`).join(', ')}; report-only areas: ${Object.keys(snap.mostlyBusy).filter(k => snap.mostlyBusy[k]).join(', ') || 'none'}`)

const FIND = { type: 'object', required: ['findings'], properties: { findings: { type: 'array', items: {
  type: 'object', required: ['id', 'file', 'severity', 'summary', 'evidence', 'fix'],
  properties: { id: { type: 'string' }, file: { type: 'string' }, line: { type: 'integer' },
    severity: { type: 'string', enum: ['high', 'medium', 'low'] }, summary: { type: 'string' },
    evidence: { type: 'string' }, fix: { type: 'string' }, busy: { type: 'boolean' }, caddy: { type: 'boolean' } } } } } }

phase('Audit')
const audits = await parallel(AREAS.flatMap(ar => LENS_KEYS.map(k => () => agent(`${RULES}
Audit ONE area through ONE lens. Read-only: change nothing. Use the Skill tool for: ${ALL_LENSES[k].skill}.
Area: ${ar.name}. URLs: ${ar.urls.join(', ')}. NUC roots: ${ar.roots.join(', ')}. Backends: ${(ar.backends || []).join(', ') || 'none'}.
Notes: ${ar.notes}
Local render recipe: ${A.renderRecipe}
BUSY files (still report, mark busy=true): ${JSON.stringify(snap.busy[ar.name] || [])}${snap.mostlyBusy[ar.name] ? '\nThis area is mostly busy: report only.' : ''}
Lens focus: ${ALL_LENSES[k].focus}
Only defects with concrete evidence (console line, curl status, measured bytes/frames, file:line). Mark caddy=true when the fix is a Caddyfile change. id "${ar.name}-${k}-N". At most ${CAP} findings, most costly first; empty list if nothing real.`,
  { label: `${ar.name}:${k}`, phase: 'Audit', schema: FIND })
  .then(r => ({ area: ar.name, lens: k, findings: (r && r.findings) || [] })))))
const all = audits.filter(Boolean).flatMap(a => a.findings.map(f => ({ ...f, area: a.area, lens: a.lens })))
log(`Audit: ${all.length} findings (${all.filter(f => f.busy).length} in busy files).`)
if (!all.length) return { snapshot: snap, findings: [], note: 'nothing found' }

phase('Verify')
const VERD = { type: 'object', required: ['verdicts'], properties: { verdicts: { type: 'array', items: {
  type: 'object', required: ['id', 'real'], properties: { id: { type: 'string' }, real: { type: 'boolean' }, reason: { type: 'string' },
    safeToAutoFix: { type: 'boolean' }, dupOf: { type: 'string' } } } } } }
const verified = await parallel(LENS_KEYS.map(k => {
  const batch = all.filter(f => f.lens === k)
  if (!batch.length) return () => Promise.resolve({ verdicts: [] })
  return () => agent(`${RULES}
Adversarially verify these ${k} findings: try to REFUTE each by re-checking the evidence yourself. Default real=false if you cannot reproduce. A fix that would reduce or gate motion is real=false unless rewritten as a same-looking performance fix (give it in reason).
safeToAutoFix=true only for small reversible changes to non-busy static files or backend scripts (Caddy findings: safeToAutoFix=false, they go to the Caddy stage).
Dedup: if two findings share the root cause (same file, or the same asset copied into several areas), set dupOf on the later one to the first id; the fixer applies it once and copies it to each copy.
All findings of every lens, for dedup context only: ${JSON.stringify(all.map(f => ({ id: f.id, file: f.file, summary: f.summary.slice(0, 120) })))}
Verify these: ${JSON.stringify(batch)}`, { label: `verify:${k}`, phase: 'Verify', schema: VERD })
}))
const vmap = {}
verified.filter(Boolean).forEach(v => v.verdicts.forEach(x => { vmap[x.id] = x }))
const confirmed = all.filter(f => vmap[f.id] && vmap[f.id].real && !vmap[f.id].dupOf)
const fixable = confirmed.filter(f => vmap[f.id].safeToAutoFix && !f.busy && !snap.mostlyBusy[f.area] && !f.caddy)
const caddyItems = confirmed.filter(f => f.caddy)
log(`Verify: ${confirmed.length} real (deduped), ${fixable.length} auto-fixable, ${caddyItems.length} Caddy.`)

phase('Fix')
const FIXR = { type: 'object', required: ['results'], properties: { results: { type: 'array', items: {
  type: 'object', required: ['id', 'status'], properties: { id: { type: 'string' },
    status: { type: 'string', enum: ['fixed', 'deferred', 'rolled_back'] }, files: { type: 'array', items: { type: 'string' } },
    backup: { type: 'string' }, proof: { type: 'string' }, patch: { type: 'string' } } } } } }
const fixes = await parallel(AREAS.map(ar => {
  const mine = fixable.filter(f => f.area === ar.name)
  if (!mine.length) return () => Promise.resolve({ area: ar.name, results: [] })
  return () => agent(`${RULES}
Use the Skill tool for caveman:lean-build and code-commenting, then fix these confirmed findings for ${ar.name}, one at a time, smallest change, in the existing style (dated comment saying what was tried and verified).
Per touched file: copy to <file>.before-afk-${A.stamp}, edit in place, prove it with the finding's own evidence (re-render/curl/measure). Proof fails -> restore from backup, status rolled_back.
Right before editing, re-check the file's mtime: changed in the last ${BUSY_MIN} minutes -> do not edit; status deferred with the exact unified diff in patch.
Backend scripts: python3 -m py_compile; let cron/flock pick it up (never kill processes).
Findings: ${JSON.stringify(mine)}`, { label: `fix:${ar.name}`, phase: 'Fix', schema: FIXR }).then(r => ({ area: ar.name, results: (r && r.results) || [] }))
}))

let caddy = null
if (A.allowCaddy && caddyItems.length) {
  phase('Caddy')
  caddy = await agent(`${RULES}
Apply these confirmed Caddyfile findings using the Skill tool for nuc-caddy-change (backup to ~/archive/<date>/, statuses before, edit IN PLACE with r+/truncate, grep inside caddy-nuc, validate, reload, statuses after, diff; any unplanned status change -> restore in place and reload).
Known lesson (tested 2026-12-19): "header ?Field" defaults are applied innermost-first, so put the general default BEFORE the specific ?-lines; inline "/*.ext" matchers match only top-level files and "*.ext" inline crashes Caddy — use a named matcher (@m path *.webp ...) inside the block. Test new header logic first in a throwaway container: docker run -d --network none -v <test Caddyfile>:/etc/caddy/Caddyfile <caddy-nuc image>.
Prove signed-in headers with pass-cli run --env-file D:/scratchpad/nuc/session-2026-12-09/loops/crawl.refs -- C:/Users/USER/.venvs/cardart/Scripts/python.exe D:/scratchpad/nuc/session-2026-12-19/home_headers_check.py (edit its PATHS list for the area).
Findings: ${JSON.stringify(caddyItems)}`, { label: 'caddy', phase: 'Caddy', schema: FIXR })
}

phase('Test')
const TEST = { type: 'object', required: ['pass', 'checks'], properties: { pass: { type: 'boolean' },
  checks: { type: 'array', items: { type: 'object', required: ['name', 'ok'], properties: { name: { type: 'string' }, ok: { type: 'boolean' }, detail: { type: 'string' } } } },
  regressions: { type: 'array', items: { type: 'string' } } } }
const changed = AREAS.filter(ar => {
  const f = fixes.filter(Boolean).find(x => x.area === ar.name)
  return (f && f.results.some(r => r.status === 'fixed')) || (caddy && caddy.results.some(r => r.status === 'fixed'))
})
const tests = await parallel(changed.map(ar => () => agent(`${RULES}
Independent tester for ${ar.name}; you did not write the fixes, assume they may be wrong. Use the Skill tool for superpowers:verification-before-completion. Fix nothing.
Fixes: ${JSON.stringify([...(fixes.filter(Boolean).find(f => f.area === ar.name) || { results: [] }).results, ...((caddy && caddy.results) || [])])}
Check: (1) signed-out curl of every URL and sample assets: same status as before (gated = 303); (2) render at 412 and 1400 px (${A.renderRecipe}) with zero new console errors; (3) each fixed finding's evidence is gone; (4) every animation that ran before still runs and looks the same; grep the diffs for IntersectionObserver, visibilitychange, prefers-reduced-motion, animation-play-state and flag each hit; (5) perf before vs after from the .before-afk-${A.stamp} copies served the same way: median of 3 runs of frames/5 s and long-task total; (6) diff every touched file against its backup and flag any change no finding explains (another session may also be editing: name the files and times).
URLs: ${ar.urls.join(', ')}. Roots: ${ar.roots.join(', ')}.`, { label: `test:${ar.name}`, phase: 'Test', schema: TEST })
  .then(r => ({ area: ar.name, ...(r || { pass: false, checks: [], regressions: ['tester died'] }) }))))

phase('Retro')
const deferred = fixes.filter(Boolean).flatMap(f => f.results.filter(r => r.status === 'deferred'))
const retro = await agent(`Review this workflow RUN (not the site): snapshot -> lenses ${LENS_KEYS.join('/')} per area -> verifier per lens with dedup -> fixer per area -> optional Caddy stage -> tester per changed area.
Counts: found=${all.length}, confirmed=${confirmed.length}, fixable=${fixable.length}, deferred=${deferred.length}, caddy=${caddyItems.length}.
Per lens: ${JSON.stringify(LENS_KEYS.map(k => ({ lens: k, found: all.filter(f => f.lens === k).length, real: confirmed.filter(f => f.lens === k).length })))}
Fixes: ${JSON.stringify(fixes.filter(Boolean))}  Caddy: ${JSON.stringify(caddy)}  Tests: ${JSON.stringify(tests.filter(Boolean))}
Return up to 8 one-line edits to make the workflow more reliable or cheaper next time, highest value first.`, { label: 'retro', phase: 'Retro',
  schema: { type: 'object', required: ['improvements'], properties: { improvements: { type: 'array', items: { type: 'string' } } } } })

return { snapshot: snap, lenses: LENS_KEYS, confirmed, reportOnly: confirmed.filter(f => !fixable.includes(f) && !f.caddy),
  fixes: fixes.filter(Boolean), deferred, caddy, tests: tests.filter(Boolean), retro: retro && retro.improvements }
