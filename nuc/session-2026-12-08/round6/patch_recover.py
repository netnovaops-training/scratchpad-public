"""patch_recover.py - round 6 (2026-12-08) edit of D:/scratchpad/tools/ticket_stats/legacy_recover.py.
1. Session matching: only strong signals switch the ticket (tickets.py <cmd> NAME, a tickets/NAME.md file, a prompt
   naming it); a call naming 3+ tickets never switches; credit expires after 60 min without a signal.
   WAS: any tool call that mentioned a name switched, so 1080 got 962M tokens / $401 and ~200 junk links.
2. out/notes.json: per ticket up to 40 short scrubbed work notes (prompts, replies, note/close evidence, tool + file).
3. Before/after table of the 10 biggest token changes against the previous tickets.json.
Run: py -3.14 -I patch_recover.py
"""
import pathlib
import shutil

p = pathlib.Path("D:/scratchpad/tools/ticket_stats/legacy_recover.py")
shutil.copy(p, p.with_suffix(".py.bak-r6"))
s = p.read_text(encoding="utf-8")


def sub(a, b):
    """Replace one exact unique block."""
    global s
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b)


sub('''GAP_CAP_S = 300''', r'''# Round 6 (12-08): what may switch the ticket a session's work is credited to (see process()).
STRONG_RE = re.compile(r"tickets(?:_v2)?\.py\s+(?:show|note|close|status|part|parts|part-add|resume|prompt|answer|reopen|"
                       r"rename|address)\s+['\"]?(P[0-3]-[A-Z]+-[a-z0-9-]+)")
FILE_RE = re.compile(r"tickets/(P[0-3]-[A-Z]+-[a-z0-9-]+)\.md")
NOTE_RE = re.compile(r"tickets(?:_v2)?\.py\s+(?:note|close)\s+\S+\s+(['\"])(.{8,600}?)\1", re.S)
EXPIRE_S = 3600          # credit goes back to legacy:<session> after 60 min with no signal for the current ticket
NOTES_MAX = 40
# notes scrub: an item that still looks secret after masking is dropped, never kept
SECRET_ITEM = re.compile(r"(?i)\b[A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSW(?:OR)?D|PWD|AUTH|COOKIE|BEARER)[A-Z0-9_]*\s*[=:]\s*\S{6,}"
                         r"|\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|AKIA[0-9A-Z]{16}"
                         r"|xox[abprs]-[\w-]{10,}|AIza[0-9A-Za-z_-]{30,}|glpat-[\w-]{20,})|-----BEGIN [A-Z ]*PRIVATE KEY"
                         r"|[A-Za-z0-9+/_=-]{40,}")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
GAP_CAP_S = 300''')

sub('''def cost(by_model, prices):''', r'''def scrub(txt, n):
    """Short, single-line, secret-free text or '' (dropped). Emails masked, URL query secrets redacted."""
    t = re.sub(r"(?s)<(system-reminder|command-[a-z-]+|local-command-[a-z-]+|task-notification)>.*?</\1>",
               " ", str(txt or ""))   # harness blocks inside a prompt are not Jason's words
    t = re.sub(r"(?s)<pasted_content[^>]*>.*?</pasted_content[^>]*>", " [pasted text] ", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    t = URL_RE.sub(lambda m: clean_url(m.group(0)) or "[link]", t)
    t = EMAIL.sub("[email]", t)
    if not t or SECRET_ITEM.search(t):
        return ""
    return t[:n] + ("..." if len(t) > n else "")


def add_note(notes, ticket, kind, text):
    """Append one work note to a ticket (consecutive duplicates skipped, newest NOTES_MAX kept)."""
    if not text or ticket.startswith("legacy:"):
        return
    q = notes[ticket]
    if q and q[-1][1:] == [kind, text]:
        return
    q.append([None, kind, text])
    if len(q) > NOTES_MAX:
        del q[0]


def cost(by_model, prices):''')

# process(): signals, expiry, notes
sub('''def process(files, tmap, since):
    sessions, tickets = {}, collections.defaultdict(new_bucket)''', '''def process(files, tmap, since):
    """(sessions, tickets, notes) from the session logs; see the module doc and STRONG_RE for how work is credited."""
    sessions, tickets, notes = {}, collections.defaultdict(new_bucket), collections.defaultdict(list)''')
sub('''        current = f"legacy:{sid}"
        seen_msg = set()''', '''        current = f"legacy:{sid}"
        signal_t = None   # time of the last strong signal for `current`
        seen_msg = set()''')
sub('''                    last_t = t
                    tb = tickets[current]''', '''                    last_t = t
                    if not is_sub and signal_t and not current.startswith("legacy:") and (t - signal_t).total_seconds() > EXPIRE_S:
                        current, signal_t = f"legacy:{sid}", None   # round 6: credit expires
                    tb = tickets[current]''')
sub('''                if role == "user" and not is_sub and not s["first_prompt"]:
                    txt = content if isinstance(content, str) else " ".join(
                        c.get("text", "") for c in (content or []) if isinstance(c, dict) and c.get("type") == "text")
                    txt = re.sub(r"<[^>]+>", " ", txt or "").strip()
                    if txt and not txt.startswith(("Caveat", "[Request")):
                        s["first_prompt"] = re.sub(r"\\s+", " ", txt)[:140]''', '''                if role == "user" and not is_sub:
                    txt = content if isinstance(content, str) else " ".join(
                        c.get("text", "") for c in (content or []) if isinstance(c, dict) and c.get("type") == "text")
                    txt = re.sub(r"<[^>]+>", " ", txt or "").strip()
                    if txt and not txt.startswith(("Caveat", "[Request", "This session is being continued")):
                        if not s["first_prompt"]:
                            s["first_prompt"] = re.sub(r"\\s+", " ", txt)[:140]
                        named = list(dict.fromkeys(NAME_RE.findall(txt) + [tmap[f"T{n}"] for n in TNUM_RE.findall(txt) if f"T{n}" in tmap]))
                        if 0 < len(named) <= 2:   # Jason named the ticket: strong signal
                            current, signal_t = named[-1], t or signal_t
                            s["tickets"][current] += 1
                        add_note(notes, current, "you", scrub(txt, 300))''')
sub('''                        names = NAME_RE.findall(txt) + [tmap[f"T{n}"] for n in TNUM_RE.findall(txt) if f"T{n}" in tmap]
                        if names and not is_sub:
                            current = names[-1]
                            s["tickets"][current] += 1''', '''                        names = list(dict.fromkeys(NAME_RE.findall(txt) + [tmap[f"T{n}"] for n in TNUM_RE.findall(txt) if f"T{n}" in tmap]))
                        strong = STRONG_RE.findall(txt) + FILE_RE.findall(txt)
                        old_t = [n for n in names if not NAME_RE.fullmatch(n)] if False else []
                        if not is_sub and len(names) <= 2:
                            # round 6: a tickets.py command or the ticket file switches; an old T-number (pre 12-01 tooling)
                            # mentioned alone also does. A mention of the CURRENT ticket only renews its credit.
                            pick = strong[-1] if strong else (names[-1] if names and TNUM_RE.search(txt) else None)
                            if pick:
                                current, signal_t = pick, last_t or signal_t
                                s["tickets"][current] += 1
                            elif current in names:
                                signal_t = last_t or signal_t
                        if not is_sub:
                            for _q, ev in NOTE_RE.findall(inp.get("command", "") if isinstance(inp.get("command"), str) else ""):
                                add_note(notes, current, "note", scrub(ev, 400))
                            fp = inp.get("file_path") or ""
                            if name in ("Edit", "Write", "Read") and fp:
                                add_note(notes, current, "tool", f"{name} {os.path.basename(fp)}")
                            elif name in ("Bash", "PowerShell") and inp.get("description"):
                                add_note(notes, current, "tool", scrub(f"{name}: {inp['description']}", 140))''')
sub('''                    elif c.get("type") == "text" and role == "assistant":
                        for u_ in URL_RE.findall(c.get("text", "")):''', '''                    elif c.get("type") == "text" and role == "assistant":
                        if not is_sub:
                            add_note(notes, current, "claude", scrub(c.get("text", ""), 400))
                        for u_ in URL_RE.findall(c.get("text", "")):''')
sub('''        if s["first"]:
            sessions[sid] = s
    return sessions, tickets''', '''        if s["first"]:
            sessions[sid] = s
    return sessions, tickets, notes''')
s = s.replace('''                        old_t = [n for n in names if not NAME_RE.fullmatch(n)] if False else []
''', "")

# main(): notes.json + before/after table
sub('''    sessions, tickets = process(files, load_map(), a.since)
    OUT.mkdir(exist_ok=True)''', '''    sessions, tickets, notes = process(files, load_map(), a.since)
    OUT.mkdir(exist_ok=True)
    before = json.loads((OUT / "tickets.json").read_text(encoding="utf-8")) if (OUT / "tickets.json").exists() else {}''')
sub('''    (OUT / "tickets.json").write_text(json.dumps(tj, indent=1), encoding="utf-8")''', '''    (OUT / "tickets.json").write_text(json.dumps(tj, indent=1), encoding="utf-8")
    # round 6: short scrubbed work notes per ticket for the local-AI summary (ticket_brief.py on the NUC)
    (OUT / "notes.json").write_text(json.dumps({k: [[kd, tx] for _, kd, tx in v] for k, v in notes.items() if v},
                                               indent=1, ensure_ascii=False), encoding="utf-8")
    if before:
        ch = sorted(((before.get(k, {}).get("tokens_total", 0), tj.get(k, {}).get("tokens_total", 0), k)
                     for k in set(before) | set(tj) if not k.startswith("legacy:")), key=lambda x: -abs(x[1] - x[0]))[:10]
        print("biggest token changes (before -> after):")
        for b0, b1, k in ch:
            print(f"  {b0:>14,} -> {b1:>14,}  {k}")''')
p.write_text(s, encoding="utf-8", newline="\n")
print("patched", p)
