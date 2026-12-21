"""Pull every script/file/command written for pat (Mom's Pi 4) out of last week's Claude chat logs (2026-12-10).

Jason: pat shows a solid red light and will not boot; he is copying the SD card off to examine the OS and scripts.
This gathers what Claude wrote for pat so the working versions can be compared with the card.
Read-only on the chat logs. Output: one file per Write tool call that targets pat work, plus commands.txt with every
Bash/PowerShell command that touched pat (ssh to 100.64.0.17 / pat, or names its services), in order, with the
chat id and time. Secrets: lines that look like keys/passwords are redacted before writing.
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path("C:/Users/USER/.claude/projects")
CHATS = [
    "C--Users-USER-Projects-deps-wt-jasons-site-ai-stack/fc688ee4-0f1c-4043-92b6-76681549e08f.jsonl",
    "C--Jasons-New-Site-www/142597d3-40d3-4242-9739-cfe5ac3407f1.jsonl",
    "C--Users-USER-Projects-deps-wt-jasons-site-ai-stack/c918fce8-86f4-5962-80a1-df6bcbff53cb.jsonl",
]
OUT = pathlib.Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
PAT = re.compile(r"100\.67\.96\.21|\bdee\b|pat-game|retroarch|printdammit|print-dammit|print_dammit|mom-pi", re.I)
SECRET = re.compile(r"(?i)(password|passwd|secret|token|api[_-]?key|psk|private[_-]?key)\s*[=:]\s*\S{6,}")


def redact(s):
    return SECRET.sub(lambda m: m.group(0).split(m.group(0)[len(m.group(1))])[0] + "=<redacted>", s)


cmds, nfiles = [], 0
for rel in CHATS:
    chat = rel.split("/")[1][:8]
    for line in (ROOT / rel).open(encoding="utf-8", errors="replace"):
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        msg = ev.get("message") or {}
        if msg.get("role") != "assistant" or not isinstance(msg.get("content"), list):
            continue
        ts = (ev.get("timestamp") or "")[:16]
        for part in msg["content"]:
            if part.get("type") != "tool_use":
                continue
            name, inp = part.get("name"), part.get("input") or {}
            if name == "Write" and PAT.search(inp.get("file_path", "") + inp.get("content", "")[:3000]):
                fp = inp["file_path"]
                safe = re.sub(r"[^A-Za-z0-9._-]+", "_", fp.split(":")[-1].strip("/\\"))[-120:]
                (OUT / "files").mkdir(exist_ok=True)
                (OUT / "files" / f"{ts[:10]}_{chat}_{safe}").write_text(redact(inp.get("content", "")), encoding="utf-8")
                nfiles += 1
            elif name in ("Bash", "PowerShell") and PAT.search(inp.get("command", "")):
                cmds.append(f"### {ts} chat {chat} ({name})\n{redact(inp['command'])}\n")
(OUT / "commands.txt").write_text("\n".join(cmds), encoding="utf-8")
print(f"files: {nfiles}, commands: {len(cmds)} -> {OUT}")
