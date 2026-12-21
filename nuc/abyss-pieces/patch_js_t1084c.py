"""patch_js_t1084c.py - T1084 build-order step 3, browser half (autopilot 2026-11-29 17:00).

send.js's piece sender moves to the new static/pieces.js (copied in beside this script by hand), and the three
other upload doors use it for bodies over 90 MB: /new shareable link (send.js makeShare), /album items (album.js
upload) and /shares versions (shares.js upload). The pages load pieces.js before their own script.
Usage: python3 patch_js_t1084c.py <static folder>   (refuses, changing nothing, if any marker is not found once)
"""
import os
import sys

S = sys.argv[1]
files = {n: open(os.path.join(S, n), encoding="utf-8").read()
         for n in ("send.js", "album.js", "shares.js", "send.html", "album.html", "shares.html")}


def swap(name, old, new):
    if files[name].count(old) != 1:
        sys.exit("%s: marker not found exactly once: %r (nothing written)" % (name, old[:50]))
    files[name] = files[name].replace(old, new)


# send.js: the old sendPieces block (const PIECE_OVER ... end of sendPieces) becomes a thin wrapper over pieces.js
s = files["send.js"]
a = s.find("const PIECE_OVER = 90 * 1048576;\n")
end_marker = "  return {ok: false, j: {}};\n}\n"
b = s.find(end_marker, a)
if a < 0 or b < 0 or s.count("const PIECE_OVER = 90 * 1048576;\n") != 1:
    sys.exit("send.js: sendPieces block not found (nothing written)")
files["send.js"] = s[:a] + '''// T1084 step 3 browser half (autopilot 2026-11-29): the piece sender itself moved to pieces.js unchanged (one copy
// for /new, /album and /shares); this wrapper keeps the /new bar and message. Returns {ok, status, j}.
const PIECE_OVER = AbyssPieces.OVER;
function sendPieces(meta, blob, target, aid) {
  say("Sending, locked, in pieces...");
  return AbyssPieces.send(meta, blob, {target, aid, progress: f => { $("bar").classList.remove("hidden"); $("fill").style.width = (f * 100) + "%"; }});
}
''' + s[b + len(end_marker):]
swap("send.js",
     '    const r2 = await upload("/api/share/" + sid + "/item", {id: iid, type: f.type, size: blob.length, wrap}, new Blob([blob]));\n'
     '    if (r2.status !== 201) throw new Error(r2.j.error || "That didn\'t send. Try again.");\n',
     '    const im = {id: iid, type: f.type, size: blob.length, wrap};\n'
     '    const r2 = blob.length > PIECE_OVER ? await sendPieces(im, new Blob([blob]), "share", sid)     // T1084: over 90 MB in pieces\n'
     '                                        : await upload("/api/share/" + sid + "/item", im, new Blob([blob]));\n'
     '    if (!(r2.ok || r2.status === 201)) throw new Error(r2.j.error || "That didn\'t send. Try again.");\n')

WRAP = '''// T1084 (autopilot 2026-11-29): bodies over 90 MB go in pieces (pieces.js), each request under Cloudflare's 100 MB
// cap on the .com; smaller ones keep the one-request POST below (upload1), unchanged.
async function upload(%(id)s, meta, body) {
  const b = body instanceof Blob ? body : new Blob([body]);
  if (b.size <= AbyssPieces.OVER) return upload1(%(id)s, meta, body);
  const r = await AbyssPieces.send(meta, b, {target: "%(target)s", aid: %(id)s, progress: f => { $("fill").style.width = (f * 100) + "%%"; }});
  if (!r.ok) throw new Error(r.status === 0 ? "The connection dropped. Try again." : (r.j.error || "Not added."));
  return r.j;
}
function upload1(%(id)s, meta, body) {
'''
swap("album.js", "function upload(aid, meta, body) {\n", WRAP % {"id": "aid", "target": "album"})
swap("shares.js", "function upload(mid, meta, body) {\n", WRAP % {"id": "mid", "target": "managed"})

swap("send.html", '<script src="/static/send.js"></script>', '<script src="/static/pieces.js"></script>\n<script src="/static/send.js"></script>')
swap("album.html", '<script src="/static/album.js"></script>', '<script src="/static/pieces.js"></script>\n<script src="/static/album.js"></script>')
swap("shares.html", '<script src="/static/shares.js"></script>', '<script src="/static/pieces.js"></script>\n<script src="/static/shares.js"></script>')

for n, t in files.items():
    open(os.path.join(S, n), "w", encoding="utf-8").write(t)
print("patched send.js album.js shares.js + 3 pages (pieces.js loaded first)")
