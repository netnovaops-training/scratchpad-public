"""portal_v2.py - the one-flow drop page at /v2 (T1075 step 3, autopilot 2026-11-28). The old page stays at /.

Why (Jason 2026-11-28, screenshots of the old page): three upload forms + "Other apps" is not what he wants to
see. He wants ONE workflow: send the file, see only an animation and how long until it is filed and tagged,
see where it went, open it in its app, then be asked whether to share it. Preview he looked at:
https://claude.ai/artifact/GuQ3yraiRbA31eyDvWF1g3 (source D:/scratchpad/nuc/novashare-oneflow/preview.html).

How it works (no new server logic; it only uses routes that already exist):
- One card that changes in place: drop -> (video library question, PRIVATE_OK only) -> sending -> filing -> done.
- Files go through the resumable engine (/atomic.js, Atomic.send -> /up/*), the same one /sending and the old
  page use: 4 MB checked pieces, resume after a lost signal, sign-in-expired handling.
- A video is recognised by its file type (hint=video when type is video/*), so nobody picks a form any more.
- A pasted link goes to POST share with Accept: application/json (the same call /sending makes for a shared link).
- Every routed file's result carries "job" (route_file, T1075 step 2b); the page polls GET status/<job> until the
  job is done, then shows where it went and the Open-in-app link. Results with no job (job not written, zip
  skipped, error) show the plain words from Atomic.plain, never a false "Filed".
- Share step (T1075 step 4, autopilot 2026-11-28 18:00): the done card asks "Share it with someone?" with two
  buttons, "Choose who" and "No thanks". "Choose who" does NOT build a second send path: it writes the files the
  phone still holds (the same File objects it just sent, or the pasted link) into IndexedDB "novashare-pick" in
  the share-sheet record shape and opens /relay/share?k=<key> (pick.py / pick_js.py, live since 11-24), which
  already offers People and My devices (end-to-end locked, the server never sees the file) and, for Jason only,
  Send as Abyss (the link). The preview showed four buttons (a person / my devices / make a link / no thanks);
  three of them would all open that same picker, so they were folded into one honest "Choose who". The picker
  also lists Library: choosing it files the file again, which route_file answers "Already in" (harmless).
  Shown only on the horizon (Novashare) theme, where /relay/share exists, and when something was saved (never
  after "Not saved"). NOT gated on atomic_ui.PICKER: first try was, and the 2026-11-28 16:17 live check showed
  PICKER False, because T1066 set INTAKE_SHARE_PICKER=0 the same day (Android shares go straight to the library).
  That flag only changes the share sheet's service worker; pick.py's router is included unconditionally in app.py.

Security: the site CSP forbids inline script and style and requires Trusted Types, so the page has no inline
code, CSS and JS are /assets files with SRI (site_assets), and the script builds every node with createElement /
textContent (no innerHTML anywhere, so no Trusted Types policy is needed). The only URL the page puts into an href
from the server is open_url, and only when it starts with https:// (jobs_api already allows https only).
Functions: page (HTML), route v2. Variables: router, CSS, JS, APP_NAMES.
"""
from __future__ import annotations

import html
import json

from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import HTMLResponse

import dropconfig
import portal
import site_assets
import themes

router = APIRouter()

# Kind -> the app's name in words people know (the "Filed in <app>" line). Matches the [open] kinds in jobs_api.
APP_NAMES = {"book": "the Reader", "comic": "the Reader", "video": "Jellyfin", "document": "Paperless",
             "photo": "Photos", "recipe": "Recipes", "workout": "Workouts"}

CSS = """
/* T1075 step 3: copied from the approved preview; colours come from portal's tokens + the theme's portal_root. */
:root{--ink:#12151a;--dim:#56606b;--line:#dfe3e8;--bg:#f7f8fa;--card:#fff;--accent:#1f6f5c;--on-accent:#fff;
  --accent-soft:#e8f2ef;--warn:#8a5a00;--ok:#1f6f5c;--bad:#b42318}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--ink:#e8ecef;--dim:#a3adb8;--line:#2a3038;
  --bg:#0f1216;--card:#161a20;--accent:#6fd3b5;--on-accent:#0f1216;--accent-soft:#16302a;--warn:#e0b062;
  --ok:#6fd3b5;--bad:#f87171}}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;
  padding:24px max(16px,env(safe-area-inset-right,0px)) 48px max(16px,env(safe-area-inset-left,0px))}
.wrap{max-width:440px;margin:0 auto;display:flex;flex-direction:column;gap:20px}
header{display:flex;align-items:center;justify-content:space-between;gap:12px}
h1{font-size:1.5rem;line-height:1.2;margin:0;display:flex;align-items:center;gap:10px}
.who{color:var(--dim);font-size:.875rem;margin:0}
.menu{position:relative}
.menu summary{list-style:none;cursor:pointer;min-height:44px;min-width:44px;display:grid;place-items:center;
  border:1px solid var(--line);border-radius:12px;color:var(--dim);font-size:1.25rem}
.menu summary::-webkit-details-marker{display:none}
.menu nav{position:absolute;right:0;top:52px;background:var(--card);border:1px solid var(--line);border-radius:12px;
  padding:6px;display:flex;flex-direction:column;min-width:200px;z-index:2}
.menu nav a{color:var(--ink);text-decoration:none;padding:10px 12px;border-radius:8px;min-height:44px;display:flex;align-items:center}
.menu nav a:hover{background:var(--accent-soft)}
.flag{border:1px solid var(--warn);border-radius:12px;padding:12px 14px;font-size:.9rem}
.flag strong{color:var(--warn)}
.flag a{color:var(--accent)}
.stage{background:var(--card);border:1px solid var(--line);border-radius:20px;padding:24px;display:flex;
  flex-direction:column;gap:16px;min-height:360px}
.drop{border:2px dashed var(--line);border-radius:16px;padding:28px 16px;display:flex;flex-direction:column;
  align-items:center;gap:12px;text-align:center;transition:border-color .2s,background-color .2s}
.drop.over{border-color:var(--accent);background:var(--accent-soft)}
.stage h2{font-size:1.2rem;line-height:1.25;margin:0;text-wrap:balance}
.drop p,.status p{margin:0;color:var(--dim);font-size:.9rem}
button,.btn{font:inherit;font-weight:600;line-height:1.2;min-height:48px;border-radius:12px;padding:0 18px;cursor:pointer;
  border:1px solid var(--accent);background:none;color:var(--accent);touch-action:manipulation;text-decoration:none;
  display:inline-flex;align-items:center;justify-content:center;gap:8px}
button.primary,.btn.primary{background:var(--accent);color:var(--on-accent)}
button.quiet{border-color:var(--line);color:var(--dim)}
button:disabled{opacity:.5;cursor:default}
:focus-visible{outline:3px solid var(--accent);outline-offset:3px}
.or{color:var(--dim);font-size:.8rem;letter-spacing:.08em;text-transform:uppercase}
form.link{display:flex;gap:8px;width:100%}
form.link input{flex:1;min-width:0;min-height:48px;border-radius:12px;border:1px solid var(--line);background:var(--bg);
  color:var(--ink);padding:0 12px;font:inherit}
form.link input:user-invalid{border-color:var(--bad);border-width:2px}
.err{color:var(--bad);font-size:.9rem;margin:0}
.atom{width:96px;height:96px;margin:8px auto 0;display:block}
.atom .ring{fill:none;stroke:var(--accent);stroke-width:1.5;opacity:.6;transform-origin:48px 48px;transform-box:view-box}
.atom .r1{animation:spin 6s linear infinite}.atom .r2{animation:spin 9s linear infinite reverse}
.atom .core{fill:var(--warn)}
@keyframes spin{to{rotate:360deg}}
@media (prefers-reduced-motion:reduce){.atom .ring{animation:none}}
.status{text-align:center;display:flex;flex-direction:column;gap:6px}
.nums{font-variant-numeric:tabular-nums;color:var(--dim);font-size:.875rem;display:flex;justify-content:space-between;gap:8px}
progress{width:100%;height:10px;accent-color:var(--accent)}
.choice{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.jobs{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:14px}
.jobs>li{display:flex;flex-direction:column;gap:8px}
.jobs .name{font-weight:600;overflow-wrap:anywhere}
.steps{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:6px;font-size:.9rem}
.steps li{display:flex;gap:10px;align-items:center;color:var(--dim)}
.steps li::before{content:"";width:10px;height:10px;border-radius:50%;border:2px solid var(--line);flex:none}
.steps li.done{color:var(--ink)}.steps li.done::before{background:var(--ok);border-color:var(--ok)}
.steps li.now{color:var(--ink)}.steps li.now::before{border-color:var(--accent)}
.steps li.failed{color:var(--bad)}.steps li.failed::before{border-color:var(--bad)}
.tick{width:48px;height:48px;border-radius:50%;background:var(--ok);color:var(--on-accent);display:grid;place-items:center;
  font-size:1.5rem;margin:0 auto}
.stage>h2.mid{text-align:center}
.where{background:var(--bg);border:1px solid var(--line);border-radius:12px;padding:12px 14px;font-size:.9rem;
  display:grid;grid-template-columns:auto 1fr;gap:4px 12px;margin:0}
.where dt{color:var(--dim)}.where dd{margin:0;min-width:0;overflow-wrap:anywhere}
.held{border:1px solid var(--warn);border-radius:12px;padding:12px 14px;font-size:.9rem;margin:0}
.held strong{color:var(--warn)}
.share{border-top:1px solid var(--line);padding-top:16px;display:flex;flex-direction:column;gap:10px}
.share h3{font-size:1.05rem;margin:0}
.share .who,.share .err{margin:0}
.visually-hidden{position:absolute!important;clip-path:inset(50%)!important;width:1px!important;height:1px!important;
  overflow:hidden!important;white-space:nowrap!important}
"""

JS = r"""/* global Atomic */   // from /atomic.js, loaded (deferred) just before this file
// T1075 step 3 (autopilot 2026-11-28): the one-flow drop page. Built from DOM calls only (Trusted Types are
// required on this origin; never an HTML-string sink). Server routes used: up/* (Atomic.send), share, status/<id>.
(() => {
  const main = document.getElementById('flow'), stage = document.getElementById('stage');
  const PRIVATE = main.dataset.private === '1', PICKER = main.dataset.picker === '1';
  const APPS = JSON.parse(main.dataset.apps || '{}');
  const KINDS = {book: 'A book', comic: 'A comic', document: 'Paperwork', video: 'A video', photo: 'A photo',
                 recipe: 'A recipe', workout: 'A workout', torrent: 'A download', unsorted: 'Not sure yet'};
  const say = document.getElementById('say');            // one polite live region; only state changes are read out
  const announce = t => { say.textContent = ''; setTimeout(() => { say.textContent = t; }, 100); };

  function el(tag, attrs, ...kids) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === 'class') n.className = v; else if (k === 'text') n.textContent = v;
      else if (k.startsWith('on')) n.addEventListener(k.slice(2), v); else n.setAttribute(k, v === true ? '' : v);
    }
    for (const c of kids) if (c !== null && c !== undefined) n.append(c);
    return n;
  }
  function atom() {                                       // the animation the preview showed (aria-hidden)
    const NS = 'http://www.w3.org/2000/svg', s = document.createElementNS(NS, 'svg');
    s.setAttribute('class', 'atom'); s.setAttribute('viewBox', '0 0 96 96'); s.setAttribute('aria-hidden', 'true');
    for (const [c, rx, ry] of [['ring r1', 40, 14], ['ring r2', 14, 40]]) {
      const e = document.createElementNS(NS, 'ellipse');
      for (const [k, v] of [['class', c], ['cx', 48], ['cy', 48], ['rx', rx], ['ry', ry]]) e.setAttribute(k, v);
      s.append(e);
    }
    const core = document.createElementNS(NS, 'circle');
    for (const [k, v] of [['class', 'core'], ['cx', 48], ['cy', 48], ['r', 9]]) core.setAttribute(k, v);
    s.append(core); return s;
  }
  // Nulls dropped first: replaceChildren(null) inserts the TEXT "null" (seen twice on the final card in the
  // 2026-11-28 sandbox browser run, before this filter).
  const show = (...kids) => stage.replaceChildren(...kids.filter(k => k !== null && k !== undefined));
  // The heading for a finished job, from jobs.public()'s "end" (placed | duplicate | queued | kept).
  const heading = v => v.end === 'duplicate' ? 'Already in ' + (APPS[v.kind] || 'your library')
    : v.end === 'queued' ? 'Handed to the downloader' : v.end === 'placed' ? 'Filed in ' + (APPS[v.kind] || 'its app')
    : 'Kept safe, not filed yet';
  const about = s => s >= 60 ? 'about ' + Math.round(s / 60) + ' min' : 'about ' + Math.max(1, Math.round(s)) + ' s';

  // ---- 1. drop -------------------------------------------------------------------------------------------
  function drop(err) {
    const input = el('input', {type: 'file', multiple: true, class: 'visually-hidden', id: 'pick', tabindex: '-1',
                               'aria-hidden': 'true'});
    input.addEventListener('change', () => { if (input.files.length) chosen([...input.files]); });
    const url = el('input', {type: 'url', id: 'lk', name: 'url', inputmode: 'url', required: true,
                             pattern: 'https?://.+', placeholder: 'https://', autocomplete: 'off',
                             autocapitalize: 'off', spellcheck: 'false', 'aria-label': 'Link'});
    const form = el('form', {class: 'link', novalidate: false}, url, el('button', {type: 'submit', text: 'Send'}));
    form.addEventListener('submit', e => { e.preventDefault(); if (form.reportValidity()) sendLink(url.value.trim()); });
    const zone = el('div', {class: 'drop'},
      el('h2', {text: 'Send it here'}),
      el('p', {text: 'Any file: a book, a video, paperwork, photos. It finds its own shelf.'}),
      el('button', {type: 'button', class: 'primary', text: 'Choose files', onclick: () => input.click()}),
      el('span', {class: 'or', text: 'or paste a link'}), form, input,
      err ? el('p', {class: 'err', role: 'alert', text: err}) : null);
    for (const t of ['dragenter', 'dragover']) zone.addEventListener(t, e => { e.preventDefault(); zone.classList.add('over'); });
    zone.addEventListener('dragleave', () => zone.classList.remove('over'));
    zone.addEventListener('drop', e => { e.preventDefault(); zone.classList.remove('over');
      const fs = [...(e.dataTransfer && e.dataTransfer.files || [])]; if (fs.length) chosen(fs); });
    show(zone);
  }

  // ---- 2. the one question left: which video library (only the two private-library accounts) -------------
  const isVideo = f => /^video\//.test(f.type || '');
  function chosen(files) {
    if (!(PRIVATE && files.some(isVideo))) return sendFiles(files, null);
    const pick = shelf => () => sendFiles(files, shelf);
    show(el('h2', {class: 'mid', text: 'Which video library?'}),
         el('p', {class: 'who', text: 'Only you and one other person can see Private.'}),
         el('div', {class: 'choice'}, el('button', {type: 'button', class: 'primary', text: 'General', onclick: pick('general')}),
                                      el('button', {type: 'button', text: 'Private', onclick: pick('private')})));
    stage.querySelector('button').focus();
  }

  // ---- 3. sending ----------------------------------------------------------------------------------------
  async function sendFiles(files, shelf) {
    const total = files.reduce((s, f) => s + f.size, 0) || 1, done = new Array(files.length).fill(0), t0 = performance.now();
    const title = files.length === 1 ? 'Sending ' + files[0].name : 'Sending ' + files.length + ' files';
    const left = el('p', {text: 'Starting…'}), bar = el('progress', {max: '100', value: '0', 'aria-label': 'Sent so far'});
    const pc = el('span', {text: '0%'}), rate = el('span'), again = el('button', {type: 'button', class: 'quiet', hidden: true,
      text: 'Try again now', onclick: () => { again.hidden = true; Atomic.poke(); }});
    show(atom(), el('div', {class: 'status'}, el('h2', {text: title}), left), bar,
         el('div', {class: 'nums', 'aria-hidden': 'true'}, pc, rate, el('span', {text: Atomic.mb(total)})), again);
    announce(title);
    const paint = () => { const got = done.reduce((s, v) => s + v, 0), secs = (performance.now() - t0) / 1000,
      r = secs > 1 ? got / secs : 0; bar.value = got / total * 100; pc.textContent = Math.floor(got / total * 100) + '%';
      rate.textContent = r ? Atomic.mb(r) + '/s' : '';
      if (r && got < total) left.textContent = Atomic.left((total - got) / r) + ' · keeps going if the signal drops'; };
    const results = []; let next = 0;
    const worker = async () => { while (next < files.length) { const i = next++, f = files[i];
      const opts = {hint: isVideo(f) ? 'video' : null, shelf: isVideo(f) ? shelf : null};
      const res = await Atomic.send({name: f.name, blob: f}, opts, {
        save: async () => {},
        sending: n => { again.hidden = true; done[i] = n; paint(); },
        progress: n => { done[i] = n; paint(); },
        sorting: () => { left.textContent = 'Sorting…'; },
        waiting: () => { again.hidden = false; left.textContent = 'Signal lost. It carries on by itself.'; },
        busy: () => { again.hidden = false; left.textContent = 'The server is busy. Trying again…'; },
        signin: () => { again.hidden = false; left.replaceChildren('Sign-in expired. ',
          el('a', {href: './', target: '_blank', rel: 'noopener', text: 'Sign in'}),
          ' in a new tab, then tap Try again now. Nothing is lost.'); },
      });
      done[i] = f.size; paint();
      for (const r of res) results.push({...r, name: r.name || f.name});
    } };
    await Promise.all([worker(), worker(), worker()]);
    filing(results, {files});
  }

  // A link: same call /sending makes (atomic_ui sendLink); 401/redirect = sign in again, 5xx = retry a few times.
  async function sendLink(url) {
    const left = el('p', {text: 'Reading the page…'});
    show(atom(), el('div', {class: 'status'}, el('h2', {text: 'Saving the link'}), left),
         el('progress', {'aria-label': 'Saving the link'}));
    announce('Saving the link');
    for (let tries = 0; tries < 8; tries++) {
      try {
        const fd = new FormData(); fd.set('url', url); fd.set('title', ''); fd.set('text', '');
        const r = await fetch('share', {method: 'POST', body: fd, headers: {'Accept': 'application/json', 'X-Atomic-Direct': '1'}});
        if (r.redirected || r.status === 401) return drop('Your sign-in expired. Reload this page to sign in, then send the link again.');
        if (r.status >= 500 && r.status !== 507) throw new Error('busy');
        let j = null; try { j = await r.json(); } catch { /* not JSON: handled below */ }
        if (!r.ok || !Array.isArray(j)) return filing([{name: url, status: 'error', code: r.status,
          why: r.status === 403 ? 'you may not add to this library' : 'the server did not accept this link'}]);
        return filing(j.map(x => ({...x, name: x.name || url})), {url});
      } catch {
        left.textContent = 'No answer yet. Trying again…';
        await Atomic.pause(Math.min(8000, 1000 * 2 ** Math.min(tries, 3)));
      }
    }
    filing([{name: url, status: 'error', why: 'the server could not take this link right now; send it again later'}]);
  }

  // ---- 4. filing: poll status/<job> for every result that has one ------------------------------------------
  // src = what the phone still holds ({files} or {url}); only the share step uses it.
  async function filing(results, src) {
    const jobs = results.filter(r => r.job), plain = results.filter(r => !r.job);
    if (!jobs.length) return finish([], plain, src);
    const views = new Map();                            // job id -> latest public view (or {gone:true})
    const head = el('h2', {text: 'Filing and tagging'}), left = el('p', {text: 'Working…'}), list = el('ul', {class: 'jobs'});
    show(atom(), el('div', {class: 'status'}, head, left), el('progress', {'aria-label': 'Filing'}), list);
    announce('Sent. Filing and tagging.');
    const t0 = Date.now();
    for (let n = 0; ; n++) {
      await Promise.all(jobs.filter(r => !(views.get(r.job) || {}).done && !(views.get(r.job) || {}).gone).map(async r => {
        try {
          const x = await fetch('status/' + encodeURIComponent(r.job), {headers: {'Accept': 'application/json'}, cache: 'no-store'});
          if (x.status === 404) views.set(r.job, {gone: true});
          else if (x.ok) views.set(r.job, await x.json());
        } catch { /* lost signal: keep the last view, ask again next round */ }
      }));
      const vs = jobs.map(r => views.get(r.job)).filter(Boolean);
      list.replaceChildren(...jobs.map(r => jobRow(r, views.get(r.job))));
      const secs = Math.max(0, ...vs.filter(v => !v.done && v.seconds_left !== null && v.seconds_left !== undefined).map(v => v.seconds_left));
      left.textContent = vs.some(v => v.slow) ? 'Taking longer than usual. It is safe in the queue; you can close this.'
        : (secs ? about(secs) + ' left · you can close this, it carries on' : 'Almost there…');
      if (jobs.every(r => { const v = views.get(r.job); return v && (v.done || v.gone); })) break;
      if (Date.now() - t0 > 15 * 60 * 1000) break;       // 15 min: stop polling; the job carries on without us
      await Atomic.pause(Date.now() - t0 < 30000 ? 2000 : 5000);
    }
    finish(jobs.map(r => ({r, v: views.get(r.job)})), plain, src);
  }
  function steps(v) {
    return el('ul', {class: 'steps'}, ...(v.stages || []).map(s => el('li', {class: s.state === 'wait' ? '' : s.state, text: s.name})));
  }
  function jobRow(r, v) {
    if (!v) return el('li', {}, el('span', {class: 'name', text: r.name}), el('p', {class: 'who', text: 'Checking…'}));
    if (v.gone) return el('li', {}, el('span', {class: 'name', text: r.name}),
                          el('p', {class: 'who', text: 'This send is too old to show; check the app directly.'}));
    return el('li', {}, el('span', {class: 'name', text: v.name || r.name}), steps(v));
  }

  // ---- 5. done: where it went + Open in <app> -----------------------------------------------------------
  const safeUrl = u => typeof u === 'string' && /^https:\/\//.test(u) ? u : null;
  function openBtn(v, primary) {
    const u = safeUrl(v.open_url); if (!u) return null;
    return el('a', {class: primary ? 'btn primary' : 'btn', href: u, target: '_blank', rel: 'noopener',
                    text: 'Open in ' + (APPS[v.kind] || 'its app')});
  }
  // ---- 6. share step (T1075 step 4): hand what the phone holds to the share picker (/relay/share) ---------
  // Record shape = the share sheet's (atomic_ui.SW / pick_js loadRec): {key, created, title, text, url, files:
  // [{name, type, size, blob}]}; store "pending" keyPath "key", DB version 1, made here if this phone never had it.
  function keep(rec) {
    return new Promise((ok, no) => { const q = indexedDB.open('novashare-pick', 1);
      q.onupgradeneeded = () => q.result.createObjectStore('pending', {keyPath: 'key'});
      q.onerror = () => no(q.error);
      q.onsuccess = () => { const d = q.result, t = d.transaction('pending', 'readwrite'); t.objectStore('pending').put(rec);
        t.oncomplete = () => { d.close(); ok(); }; t.onerror = () => { d.close(); no(t.error); }; }; });
  }
  function shareBox(src, allBad) {
    const files = (src && src.files) || [], url = (src && src.url) || '';
    if (!PICKER || allBad || (!files.length && !url)) return null;
    const msg = el('p', {class: 'who', text: 'A person, one of your devices, or a link. Locked on this phone first.'});
    const box = el('div', {class: 'share', role: 'group', 'aria-labelledby': 'sh'});
    const yes = el('button', {type: 'button', class: 'primary', text: 'Choose who', onclick: async () => {
      yes.disabled = true;
      const key = 'v2-' + Date.now() + '-' + Math.random().toString(36).slice(2, 8);
      try {
        await keep({key, created: Date.now(), title: '', text: '', url,
                    files: files.map(f => ({name: f.name, type: f.type, size: f.size, blob: f}))});
        location.assign('relay/share?k=' + encodeURIComponent(key));
      } catch {
        yes.disabled = false;
        msg.className = 'err'; msg.textContent = 'This phone could not hold the file for sharing. Share it from the app instead.';
      }
    }});
    const no = el('button', {type: 'button', class: 'quiet', text: 'No thanks', onclick: () => { box.remove();
      const a = stage.querySelector('button'); if (a) a.focus(); }});
    box.append(el('h3', {id: 'sh', text: 'Share it with someone?'}), msg, el('div', {class: 'choice'}, yes, no));
    return box;
  }
  function finish(pairs, plain, src) {
    const again = el('button', {type: 'button', text: 'Send something else', onclick: () => drop()});
    const allBad = !pairs.length && Atomic.bad(plain);
    const one = pairs.length === 1 && !plain.length ? pairs[0].v : null;
    if (one && !one.gone) {
      const kept = one.end === 'kept' || !one.end;      // no "end" (older job file) = say kept, never a false Filed
      show(kept ? null : el('div', {class: 'tick', 'aria-hidden': 'true', text: '\u2713'}),
           el('h2', {class: 'mid', text: one.done ? heading(one) : 'Still filing; it carries on by itself'}),
           kept && one.why ? el('p', {class: 'held'}, el('strong', {text: 'Why: '}), one.why) : null,
           el('dl', {class: 'where'}, el('dt', {text: 'File'}), el('dd', {text: one.name}),
                                     el('dt', {text: 'What'}), el('dd', {text: KINDS[one.kind] || one.kind})),
           steps(one), openBtn(one, true), shareBox(src, false), again);
      announce(stage.querySelector('h2').textContent);
      return again.focus();
    }
    const rows = [...pairs.map(({r, v}) => !v || v.gone ? jobRow(r, v)
                   : el('li', {}, el('span', {class: 'name', text: v.name || r.name}),
                        el('p', {class: v.end === 'kept' ? 'held' : 'who', text: !v.done
                          ? 'Still filing; it carries on by itself.'
                          : heading(v) + (v.end === 'kept' && v.why ? ': ' + v.why : '')}),
                        openBtn(v, false))),
                  ...plain.map(r => el('li', {}, el('span', {class: 'name', text: r.name || 'File'}),
                                       el('p', {class: Atomic.bad([r]) ? 'err' : 'who', text: Atomic.plain(r)})))];
    show(allBad ? null : el('div', {class: 'tick', 'aria-hidden': 'true', text: '\u2713'}),
         el('h2', {class: 'mid', text: allBad ? 'Not saved' : 'Done'}), el('ul', {class: 'jobs'}, ...rows),
         shareBox(src, allBad), again);
    announce(allBad ? 'Not saved' : 'Done');
    again.focus();
  }

  // Shares from the phone's share sheet that have not finished sending (kept by the service worker): same check
  // as the old page, so the way back to /sending is not lost.
  try { const r = indexedDB.open('atomic-share', 1);
    r.onupgradeneeded = () => r.result.createObjectStore('pending', {keyPath: 'key'});
    r.onsuccess = () => { try { const q = r.result.transaction('pending').objectStore('pending').count();
      q.onsuccess = () => { if (q.result > 0) { const w = document.getElementById('waiting');
        w.querySelector('span').textContent = q.result === 1 ? '1 share from your phone is waiting to send. '
          : q.result + ' shares from your phone are waiting to send. '; w.hidden = false; } }; } catch { /* none */ } };
  } catch { /* IndexedDB not available: nothing to show */ }

  drop();
})();
"""


def _css() -> str:
    t = themes.current()
    theme = f":root:not(#_){{{t['portal_root']}}}\n" if t.get("portal_root") else ""
    return CSS + theme + themes.svg_parts(t.get("mark", ""))[1] + "\n"


def _js() -> str:
    return portal.SW_REGISTER + JS + themes.svg_parts(themes.current().get("mark", ""))[2] + "\n"


site_assets.register("portal_v2.css", _css)
site_assets.register("portal_v2.js", _js)


def page(email: str, person: str | None) -> str:
    """The /v2 page: header + menu, one empty stage the script fills. Everything dynamic is escaped here."""
    import atomic_ui
    t = themes.current()
    name = portal.NAMES.get(person or "", "")
    who = f"Filing as {html.escape(name)}" if name else f"Signed in as {html.escape(email)}"
    unknown = "" if person else (
        '<p class="flag"><strong>This account is not mapped to a person.</strong> Your files are kept with a note '
        "instead of being filed. Nothing is lost. Ask Jason to add your account.</p>")
    admin = ""
    if person and person == portal.ADMIN:   # same rule as the old page (review 11-23 #10): admin tools for Jason only
        admin = ('<a href="/">Old drop page</a><a href="routes">Routes</a>'
                 '<a href="https://grab.home.example.net/">Grab tool (advanced)</a>'
                 '<a href="https://torrent.home.example.net/">qBittorrent</a>')
    apps = html.escape(json.dumps(APP_NAMES), quote=True)
    private = "1" if email in portal.PRIVATE_OK else "0"
    # step 4: /relay/share exists on Novashare (horizon) only. themes.current() has no id key (checked live), so
    # the theme name comes from drop.toml [brand], the same test atomic_ui.PICKER uses before its env switch.
    picker = "1" if dropconfig.BRAND.get("theme") == "horizon" else "0"
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<title>{html.escape(t['name'])}</title>
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<link rel="manifest" href="manifest.webmanifest">
<meta name="theme-color" content="{t['theme_color']}">
{site_assets.css_tag("portal_v2.css")}
<main class="wrap" id="flow" data-private="{private}" data-picker="{picker}" data-apps="{apps}">
  <header>
    <div>
      <h1>{themes.svg_parts(t.get('mark', ''))[0]}{html.escape(t['name'])}</h1>
      <p class="who">{who}</p>
    </div>
    <details class="menu">
      <summary aria-label="Other apps">&#x22EF;</summary>
      <nav aria-label="Other apps">
        <a href="https://example.org/read/">Reader</a>
        <a href="https://media.home.example.net/">Jellyfin</a>
        <a href="https://abyss.home.example.net/new">Abyss links</a>
        <a href="devices">My devices</a>{admin}
      </nav>
    </details>
  </header>
  {unknown}
  <p class="flag" id="waiting" hidden><span></span><a href="sending">Carry on sending</a></p>
  <section class="stage" id="stage" aria-label="Send"></section>
  <div id="say" class="visually-hidden" aria-live="polite"></div>
</main>
<script defer src="/atomic.js" integrity="{atomic_ui._atomic_sri()}"></script>
{site_assets.js_tag("portal_v2.js")}"""


@router.get("/v2", response_class=HTMLResponse)
def v2(x_auth_email: str | None = Header(default=None)):
    """Same identity rule as the old page (app.drop_page): no gate identity = 401, never a page that files as nobody."""
    email = (x_auth_email or "").strip().lower()
    if not email:
        raise HTTPException(401, "no identity from the gate")
    return HTMLResponse(page(email, portal.WHO.get(email)))
