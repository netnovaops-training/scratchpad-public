#!/usr/bin/env python3
"""T1030 patch (2026-11-27 autopilot): Abyss /new short by default, the rest under "More options".

Usage: python3 t1030_patch.py ABYSS_DIR   (a copy of ~/nuc-homelab/abyss; never run on live first)

Each step checks that its anchor text exists exactly once and refuses (exit 1) otherwise, so it is safe to
re-run: an already-patched file is reported "already" and left alone.
"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])
fail = []


def sub(path, old, new, tag):
    """Replace OLD by NEW once in ROOT/path; skip if NEW is already there; record a failure otherwise."""
    p = ROOT / path
    s = p.read_text()
    if new in s:
        print("already", tag)
        return
    if s.count(old) != 1:
        fail.append("%s: anchor found %d times" % (tag, s.count(old)))
        return
    p.write_text(s.replace(old, new))
    print("patched", tag)


# ---------- send.html ----------
OLD_MID = s_old = (ROOT / "static/send.html").read_text()
start = OLD_MID.find('    <div class="card only-share hidden">\n      <label for="endAt">')
end = OLD_MID.find('    <p class="dim" id="honest">')
if "id=\"moreOpts\"" in OLD_MID:
    print("already html-more")
elif start < 0 or end < 0:
    fail.append("html-more: anchors missing")
else:
    new_mid = '''    <div class="card">
      <label for="to">Who it's for (optional)<small>Their name is stamped across it while it's open. Empty: "Anyone with the link".</small></label>
      <input id="to" type="text" maxlength="60" autocomplete="off" spellcheck="false" placeholder="a name or label">
    </div>
    <!-- T1030 (2026-11-27): #pinNote removed. It was static, repeated this hint and said "6-digit" while the label
         and send.js accept 6 to 8 digits; its "5 wrong tries" words moved into the hint here. -->
    <div class="card">
      <label for="pin">PIN (optional)<small>6 to 8 digits. 5 wrong tries in a row burns it (a shareable link locks). Send it separately (text or call), not with the link.</small></label>
      <input id="pin" type="password" inputmode="numeric" pattern="[0-9]*" minlength="6" maxlength="8" autocomplete="off" placeholder="leave empty for none">
    </div>
    <!-- T1030 (2026-11-27, review F5): /new was 3.4 phone screens with Make under 9 equal cards. File, link type,
         who, PIN, the honest line and Make stay in view; the rest sits in this one disclosure. Its summary
         (#moreSum, send.js drawMore) shows the current choices, incl. "Stream only: off/on", because the honest
         line next to Make names Stream only. The .only-once / .only-share toggles work by class, so they still
         work in here. An error about a field in here opens it and focuses that field (send.js sayAt). -->
    <details class="card more" id="moreOpts">
      <summary><span class="mt">More options</span><small id="moreSum"></small></summary>
      <div class="opt only-share hidden">
        <label for="endAt">End share date<small>The link stops at this time and the file is deleted from the server. Or pick No end date: it works until you revoke it.</small></label>
        <div class="seg" id="endPick" role="group" aria-label="Quick picks"></div>
        <input id="endAt" type="datetime-local">
        <p class="msg" id="endMsg" aria-live="polite"></p>
      </div>
      <div class="opt only-once">
        <span class="label" id="holdLabel">How long it waits to be opened</span>
        <div class="seg" id="hold" role="group" aria-labelledby="holdLabel"></div>
      </div>
      <div class="opt only-once">
        <span class="label" id="partLabel">Each photo or PDF page shows for</span>
        <div class="seg" id="partSecs" role="group" aria-labelledby="partLabel"></div>
      </div>
      <div class="opt only-once">
        <span class="label" id="viewLabel">At most, in all</span>
        <div class="seg" id="view" role="group" aria-labelledby="viewLabel"></div>
      </div>
      <div class="opt only-once">
        <label class="row" for="holdView"><span class="t">Hold to play<small>It plays by itself, part after part, only while their finger or mouse button is held. Lifting it before the end ends it for good. It needs a touch screen or a mouse; turn it off for someone who uses only a keyboard.</small></span>
          <input id="holdView" type="checkbox" checked></label>
      </div>
      <div class="opt">
        <label class="row" for="stream"><span class="t">Stream only<small>Not end-to-end encrypted: the key goes to the NUC, which decrypts and shows the media; the recipient gets only a video stream. Photos and videos only; videos play without sound. A shareable Stream only link has no Download.</small></span>
          <input id="stream" type="checkbox"></label>
        <p class="msg err" id="streamMsg" aria-live="polite"></p>
      </div>
    </details>
'''
    (ROOT / "static/send.html").write_text(OLD_MID[:start] + new_mid + OLD_MID[end:])
    print("patched html-more")

# ---------- abyss.css ----------
CSS_ADD = '''
/* T1030 (2026-11-27): /new "More options" disclosure (same marker as .sgroup on /shares), one help-text size on
   /new (was small .9rem next to p.dim at the 17px body size), and a sticky Make on phones. The sticky Make lives
   inside #make, so it only sticks while the form is on screen; .lib-on (send.js, while the library panel is open)
   turns it off so it never stacks on the library's own sticky Add bar (one sticky row, under 12% of the screen). */
.more>summary{min-height:44px;display:flex;flex-direction:column;justify-content:center;gap:2px;cursor:pointer;list-style:none;
  border-radius:12px}
.more>summary::-webkit-details-marker{display:none}
.more>summary .mt{font-weight:700}
.more>summary .mt::before{content:"\\25B8";display:inline-block;margin-right:8px;color:var(--accent);transition:transform .15s}
.more[open]>summary .mt::before{transform:rotate(90deg)}
.more>summary:focus-visible{outline:2px solid var(--ring);outline-offset:2px}
.more .opt{border-top:1px solid var(--line);padding-top:14px;margin-top:14px}
.more .opt:first-of-type{margin-top:12px}
#streamMsg:empty{display:none}
#make p.dim,#make p.msg:not(#msg){font-size:.9rem}
@media (max-width:40rem){
  #make:not(.lib-on) #go{position:sticky;bottom:calc(env(safe-area-inset-bottom,0px) + 12px);z-index:4;
    box-shadow:0 6px 18px rgba(0,0,0,.6)}
}
@media (prefers-reduced-motion:reduce){.more>summary .mt::before{transition:none}}
'''
css = (ROOT / "static/abyss.css").read_text()
if "T1030 (2026-11-27)" in css:
    print("already css")
else:
    (ROOT / "static/abyss.css").write_text(css.rstrip("\n") + "\n" + CSS_ADD)
    print("patched css")

# ---------- send.js ----------
sub("static/send.js",
    '''function goBlock() {
  if (!files.length)''',
    '''// T1030: blockAt = the field a goBlock() reason is about ("" = none), so Make can open More options and focus it.
let blockAt = "";
function goBlock() {
  blockAt = "";
  if (!files.length)''', "js-blockAt-decl")
sub("static/send.js",
    '''    if (!endOk()) return "The end share date must be a few minutes to a year ahead. Or pick No end date.";
  }
  const pin = $("pin").value.trim();
  if (pin && !/^[0-9]{6,8}$/.test(pin)) return "The PIN''',
    '''    if (!endOk()) { blockAt = "endAt"; return "The end share date must be a few minutes to a year ahead. Or pick No end date."; }
  }
  const pin = $("pin").value.trim();
  if (pin && !/^[0-9]{6,8}$/.test(pin)) blockAt = "pin";
  if (pin && !/^[0-9]{6,8}$/.test(pin)) return "The PIN''', "js-blockAt-set")
sub("static/send.js",
    '''function say(t, err) { $("msg").textContent = t; $("msg").classList.toggle("err", !!err);
  if (err && t) try { $("msg").scrollIntoView({block: "nearest", behavior: "smooth"}); } catch (e) {} }''',
    '''function say(t, err) { $("msg").textContent = t; $("msg").classList.toggle("err", !!err);
  if (err && t) try { $("msg").scrollIntoView({block: "nearest", behavior: "smooth"}); } catch (e) {} }
// T1030 (2026-11-27): an error about a field that may sit in the closed "More options" (end date, Stream only)
// must not name a field the user cannot see: open the details, say it in #msg AND next to the field (inlineId),
// then focus the field (web guideline: errors inline next to fields; focus the first error on submit).
function sayAt(id, t, inlineId) {
  const f = $(id), more = $("moreOpts");
  if (more && more.contains(f)) more.open = true;
  say(t, true);
  if (inlineId) $(inlineId).textContent = t;
  try { f.focus(); f.scrollIntoView({block: "center", behavior: "smooth"}); } catch (e) {}
}''', "js-sayAt")
sub("static/send.js",
    '''  const why = goBlock();
  if (why) return say(why, true);''',
    '''  const why = goBlock();
  if (why) return blockAt ? sayAt(blockAt, why) : say(why, true);''', "js-go-block")
sub("static/send.js",
    '''  if (stream && files.some(f => f.type !== "image" && f.type !== "video")) return say("Stream only works for photos and videos.", true);''',
    '''  if (stream && files.some(f => f.type !== "image" && f.type !== "video")) return sayAt("stream", "Stream only works for photos and videos.", "streamMsg");''',
    "js-stream-once")
sub("static/send.js",
    '''  if (stream && f.type !== "image" && f.type !== "video") return say("Stream only works for photos and videos.", true);
  if (!endOk()) return say("Pick an end share date from a few minutes to a year ahead, or No end date.", true);''',
    '''  if (stream && f.type !== "image" && f.type !== "video") return sayAt("stream", "Stream only works for photos and videos.", "streamMsg");
  if (!endOk()) return sayAt("endAt", "Pick an end share date from a few minutes to a year ahead, or No end date.");''',
    "js-stream-share")
sub("static/send.js",
    '''    if (stream) return say("Stream only works for one photo or video, not a zip.", true);''',
    '''    if (stream) return sayAt("stream", "Stream only works for one photo or video, not a zip.", "streamMsg");''',
    "js-stream-zip")
sub("static/send.js",
    '''      : "A shareable link is for one file. Zip these " + files.length + " into one, remove the others, or use an album.";
  }
}''',
    '''      : "A shareable link is for one file. Zip these " + files.length + " into one, remove the others, or use an album.";
  }
  drawMore();
}''', "js-ready-drawMore")
sub("static/send.js",
    '''$("endAt").oninput = () => {''',
    '''// T1030 (2026-11-27): the "More options" summary shows the current choices, so a closed disclosure still says
// what the link will do. Redrawn from ready() (file, type and end date changes) and after any click or change
// inside the disclosure (the seg buttons redraw in their own onclick, which runs before this bubbling listener).
const labelOf = (list, v) => (list.find(o => o[0] === v) || [0, ""])[1];
function drawMore() {
  const bits = [];
  if (linkType === "share") { const t = endTime(); bits.push(t ? "Ends " + new Date(t * 1000).toLocaleDateString() : "No end date"); }
  else {
    bits.push("Waits " + labelOf(HOLDS, hold));
    bits.push(partSecs === 0 ? "Parts until lifted" : labelOf(PART_SECS, partSecs) + " a part");
    bits.push("At most: " + labelOf(VIEWS[viewKind()], view));
    bits.push($("holdView").checked ? "Hold to play" : "No hold");
  }
  bits.push("Stream only: " + ($("stream").checked ? "on" : "off"));
  $("moreSum").textContent = bits.join(" \\u00b7 ");
}
$("moreOpts").addEventListener("click", () => drawMore());
$("moreOpts").addEventListener("change", e => { if (e.target.id === "stream") $("streamMsg").textContent = ""; drawMore(); });
// T1030: no sticky Make while the library panel (with its own sticky Add bar) is open. Watching the class catches
// every way it opens or closes (From library, Close, Add) without touching those handlers.
new MutationObserver(() => $("make").classList.toggle("lib-on", !$("lib").classList.contains("hidden")))
  .observe($("lib"), {attributes: true, attributeFilter: ["class"]});
$("endAt").oninput = () => {''', "js-drawMore")

# ---------- browser tests: open More options before touching a field inside it ----------
HELP = '''
def open_more(pg):
    """T1030: click '#moreOpts summary' only when the disclosure is closed (a second click would close it again;
    Playwright cannot click a control inside a closed <details>)."""
    if pg.locator("#moreOpts").count() and not pg.evaluate("document.getElementById('moreOpts').open"):
        pg.click("#moreOpts summary")
'''


def add_helper(path):
    """Insert open_more() before the first top-level 'def ' in a test file (once)."""
    p = ROOT / path
    s = p.read_text()
    if "def open_more(" in s:
        print("already helper", path)
        return
    i = s.find("\ndef ")
    if i < 0:
        fail.append("helper %s: no def" % path)
        return
    p.write_text(s[:i] + "\n" + HELP + s[i:])
    print("patched helper", path)


for t in ("test_share_pw.py", "test_ios_pw.py", "test_pdf_pw.py", "test_trim_pw.py"):
    add_helper(t)
sub("test_share_pw.py", '''                jp.fill("#endAt", end_local)''',
    '''                open_more(jp); jp.fill("#endAt", end_local)''', "share fill")
sub("test_share_pw.py", '''              jp.is_visible("#endAt") and not jp.is_visible("#hold")''',
    '''              (open_more(jp) or True) and jp.is_visible("#endAt") and not jp.is_visible("#hold")''', "share visible")
sub("test_ios_pw.py", '''                jp.click("#partSecs button:has-text('3 s')")''',
    '''                open_more(jp); jp.click("#partSecs button:has-text('3 s')")''', "ios partSecs")
sub("test_pdf_pw.py", '''                jp.click("#partSecs button:has-text('3 s')")''',
    '''                open_more(jp); jp.click("#partSecs button:has-text('3 s')")''', "pdf partSecs")
sub("test_trim_pw.py", '''            jp.click("label[for=holdView]")''',
    '''            open_more(jp); jp.click("label[for=holdView]")''', "trim holdView")

if fail:
    print("FAILED:", *fail, sep="\n  ")
    sys.exit(1)
print("all ok")
