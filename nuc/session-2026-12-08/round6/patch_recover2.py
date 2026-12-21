"""patch_recover2.py - round 6 follow-up (12-08): the ticket file counts only via Read/Edit/Write (a grep peek gave
P1-DOC-unified-folder-structure 970M tokens), and prompt blocks (reminders, pasted text) are stripped before a prompt
can name a ticket. Run: py -3.14 -I patch_recover2.py"""
import pathlib

p = pathlib.Path("D:/scratchpad/tools/ticket_stats/legacy_recover.py")
s = p.read_text(encoding="utf-8")


def sub(a, b):
    """Replace one exact unique block."""
    global s
    assert s.count(a) == 1, a[:60]
    s = s.replace(a, b)


sub(r'''                        strong = STRONG_RE.findall(txt) + FILE_RE.findall(txt)''',
    r'''                        # the ticket file counts only when opened or changed by Read/Edit/Write; a grep / sed peek in a
                        # shell does not (12-08: one grep gave P1-DOC-unified-folder-structure 970M tokens)
                        strong = STRONG_RE.findall(txt) + (FILE_RE.findall(str(inp.get("file_path", "")))
                                                           if name in ("Read", "Edit", "Write") else [])''')
sub(r'''                    txt = re.sub(r"<[^>]+>", " ", txt or "").strip()
                    if txt and not txt.startswith(("Caveat", "[Request", "This session is being continued")):''',
    r'''                    txt = strip_blocks(txt or "")   # round 6: reminders / pasted text name tickets Jason did not
                    if txt and not txt.startswith(("Caveat", "[Request", "This session is being continued")):''')
i = s.index("def scrub(txt, n):")
j = s.index('    t = re.sub(r"\\s+", " ", t).strip()', i)
s = s[:i] + r'''def strip_blocks(txt):
    """Prompt text without harness blocks (system reminders, command output, pasted text) and tags."""
    t = re.sub(r"(?s)<(system-reminder|command-[a-z-]+|local-command-[a-z-]+|task-notification)>.*?</\1>", " ", str(txt or ""))
    t = re.sub(r"(?s)<pasted_content[^>]*>.*?</pasted_content[^>]*>", " [pasted text] ", t)
    return re.sub(r"<[^>]+>", " ", t).strip()


def scrub(txt, n):
    """Short, single-line, secret-free text or '' (dropped). Emails masked, URL query secrets redacted."""
    t = strip_blocks(txt)   # harness blocks inside a prompt are not Jason's words
''' + s[j:]
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
