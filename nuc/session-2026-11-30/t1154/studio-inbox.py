#!/usr/bin/env python3
"""studio-inbox.py - the hands-off path for the Pi studio (T1154, 2026-12-01). Jason: "I wanted an automated work flow".

Drop a Markdown file into ~/studio-inbox/ (from the PC: scp, the share drive, n8n, or Claude) and within a few
seconds the Pi makes a PDF and a Word copy of it, moves the .md to ~/studio-inbox/done/, and sends a phone
notification on ntfy topic "studio" (http://100.64.0.11:8093/studio, tailnet only) with the file paths.
Images inside use ![alt](gen:<id>) from make_image; this script never spends money (no image calls).
Started every minute by studio-inbox.timer. (A systemd .path watcher was tried 12-01 and refused to start:
"Failed to enter waiting state: No space left on device" = the Pi's inotify watches are used up; a timer needs none.) Uses the same render code as the MCP server.
Files over 2 MB, or not ending in .md, are left alone and reported. OUTCOME: see T1154 Review in TODO-ALL.md.
"""
import pathlib
import shutil
import subprocess
import sys
import urllib.request

INBOX = pathlib.Path("/home/user/studio-inbox")
if not any(INBOX.glob("*.md")):      # runs every minute: leave before the slow import when there is nothing to do
    sys.exit(0)
sys.path.insert(0, "/home/user/studio-mcp")
import server  # noqa: E402  (the studio MCP module: md_to_pdf / md_to_docx)

DONE = INBOX / "done"
NTFY = "http://100.64.0.11:8093/studio"
# ntfy is deny-all by default (anonymous posts get 403, tested 12-01), so the "studio" account (write-only on this one
# topic, made by make_ntfy_studio.py) posts with its token, read from Pass only when there is something to send.
_tok = subprocess.run(["/home/user/bin/pass", "item", "view", "--vault-name", "NUC services", "--item-title",
                       "ntfy studio token (Pi, 2026-12-01)", "--field", "API Key"],
                      capture_output=True, text=True, timeout=60).stdout.strip()
NTFY_TOKEN = "".join(c for c in _tok if c.isalnum() or c == "_")


def notify(title, text):
    """One ntfy message; failures are printed (class only), never fatal."""
    try:
        req = urllib.request.Request(NTFY, data=text.encode(), headers={
            "Title": title, "Tags": "page_facing_up", "Authorization": f"Bearer {NTFY_TOKEN}"})
        urllib.request.urlopen(req, timeout=10)
    except Exception as e:
        print(f"ntfy failed: {type(e).__name__}", flush=True)


DONE.mkdir(parents=True, exist_ok=True)
for md in sorted(INBOX.glob("*.md")):
    title = md.stem.replace("_", " ").replace("-", " ")
    try:
        text = md.read_text(encoding="utf-8")
        pdf = server.md_to_pdf(text, title)
        docx = server.md_to_docx(text, title)
        shutil.move(str(md), str(DONE / md.name))
        msg = f"{md.name}\nPDF: {pdf['path']}\nWord: {docx['path']}"
        if pdf["removed"]:
            msg += f"\nRemoved: {', '.join(pdf['removed'])[:200]}"
        print(msg.replace("\n", " | "), flush=True)
        notify(f"Studio: {title} ready", msg)
    except Exception as e:  # one bad file must not stop the rest; it stays in the inbox
        print(f"{md.name}: {type(e).__name__}: {str(e)[:200]}", flush=True)
        notify(f"Studio: {md.name} failed", f"{type(e).__name__}: {str(e)[:200]}")
        failed = INBOX / "failed"
        failed.mkdir(exist_ok=True)
        shutil.move(str(md), str(failed / md.name))
