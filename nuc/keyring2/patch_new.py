# patch_new.py - run by patch_abyss.py (exec, same globals: D, sub). /new shareable links: "No end date" (Jason
# 2026-11-24). A shareable link may have NO end date (grant kind "open", like managed shares): it works until revoked
# and the share is never swept by date (a["no_end"]). 7 days stays the default pick; an EMPTY date never blocks.
sub("album.py", [
    ('''    share=True (share.py): kind must be "until" (the END SHARE DATE is required, there is no "never"), the share must
    hold its item and not have ended, and the share's ends_at moves to the latest end date of its links (the sweep
    deletes the ciphertext then)."""''',
     '''    share=True (share.py): kind "until" (an END SHARE DATE) or, since 2026-11-24 (Jason: "No end date"), "open"
    (until revoked; the share gets no_end and is never swept by date). The share must hold its item and not have
    ended; its ends_at moves to the latest end date of its dated links (the sweep deletes the ciphertext then)."""'''),
    ('''        if share is True and kind != "until":
            return _err(400, "A shareable link needs its end share date.")''',
     '''        if share is True and kind not in ("until", "open"):
            return _err(400, "A shareable link has an end share date or none (until revoked).")'''),
    ('''        if share is True:
            a["ends_at"] = max(int(a.get("ends_at") or 0), until)''',
     '''        if share is True and kind == "open":
            a["no_end"] = True
        elif share is True:
            a["ends_at"] = max(int(a.get("ends_at") or 0), until)'''),
    ('''    if a.get("ended_at"):
        return "drop" if now - a["ended_at"] > core.KEEP_RECORD else ""
    if not ends and now - a.get("created_at", now) > 3600:''',
     '''    if a.get("ended_at"):
        return "drop" if now - a["ended_at"] > core.KEEP_RECORD else ""
    if a.get("no_end"):                                   # a "No end date" link: only Jason's Delete ends it
        return ""
    if not ends and now - a.get("created_at", now) > 3600:'''),
])
sub("share.py", [
    ('''until its END SHARE DATE (required, no "never"), with a Download button,''',
     '''until its END SHARE DATE (or, since 2026-11-24, with "No end date": until revoked), with a Download button,'''),
    ('''            "ends_at": a.get("ends_at"), "ended_at": a.get("ended_at"),''',
     '''            "ends_at": a.get("ends_at"), "ended_at": a.get("ended_at"), "no_end": bool(a.get("no_end")),'''),
])
sub("test_share.py", [
    ('''    check('a share link of kind "open" (never ends) -> 400', new_link(c, sid, ks, "Ana", kind="open")[0].status_code == 400)''',
     '''    # 2026-11-24 (Jason): "No end date" is allowed now (kind "open"); test_noend.py checks it on its own share.'''),
])
sub("static/send.html", [
    ('''<label for="endAt">End share date<small>The link stops at this time and the file is deleted from the server. Required.</small></label>''',
     '''<label for="endAt">End share date<small>The link stops at this time and the file is deleted from the server. Or pick No end date: it works until you revoke it.</small></label>'''),
    ('''<input id="endAt" type="datetime-local" required>''', '''<input id="endAt" type="datetime-local">'''),
    ('''<li>It opens as often as they like until its end share date, then the file is deleted.</li>''',
     '''<li>It opens as often as they like until its end share date, then the file is deleted. With No end date, until you revoke it.</li>'''),
])
sub("static/send.js", [
    ('''const END_PICKS = [[1, "1 day"], [7, "7 days"], [30, "30 days"]];''',
     '''const END_PICKS = [[1, "1 day"], [7, "7 days"], [30, "30 days"], [-1, "No end date"]];   // -1 = until revoked (kind "open")'''),
    ('''function setEndDays(days) { $("endAt").value = localInput(Date.now() + days * 86400000); endCheck(); drawEnd(days); }''',
     '''function setEndDays(days) { $("endAt").value = days < 0 ? "" : localInput(Date.now() + days * 86400000); endCheck(); drawEnd(days); }'''),
    ('''function endOk(inp) { const t = endTime(inp), now = Date.now() / 1000; return t >= now + 120 && t <= now + MAX_END_DAYS * 86400 - 60; }''',
     '''// An EMPTY date = No end date (Jason 11-24: it must never block making the link).
function endOk(inp) { const t = endTime(inp), now = Date.now() / 1000; return !t || (t >= now + 120 && t <= now + MAX_END_DAYS * 86400 - 60); }
const honestShare = () => "Anyone with the link (and the PIN, if you set one) can download the original until "
  + (endTime() ? "the end date" : "you revoke it") + ", unless you choose Stream only.";'''),
    ('''  $("endMsg").textContent = !t ? "Pick an end date and time." : endOk() ? "Ends " + new Date(t * 1000).toLocaleString() + "."''',
     '''  if (linkType === "share") $("honest").textContent = honestShare();
  $("endMsg").textContent = !t ? "No end date: it works until you revoke it." : endOk() ? "Ends " + new Date(t * 1000).toLocaleString() + "."'''),
    ('''$("endAt").oninput = () => { drawEnd(0); endCheck(); };''',
     '''$("endAt").oninput = () => { drawEnd($("endAt").value ? 0 : -1); endCheck(); };'''),
    ('''    ? "Opens as often as they like until its end share date, with a Download button.''',
     '''    ? "Opens as often as they like until its end share date (or until you revoke it), with a Download button.'''),
    ('''  $("honest").textContent = share ? "Anyone with the link (and the PIN, if you set one) can download the original until the end date, unless you choose Stream only."''',
     '''  $("honest").textContent = share ? honestShare()'''),
    ('''  const body = {id: gid, label, kind: "until", until, proof: await proofHash(k1)};''',
     '''  const body = {id: gid, label, kind: until ? "until" : "open", proof: await proofHash(k1)};   // no until = until revoked
  if (until) body.until = until;'''),
    ('''  if (!endOk()) return say("Pick an end share date from a few minutes to a year ahead.", true);''',
     '''  if (!endOk()) return say("Pick an end share date from a few minutes to a year ahead, or No end date.", true);'''),
    ('''  const until = endTime();
  $("go").disabled = true; say("Locking it on this device...");''',
     '''  const until = endTime() || null;                // empty = No end date
  $("go").disabled = true; say("Locking it on this device...");'''),
    ('''    $("note").textContent = "Works until " + new Date(until * 1000).toLocaleString() + "."''',
     '''    $("note").textContent = (until ? "Works until " + new Date(until * 1000).toLocaleString() + "." : "Works until you revoke it.")'''),
    ('''    : s.ends_at ? "The file is deleted " + when(s.ends_at) + "." : "No link yet.");''',
     '''    : s.no_end ? "No end date: it stays until you delete it." : s.ends_at ? "The file is deleted " + when(s.ends_at) + "." : "No link yet.");'''),
    ('''(g.state === "live" ? " until " + when(g.until) : "")''',
     '''(g.state === "live" ? (g.until ? " until " + when(g.until) : " until revoked") : "")'''),
    ('''  const drawP = cur => seg(picks, END_PICKS, cur, d => { end.value = localInput(Date.now() + d * 86400000); drawP(d); });
  drawP(7); end.oninput = () => drawP(0);''',
     '''  const drawP = cur => seg(picks, END_PICKS, cur, d => { end.value = d < 0 ? "" : localInput(Date.now() + d * 86400000); drawP(d); });
  drawP(7); end.oninput = () => drawP(end.value ? 0 : -1);'''),
    ('''const end = mk("input", {type: "datetime-local", required: true});''', '''const end = mk("input", {type: "datetime-local"});'''),
    ('''    if (!endOk(end)) { m.textContent = "Pick an end share date from a few minutes to a year ahead."; return; }''',
     '''    if (!endOk(end)) { m.textContent = "Pick an end share date from a few minutes to a year ahead, or No end date."; return; }'''),
    ('''      out.value = await makeLink(s.id, key, l, endTime(end), p); pin.value = "";''',
     '''      out.value = await makeLink(s.id, key, l, endTime(end) || null, p); pin.value = "";'''),
])
sub("static/sview.js", [
    ('''       "It's " + what + ". You can open it again until " + untilText(info.until) + "."''',
     '''       "It's " + what + ". You can open it again " + (info.until ? "until " + untilText(info.until) : "until the sender stops the link") + "."'''),
    ('''"Open the link again any time until " + untilText(j.until) + ".");''',
     '''"Open the link again any time " + (j.until ? "until " + untilText(j.until) : "until the sender stops the link") + ".");'''),
])
# ---- Jason 11-24 "I cannot send a link yet": the Make button was DISABLED with no word why (ready() needed a file,
# a "Who it's for" name and, for Shareable, a valid end date), so his phone never sent a POST. Now the button is
# always on; a click says in plain words what is missing, and an empty name becomes "Anyone with the link".
# No PIN is ever required (an empty PIN was already accepted; test_newlink_pw.py proves it).
sub("static/send.html", [
    ('''<label for="to">Who it's for (required)<small>Their name is stamped across it while it's open.</small></label>''',
     '''<label for="to">Who it's for (optional)<small>Their name is stamped across it while it's open. Empty: "Anyone with the link".</small></label>'''),
    ('''<input id="to" type="text" maxlength="60" autocomplete="off" spellcheck="false" placeholder="a name or label" required aria-required="true">''',
     '''<input id="to" type="text" maxlength="60" autocomplete="off" spellcheck="false" placeholder="a name or label">'''),
    ('''<button class="go" id="go" disabled>Make the one-time link</button>''', '''<button class="go" id="go">Make the one-time link</button>'''),
])
sub("static/send.js", [
    ('''  $("go").disabled = !(files.length && $("to").value.trim() && (!share || ((files.length === 1 || zipAll) && endOk())));''',
     '''  // 2026-11-24: never disabled for a missing field (a silent grey button blocked Jason's phone); goBlock() says why.'''),
    ('''function say(t, err) { $("msg").textContent = t; $("msg").classList.toggle("err", !!err); }''',
     '''function say(t, err) { $("msg").textContent = t; $("msg").classList.toggle("err", !!err);
  if (err && t) try { $("msg").scrollIntoView({block: "nearest", behavior: "smooth"}); } catch (e) {} }
const NOBODY = "Anyone with the link";
// What stops a link, in plain words ("" = nothing). An empty name is filled, never a blocker.
function goBlock() {
  if (!files.length) return "Pick a file first: Choose files, From library, or share one to Abyss.";
  if (!$("to").value.trim()) $("to").value = NOBODY;
  if (linkType === "share") {
    if (files.length > 1 && !zipAll) return "A shareable link is for one file. Tap Zip them into one file, remove the others, or use an album.";
    if (!endOk()) return "The end share date must be a few minutes to a year ahead. Or pick No end date.";
  }
  const pin = $("pin").value.trim();
  if (pin && !/^[0-9]{6,8}$/.test(pin)) return "The PIN is optional. If you set one, it is 6 to 8 digits. Clear it for no PIN.";
  return "";
}'''),
    ('''$("go").onclick = async () => {
  if (!files.length) return;
  if (linkType === "share") return makeShare();''',
     '''$("go").onclick = async () => {
  const why = goBlock();
  if (why) return say(why, true);
  if (linkType === "share") return makeShare();'''),
])
# The same silent grey button on /album/ and /shares link forms ("Who it's for" empty): never disabled now.
sub("static/album.js", [
    ('''function gready() { $("gmake").disabled = !$("glabel").value.trim() || (S.gkind === "until" && !$("guntil").value); }''',
     '''function gready() { $("gmake").disabled = false; }          // 2026-11-24: a click says what is missing instead'''),
    ('''  const a = S.cur, key = S.keys.get(a.id), pin = $("gpin").value.trim();
  if (pin && !/^[0-9]{6,8}$/.test(pin)) return say("gmsg", "A PIN is 6 to 8 digits.", true);   // audit #9''',
     '''  const a = S.cur, key = S.keys.get(a.id), pin = $("gpin").value.trim();
  if (!$("glabel").value.trim()) $("glabel").value = "Anyone with the link";
  if (S.gkind === "until" && !$("guntil").value) return say("gmsg", "Pick the end date, or choose Until I revoke it.", true);
  if (pin && !/^[0-9]{6,8}$/.test(pin)) return say("gmsg", "The PIN is optional. If you set one, it is 6 to 8 digits.", true);   // audit #9'''),
])
sub("static/shares.js", [
    ('''function gready() { $("gmake").disabled = !$("glabel").value.trim() || (S.end === "date" && !$("guntil").value); }''',
     '''function gready() { $("gmake").disabled = false; }          // 2026-11-24: a click says what is missing instead'''),
    ('''  const m = S.cur, key = S.keys.get(m.id), pin = $("gpin").value.trim();
  if (pin && !/^[0-9]{6,8}$/.test(pin)) return say("gmsg", "A PIN is 6 to 8 digits.", true);''',
     '''  const m = S.cur, key = S.keys.get(m.id), pin = $("gpin").value.trim();
  if (!$("glabel").value.trim()) $("glabel").value = "Anyone with the link";
  if (S.end === "date" && !$("guntil").value) return say("gmsg", "Pick the end date, or choose No end.", true);
  if (pin && !/^[0-9]{6,8}$/.test(pin)) return say("gmsg", "The PIN is optional. If you set one, it is 6 to 8 digits.", true);'''),
])
sub("static/album.html", [('''<label for="glabel">Who it's for (required)<small>Stamped across the photos while they look.</small></label>''',
                           '''<label for="glabel">Who it's for (optional)<small>Stamped across the photos while they look. Empty: "Anyone with the link".</small></label>'''),
                          (''' placeholder="a name or label" required aria-required="true">''', ''' placeholder="a name or label">'''),
                          ('''<button type="button" class="go" id="gmake" disabled>Make the link</button>''', '''<button type="button" class="go" id="gmake">Make the link</button>''')])
sub("static/shares.html", [('''<label for="glabel">Who it's for (required)<small>Stamped on the protected viewer and shown in your list.</small></label>''',
                            '''<label for="glabel">Who it's for (optional)<small>Stamped on the protected viewer and shown in your list. Empty: "Anyone with the link".</small></label>'''),
                           (''' placeholder="a name or label" required aria-required="true">''', ''' placeholder="a name or label">'''),
                           ('''<button type="button" class="go" id="gmake" disabled>Make the link</button>''', '''<button type="button" class="go" id="gmake">Make the link</button>''')])
# ---- Find duplicates (Jason 11-24: "Remove duplicates from the list"; then: show only the LATEST version, older
# copies behind a small toggle; Find stays read-only). Rows of one result page with the same file name (any case)
# are ONE row: the newest copy (an online one when the newest is offline, so Add gets a readable copy); the others
# ride in "older" (newest first) and "also" names their sources. Paging moves by raw rows (next_offset).
# Not done: the same CONTENT under different names (that needs hashing files; Find never reads contents).
sub("find.py", [
    ('''    for s, path, name, k, size, mtime in rows:
        ext = os.path.splitext(name)[1].lower()
        res["items"].append({"src": s, "path": path, "name": name, "kind": k, "size": size, "mtime": mtime,
                             "sendable": ext in SEND, "thumb": ext in THUMBABLE,
                             "too_big": bool(max_bytes) and size > max_bytes, "offline": states.get(s) != "online"})
    return res''',
     '''    groups, order = {}, []
    for s, path, name, k, size, mtime in rows:
        ext = os.path.splitext(name)[1].lower()
        it = {"src": s, "path": path, "name": name, "kind": k, "size": size, "mtime": mtime,
              "sendable": ext in SEND, "thumb": ext in THUMBABLE,
              "too_big": bool(max_bytes) and size > max_bytes, "offline": states.get(s) != "online"}
        key = name.casefold()
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(it)                           # rows come newest first, so each group is too
    for key in order:
        g = groups[key]
        top = next((x for x in g if not x["offline"]), g[0])
        older = [x for x in g if x is not top]
        res["items"].append(dict(top, older=older, also=sorted({x["src"] for x in older} - {top["src"]})))
    res["next_offset"] = offset + len(rows)
    return res'''),
])
sub("static/send.js", [
    ('''  li.append(b);
  return li;
}
// T1016: chips show how many match''',
     '''  li.append(b);
  // Find duplicates (2026-11-24): older copies of the same file name hide behind a small toggle (newest is the row).
  if (it.older && it.older.length) {
    const t = document.createElement("button"); t.type = "button"; t.className = "ghost older";
    t.textContent = "older copies (" + it.older.length + ")" + (it.also && it.also.length ? " · also in " + it.also.join(", ") : "");
    t.setAttribute("aria-expanded", "false");
    const ul = document.createElement("ul"); ul.className = "olist hidden";
    t.onclick = () => { const open = ul.classList.toggle("hidden") === false; t.setAttribute("aria-expanded", String(open));
      if (open && !ul.children.length) for (const o of it.older) ul.append(findRow(o)); };
    li.append(t, ul);
  }
  return li;
}
// T1016: chips show how many match'''),
    ('''    fnd.offset += (j.items || []).length; fnd.total = j.total || 0;''',
     '''    fnd.offset = j.next_offset != null ? j.next_offset : fnd.offset + (j.items || []).length; fnd.total = j.total || 0;'''),
])
sub("static/album.js", [
    ('''      const m = document.createElement("small"); m.textContent = it.src + ", " + new Date(it.mtime * 1000).toLocaleDateString() + why;''',
     '''      const m = document.createElement("small"); m.textContent = it.src + ", " + new Date(it.mtime * 1000).toLocaleDateString() + why
        + (it.older && it.older.length ? " · newest of " + (it.older.length + 1) + " copies" : "");   // Find duplicates, 11-24'''),
])
_css = (D / "static" / "abyss.css").read_text(encoding="utf-8")
if ".olist{" not in _css:
    (D / "static" / "abyss.css").write_text(_css.rstrip("\n") + "\n/* Find duplicates (2026-11-24): the older-copies toggle */\n"
                                            ".older{font-size:.85rem;min-height:36px;padding:4px 12px;margin:2px 0 6px}\n"
                                            ".olist{list-style:none;margin:0 0 8px 16px;padding:0}\n", encoding="utf-8", newline="\n")
import shutil as _sh  # noqa: E402
_sh.copyfile(HERE / "abyss" / "test_finddup.py", D / "test_finddup.py")
_ts = (D / "test_share.py").read_text(encoding="utf-8")
_cut = _ts.index('with TestClient(abyss.app, headers={"Origin": "https://abyss.example.test"}) as c:')
(D / "test_noend.py").write_text('"""test_noend.py - /new shareable links with "No end date" (2026-11-24). Helpers copied from test_share.py."""\n'
                                 + _ts[_ts.index("import base64"):_cut]
                                 + (HERE / "abyss" / "test_noend_body.py").read_text(encoding="utf-8"),
                                 encoding="utf-8", newline="\n")
print("patched /new No end date", D)
