// ---------- the requests (keyring2: they arrive in this page's #fragment, the answer leaves in Abyss's #kr=)
// Only these Abyss paths may be returned to, on ABYSS (the configured origin) only; anything else stops here.
const RET_RE = /^\/(album\/[A-Za-z0-9_-]{0,64}|shares)$/;
const REQ_RE = /^[A-Za-z0-9_-]{22}$/;
const P256 = { name: 'ECDH', namedCurve: 'P-256' };
const Q = new URLSearchParams(location.search);
const RET = Q.get('return') || '', REQ = Q.get('req') || '';
const FRAG = location.hash.slice(1);
history.replaceState(null, '', '/keyring');                       // the request leaves the address bar at once
let REQUEST = null, INBOX = null;
async function hkdfKey(bits, info, use) {
  const k = await crypto.subtle.importKey('raw', bits, 'HKDF', false, ['deriveKey']);
  return crypto.subtle.deriveKey({ name: 'HKDF', hash: 'SHA-256', salt: new Uint8Array(32), info: enc.encode(info) }, k, { name: 'AES-GCM', length: 256 }, false, use);
}
async function kvPut(k, v) {
  const db = await idb();
  return new Promise((res, rej) => { const tx = db.transaction('kv', 'readwrite'); tx.objectStore('kv').put(v, k);
    tx.oncomplete = () => { db.close(); res(); }; tx.onerror = () => { db.close(); rej(tx.error); }; });
}
async function inbox() {          // this device's inbox ECDH key: private half non-extractable, never leaves IndexedDB
  let ib = await kvGet('keyring-inbox');
  if (!ib || !ib.priv || !ib.pub) {
    const kp = await crypto.subtle.generateKey(P256, false, ['deriveBits']);
    ib = { priv: kp.privateKey, pub: new Uint8Array(await crypto.subtle.exportKey('raw', kp.publicKey)) };
    await kvPut('keyring-inbox', ib);
  }
  return ib;
}
// The answer, encrypted to Abyss's one-time key (REQUEST.pub): fresh ECDH P-256, HKDF, AES-GCM, AAD = the context.
async function answer(obj) {
  const apub = await crypto.subtle.importKey('raw', b64u.dec(REQUEST.pub), P256, false, []);
  const e = await crypto.subtle.generateKey(P256, false, ['deriveBits']);
  const epub = new Uint8Array(await crypto.subtle.exportKey('raw', e.publicKey));
  const ss = new Uint8Array(await crypto.subtle.deriveBits({ name: 'ECDH', public: apub }, e.privateKey, 256));
  const info = 'abyss-keyring/reply/v1|' + REQ;
  const k = await hkdfKey(ss, info, ['encrypt']); ss.fill(0);
  if (INBOX) obj.inbox = b64u.enc(INBOX.pub);
  if (S.local) obj.device = { id: S.local.device_id, label: S.local.label };
  const iv = rand(12), pt = enc.encode(JSON.stringify(obj));
  const ct = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv, additionalData: enc.encode(info) }, k, pt));
  pt.fill(0);
  const env = b64u.enc(enc.encode(JSON.stringify({ v: 1, req: REQ, e: b64u.enc(epub), ct: b64u.enc(cat(iv, ct)) })));
  location.replace(ABYSS + RET + '#kr=' + env);
}
async function openKenc(s, id) {
  const [ivs, cts] = String(s || '').split('.');
  const apub = await crypto.subtle.importKey('raw', b64u.dec(REQUEST.pub), P256, false, []);
  const ss = new Uint8Array(await crypto.subtle.deriveBits({ name: 'ECDH', public: apub }, INBOX.priv, 256));
  const info = 'abyss-keyring/key/v1|' + REQ + '|' + id;
  const k = await hkdfKey(ss, info, ['decrypt']); ss.fill(0);
  return new Uint8Array(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: b64u.dec(ivs), additionalData: enc.encode(info) }, k, b64u.dec(cts)));
}
async function doWrap(req) {
  if (!ID_RE.test(String(req.id))) throw new Error('bad request');
  const key = await openKenc(req.kenc, req.id);
  try {
    if (key.length !== 32) throw new Error('bad request');
    const wraps = [];
    for (const d of S.trusted) { const w = await wrapFor(key, req.id, d); w.sender_id = S.local.device_id; wraps.push(w); }
    return { ok: true, op: 'wrap', id: req.id, wraps };
  } finally { key.fill(0); }
}
async function doUnwrap(req) {
  if (!Array.isArray(req.jobs) || req.jobs.length > 200) throw new Error('bad request');
  const keys = [];
  for (const j of req.jobs) {
    let key = null;
    try {
      if (!ID_RE.test(String(j.id)) || !Array.isArray(j.wraps)) throw new Error('bad job');
      const w = j.wraps.find((x) => x && x.device_id === S.local.device_id);
      if (w) key = await unwrapOne(j.id, w);
    } catch { key = null; }
    keys.push({ id: String(j.id), key: key ? b64u.enc(key) : null });
    if (key) key.fill(0);
  }
  return { ok: true, op: 'unwrap', keys };
}
function ask(req) {
  const n = req.op === 'wrap' ? S.trusted.length : req.jobs.length;
  $('askText').textContent = req.op === 'wrap'
    ? 'Abyss asks to lock a key to your ' + n + (n === 1 ? ' device.' : ' devices.')
    : 'Abyss asks to open ' + n + (n === 1 ? ' album or item' : ' albums or items') + ' with this device.';
  $('ask').hidden = false;
  $('allow').onclick = async () => {
    if (S.busy) return; S.busy = true; $('allow').disabled = true; $('deny').disabled = true; sayStatus('Working...');
    let out;
    try { out = req.op === 'wrap' ? await doWrap(req) : await doUnwrap(req); }
    catch (e) { out = { ok: false, why: 'The keyring could not do that: ' + (e.message || e) }; }
    sayStatus('Done. Going back to Abyss...');
    await answer(out);
  };
  $('deny').onclick = async () => { if (S.busy) return; S.busy = true; await answer({ ok: false, why: 'Not allowed on the keyring.' }); };
}
function back() {               // a way back when the request itself is unusable (no answer can be made)
  if (!ABYSS || !RET_RE.test(RET)) return;
  const a = Object.assign(document.createElement('a'), { href: ABYSS + RET, textContent: 'Back to Abyss' });
  $('alerts').append(a);
}

async function main() {
  if (!ABYSS || !RET_RE.test(RET) || !REQ_RE.test(REQ) || !FRAG) { sayStatus('Open this from an Abyss album or shares page.'); back(); return; }
  try {
    REQUEST = JSON.parse(new TextDecoder().decode(b64u.dec(FRAG)));
    if (!REQUEST || REQUEST.v !== 1 || REQUEST.req !== REQ || !/^[A-Za-z0-9_-]{87}$/.test(String(REQUEST.pub))
        || !['wrap', 'unwrap'].includes(REQUEST.op)) throw new Error('bad');
  } catch { REQUEST = null; sayStatus('That request from Abyss was unreadable. Go back and try again.'); back(); return; }
  try {
    if (!globalThis.NovashareMLKEM) throw new Error('The ML-KEM code did not load.');
    S.local = (await kvGet('device')) || null;
    if (!S.local || !S.local.x) throw new Error('This browser is not one of your Novashare devices yet. Set it up on the Devices page first.');
    INBOX = await inbox();
    const mine = await api('/devices/api/mine');
    S.me = mine.person;
    const row = mine.devices.find((d) => d.id === S.local.device_id);
    if (!row || row.revoked != null) throw new Error('This device was removed. Set it up again on the Devices page.');
    const pins = ((await kvGet('pins:' + S.me)) || { persons: {} }).persons[S.me] || { devices: {} };
    S.trusted = []; S.trustedAll = new Map();
    for (const d of mine.devices) {
      const x = b64u.dec(d.x25519_pub), m = b64u.dec(d.mlkem_pub);
      const fp = await deviceFp(S.me, d.id, x, m);
      const ok = fp === d.fingerprint && (d.id === S.local.device_id || pins.devices[d.id] === fp);
      if (!ok) { $('skipped').append(Object.assign(document.createElement('li'), { textContent: 'Skipped ' + (d.label || d.id.slice(0, 6)) + ': open Devices and check its key first.' })); continue; }
      S.trustedAll.set(d.id, { id: d.id, fp, x, m });                 // senders: revoked devices still open old wraps
      if (d.revoked == null) S.trusted.push({ id: d.id, fp, x, m });
    }
    sayStatus('This device: ' + S.local.label + '. ' + S.trusted.length + (S.trusted.length === 1 ? ' device' : ' devices') + ' can hold keys.');
    // A key to wrap that Abyss could not encrypt to this inbox (first time here, or the inbox is new): answer with
    // the inbox's public half at once (nothing secret), and Abyss resends it encrypted.
    if (REQUEST.op === 'wrap') {
      let fine = false;
      if (REQUEST.kenc) { try { (await openKenc(REQUEST.kenc, REQUEST.id)).fill(0); fine = true; } catch { fine = false; } }
      if (!fine) { sayStatus('Setting up this device for Abyss...'); await answer({ ok: false, code: 'inbox', why: 'Try again.' }); return; }
    }
    if (REQUEST.op === 'unwrap' && !Array.isArray(REQUEST.jobs)) throw new Error('bad request');
    ask(REQUEST);
  } catch (e) {
    sayStatus(e.message || String(e));
    try { await answer({ ok: false, why: e.message || String(e) }); } catch { back(); }
  }
}
main();
