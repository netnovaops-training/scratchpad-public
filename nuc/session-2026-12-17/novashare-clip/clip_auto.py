"""clip_auto.py - Novashare "Auto" link capture from the clipboard + a small Options drop-down (2026-12-17).

Ticket P2-UI-novashare-smart-capture-button-link-clipboard. Jason 12-17:
  * "grab URLs out of clipboard ... smart with an auto capture button and maybe a drop down manual button that helps
    make it look minimalist"
  * one Auto button; tapping it FIRST shows a short explanation, THEN asks the browser for clipboard permission;
  * once on, opening Novashare checks the clipboard and OFFERS to add the copied link (never sends on its own);
  * when on, the button reads "Turn off Auto"; tapping it turns Auto off and only then shows how to remove the
    clipboard permission, for whatever device / browser is in use.

WHAT IS TRUE PER BROWSER (MDN Clipboard.readText, checked 12-17):
  Chrome / Edge (desktop + Android): one permission prompt, remembered per site -> real auto check on open.
  Firefox and Safari (incl. every iPhone browser): no stored permission; each read shows a small "Paste" button the
  person taps. Auto still works, it just needs that tap each time, and there is nothing to remove afterwards.
  Samsung Internet: Chromium-based, same as Chrome (permission under Site permissions).

Sorting by metadata is already done server-side (share.py / link_route: video sites, adult -> private, file links,
articles), so this file only fills the existing link form (#f3 / #u3, note #u3t) and submits it.
Assets: /assets/clip.js and /assets/clip.css through site_assets (strict CSP, Trusted Types: textContent only).
"""
import site_assets

JS = r"""// clip.js (clip_auto.py, 2026-12-17): Auto link capture + Options for the Novashare link form.
(() => {
  const form = document.getElementById('f3'), url = document.getElementById('u3'), note = document.getElementById('u3t');
  if (!form || !url) return;
  const KEY = 'novashare-clip-auto', LAST = 'novashare-clip-last';
  const PRIVATE = form.dataset.private === '1';
  const el = (tag, attrs, ...kids) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === 'text') n.textContent = v; else if (k === 'class') n.className = v;
      else if (k.startsWith('on')) n.addEventListener(k.slice(2), v); else n.setAttribute(k, v === true ? '' : v);
    }
    for (const c of kids) if (c !== null && c !== undefined) n.append(typeof c === 'string' ? document.createTextNode(c) : c);
    return n;
  };
  const on = () => localStorage.getItem(KEY) === '1';
  const canRead = !!(navigator.clipboard && navigator.clipboard.readText);

  // ---- which device / browser: only used to pick the turn-off steps ----
  function device() {
    const ua = navigator.userAgent;
    if (/iPhone|iPad|iPod/.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1)) return 'ios';
    if (/SamsungBrowser/.test(ua)) return 'samsung';
    if (/Firefox\//.test(ua)) return 'firefox';
    if (/Android/.test(ua)) return 'android';
    if (/Edg\//.test(ua)) return 'edge';
    if (/Chrome\//.test(ua)) return 'chrome';
    if (/Safari\//.test(ua)) return 'safari';
    return 'other';
  }
  const STEPS = {
    android: ['Tap the icon left of the web address (or ⋮ > Settings > Site settings if Novashare is installed as an app).',
              'Tap Permissions, then Clipboard.', 'Choose Block, or Reset permissions.'],
    samsung: ['Tap the menu ☰, then Settings.', 'Tap Sites and downloads, then Site permissions.',
              'Find this site and remove its Clipboard permission.'],
    chrome: ['Click the icon left of the web address.', 'Click Site settings.',
             'Set Clipboard to Ask or Block. (Or open chrome://settings/content/clipboard.)'],
    edge: ['Click the lock icon left of the web address.', 'Click Permissions for this site.',
           'Set Clipboard to Ask or Block. (Or open edge://settings/content/clipboard.)'],
    ios: ['Nothing to remove: Safari never keeps clipboard permission.', 'It shows a Paste button each time and reads only when you tap it.'],
    safari: ['Nothing to remove: Safari never keeps clipboard permission.', 'It shows a Paste button each time and reads only when you tap it.'],
    firefox: ['Nothing to remove: Firefox never keeps clipboard permission.', 'It shows a Paste button each time and reads only when you tap it.'],
    other: ['Open this browser\'s settings and look for Site settings or Permissions.', 'Remove the Clipboard permission for this site.'],
  };

  // ---- the panel (explanation, offer, turn-off steps) shown right above the form ----
  const panel = el('div', {class: 'clip-panel', hidden: true, role: 'region', 'aria-label': 'Auto link capture'});
  const show = (...kids) => { panel.replaceChildren(...kids); panel.hidden = false; };
  const hide = () => { panel.hidden = true; panel.replaceChildren(); };
  const close = () => el('button', {type: 'button', class: 'quiet', text: 'Close', onclick: hide});

  const btn = el('button', {type: 'button', class: 'clip-btn quiet', 'aria-pressed': 'false'});
  function paintBtn() { btn.textContent = on() ? 'Turn off Auto' : 'Auto'; btn.setAttribute('aria-pressed', on() ? 'true' : 'false'); }

  function explain() {
    show(el('h3', {text: 'Auto: send links you copied'}),
         el('ul', {},
           el('li', {text: 'When you open Novashare it looks at what you last copied. Only a web link is used; anything else is ignored.'}),
           el('li', {text: 'It only offers the link. Nothing is sent until you tap Send.'}),
           el('li', {text: 'Your browser asks for permission next. Some browsers show a Paste button each time instead.'}),
           el('li', {text: 'To stop, tap Turn off Auto. You will then see how to remove the permission on this device.'})),
         el('div', {class: 'row'},
           el('button', {type: 'button', text: 'Turn on Auto', onclick: turnOn}), close()));
  }
  async function turnOn() {
    if (!canRead) return show(el('p', {text: 'This browser cannot read the clipboard. Paste the link into the box instead.'}), close());
    try {
      const t = await navigator.clipboard.readText();     // this call is the permission prompt
      localStorage.setItem(KEY, '1'); paintBtn(); hide();
      offer(t, true);
    } catch {
      show(el('p', {text: 'The browser did not allow reading the clipboard, so Auto stays off. You can try again, or paste links into the box.'}), close());
    }
  }
  function turnOff() {
    localStorage.removeItem(KEY); localStorage.removeItem(LAST); paintBtn();
    const d = device();
    show(el('h3', {text: 'Auto is off'}),
         el('p', {text: 'Novashare no longer looks at your clipboard. To also remove the permission from this browser:'}),
         el('ol', {}, ...STEPS[d].map(s => el('li', {text: s}))), el('div', {class: 'row'}, close()));
  }
  btn.addEventListener('click', () => on() ? turnOff() : explain());

  // ---- the check on open: offer the copied link once ----
  const LINK = /https?:\/\/[^\s<>"']+/i;
  function offer(text, fresh) {
    const m = LINK.exec(text || ''); if (!m) return fresh ? show(el('p', {text: 'Auto is on. Copy a link, then open Novashare.'}), close()) : null;
    const link = m[0].replace(/[).,;]+$/, '');
    if (!fresh && localStorage.getItem(LAST) === link) return;
    localStorage.setItem(LAST, link);
    let host = link; try { host = new URL(link).hostname.replace(/^www\./, ''); } catch { /* keep the text */ }
    show(el('p', {class: 'clip-offer'}, 'You copied a link from ', el('strong', {text: host}), '.'),
         el('p', {class: 'clip-url', text: link}),
         el('div', {class: 'row'},
           el('button', {type: 'button', text: 'Send it', onclick: () => { url.value = link; hide(); send(); }}),
           el('button', {type: 'button', class: 'quiet', text: 'Not now', onclick: hide})));
  }
  async function check() {
    if (!on() || !canRead || document.visibilityState !== 'visible') return;
    try { offer(await navigator.clipboard.readText(), false); } catch { /* not allowed right now: stay quiet */ }
  }

  // ---- Options: the manual drop-down (format, private, note), words go into the note share.py already reads ----
  const fmt = el('select', {id: 'clip-fmt', 'aria-label': 'Save as'},
    el('option', {value: '', text: 'Decide for me'}), el('option', {value: 'mp4', text: 'Video (mp4)'}),
    el('option', {value: 'mp3', text: 'Song (add to my /yt list)'}));
  const priv = PRIVATE ? el('label', {class: 'check'}, el('input', {type: 'checkbox', id: 'clip-priv'}), ' Private videos') : null;
  const opts = el('details', {class: 'clip-opts'}, el('summary', {text: 'Options'}),
    el('div', {class: 'field'}, el('label', {for: 'clip-fmt', text: 'Save as'}), fmt), priv);
  const noteField = note ? note.closest('.field') : null;
  if (noteField) opts.append(noteField);

  function send() { if (form.requestSubmit) form.requestSubmit(); else if (form.reportValidity()) form.submit(); }
  form.addEventListener('submit', () => {
    if (!note) return;
    const words = [fmt.value, priv && priv.querySelector('input').checked ? 'private' : ''].filter(Boolean);
    if (words.length && !words.every(w => new RegExp('\\b' + w + '\\b', 'i').test(note.value)))
      note.value = [note.value.trim(), ...words].filter(Boolean).join(' ');
  });

  const bar = el('div', {class: 'clip-bar'}, btn, opts);
  form.prepend(panel);
  form.querySelector('.row').before(bar);
  paintBtn();
  check();
  document.addEventListener('visibilitychange', check);
})();
"""

CSS = r"""/* clip.css (clip_auto.py, 2026-12-17) */
.clip-bar{display:flex;flex-wrap:wrap;gap:.5rem;align-items:flex-start;margin:.25rem 0 .75rem}
.clip-btn{min-height:44px}
.clip-btn[aria-pressed=true]{outline:2px solid currentColor;outline-offset:-2px}
.clip-opts{flex:1 1 12rem}
.clip-opts>summary{cursor:pointer;min-height:44px;display:flex;align-items:center;padding:0 .25rem}
.clip-opts select{width:100%;min-height:44px;font:inherit}
.clip-opts .check{display:flex;gap:.5rem;align-items:center;min-height:44px}
.clip-panel{border:1px solid currentColor;border-radius:.6rem;padding:.75rem 1rem;margin:0 0 .75rem}
.clip-panel h3{margin:0 0 .4rem;font-size:1.05rem}
.clip-panel ul,.clip-panel ol{margin:.25rem 0 .5rem;padding-left:1.2rem}
.clip-panel li{margin:.2rem 0}
.clip-panel .row{display:flex;gap:.5rem;flex-wrap:wrap}
.clip-url{word-break:break-all;opacity:.8;font-size:.9rem;margin:.25rem 0 .5rem}
"""

site_assets.register("clip.js", lambda: JS)
site_assets.register("clip.css", lambda: CSS)
