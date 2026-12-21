"""make_keyring_js.py - builds keyring2's intake/abyss_keyring_js.py from the HARDENED (step 7, live again 11-24) file in orig-hard/.

Run once on the PC: python make_keyring_js.py. Crypto helpers (wrapFor, unwrapOne, deviceFp, the device checks) are
kept byte-for-byte from the live file; only the transport changes (popup + postMessage -> full-page redirect).
"""
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
src = (HERE / "orig-hard" / "abyss_keyring_js.py").read_text(encoding="utf-8")

src = src.replace('''unwrapOne is its twin (the receiving side relay's step 3 will need too). DOM: textContent / createElement only.
"""''', '''unwrapOne is its twin (the receiving side relay's step 3 will need too). DOM: textContent / createElement only.

keyring2 (2026-11-24): the popup + postMessage handshake is GONE. On Android (Brave, the installed app) the popup was
a plain tab with no window.opener ("Open this from an Abyss album page."), so albums and managed shares could not be
made or unlocked. Now Abyss navigates THIS tab here: /keyring?req=<id>&return=<path>#<b64u(JSON request)>; the page
clears the fragment at once, asks "Allow", does the work with this device's keys, and location.replace()s back to
ABYSS + the allow-listed path with the answer ONLY in "#kr=" (encrypted to Abyss's one-time ECDH P-256 key, so the
answer is useless without that tab's IndexedDB). A key to wrap arrives encrypted to this device's "inbox" ECDH key
(non-extractable, IndexedDB key "keyring-inbox"); its public half rides in every reply. decaps reads both the live
AES-KW record ('noble') and the step 7 'noble2' record, so the same file serves the live and the hardened image.
OUTCOME: Abyss test_keyring2_pw.py (noopener context + Pixel 7 emulation, sandbox keyring2).
"""''')
src = src.replace("// keyring.js - Novashare Keyring for Abyss albums (keyring_js.py, 2026-11-24).",
                  "// keyring.js - Novashare Keyring for Abyss albums and managed shares (keyring_js.py, 2026-11-24, keyring2: redirect).")
old = src[src.index("async function decaps(ct) {"):src.index("async function unwrapOne")]
src = src.replace(old, """async function decaps(ct) {
  const m = S.local.mlkem;
  if (m.mode === 'native') return new Uint8Array(await crypto.subtle.decapsulateBits({ name: 'ML-KEM-768' }, m.privateKey, ct));
  // 'noble2' = step 7 record (non-extractable AES-GCM seal); 'noble' = the AES-KW record (live before step 7).
  let sk;
  if (m.mode === 'noble2') sk = new Uint8Array(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: m.iv, additionalData: enc.encode('novashare/mlkem-secret/v2') }, m.kek, m.ct));
  else sk = new Uint8Array(await crypto.subtle.exportKey('raw', await crypto.subtle.unwrapKey('raw', m.wrapped, m.kw, 'AES-KW', { name: 'HMAC', hash: 'SHA-256' }, true, ['sign'])));
  try { return globalThis.NovashareMLKEM.decapsulate(ct, sk); } finally { sk.fill(0); }
}
""")
src = src.replace("function post(msg) { if (window.opener && ABYSS) window.opener.postMessage(msg, ABYSS); }\n", "")
src = src.replace("function status(t) { $('support').textContent = t; }", "function sayStatus(t) { $('support').textContent = t; }")
src = src[:src.index("// ---------- the requests")] + (HERE / "keyring_tail.js").read_text(encoding="utf-8") + '"""\n'
assert "opener" not in src.split('JS = r"""')[1], "postMessage/opener code left"
(HERE / "intake").mkdir(exist_ok=True)
(HERE / "intake" / "abyss_keyring_js.py").write_text(src, encoding="utf-8", newline="\n")
print("wrote intake/abyss_keyring_js.py", len(src))
