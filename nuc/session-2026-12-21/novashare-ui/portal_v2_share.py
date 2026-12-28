"""portal_v2_share.py - Save / Save + share / Share only on the Novashare front door (2026-12-21, P1-UI-abyss-novashare-simplify-memory-send).

Jason 12-21: "one site that buttons and script guide as options. Save, save+share, share only ... put encrypted below
share only ... after saving add option to ask to share". JS below is spliced INTO portal_v2's page script (inside its
IIFE, just before drop(); see portal_v2._js), so it uses that script's el / show / announce / stage / main / drop /
chosen / finish. It does anything only for Jason: data-abyss is set only for the admin (pick.abyss_url), because only
Jason can make Abyss links. Everyone else keeps the old flow (pick = save).

Sharing is done by Abyss, never here: the files go to Abyss /new?from=novashare&how=<how> through the same
postMessage handoff /sending and the share picker already use (Abyss answers only Novashare's exact origin and
its opener; the bytes are transferred to Abyss's origin only), and Abyss locks them and makes the link.
how=direct also sends auto=1: Abyss sends at once and copies the link (static/how.js), so sharing from here is
pick -> Share only -> Encrypted direct -> the link is copied.
Functions: none (two strings). Variables: JS, CSS.
"""

JS = r"""
  // ---- portal_v2_share.py (2026-12-21): Save / Save + share / Share only; sharing itself is Abyss's job --------
  const ABYSS = main.dataset.abyss || '';
  const HOWS = [['direct', 'Encrypted direct, not saved', 'They download it once, within 1 hour. Never stored: memory only.'],
                ['view', 'Disappearing view', 'They can only look, no download. One view, or a few.'],
                ['album', 'Album', 'Add it to one of your Abyss albums.']];
  let shareAfter = null;                                    // the files of a "Save + share", until filing ends
  const big = (cls, title, small, onclick) => el('button', {type: 'button', class: cls, onclick},
    el('span', {class: 'howt', text: title}), el('small', {text: small}));
  function toAbyss(files, how) {
    const w = window.open(ABYSS + '/new?from=novashare&how=' + how + (how === 'direct' ? '&auto=1' : ''), 'abyss');
    if (!w) { announce('The Abyss window was blocked. Allow pop-ups for this site, then try again.'); return; }
    let handed = false;
    const onMsg = async (e) => {
      if (e.origin !== ABYSS || e.source !== w || !e.data || typeof e.data !== 'object') return;
      if (e.data.type === 'abyss-ready' && !handed) {
        handed = true;
        const out = [];
        for (const f of files) out.push({name: f.name, type: f.type || 'application/octet-stream', buffer: await f.arrayBuffer()});
        w.postMessage({type: 'abyss-files', files: out}, ABYSS, out.map((f) => f.buffer));
      } else if (e.data.type === 'abyss-received') {
        removeEventListener('message', onMsg);
        announce(e.data.count ? 'Handed to Abyss. The link is made in its window.' : 'Abyss could not take these files.');
      }
    };
    addEventListener('message', onMsg);
  }
  const howButtons = (files) => el('div', {class: 'hows'},
    ...HOWS.map(([h, t, s], i) => big(i ? 'how' : 'primary how', t, s, () => toAbyss(files, h))));
  function howPick(files, back) {
    show(el('h2', {class: 'mid', text: 'How should it be shared?'}), howButtons(files),
         el('button', {type: 'button', class: 'quiet', text: 'Back', onclick: back}));
    announce('How should it be shared?'); stage.querySelector('button').focus();
  }
  const chosenSave = chosen;
  chosen = (files) => {                                     // Jason only: what to do with what he picked
    if (!ABYSS) return chosenSave(files);
    const again = () => chosen(files);
    show(el('h2', {class: 'mid', text: files.length === 1 ? files[0].name : files.length + ' files'}),
         el('div', {class: 'hows'},
           big('primary how', 'Save', 'File it in your library.', () => chosenSave(files)),
           big('how', 'Save + share', 'File it, then make a link.', () => { shareAfter = files; chosenSave(files); }),
           big('how', 'Share only', 'Not saved in your library. Pick how next.', () => howPick(files, again))),
         el('button', {type: 'button', class: 'quiet', text: 'Cancel', onclick: () => drop()}));
    announce('Save, or share?'); stage.querySelector('button').focus();
  };
  const finishSave = finish;
  finish = (pairs, plain, src) => {                         // after saving: ask to share (Save + share: open it)
    finishSave(pairs, plain, src);
    const files = (src && src.files) || [];
    if (!ABYSS || !files.length || (!pairs.length && Atomic.bad(plain))) { shareAfter = null; return; }
    const now = shareAfter === files; shareAfter = null;
    const box = el('div', {class: 'share', role: 'group', 'aria-labelledby': 'shl'},
      el('h3', {id: 'shl', text: now ? 'Now share it' : 'Share it with a link?'}), howButtons(files));
    const again = [...stage.querySelectorAll('button')].pop();   // keep "Send something else" last
    stage.insertBefore(box, again);
    if (now) box.querySelector('button').focus();
  };
"""

CSS = """
/* portal_v2_share.py (2026-12-21): Save / Save + share / Share only and the three ways to share. */
.hows{display:grid;gap:10px}
button.how{display:block;width:100%;text-align:left;padding:14px 16px;min-height:64px}
button.how .howt{display:block;font-size:1.02rem}
button.how small{display:block;font-weight:400;font-size:.875rem;opacity:.85;margin-top:2px}
"""
