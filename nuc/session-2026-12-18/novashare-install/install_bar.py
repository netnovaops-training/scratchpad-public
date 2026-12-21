"""install_bar.py - Novashare "Install app" bar at the top of the drop page (2026-12-18).

Jason 12-17: "add the install bar ... check if it's installed. On Brave Android for Nova launcher it won't work for
me to install to desktop but works in Chrome. I want to use Brave."

WHAT IS TRUE PER BROWSER (checked 12-17/18, sources in the session notes):
  * Chrome / Edge on Android and desktop fire `beforeinstallprompt` -> a real "Install app" button (WebAPK on
    Android: own app, in the app drawer, and in the Share menu through the manifest's share_target).
  * Brave / Firefox on Android cannot make a real installed app: Google has not opened WebAPK minting to other
    browsers (Brave issue #7357, open since 2018). Brave's "Add to Home screen" makes a SHORTCUT with a Brave badge
    that opens the site in Brave; it never appears in Android's Share menu. Some launchers (Nova) only accept the
    shortcut after Android Settings > Apps > Brave allows home-screen shortcuts. A page cannot change any of this,
    so the bar shows the steps instead of a button.
  * iPhone / iPad Safari: Share > Add to Home Screen (no prompt API).
BEHAVIOUR
  * Already running as an installed app (display-mode standalone) -> no bar. "Hide" remembers per browser
    (localStorage "ns.install.hidden").
  * Built with DOM calls and textContent only (strict CSP + Trusted Types on this origin: no innerHTML).
Assets: /assets/install.js and /assets/install.css through site_assets; portal.py adds the two tags.
"""
from __future__ import annotations
import site_assets

JS = r"""/* install.js (install_bar.py, 2026-12-18): the "Install app" bar. DOM + textContent only. */
(() => {
  const standalone = () => navigator.standalone === true || (window.matchMedia && matchMedia('(display-mode: standalone)').matches);
  if (standalone() || localStorage.getItem('ns.install.hidden') === '1') return;
  const ua = navigator.userAgent || '';
  const android = /Android/i.test(ua), ios = /iPhone|iPad|iPod/i.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; };
  const bar = el('section', 'ns-install'); bar.setAttribute('aria-label', 'Install Novashare');
  const title = el('p', 'ns-install-title', 'Install Novashare as an app');
  const body = el('div', 'ns-install-body');
  const row = el('div', 'ns-install-row');
  const hide = el('button', 'ns-install-hide', 'Hide'); hide.type = 'button';
  hide.addEventListener('click', () => { localStorage.setItem('ns.install.hidden', '1'); bar.remove(); });
  bar.append(title, body, row);
  const steps = (lines) => { body.textContent = ''; const ol = el('ol'); lines.forEach((l) => ol.append(el('li', '', l))); body.append(ol); };
  const say = (t) => { body.textContent = ''; body.append(el('p', '', t)); };
  let deferred = null;
  function showButton() {
    row.textContent = '';
    const b = el('button', 'ns-install-go', 'Install app'); b.type = 'button';
    b.addEventListener('click', async () => { if (!deferred) return; deferred.prompt(); const r = await deferred.userChoice; deferred = null;
      if (r.outcome === 'accepted') say('Installing. Novashare will be on your home screen and in the Share menu.'); else showFallback(); });
    say('One tap adds Novashare to your home screen, and to the Share menu on Android.');
    row.append(b, hide);
  }
  async function showFallback() {
    row.textContent = ''; row.append(hide);
    const brave = navigator.brave && await navigator.brave.isBrave().catch(() => false);
    if (brave && android) {
      title.textContent = 'Brave can add a shortcut, not a full app';
      steps(['Tap the three dots, then "Add to Home screen", then Add.',
             'Nothing on your home screen (Nova Launcher and some phones)? Open Android Settings > Apps > Brave and allow home screen shortcuts, then try again.',
             'The shortcut opens Novashare in Brave. To get Novashare in the Share menu, install it once from Chrome; Brave stays your browser for everything else.']);
    } else if (ios) {
      steps(['Tap the Share button.', 'Tap "Add to Home Screen", then Add.']);
    } else if (android) {
      steps(['Open the browser menu (three dots).', 'Tap "Install app" or "Add to Home screen".', 'For the Share menu, install from Chrome.']);
    } else {
      steps(['Use the install icon at the right end of the address bar, or the browser menu > "Install Novashare".']);
    }
  }
  window.addEventListener('beforeinstallprompt', (e) => { e.preventDefault(); deferred = e; showButton(); });
  window.addEventListener('appinstalled', () => { title.textContent = 'Novashare is installed'; say('Open it from your home screen or app list.'); row.textContent = ''; row.append(hide); });
  const wrap = document.querySelector('.wrap'), h1 = wrap && wrap.querySelector('h1');
  if (!wrap) return;
  (h1 ? h1.after(bar) : wrap.prepend(bar));
  say('Checking what this browser can do...');
  setTimeout(() => { if (!deferred) showFallback(); }, 2500);   // Chrome fires the event within a second or two
})();
"""

CSS = r"""/* install.css (install_bar.py, 2026-12-18) - uses the page's theme variables. */
.ns-install { border: 1px solid var(--line); background: var(--accent-soft); border-radius: 12px; padding: 12px 14px; margin: 10px 0 16px; }
.ns-install-title { margin: 0 0 6px; font-weight: 600; color: var(--ink); }
.ns-install-body p, .ns-install-body ol { margin: 0 0 8px; color: var(--ink); }
.ns-install-body ol { padding-left: 1.3em; }
.ns-install-body li { margin: 4px 0; }
.ns-install-row { display: flex; gap: 10px; flex-wrap: wrap; }
.ns-install-row button { min-height: 44px; padding: 8px 16px; border-radius: 10px; font: inherit; cursor: pointer; border: 1px solid var(--line); background: var(--card); color: var(--ink); }
.ns-install-row .ns-install-go { background: var(--accent); color: var(--on-accent); border-color: transparent; font-weight: 600; }
.ns-install-row button:focus-visible { outline: 3px solid var(--accent); outline-offset: 2px; }
"""

site_assets.register("install.js", lambda: JS)
site_assets.register("install.css", lambda: CSS)
