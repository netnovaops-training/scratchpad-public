"""patch_case.py - 4b leftovers into case_page.py: owner-only Technician notes editor + Pictures (upload/view/remove).
Run in this folder on the live copy of case_page.py. Each replace must match exactly once, or nothing is written."""
import pathlib

p = pathlib.Path("case_page.py")
s = p.read_text(encoding="utf-8")


def rep(a, b):
    global s
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b)


rep('''This slice is READ-ONLY. Not built yet (later 4b slices): the owner-only Technician notes editor (needs a POST
route + CSRF rules like todo_api's /api/answer), pictures upload, the closed-ticket PDF (part 5, on the Pi).''',
'''4b leftovers (2026-12-06 22:xx): the owner-only Technician notes editor and Pictures. WAS read-only (slice 1).
    POST /api/case/<ID>/note        {"text", "kind"}  -> tickets_lib.note(NAME, "(Jason) text", kind): one History
                                    line that JASON_RE files under Jason's notes; kind tags it as scope added
    POST /api/case/<ID>/pic         raw image body (png/jpeg/webp/gif, <= 8 MB, type from the magic bytes, NOT from
                                    the Content-Type header or a file name; SVG refused: it can carry script)
    POST /api/case/<ID>/pic-remove  {"file"}  -> moved to .removed/ (never deleted)
    GET  /api/case/<ID>/pic/<file>  the picture; <file> must match PIC_NAME, so no path ever reaches the disk
Pictures live in ~/ticket-stats/pics/<ID>/ (700, outside the git repo so images never bloat it). Owner-only because
todo_api's allowed() refuses everyone but Jason before any route runs; POSTs also need Sec-Fetch-Site same-origin.
Not built yet: the closed-ticket PDF (part 5, on the Pi), bold "what changed" from Jason's notes.''')

rep('''import json
import pathlib
import re
import subprocess
import sys
''', '''import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
''')

rep('''PROBLEM_RE = re.compile(''', '''PICS = pathlib.Path.home() / "ticket-stats" / "pics"
PIC_MAX = 8 * 1024 * 1024          # one phone photo is 2-5 MB; Caddy's /todo route has no body limit of its own
PIC_PER_TICKET = 60
PIC_NAME = re.compile(r"[0-9a-f]{16}\\.(png|jpg|gif|webp)")
PIC_TYPE = {"png": "image/png", "jpg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}
NOTE_MAX = 600                     # Jason 12-06: notes are 1-2 sentences, maybe a link
PROBLEM_RE = re.compile(''')

rep('''def case(tid):''', '''def pic_kind(b):
    """Image type from the first bytes, or None. The browser's Content-Type and the file name are never trusted."""
    if b.startswith(b"\\x89PNG\\r\\n\\x1a\\n"):
        return "png"
    if b.startswith(b"\\xff\\xd8\\xff"):
        return "jpg"
    if b[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return "webp"
    return None


def pics(tid):
    """Pictures of one ticket, oldest first: [{"file", "kb"}]."""
    d = PICS / str(tid)
    if not d.is_dir():
        return []
    fs = sorted((f for f in d.iterdir() if f.is_file() and PIC_NAME.fullmatch(f.name)), key=lambda f: f.stat().st_mtime)
    return [{"file": f.name, "kb": round(f.stat().st_size / 1024)} for f in fs]


def save_pic(tid, data):
    """(code, json) after storing one upload. Name = first 16 hex of its sha256, so a repeat upload is a no-op."""
    name = name_for(tid)
    if not name:
        return 404, '{"error":"no ticket with that number"}'
    kind = pic_kind(data)
    if not kind:
        return 415, '{"error":"only png, jpeg, webp or gif pictures"}'
    d = PICS / str(tid)
    fn = hashlib.sha256(data).hexdigest()[:16] + "." + kind
    if (d / fn).exists():
        return 200, json.dumps({"ok": True, "file": fn, "dup": True})
    if len(pics(tid)) >= PIC_PER_TICKET:
        return 409, '{"error":"this ticket already has the most pictures allowed (60)"}'
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = d / (".up-" + fn)
    with open(tmp, "wb") as f:
        f.write(data)
    os.chmod(tmp, 0o600)
    os.replace(tmp, d / fn)
    tl.note(name, f"(Jason) Picture added: {fn} ({round(len(data) / 1024)} KB)")
    return 200, json.dumps({"ok": True, "file": fn})


def remove_pic(tid, fn):
    """Move one picture to .removed/ (kept, never deleted)."""
    name = name_for(tid)
    if not name or not isinstance(fn, str) or not PIC_NAME.fullmatch(fn) or not (PICS / str(tid) / fn).is_file():
        return 404, '{"error":"no such picture"}'
    trash = PICS / str(tid) / ".removed"
    trash.mkdir(exist_ok=True, mode=0o700)
    os.replace(PICS / str(tid) / fn, trash / fn)
    tl.note(name, f"(Jason) Picture removed: {fn}")
    return 200, '{"ok":true}'


def add_note(tid, text, kind):
    """One Jason note as a History line. kind '' or one of tickets_lib.NOTE_KINDS."""
    name = name_for(tid)
    if not name:
        return 404, '{"error":"no ticket with that number"}'
    text = re.sub(r"\\s+", " ", str(text or "")).strip()
    kind = str(kind or "")
    if not text:
        return 400, '{"error":"empty note"}'
    if len(text) > NOTE_MAX:
        return 400, json.dumps({"error": f"keep it under {NOTE_MAX} characters"})
    if kind and kind not in tl.NOTE_KINDS:
        return 400, '{"error":"bad kind"}'
    tl.note(name, "(Jason) " + text, kind)
    return 200, '{"ok":true}'


def handle_post(path, body):
    """JSON POSTs (todo_api has already checked owner, same-origin and parsed the JSON body). None = not ours."""
    m = re.fullmatch(r"/api/case/(\\d{1,6})/(note|pic-remove)", path)
    if not m:
        return None
    tid = int(m.group(1))
    if m.group(2) == "note":
        return add_note(tid, body.get("text"), body.get("kind"))
    return remove_pic(tid, body.get("file"))


def handle_upload(path, length, rfile):
    """Raw-body picture upload. None = not ours. length = the Content-Length header (already an int)."""
    m = re.fullmatch(r"/api/case/(\\d{1,6})/pic", path)
    if not m:
        return None
    if length <= 0:
        return 400, '{"error":"empty upload"}'
    if length > PIC_MAX:
        return 413, '{"error":"picture over 8 MB"}'
    return save_pic(int(m.group(1)), rfile.read(length))


def case(tid):''')

rep('''        "sources": urls,
    }''', '''        "sources": urls, "pics": pics(tid), "note_kinds": list(tl.NOTE_KINDS), "note_max": NOTE_MAX,
    }''')

rep('''    m = re.fullmatch(r"/api/case/(\\d{1,6})", path)
    if m:''', '''    m = re.fullmatch(r"/api/case/(\\d{1,6})/pic/([0-9a-f]{16}\\.(?:png|jpg|gif|webp))", path)
    if m:
        f = PICS / m.group(1) / m.group(2)
        if not f.is_file():
            return 404, '{"error":"no such picture"}', "application/json"
        return 200, f.read_bytes(), PIC_TYPE[m.group(2).rsplit(".", 1)[1]]
    m = re.fullmatch(r"/api/case/(\\d{1,6})", path)
    if m:''')

# --- page CSS ---
rep('''.empty{color:var(--dim);font-style:italic}''', '''.empty{color:var(--dim);font-style:italic}
form.note{display:grid;gap:8px;margin-top:14px;padding-top:12px;border-top:1px solid var(--line)}
textarea,select,button.btn{font:inherit;color:var(--ink);background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:8px}
textarea{min-height:5rem;resize:vertical;width:100%}
.row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
button.btn{cursor:pointer;min-height:36px;padding:6px 14px;background:var(--accent);color:var(--on);border-color:var(--accent);font-weight:600}
button.btn.ghost{background:transparent;color:var(--ink);border-color:var(--line);font-weight:500}
button.btn:active{transform:scale(.96)}button.btn:disabled{opacity:.6;cursor:progress}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:10px;margin:0 0 12px}
figure{margin:0;border:1px solid var(--line);border-radius:10px;overflow:hidden;background:var(--bg)}
figure img{display:block;width:100%;aspect-ratio:4/3;object-fit:cover;outline:1px solid rgba(0,0,0,.08);outline-offset:-1px}
figcaption{display:flex;justify-content:space-between;align-items:center;gap:6px;padding:4px 6px;font-size:.78rem;color:var(--dim)}
figcaption button{all:unset;cursor:pointer;color:var(--red);padding:4px;min-height:24px}
figcaption button:focus-visible{outline:2px solid var(--accent)}''')

# --- JS: notes editor ---
rep('''  nt.append(el("p","small","Technician notes editor: not built yet (later 4b slice)."));''',
'''  nt.append(noteForm(c));''')

rep('''  const pi=el("div");pi.append(empty("No pictures yet."));''', '''  const pi=picsTab(c);''')

rep('''async function load(){''', '''async function post(url,body,type){const r=await fetch(url,{method:"POST",headers:{"Content-Type":type||"application/json"},
  body:type?body:JSON.stringify(body)});let j={};try{j=await r.json()}catch(e){}if(!r.ok)throw new Error(j.error||("HTTP "+r.status));return j}
function reloadTo(tab){location.hash=tab;location.reload()}
// Technician notes (4b, owner-only: todo_api refuses anyone but Jason). Saved as one History line "(Jason) text".
function noteForm(c){const f=el("form","note");f.noValidate=true;
  const lab=el("label",null,"Add a technician note (1\\u20132 sentences; a link is fine)");lab.htmlFor="nt-text";
  const ta=el("textarea");ta.id="nt-text";ta.maxLength=c.note_max;ta.required=true;
  const kl=el("label",null,"Counts as");kl.htmlFor="nt-kind";const ks=el("select");ks.id="nt-kind";
  ks.append(new Option("just a note",""));c.note_kinds.forEach(k=>ks.append(new Option(k==="problem"?"problem hit":"scope added: "+k,k)));
  const b=el("button","btn","Save note");b.type="submit";const st=el("span","small");st.setAttribute("role","status");
  const left=el("span","small");const upd=()=>left.textContent=(c.note_max-ta.value.length)+" left";ta.oninput=upd;upd();
  const r1=el("div","row");r1.append(kl,ks);const r2=el("div","row");r2.append(b,left,st);f.append(lab,ta,r1,r2);
  f.onsubmit=async e=>{e.preventDefault();if(!ta.value.trim()){st.textContent="Write something first.";ta.focus();return}
    b.disabled=true;st.textContent="Saving\\u2026";
    try{await post("/todo/api/case/"+c.id+"/note",{text:ta.value,kind:ks.value});reloadTo("notes")}
    catch(er){st.textContent="Not saved: "+er.message;b.disabled=false}};
  return f}
// Pictures (4b). The server checks the type from the file's first bytes; accept= only filters the picker.
function picsTab(c){const w=el("div");
  if(c.pics.length){const g=el("div","grid");c.pics.forEach((p,i)=>{const fg=el("figure");const a=el("a");
      a.href="/todo/api/case/"+c.id+"/pic/"+p.file;a.target="_blank";a.rel="noopener";const im=el("img");im.src=a.href;
      im.alt="Picture "+(i+1)+" for ticket #"+c.id;im.loading="lazy";a.append(im);
      const cap=el("figcaption");const rm=el("button",null,"Remove");rm.type="button";rm.setAttribute("aria-label","Remove picture "+(i+1));
      rm.onclick=async()=>{if(rm.dataset.sure!=="1"){rm.dataset.sure="1";rm.textContent="Sure? Remove";return}
        rm.textContent="Removing\\u2026";try{await post("/todo/api/case/"+c.id+"/pic-remove",{file:p.file});reloadTo("pictures")}
        catch(er){rm.textContent="Failed: "+er.message}};
      cap.append(el("span",null,"#"+(i+1)+" \\u00B7 "+p.kb+" KB"),rm);fg.append(a,cap);g.append(fg)});w.append(g)}
  else w.append(empty("No pictures yet."));
  const lab=el("label","btn ghost","Add pictures");const inp=el("input");inp.type="file";inp.multiple=true;
  inp.accept="image/png,image/jpeg,image/webp,image/gif";inp.id="pic-in";lab.htmlFor="pic-in";
  inp.style.cssText="position:absolute;width:1px;height:1px;opacity:0";const st=el("span","small");st.setAttribute("role","status");
  inp.onchange=async()=>{const fs=[...inp.files];let n=0;for(const f of fs){st.textContent="Uploading "+(++n)+" of "+fs.length+"\\u2026";
      if(f.size>8*1024*1024){st.textContent=f.name+" is over 8 MB.";return}
      try{await post("/todo/api/case/"+c.id+"/pic",f,f.type||"application/octet-stream")}catch(er){st.textContent=f.name+": "+er.message;return}}
    reloadTo("pictures")};
  const r=el("div","row");lab.style.cssText="display:inline-flex;align-items:center;cursor:pointer;border:1px solid var(--line);border-radius:8px;padding:6px 14px;min-height:36px";
  r.append(lab,inp,el("span","small","PNG, JPEG, WebP or GIF, up to 8 MB each."),st);w.append(r);return w}
async function load(){''')

p.write_bytes(s.encode("utf-8"))
print("patched case_page.py")
