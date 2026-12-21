"""patch_sendjs_t1084.py - T1084 build step 3a (autopilot 2026-11-29): send.js sends bodies over 90 MB in pieces.

Patches ONE file given on the command line (the sandbox copy ~/sandbox/abyss-pieces/static/send.js; the live copy is
only touched at the swap). Refuses to run twice (looks for the T1084 marker) and refuses when an anchor is missing,
so a drifted file is never half-patched.
Usage: python3 patch_sendjs_t1084.py <path to send.js>
"""
import sys

HELPERS = r'''
// T1084 (autopilot 2026-11-29): Cloudflare Free refuses any request body over 100 MB, and every .com name goes
// through the Tunnel since 11-28, so a body over PIECE_OVER goes to /api/up (pieces.py) in pieces of j.piece bytes
// (32 MB). Smaller bodies keep the proven one-request POST. Each piece carries its SHA-256 (422 = resend it); a 409
// names the server's real offset, so the loop jumps there; a dropped signal asks GET /api/up/<id> where to carry on.
// 3 failed tries in a row = cancel (the server drops the .part) and say so. Verified: see test_pieces_pw.py (sandbox).
const PIECE_OVER = 90 * 1048576;
function putPiece(url, piece, sha, done, total) {
  return new Promise((resolve, reject) => {
    const x = new XMLHttpRequest(); x.open("PUT", url);
    x.setRequestHeader("Content-Type", "application/octet-stream"); x.setRequestHeader("X-Piece-Sha256", sha);
    x.upload.onprogress = e => { if (e.lengthComputable) { $("bar").classList.remove("hidden"); $("fill").style.width = ((done + e.loaded) / total * 100) + "%"; } };
    x.onload = () => { let j = {}; try { j = JSON.parse(x.responseText); } catch (e) {} resolve({status: x.status, j}); };
    x.onerror = () => reject(new Error("net")); x.send(piece);
  });
}
async function shaHex(blob) {
  const d = new Uint8Array(await crypto.subtle.digest("SHA-256", await blob.arrayBuffer()));
  return Array.from(d, b => b.toString(16).padStart(2, "0")).join("");
}
async function sendPieces(meta, blob) {
  say("Sending, locked, in pieces...");
  const r0 = await fetch("/api/up/start", {method: "POST", headers: {"Content-Type": "application/json", "X-Abyss-Meta": asciiJson(meta)},
                                           body: JSON.stringify({total: blob.size})});
  const j0 = await r0.json().catch(() => ({}));
  if (r0.status !== 200 || !j0.id) return {ok: false, j: j0};
  const base = "/api/up/" + encodeURIComponent(j0.id), piece = j0.piece || 32 * 1048576;
  const giveUp = j => { fetch(base + "/cancel", {method: "POST"}).catch(() => {}); return {ok: false, j: j || {}}; };
  let off = 0, tries = 0, last = {};
  while (off < blob.size) {
    const part = blob.slice(off, off + piece);
    let r = null;
    try { r = await putPiece(base + "?offset=" + off, part, await shaHex(part), off, blob.size); } catch (e) { r = null; }
    if (r && r.status === 200 && typeof r.j.offset === "number") { off = r.j.offset; tries = 0; continue; }
    if (r && [400, 403, 404, 413].includes(r.status) && !/stopped/i.test(r.j.error || "")) return giveUp(r.j);   // will never work
    last = r ? r.j : {};
    if (++tries > 3) return giveUp(last);
    await new Promise(ok => setTimeout(ok, 1000 * tries));
    if (r && r.status === 409 && typeof r.j.offset === "number") { off = r.j.offset; continue; }
    const s = await fetch(base, {cache: "no-store"}).then(x => x.ok ? x.json() : null, () => null);
    if (s && typeof s.offset === "number") off = s.offset;
  }
  for (let i = 1; i <= 3; i++) {
    const r = await fetch(base + "/finish", {method: "POST"}).catch(() => null);
    const j = r ? await r.json().catch(() => ({})) : {};
    if (r && r.status === 200) return {ok: true, j};
    if (r && r.status !== 409 && r.status < 500) return {ok: false, j};          // refused by the same checks as /api/items
    await new Promise(ok => setTimeout(ok, 1000 * i));                          // finish twice = same answer, so a retry is safe
  }
  return {ok: false, j: {}};
}
'''

A1 = 'const asciiJson = o => JSON.stringify(o).replace('
A2_OLD = '    const r = await new Promise((resolve, reject) => {\n      const x = new XMLHttpRequest();\n      x.open("POST", "/api/items");'
A2_NEW = '    const r = upload.size > PIECE_OVER ? await sendPieces(meta, upload) : await new Promise((resolve, reject) => {\n      const x = new XMLHttpRequest();\n      x.open("POST", "/api/items");'


def main(path: str) -> int:
    """Apply both edits to path, or change nothing and exit 1."""
    src = open(path, encoding="utf-8").read()
    if "T1084 (autopilot 2026-11-29)" in src:
        print("already patched"); return 1
    if src.count(A2_OLD) != 1:
        print("anchor 2 (one-request POST) not found exactly once"); return 1
    lines = src.split("\n")
    hits = [i for i, l in enumerate(lines) if l.startswith(A1)]
    if len(hits) != 1:
        print("anchor 1 (asciiJson) not found exactly once"); return 1
    lines.insert(hits[0] + 1, HELPERS.strip("\n"))
    src = "\n".join(lines).replace(A2_OLD, A2_NEW)
    open(path, "w", encoding="utf-8", newline="\n").write(src)
    print("patched", path); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
