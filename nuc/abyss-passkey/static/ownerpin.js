// ownerpin.js - Abyss OWNER PIN + this browser's own key store, for /album/ and /shares. 2026-11-24.
// Replaces the Novashare keyring popup (no window.opener on Android: Jason could not make or unlock anything).
// Formats and limits: ownerpin.py's docstring. In short:
//   * No PIN (the default, optional): a record key K is kept on the browser that made or opened it, wrapped by a
//     NON-extractable AES-GCM key in this origin's IndexedDB "abyss-local" (never sent anywhere); other devices use
//     the recovery code.
//   * PIN set: v = PBKDF2(PIN, salt_v, 600k) goes to the server, which answers S only when v is right (5 wrong in
//     15 min = locked + an alert). KEK = HKDF(PBKDF2(PIN, salt_k, 600k) || S, per-wrap salt, id); pwrap =
//     AES-GCM(KEK, K). After a right PIN, THIS browser remembers S + the stretched PIN like its own keys (sealed
//     by the same non-extractable key in "abyss-local"), so its new albums get PIN unlock without asking again;
//     a PIN change elsewhere (new salt) or "Remove the PIN" drops that memory. Other browsers must type the PIN.
// UI: a gentle, skippable "Set a PIN to open these on your other devices" card and an unlock row, built here with
// createElement/textContent only (strict CSP), so the pages only add this script.
// OUTCOME: test_ownerpin_pw.py (phone-size Chrome: no-PIN path and PIN path end to end).
// 2026-12-05 (autopilot): optional passkey unlock added beside the PIN (section "passkey unlock" below;
// P2-SEC-abyss-passkey-re-check-step-up). The PIN path is unchanged.
"use strict";
(() => {
  const enc = new TextEncoder();
  const ITER = 600000;
  const b64u = u => { let s = ""; u = new Uint8Array(u); for (let i = 0; i < u.length; i++) s += String.fromCharCode(u[i]);
    return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); };
  const unb64u = s => { s = String(s).replace(/-/g, "+").replace(/_/g, "/"); while (s.length % 4) s += "=";
    const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u; };
  const hex = b => Array.from(new Uint8Array(b), x => x.toString(16).padStart(2, "0")).join("");
  const rand = n => crypto.getRandomValues(new Uint8Array(n));
  const PIN_RE = /^[0-9]{6,8}$/;
  // S and the stretched PIN: memory only. saltK = the salt_k they belong to (P2-SEC-abyss-owner-pin-pin-change-must,
  // 2026-12-04): when the server's salt_k differs, the PIN was changed elsewhere, so S + pk are stale and dropped.
  const M = {state: null, s: null, pk: null, saltK: null};
  const ls = {get(k) { try { return localStorage.getItem(k) || ""; } catch (e) { return ""; } },
              set(k, v) { try { v ? localStorage.setItem(k, v) : localStorage.removeItem(k); } catch (e) {} }};

  async function api(path, json) {
    const o = {method: json ? "POST" : "GET", cache: "no-store", headers: {}};
    if (json) { o.headers["Content-Type"] = "application/json"; o.body = JSON.stringify(json); }
    const r = await fetch(path, o);
    let j = {}; try { j = await r.json(); } catch (e) {}
    if (!r.ok) { const e = new Error(j.error || ("The server answered " + r.status + ".")); e.status = r.status; throw e; }
    return j;
  }
  async function stretch(pin, salt) {
    const b = await crypto.subtle.importKey("raw", enc.encode(pin), "PBKDF2", false, ["deriveBits"]);
    return new Uint8Array(await crypto.subtle.deriveBits({name: "PBKDF2", hash: "SHA-256", salt, iterations: ITER}, b, 256));
  }
  const sha = async u => hex(await crypto.subtle.digest("SHA-256", u));
  async function kek(pk, s, salt, id, use) {
    const ikm = new Uint8Array(64); ikm.set(pk); ikm.set(s, 32);
    const b = await crypto.subtle.importKey("raw", ikm, "HKDF", false, ["deriveKey"]); ikm.fill(0);
    return crypto.subtle.deriveKey({name: "HKDF", hash: "SHA-256", salt, info: enc.encode("abyss-owner-pin/kek/v1|abyss-album/" + id)},
      b, {name: "AES-GCM", length: 256}, false, use);
  }
  const AAD = id => enc.encode("abyss-owner-pin/wrap/v1|abyss-album/" + id);
  async function wrapWith(pk, s, id, key) {
    const salt = rand(16), iv = rand(12), k = await kek(pk, s, salt, id, ["encrypt"]);
    const ct = new Uint8Array(await crypto.subtle.encrypt({name: "AES-GCM", iv, additionalData: AAD(id)}, k, key));
    const box = new Uint8Array(12 + ct.length); box.set(iv); box.set(ct, 12);
    return {salt: b64u(salt), box: b64u(box)};
  }
  async function openWith(pk, s, id, w) {
    const box = unb64u(w.box), k = await kek(pk, s, unb64u(w.salt), id, ["decrypt"]);
    return new Uint8Array(await crypto.subtle.decrypt({name: "AES-GCM", iv: box.slice(0, 12), additionalData: AAD(id)}, k, box.slice(12)));
  }

  // ---------- this browser's own keys (no PIN needed): IndexedDB "abyss-local", the wrapping key non-extractable
  function db() {
    return new Promise((res, rej) => { const r = indexedDB.open("abyss-local", 1);
      r.onupgradeneeded = () => r.result.createObjectStore("kv"); r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error); });
  }
  async function kv(mode, fn) {
    const d = await db();
    return new Promise((res, rej) => { const t = d.transaction("kv", mode); let out; fn(t.objectStore("kv"), v => { out = v; });
      t.oncomplete = () => { d.close(); res(out); }; t.onerror = () => { d.close(); rej(t.error); }; });
  }
  const kvGet = k => kv("readonly", (s, out) => { const r = s.get(k); r.onsuccess = () => out(r.result); });
  const kvPut = (k, v) => kv("readwrite", s => s.put(v, k));
  async function wrapper() {
    let w = await kvGet("wrapper");
    if (!w) { w = await crypto.subtle.generateKey({name: "AES-GCM", length: 256}, false, ["encrypt", "decrypt"]); await kvPut("wrapper", w); }
    return w;
  }
  const local = {
    async save(id, key) {
      try { const iv = rand(12), w = await wrapper();
        const ct = new Uint8Array(await crypto.subtle.encrypt({name: "AES-GCM", iv, additionalData: AAD(id)}, w, key));
        await kvPut("k:" + id, {iv, ct}); } catch (e) {}
    },
    async load(id) {
      try { const r = await kvGet("k:" + id); if (!r) return null;
        return new Uint8Array(await crypto.subtle.decrypt({name: "AES-GCM", iv: r.iv, additionalData: AAD(id)}, await wrapper(), r.ct)); }
      catch (e) { return null; }
    },
    async drop(id) { try { await kv("readwrite", s => s.delete("k:" + id)); } catch (e) {} },
  };

  // ---------- the PIN
  const CACHE_AAD = enc.encode("abyss-owner-pin/cache/v1");
  async function remember() {
    try { const iv = rand(12), w = await wrapper(), body = new Uint8Array(64); body.set(M.pk); body.set(M.s, 32);
      const ct = new Uint8Array(await crypto.subtle.encrypt({name: "AES-GCM", iv, additionalData: CACHE_AAD}, w, body)); body.fill(0);
      await kvPut("pin", {salt_k: M.state.salt_k, iv, ct}); } catch (e) {}
  }
  async function recall(st) {
    try { const r = await kvGet("pin");
      if (!r || !st.set || r.salt_k !== st.salt_k) { if (r) await kv("readwrite", s => s.delete("pin")); return; }
      const body = new Uint8Array(await crypto.subtle.decrypt({name: "AES-GCM", iv: r.iv, additionalData: CACHE_AAD}, await wrapper(), r.ct));
      M.pk = body.slice(0, 32); M.s = body.slice(32); M.saltK = r.salt_k; body.fill(0); } catch (e) {}
  }
  async function state(fresh) {
    if (!M.state || fresh) {
      M.state = await api("/api/owner-pin");
      // 2026-12-04: a tab left open across a PIN change (or Remove) on another device used to keep the old S + pk
      // and wrap new albums under the OLD PIN. Drop them when the server's salt_k is not the one they came with;
      // recall() then loads this browser's saved copy only if it matches the new salt_k (else deletes it).
      if (M.s && (!M.state.set || M.state.salt_k !== M.saltK)) { M.s = M.pk = M.saltK = null; }
      if (!M.s) await recall(M.state);
    }
    if (!M.state.set) { M.s = M.pk = null; }
    return M.state;
  }
  async function unlock(pin) {
    if (!PIN_RE.test(pin)) throw new Error("A PIN is 6 to 8 digits.");
    const st = await state(true);
    if (!st.set) throw new Error("No PIN is set yet.");
    const v = await stretch(pin, unb64u(st.salt_v));
    const j = await api("/api/owner-pin/unlock", {v: hex(v)}); v.fill(0);
    M.pk = await stretch(pin, unb64u(st.salt_k)); M.s = unb64u(j.s); M.saltK = st.salt_k;
    await remember();
  }
  async function newSalts(pin) {
    const salt_v = rand(16), salt_k = rand(16);
    const v = await stretch(pin, salt_v), verifier = await sha(v); v.fill(0);
    return {salt_v: b64u(salt_v), salt_k: b64u(salt_k), verifier};
  }
  // Every album + managed item of Jason's (both lists), with the key from `mem` (Map id -> key) or this browser.
  async function records() {
    const [a, m] = await Promise.all([api("/api/album/list"), api("/api/managed/list")]);
    return a.albums.concat(m.items);
  }
  async function keyFor(r, mem) {
    if (mem && mem.has(r.id)) return mem.get(r.id);
    const k = await local.load(r.id);
    if (k) return k;
    if (r.pwrap && M.s) { try { return await openWith(M.pk, M.s, r.id, r.pwrap); } catch (e) {} }
    return null;
  }
  // Give every record this page or browser can open a PIN wrap (the migration). Returns how many were added.
  async function migrate(mem) {
    if (!M.s) return 0;
    let n = 0;
    for (const r of await records()) {
      if (r.pwrap) continue;
      const k = await keyFor(r, mem); if (!k) continue;
      try { await api("/api/owner-pin/wrap/" + r.id, {pwrap: await wrapWith(M.pk, M.s, r.id, k)}); r.pwrap = true; n++; } catch (e) {}
    }
    return n;
  }
  async function setPin(pin, mem) {
    if (!PIN_RE.test(pin)) throw new Error("A PIN is 6 to 8 digits.");
    await api("/api/owner-pin/set", await newSalts(pin));
    await unlock(pin);
    return migrate(mem);
  }
  async function changePin(oldPin, pin, mem) {
    if (!PIN_RE.test(pin)) throw new Error("A new PIN is 6 to 8 digits.");
    await unlock(oldPin);
    // 2026-12-04: a fresh S too (s2), so the old PIN + old S open nothing made after the change.
    const st = await newSalts(pin), pk = await stretch(pin, unb64u(st.salt_k)), s2 = rand(32), pwraps = {};
    for (const r of await records()) {
      if (!r.pwrap) continue;
      const k = await keyFor(r, mem);
      if (!k) throw new Error("A PIN album didn't open. Nothing changed.");
      pwraps[r.id] = await wrapWith(pk, s2, r.id, k);
    }
    const st0 = await state(true);
    const v = await stretch(oldPin, unb64u(st0.salt_v));
    await api("/api/owner-pin/change", Object.assign({v: hex(v), pwraps, s: b64u(s2)}, st)); v.fill(0);
    M.pk = pk; M.s = s2; M.saltK = st.salt_k; await state(true); await remember();
    return Object.keys(pwraps).length;
  }
  // T1024 (2026-11-26): Remove needs the current PIN (sent as v, never the PIN); wrong tries count to the lockout.
  async function forget(pin) {
    if (!PIN_RE.test(pin)) throw new Error("Type your current PIN to remove it.");
    const st = await state(true);
    const v = await stretch(pin, unb64u(st.salt_v));
    await api("/api/owner-pin/forget", {v: hex(v)}); v.fill(0); M.s = M.pk = M.saltK = null;
    try { await kv("readwrite", s => s.delete("pin")); } catch (e) {} await state(true); }
  // 2026-12-04: wrap() asks the server first (state(true)) and wraps nothing when that fails; it used the cached
  // state, so a stale tab wrapped new albums under the old PIN. No wrap = the album still opens on this browser
  // and with its recovery code, and gets a PIN wrap after the next unlock (migrate).
  async function wrap(id, key) { try { await state(true); } catch (e) { return null; }
    return M.s ? wrapWith(M.pk, M.s, id, key) : null; }
  async function open(id, w) { if (!w) return null; try { await state(); } catch (e) {}
    if (!M.s) return null; try { return await openWith(M.pk, M.s, id, w); } catch (e) { return null; } }

  // ---------- passkey unlock (P2-SEC-abyss-passkey-re-check-step-up, build step 3, 2026-12-05 autopilot)
  // Server side + formats: ownerpasskey.py docstring. A passkey tap replaces TYPING the PIN: the passkey's PRF
  // output (32 bytes, NEVER sent) -> HKDF(info "abyss-owner-pin/passkey/v1|<cred_id>") -> AES-GCM key that seals Pk
  // (the stretched PIN). The server keeps that pkwrap and hands {s, pkwrap} back only after a verified assertion,
  // so Pk || S opens every pwrap exactly as a typed PIN would. Browsers whose passkey gives no PRF keep the PIN.
  // SECURITY: PublicKeyCredential.toJSON() copies clientExtensionResults, which holds prf.results.first: sending
  // that would hand the server the very secret that keeps Pk off its disk. credJSON() builds the JSON by hand
  // with clientExtensionResults {} on purpose; do not "simplify" it to toJSON().
  const PK_HIDE = "abyss-passkey-noprf";       // set when this browser's passkey gave no PRF: hide the button here
  const pkAAD = id => enc.encode("abyss-owner-pin/pkwrap/v1|" + id);
  async function pkKey(prf, salt, id, use) {
    const b = await crypto.subtle.importKey("raw", prf, "HKDF", false, ["deriveKey"]);
    return crypto.subtle.deriveKey({name: "HKDF", hash: "SHA-256", salt, info: enc.encode("abyss-owner-pin/passkey/v1|" + id)},
      b, {name: "AES-GCM", length: 256}, false, use);
  }
  const pkSupported = () => !!(globalThis.PublicKeyCredential && navigator.credentials && window.isSecureContext);
  // Server options (py_webauthn options_to_json: base64url strings) -> the ArrayBuffer shape credentials.* wants.
  function pkOpts(o, prfSalt) {
    const p = Object.assign({}, o);
    p.challenge = unb64u(o.challenge);
    if (o.user) p.user = Object.assign({}, o.user, {id: unb64u(o.user.id)});
    for (const k of ["excludeCredentials", "allowCredentials"])
      if (o[k]) p[k] = o[k].map(c => Object.assign({}, c, {id: unb64u(c.id)}));
    p.extensions = {prf: {eval: {first: unb64u(prfSalt)}}};
    return p;
  }
  function credJSON(c) {
    const r = c.response, out = {id: c.id, rawId: b64u(c.rawId), type: c.type, clientExtensionResults: {},
      authenticatorAttachment: c.authenticatorAttachment || undefined, response: {clientDataJSON: b64u(r.clientDataJSON)}};
    if (r.attestationObject) {
      out.response.attestationObject = b64u(r.attestationObject);
      if (r.getTransports) out.response.transports = r.getTransports();
    } else {
      out.response.authenticatorData = b64u(r.authenticatorData);
      out.response.signature = b64u(r.signature);
      if (r.userHandle) out.response.userHandle = b64u(r.userHandle);
    }
    return out;
  }
  const prfOf = c => { const x = (c.getClientExtensionResults() || {}).prf; return x && x.results && x.results.first
    ? new Uint8Array(x.results.first) : null; };
  // Add a passkey to this account. Needs the current PIN (the server's step-up for enrolling; ownerpasskey.py
  // RULES). The PRF output is not always returned at create time (spec allows enabled:true with no results), so
  // a second, local-only get() on the new credential fetches it; its challenge is random and never sent, because
  // only the PRF output is wanted from it. No PRF either way -> nothing is registered, the PIN stays the way in.
  async function addPasskey(pin, label) {
    if (!pkSupported()) throw new Error("This browser has no passkeys.");
    await unlock(pin);                                       // checks the PIN and gives M.pk
    const st = M.state;
    const o = await api("/api/owner-pin/passkey/options", {purpose: "register"});
    const c = await navigator.credentials.create({publicKey: pkOpts(o.publicKey, o.prf_salt)});
    if (!c) throw new Error("No passkey was made.");
    let prf = prfOf(c);
    if (!prf) {
      const ext = (c.getClientExtensionResults() || {}).prf;
      if (ext && ext.enabled === false) { ls.set(PK_HIDE, "1"); throw new Error("This passkey can't unlock Abyss. Keep using the PIN."); }
      const g = await navigator.credentials.get({publicKey: {challenge: rand(32), rpId: o.publicKey.rp && o.publicKey.rp.id,
        allowCredentials: [{type: "public-key", id: c.rawId}], userVerification: "required",
        extensions: {prf: {eval: {first: unb64u(o.prf_salt)}}}}});
      prf = g && prfOf(g);
    }
    if (!prf) { ls.set(PK_HIDE, "1"); throw new Error("This passkey can't unlock Abyss. Keep using the PIN."); }
    const salt = rand(16), iv = rand(12), k = await pkKey(prf, salt, c.id, ["encrypt"]); prf.fill(0);
    const ct = new Uint8Array(await crypto.subtle.encrypt({name: "AES-GCM", iv, additionalData: pkAAD(c.id)}, k, M.pk));
    const box = new Uint8Array(12 + ct.length); box.set(iv); box.set(ct, 12);
    const v = await stretch(pin, unb64u(st.salt_v));
    await api("/api/owner-pin/passkey/register", {v: hex(v), credential: credJSON(c),
      pkwrap: {salt: b64u(salt), box: b64u(box)}, label: String(label || "passkey").slice(0, 40)}); v.fill(0);
    ls.set(PK_HIDE, "");
    await state(true);
  }
  // Unlock with a passkey tap: same end state as unlock(pin) (M.pk, M.s, remembered on this browser).
  async function unlockPasskey() {
    if (!pkSupported()) throw new Error("This browser has no passkeys.");
    const o = await api("/api/owner-pin/passkey/options", {purpose: "unlock"});
    const c = await navigator.credentials.get({publicKey: pkOpts(o.publicKey, o.prf_salt)});
    if (!c) throw new Error("No passkey was picked.");
    const prf = prfOf(c);
    if (!prf) { ls.set(PK_HIDE, "1"); throw new Error("This browser's passkey can't unlock Abyss. Use the PIN."); }
    const j = await api("/api/owner-pin/passkey/unlock", {credential: credJSON(c)});
    const box = unb64u(j.pkwrap.box), k = await pkKey(prf, unb64u(j.pkwrap.salt), c.id, ["decrypt"]); prf.fill(0);
    let pk;
    try { pk = new Uint8Array(await crypto.subtle.decrypt({name: "AES-GCM", iv: box.slice(0, 12), additionalData: pkAAD(c.id)}, k, box.slice(12))); }
    catch (e) { throw new Error("The passkey answered, but its key did not open. Use the PIN."); }
    M.pk = pk; M.s = unb64u(j.s); M.saltK = j.salt_k;
    await state(true); await remember();
  }
  async function removePasskey(pin, id) {
    if (!PIN_RE.test(pin)) throw new Error("Type your current PIN to remove a passkey.");
    const st = await state(true);
    const v = await stretch(pin, unb64u(st.salt_v));
    await api("/api/owner-pin/passkey/remove", {v: hex(v), id}); v.fill(0);
    await state(true);
  }
  // The passkey button shows only when a passkey exists, this browser has WebAuthn, and its passkey has not
  // already answered "no PRF" here (PK_HIDE). PRF itself is only known after a tap, hence the remembered flag.
  const pkOffer = st => !!(st && st.set && (st.passkeys || []).length && pkSupported() && !ls.get(PK_HIDE));

  // ---------- UI (createElement/textContent only)
  function el(tag, props, ...kids) { const e = Object.assign(document.createElement(tag), props || {}); e.append(...kids); return e; }
  function pinInput(id, label, auto) {
    return [el("label", {htmlFor: id, textContent: label}),
            el("input", {id, type: "password", inputMode: "numeric", maxLength: 8, autocomplete: auto || "off", pattern: "[0-9]*"})];
  }
  // An unlock row: [PIN][Unlock] + a message. onKeys() runs after S is known (the page opens its pwraps).
  function unlockRow(idp, onKeys) {
    const inp = el("input", {id: idp + "In", type: "password", inputMode: "numeric", maxLength: 8, autocomplete: "off",
                             placeholder: "Owner PIN", pattern: "[0-9]*"});
    inp.setAttribute("aria-label", "Owner PIN");
    const go = el("button", {id: idp + "Go", type: "button", className: "copy", textContent: "Unlock"});
    const msg = el("p", {id: idp + "Msg", className: "msg"}); msg.setAttribute("aria-live", "polite");
    // 2026-12-05: passkey button, hidden until state() says a passkey exists (pkOffer); the PIN box always stays.
    const pk = el("button", {id: idp + "Pk", type: "button", className: "go small hidden", textContent: "Unlock with passkey"});
    const box = el("div", {id: idp, className: "hidden"}, el("div", {className: "link"}, inp, go), pk, msg);
    const run = async () => {
      go.disabled = true; msg.classList.remove("err"); msg.textContent = "Checking the PIN (a second)...";
      try { await unlock(inp.value.trim()); inp.value = ""; msg.textContent = ""; await onKeys(); }
      catch (e) { msg.textContent = e.message; msg.classList.add("err"); }
      go.disabled = false;
    };
    pk.onclick = async () => {
      pk.disabled = true; msg.classList.remove("err"); msg.textContent = "Waiting for your passkey...";
      try { await unlockPasskey(); msg.textContent = ""; await onKeys(); }
      catch (e) {
        // NotAllowedError = the person closed the passkey sheet; say it plainly, no error colour.
        msg.textContent = e && e.name === "NotAllowedError" ? "Passkey cancelled. Use the PIN or try again." : e.message;
        msg.classList.toggle("err", !(e && e.name === "NotAllowedError"));
        if (!pkOffer(M.state)) pk.classList.add("hidden");
      }
      pk.disabled = false;
    };
    go.onclick = run; inp.onkeydown = e => { if (e.key === "Enter") run(); };
    state().then(st => pk.classList.toggle("hidden", !pkOffer(st))).catch(() => {});
    return box;
  }
  // The PIN row (T1027, 2026-11-26): a closed <details> whose summary is the ONLY PIN button on the page; set
  // (skippable), change and remove live inside it. Was an open div card mounted under the lockbar plus a separate
  // "Owner PIN" button, so an empty page spent its first 1.5 phone screens on PIN setup (review F1).
  // mem() gives the page's open keys; done() redraws the page.
  function card(noun, mem, done) {
    const title = el("summary", {textContent: "PIN for your other devices (optional)"});
    const text = el("p", {className: "dim"});
    const [oldL, oldI] = pinInput("pinOld", "Current PIN");
    const [n1L, n1I] = pinInput("pinNew", "New PIN (6 to 8 digits)", "new-password");
    const [n2L, n2I] = pinInput("pinNew2", "The same PIN again", "new-password");
    const save = el("button", {id: "pinSave", type: "button", className: "go small", textContent: "Set PIN"});
    const skip = el("button", {id: "pinSkip", type: "button", className: "ghost", textContent: "Not now"});
    const drop = el("button", {id: "pinForget", type: "button", className: "ghost", textContent: "Remove the PIN"});
    const msg = el("p", {id: "pinMsg", className: "msg"}); msg.setAttribute("aria-live", "polite");
    const honest = el("p", {className: "dim", textContent: "5 wrong PINs lock it for 15 minutes and email you. Someone who "
      + "stole the server's disk could still guess a short PIN offline, so 8 digits is safer. The recovery codes keep working."});
    // Passkeys (2026-12-05): add / remove both use the Current PIN box above (the server needs v for each).
    const pkHead = el("p", {className: "dim", textContent: "Passkeys: tap instead of typing the PIN on browsers that support it."});
    const pkList = el("ul", {id: "pkList", className: "dim"});
    const pkAdd = el("button", {id: "pkAdd", type: "button", className: "ghost", textContent: "Add a passkey on this device"});
    const pkBox = el("div", {id: "pkBox", className: "hidden"}, pkHead, pkList, el("div", {className: "actions"}, pkAdd));
    const box = el("details", {id: "pinCard", className: "card"}, title, text, oldL, oldI, n1L, n1I, n2L, n2I,
      el("div", {className: "actions"}, skip, drop, save), pkBox, msg, honest);
    const say = (t, bad) => { msg.textContent = t || ""; msg.classList.toggle("err", !!bad); };
    const needPin = what => { say("Type your current PIN above, then " + what + ".", true); oldI.focus(); };
    pkAdd.onclick = async () => {
      const cur = oldI.value.trim();
      if (!PIN_RE.test(cur)) return needPin("Add a passkey");
      pkAdd.disabled = true; say("Follow your device's passkey prompt...");
      try { await addPasskey(cur, "Added " + new Date().toLocaleDateString()); oldI.value = ""; await draw();
        say("Passkey added. Next time, tap Unlock with passkey."); }
      catch (e) { say(e && e.name === "NotAllowedError" ? "Passkey cancelled." : e.message, !(e && e.name === "NotAllowedError")); }
      pkAdd.disabled = false;
    };
    async function draw() {
      const st = await state();
      for (const x of [oldL, oldI, drop]) x.classList.toggle("hidden", !st.set);
      pkBox.classList.toggle("hidden", !st.set || !pkSupported());
      pkList.replaceChildren(...(st.passkeys || []).map(p => {
        const rm = el("button", {type: "button", className: "ghost", textContent: "Remove"});
        rm.onclick = async () => {
          const cur = oldI.value.trim();
          if (!PIN_RE.test(cur)) return needPin("Remove");
          try { await removePasskey(cur, p.id); oldI.value = ""; await draw(); say("Passkey removed."); } catch (e) { say(e.message, true); }
        };
        return el("li", {}, (p.label || "passkey") + (p.last_used ? " (last used " + new Date(p.last_used * 1000).toLocaleDateString() + ") " : " "), rm);
      }));
      title.textContent = st.set ? "Owner PIN is on: change or remove it" : "PIN for your other devices (optional)";
      text.textContent = st.set ? "Every " + noun + " with PIN unlock gets the new PIN."
        : "Optional. Without a PIN, your " + noun + "s open on this browser and with their recovery codes. With one, any "
          + "of your devices opens them with just the PIN.";
      save.textContent = st.set ? "Change PIN" : "Set PIN";
      skip.textContent = st.set ? "Close" : "Not now";
    }
    save.onclick = async () => {
      const a = n1I.value.trim(), b = n2I.value.trim();
      if (!PIN_RE.test(a)) return say("A PIN is 6 to 8 digits.", true);
      if (a !== b) return say("The two PINs differ.", true);
      save.disabled = true; say("Working (a few seconds)...");
      try {
        const st = await state(true);
        const n = st.set ? await changePin(oldI.value.trim(), a, mem()) : await setPin(a, mem());
        for (const x of [oldI, n1I, n2I]) x.value = "";
        await state(true); await draw();
        say(st.set ? "PIN changed (" + n + " re-wrapped)." : "PIN set. " + n + " can now open with it on your other devices.");
        await done();
      } catch (e) { say(e.message, true); }
      save.disabled = false;
    };
    skip.onclick = () => { ls.set("abyss-pin-skip", "1"); box.open = false; };
    drop.onclick = async () => {
      const cur = oldI.value.trim();
      if (!PIN_RE.test(cur)) { say("Type your current PIN above, then Remove the PIN.", true); oldI.focus(); return; }
      if (!confirm("Remove the PIN? Your " + noun + "s then open only on the browser that holds them, or with their recovery codes.")) return;
      try { await forget(cur); oldI.value = ""; await draw(); say("PIN removed."); await done(); } catch (e) { say(e.message, true); }
    };
    // show(true) opens the row; show(false) is the gentle offer after the first album/item (opens only when no PIN
    // is set and "Not now" was never pressed); draw() only refreshes the summary words (page load: stays closed).
    box.show = async force => { await draw(); const st = await state();
      if (force || (!st.set && !ls.get("abyss-pin-skip"))) box.open = true; };
    box.draw = draw;
    return box;
  }

  globalThis.OwnerPin = {state, unlock, unlocked: () => !!M.s, wrap, open, migrate, local, unlockRow, card,
                         addPasskey, unlockPasskey, removePasskey};
})();
