// Abyss SHAREABLE link viewer (/a/<token>#k=<K1>), 2026-11-24 (share.py). One item, opened as often as the
// recipient likes until the link's end share date, with a Download button that saves the ORIGINAL file.
//  * The URL is the access: the token (path) finds the link; K1 (fragment, never sent) opens the share key through
//    the link's gwrap: KEK = HKDF-SHA256(K1 [|| K2], info "abyss-album/grant-kek/v1"). Same formats as aview.js.
//  * Open proof (X-Abyss-Proof = HKDF(K1, "abyss-open")) on every call; the server keeps only its SHA-256.
//  * PIN links (split key): the PIN makes the PBKDF2 verifier; the open answer carries K2. 5 wrong tries in a row
//    lock the link for good.
//  * Each open = one view (the sender sees the count and the last view, and gets an email line). The file is fetched
//    once per view, decrypted HERE, shown, and offered for Download; then the view is reported done.
//  * The key stays in the address (unlike one-time links) so the recipient can open it again until the end date.
//  * No capture deterrents here: the sender chose a link with a Download button. Stream only shares use aview.js.
"use strict";
const $ = id => document.getElementById(id);
const ref = (location.pathname.split("/")[2] || "").replace(/[^A-Za-z0-9_-]/g, "");
const k = new URLSearchParams(location.hash.slice(1)).get("k") || "";
const enc = new TextEncoder(), dec = new TextDecoder();
const NOUN = {image: "a photo", video: "a video", audio: "a sound", document: "a document"};
let info = null, k1 = null, proof = "", objUrl = "";

function unb64u(s) { s = s.replace(/-/g, "+").replace(/_/g, "/"); while (s.length % 4) s += "=";
  const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u; }
const hex = b => Array.from(new Uint8Array(b), x => x.toString(16).padStart(2, "0")).join("");
const unhex = h => new Uint8Array((h.match(/../g) || []).map(x => parseInt(x, 16)));
const api = p => "/api/a/" + encodeURIComponent(ref) + p;
function show(t, l) { $("title").textContent = t; $("line").textContent = l || ""; }
function nothing() { show("Nothing here.", "This link has ended, was stopped by the sender, or never existed.");
  for (const x of ["pinBox", "open", "shared", "dl", "after"]) $(x).classList.add("hidden"); }
async function hkdf(ikm, info_) {
  const b = await crypto.subtle.importKey("raw", ikm, "HKDF", false, ["deriveBits"]);
  return new Uint8Array(await crypto.subtle.deriveBits({name: "HKDF", hash: "SHA-256", salt: new Uint8Array(0), info: enc.encode(info_)}, b, 256));
}
async function aesOpen(keyRaw, blob, aad) {
  const key = await crypto.subtle.importKey("raw", keyRaw, "AES-GCM", false, ["decrypt"]);
  return new Uint8Array(await crypto.subtle.decrypt({name: "AES-GCM", iv: blob.subarray(0, 12), additionalData: enc.encode(aad)}, key, blob.subarray(12)));
}
async function pinVerifierHex(pin) {
  const base = await crypto.subtle.importKey("raw", enc.encode(pin), "PBKDF2", false, ["deriveBits"]);
  return hex(await crypto.subtle.deriveBits({name: "PBKDF2", hash: "SHA-256", salt: unhex(info.pin_salt), iterations: info.pin_iter}, base, 256));
}
const untilText = t => new Date(t * 1000).toLocaleString([], {dateStyle: "medium", timeStyle: "short"});

async function start() {
  if (!ref) return nothing();
  try {
    const r = await fetch(api(""), {cache: "no-store"});
    if (r.status === 410 || r.status === 404) return nothing();
    if (!r.ok) return show("Couldn't reach Abyss", "Check your connection and open the link again.");
    info = await r.json();
  } catch (e) { return show("Couldn't reach Abyss", "Check your connection and open the link again."); }
  if (!k) return show("The link is missing its key", "Ask the sender for the whole link again.");
  try { k1 = unb64u(k); } catch (e) { k1 = null; }
  if (!k1 || k1.length !== 32) return show("The link was cut short", "Ask the sender for the whole link again.");
  proof = hex(await hkdf(k1, "abyss-open"));
  const what = NOUN[(info.types || [])[0]] || "a file";
  show(info.label ? "Shared with " + info.label : "Someone shared " + what,
       "It's " + what + ". You can open it again until " + untilText(info.until) + "."
       + (info.download ? " You can download it." : ""));
  if (info.pin) { $("pinBox").classList.remove("hidden"); $("unlock").onclick = pinOpen; $("pin").focus(); }
  else { $("open").classList.remove("hidden"); $("open").onclick = () => openIt(""); }
}
async function pinOpen() {
  const pin = $("pin").value.trim();
  if (!/^[0-9]{4,8}$/.test(pin)) { $("pinMsg").textContent = "The PIN is 4 to 8 digits."; return; }
  $("unlock").disabled = true; $("pinMsg").textContent = "Checking...";
  let ver = "";
  try { ver = await pinVerifierHex(pin); } catch (e) { $("pinMsg").textContent = "That didn't work on this browser."; $("unlock").disabled = false; return; }
  $("pin").value = "";
  return openIt(ver);
}
async function openIt(pinVer) {
  $("open").disabled = true; $("open").textContent = "Opening...";
  let j = {};
  try {
    const opt = {method: "POST", cache: "no-store", headers: {"X-Abyss-Proof": proof}};
    if (pinVer) { opt.headers["Content-Type"] = "application/json"; opt.body = JSON.stringify({pin: pinVer}); }
    const r = await fetch(api("/open"), opt);
    j = await r.json().catch(() => ({}));
    if (r.status === 410 && j.state === "pin-burned") { nothing(); return show("Too many wrong PINs", "This link is locked now. Ask the sender for a new one."); }
    if ((r.status === 403 && (j.state === "bad-pin" || j.state === "pin-needed")) || (r.status === 429 && j.state === "pin-slow")) {
      $("pinMsg").textContent = j.state === "bad-pin" ? "That PIN doesn't match. " + j.tries_left + (j.tries_left === 1 ? " try" : " tries") + " left."
        : (j.error || "Try again later.");
      $("unlock").disabled = false; $("pin").focus(); return;
    }
    if (r.status === 403) return show("The key doesn't match", "The link was changed or cut short. Nothing was opened.");
    if (r.status === 410 || r.status === 404) return nothing();
    if (!r.ok) return show("It wouldn't open", "Try the link again in a minute.");
  } catch (e) { return show("It wouldn't open", "The connection dropped. Try the link again."); }
  $("pinBox").classList.add("hidden"); $("open").classList.add("hidden");
  const it = (j.items || [])[0];
  if (!it) return nothing();
  let shareKey = null, plain = null, name = "";
  try {
    let ikm = k1;
    if (j.k2) { const k2 = unb64u(j.k2); ikm = new Uint8Array(64); ikm.set(k1); ikm.set(k2, 32); k2.fill(0); }
    const kek = await hkdf(ikm, "abyss-album/grant-kek/v1"); if (ikm !== k1) ikm.fill(0);
    shareKey = await aesOpen(kek, unb64u(j.gwrap), "abyss-album/grant/v1|" + j.aid + "|" + j.gid); kek.fill(0);
    try { name = dec.decode(await aesOpen(shareKey, unb64u(j.name_ct), "abyss-album/name/v1|" + j.aid)); } catch (e) { name = ""; }
  } catch (e) { return show("The key doesn't match", "The link was changed or cut short."); }
  show("Opening...", "");
  try {
    const r = await fetch(api("/item/" + encodeURIComponent(it.id)), {cache: "no-store", headers: {"X-Abyss-Proof": proof, "X-Abyss-Session": j.sid}});
    if (r.status === 410) return nothing();
    if (!r.ok) throw new Error("net");
    const blob = new Uint8Array(await r.arrayBuffer());
    const ik = await aesOpen(shareKey, unb64u(it.wrap), "abyss-album/item-key/v1|" + j.aid + "|" + it.id);
    plain = await aesOpen(ik, blob, "abyss-album/item/v1|" + j.aid + "|" + it.id); ik.fill(0); blob.fill(0);
  } catch (e) { return show("It wouldn't open", "The connection dropped. Try the link again."); }
  finally { if (shareKey) shareKey.fill(0); }
  // The view is done on the server (the count already went up at /open); the file stays on this page.
  try { fetch(api("/passed?done=1"), {method: "POST", keepalive: true, headers: {"X-Abyss-Proof": proof, "X-Abyss-Session": j.sid}}); } catch (e) {}
  const n = new DataView(plain.buffer, plain.byteOffset).getUint16(0);
  const mime = dec.decode(plain.subarray(2, 2 + n));
  const file = new Blob([plain.subarray(2 + n)], {type: mime || "application/octet-stream"});
  plain.fill(0);
  objUrl = URL.createObjectURL(file);
  const stage = $("shared"); stage.textContent = "";
  if (it.type === "image") { const im = document.createElement("img"); im.alt = name || "The shared photo"; im.src = objUrl; stage.append(im); }
  else if (it.type === "video" || it.type === "audio") {
    const e = document.createElement(it.type); e.controls = true; e.playsInline = true; e.src = objUrl; stage.append(e);
  } else { const p = document.createElement("p"); p.className = "dim"; p.textContent = (name || "A document") + " (" + (file.size / 1048576).toFixed(1) + " MB)"; stage.append(p); }
  stage.classList.remove("hidden");
  show(j.label ? "Shared with " + j.label : "Shared with you", "Open the link again any time until " + untilText(j.until) + ".");
  if (j.download) {
    const a = $("dl"); a.href = objUrl; a.download = (name || "abyss-file").replace(/[\\/:*?"<>|\x00-\x1f]/g, "_").slice(0, 200);
    a.classList.remove("hidden");
  } else { $("after").textContent = "The sender didn't allow downloads."; $("after").classList.remove("hidden"); }
}
addEventListener("pagehide", () => { if (objUrl) URL.revokeObjectURL(objUrl); });
start();
