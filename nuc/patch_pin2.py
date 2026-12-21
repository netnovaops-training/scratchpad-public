#!/usr/bin/env python3
"""patch_pin2.py - T1024 / B2 (2026-11-26 autopilot): Remove PIN and replacing a PIN wrap need the PIN, not only the
session. Patches ownerpin.py, static/ownerpin.js and test_ownerpin.py in the folder given as argv[1].
Every replace() must hit exactly once, or the script stops before writing anything.
"""
import os
import sys

D = sys.argv[1]
EDITS = {
    "ownerpin.py": [
        # docstring: routes
        ('  POST /api/owner-pin/forget          {} -> drops the PIN and every pwrap (albums still open by browser key / code)\n'
         '  POST /api/owner-pin/wrap/{id}       {pwrap}  add/replace one album\'s or managed item\'s PIN wrap\n',
         '  POST /api/owner-pin/forget          {v} -> drops the PIN and every pwrap (albums still open by browser key / code)\n'
         '  POST /api/owner-pin/wrap/{id}       {pwrap[, v]}  add one album\'s or managed item\'s PIN wrap; REPLACING an\n'
         '                                      existing wrap needs v too\n'
         '  2026-11-26 (T1024, review B2): forget and wrap-replace used to need only the session, so a left-open browser\n'
         '  could wipe or junk every wrap (data loss once the maker browser and recovery code are gone). Both now run\n'
         '  _check, so wrong or missing v counts toward the lockout. Adding a FIRST wrap stays session-only: the pages\n'
         '  wrap a new album silently after one unlock (album.js/shares.js keep() only wrap records with no pwrap).\n'),
        # forget
        ('    me, j, bad = await _body(request)\n'
         '    if bad:\n'
         '        return bad\n'
         '    with _plock, album._alock:\n'
         '        n = 0\n',
         '    me, j, bad = await _body(request)\n'
         '    if bad:\n'
         '        return bad\n'
         '    with _plock:\n'
         '        rec = _read(me)\n'
         '        if not rec.get("verifier"):\n'
         '            return album._err(404, "No PIN is set.")\n'
         '        no = _check(me, rec, j.get("v"))     # T1024: the PIN itself, not only the session\n'
         '        if no:\n'
         '            return no\n'
         '    with _plock, album._alock:\n'
         '        n = 0\n'),
        # wrap
        ('    if not _read(me).get("verifier"):\n'
         '        return album._err(409, "Set a PIN first.")\n'
         '    with album._alock:\n'
         '        a = album.read_album(rid)\n'
         '        if not a or a.get("by") != me or album._rkind(a) not in ("album", "managed"):\n'
         '            return album._err(404, "No such album.")\n'
         '        a["pwrap"] = w\n'
         '        album.write_album(a)\n',
         '    with _plock:\n'
         '        rec = _read(me)\n'
         '        if not rec.get("verifier"):\n'
         '            return album._err(409, "Set a PIN first.")\n'
         '        with album._alock:\n'
         '            a = album.read_album(rid)\n'
         '            if not a or a.get("by") != me or album._rkind(a) not in ("album", "managed"):\n'
         '                return album._err(404, "No such album.")\n'
         '            if a.get("pwrap"):                  # T1024: replacing a wrap needs the PIN\n'
         '                no = _check(me, rec, j.get("v"))\n'
         '                if no:\n'
         '                    return no\n'
         '            a["pwrap"] = w\n'
         '            album.write_album(a)\n'),
    ],
    "static/ownerpin.js": [
        ('  async function forget() { await api("/api/owner-pin/forget", {}); M.s = M.pk = null;\n',
         '  // T1024 (2026-11-26): Remove needs the current PIN (sent as v, never the PIN); wrong tries count to the lockout.\n'
         '  async function forget(pin) {\n'
         '    if (!PIN_RE.test(pin)) throw new Error("Type your current PIN to remove it.");\n'
         '    const st = await state(true);\n'
         '    const v = await stretch(pin, unb64u(st.salt_v));\n'
         '    await api("/api/owner-pin/forget", {v: hex(v)}); v.fill(0); M.s = M.pk = null;\n'),
        ('      if (!confirm("Remove the PIN? Your " + noun + "s then open only on the browser that holds them, or with their recovery codes.")) return;\n'
         '      try { await forget(); await draw(); say("PIN removed."); await done(); } catch (e) { say(e.message, true); }\n',
         '      const cur = oldI.value.trim();\n'
         '      if (!PIN_RE.test(cur)) { say("Type your current PIN above, then Remove the PIN.", true); oldI.focus(); return; }\n'
         '      if (!confirm("Remove the PIN? Your " + noun + "s then open only on the browser that holds them, or with their recovery codes.")) return;\n'
         '      try { await forget(cur); oldI.value = ""; await draw(); say("PIN removed."); await done(); } catch (e) { say(e.message, true); }\n'),
    ],
    "test_ownerpin.py": [
        ('    # forget\n'
         '    check("forget -> 200", c.post("/api/owner-pin/forget", headers=H, json={}).status_code == 200)\n',
         '    # T1024: replacing a wrap needs the PIN (adding a first wrap does not, see "migration" above)\n'
         '    junk = {"pwrap": pwrap(pk2, S, a2, os.urandom(32))}\n'
         '    r = c.post("/api/owner-pin/wrap/" + a2, headers=H, json=junk)\n'
         '    check("replace a wrap without v -> 403, wrap unchanged", r.status_code == 403\n'
         '          and popen(pk2, S, a2, c.get("/api/album/" + a2, headers=H).json()["pwrap"]) == k2, r.text)\n'
         '    good = pwrap(pk2, S, a2, k2)\n'
         '    r = c.post("/api/owner-pin/wrap/" + a2, headers=H, json={"pwrap": good, "v": v2})\n'
         '    check("replace a wrap with the right v -> 200", r.status_code == 200, r.text)\n'
         '    # forget: needs v; wrong tries count\n'
         '    r = c.post("/api/owner-pin/forget", headers=H, json={})\n'
         '    check("forget without v -> 403, PIN kept", r.status_code == 403 and c.get("/api/owner-pin", headers=H).json()["set"], r.text)\n'
         '    r = c.post("/api/owner-pin/forget", headers=H, json={"v": bad})\n'
         '    check("forget with a wrong v -> 403 and counts", r.status_code == 403 and len(ownerpin._read(me)["wrong"]) == 2, r.text)\n'
         '    check("forget -> 200", c.post("/api/owner-pin/forget", headers=H, json={"v": v2}).status_code == 200)\n'),
        ('record and refuses a partial list; forget drops the PIN and every pwrap;',
         'record and refuses a partial list; replacing a wrap and forget need v (T1024); forget drops the PIN and every pwrap;'),
    ],
}

out = {}
for f, eds in EDITS.items():
    p = os.path.join(D, f)
    t = open(p).read()
    for old, new in eds:
        n = t.count(old)
        if n != 1:
            sys.exit("%s: expected 1 match, found %d for: %r" % (f, n, old[:70]))
        t = t.replace(old, new)
    out[p] = t
for p, t in out.items():
    open(p, "w").write(t)
    print("patched", p)
