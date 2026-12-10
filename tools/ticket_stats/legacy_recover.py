#!/usr/bin/env python3
"""legacy_recover.py - rebuild per-session and per-ticket work stats from the PC's Claude Code session logs.

Why (Jason 2026-12-06): every ticket should show its stopwatch, code changes (+/- lines per language), files, tool and
script runs, tokens and cost, links used for research, and the files it made. Work done before the ticket system
recorded any of that (the 252 sessions from 2026-11-11 to 12-06) is recovered here and tagged #legacy.

Reads  ~/.claude/projects/*/<session>.jsonl  (+ <session>/subagents/*.jsonl, whose tokens and tools count for the
       parent session). Nothing is changed there.
Writes out/sessions.json   one record per session (title, start/end, active minutes, tokens, tools, lines, files,
                           links, tickets touched)
       out/tickets.json    the same counters per ticket (work goes to the ticket a session last named in a tool call:
                           a new-style name like P2-OPS-x, or an old T-number mapped through migration-map.tsv);
                           work before any ticket is named goes to "legacy:<session id>"
       out/summary.txt     what was recovered and how well it fits the ticket template
Privacy: runs on the PC only. Records keep counts, file paths and links; no chat text except the session title. URL
query values whose names look secret (key, token, sig, auth, password, code, secret) are replaced by REDACTED.
Cost: prices.json (USD per million tokens per model). Missing model = cost left null; nothing is guessed.
Usage: python legacy_recover.py [--since 2026-11-01]
OUTCOME: see out/summary.txt and README.md next to this file.
"""
import argparse
import collections
import difflib
import glob
import json
import os
import pathlib
import re
import urllib.parse
from datetime import datetime

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"
NAME_RE = re.compile(r"\bP[0-3]-(?:SEC|DB|API|OPS|UI|NET|BAK|DOC)-[a-z0-9]+(?:-[a-z0-9]+)*\b")
TNUM_RE = re.compile(r"\bT(\d{4})\b")
URL_RE = re.compile(r"https?://[^\s\"'<>)\]}`\\]+")
PY_RE = re.compile(r"\bpython[0-9.]*(?:\.exe)?\s+(?:-[A-Za-z]+\s+)*([^\s\"';|&]+\.py)\b")
SECRET_Q = re.compile(r"(key|token|sig|auth|pass|code|secret|session|cred)", re.I)
# Round 6 (12-08): what may switch the ticket a session's work is credited to (see process()).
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
GAP_CAP_S = 300          # a pause longer than 5 min between log entries does not count as active time
LANG = {".py": "py", ".sh": "bash", ".bash": "bash", ".ps1": "powershell", ".js": "js", ".mjs": "js", ".ts": "ts",
        ".css": "css", ".html": "html", ".md": "md", ".rs": "rust", ".toml": "toml", ".yml": "yaml", ".yaml": "yaml",
        ".json": "json", ".sql": "sql", ".cmd": "cmd", ".txt": "txt"}


def lang_of(path):
    """File extension -> language key; Caddyfiles have none, so they are matched by name."""
    p = path.lower()
    if "caddyfile" in p:
        return "caddy"
    if "dockerfile" in p:
        return "docker"
    return LANG.get(os.path.splitext(p)[1], "other")


def clean_url(u):
    """Strip trailing punctuation and redact secret-looking query values."""
    u = u.rstrip(".,;:!?")
    try:
        sp = urllib.parse.urlsplit(u)
    except ValueError:
        return None
    if not sp.netloc or sp.hostname in ("127.0.0.1", "localhost"):
        return None
    q = [(k, "REDACTED" if SECRET_Q.search(k) else v) for k, v in urllib.parse.parse_qsl(sp.query, keep_blank_values=True)]
    return urllib.parse.urlunsplit((sp.scheme, sp.netloc, sp.path, urllib.parse.urlencode(q), ""))


def load_map():
    """Old T-number -> ticket name, from the 12-01 cut-over (T-numbers retired that day)."""
    m = {}
    f = HERE / "migration-map.tsv"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines()[1:]:
            a, _, b = line.partition("\t")
            if a and b:
                m[a.strip()] = b.strip()
    return m


def new_bucket():
    """Empty counters for one session or ticket."""
    return {"active_s": 0, "tokens": collections.Counter(), "by_model": {}, "tools": collections.Counter(),
            "shell": 0, "scripts": collections.Counter(), "lines": {}, "files_edited": set(), "files_read": collections.Counter(),
            "links": set(), "searches": set(), "made": set(), "sessions": set(), "first": None, "last": None}


def add_lines(b, path, plus, minus):
    lg = lang_of(path)
    cur = b["lines"].setdefault(lg, [0, 0])
    cur[0] += plus
    cur[1] += minus


def diff_count(old, new):
    """(+added, -removed) lines between two strings."""
    plus = minus = 0
    for d in difflib.ndiff((old or "").splitlines(), (new or "").splitlines()):
        if d.startswith("+ "):
            plus += 1
        elif d.startswith("- "):
            minus += 1
    return plus, minus


def ts(s):
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None


def entries(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                yield json.loads(line)
            except ValueError:
                continue


def tool_text(inp):
    """The parts of a tool input that can name a ticket, a script or a link."""
    return " ".join(str(inp.get(k, "")) for k in ("command", "url", "query", "file_path", "prompt", "description"))


def process(files, tmap, since):
    """(sessions, tickets, notes) from the session logs; see the module doc and STRONG_RE for how work is credited."""
    sessions, tickets, notes = {}, collections.defaultdict(new_bucket), collections.defaultdict(list)
    for main in files:
        sid = pathlib.Path(main).stem
        sub = glob.glob(os.path.join(os.path.dirname(main), sid, "subagents", "*.jsonl"))
        s = new_bucket()
        s.update({"id": sid, "project": pathlib.Path(main).parent.name, "title": "", "first_prompt": "",
                  "tickets": collections.Counter()})
        current = f"legacy:{sid}"
        signal_t = None   # time of the last strong signal for `current`
        seen_msg = set()
        last_t = None
        for part_i, f in enumerate([main] + sub):
            is_sub = part_i > 0
            last_t = None
            for d in entries(f):
                if d.get("type") == "custom-title" and d.get("customTitle") and not is_sub:
                    s["title"] = d["customTitle"]
                t = ts(d.get("timestamp", ""))
                if t:
                    if since and t.date().isoformat() < since:
                        continue
                    s["first"] = min(filter(None, [s["first"], t]))
                    s["last"] = max(filter(None, [s["last"], t]))
                    if last_t and not is_sub:
                        gap = (t - last_t).total_seconds()
                        if 0 < gap <= GAP_CAP_S:
                            s["active_s"] += gap
                            tickets[current]["active_s"] += gap
                    last_t = t
                    if not is_sub and signal_t and not current.startswith("legacy:") and (t - signal_t).total_seconds() > EXPIRE_S:
                        current, signal_t = f"legacy:{sid}", None   # round 6: credit expires
                    tb = tickets[current]
                    tb["first"] = min(filter(None, [tb["first"], t]))
                    tb["last"] = max(filter(None, [tb["last"], t]))
                m = d.get("message")
                if not isinstance(m, dict):
                    continue
                role = m.get("role")
                content = m.get("content")
                if role == "user" and not is_sub:
                    txt = content if isinstance(content, str) else " ".join(
                        c.get("text", "") for c in (content or []) if isinstance(c, dict) and c.get("type") == "text")
                    txt = strip_blocks(txt or "")   # round 6: reminders / pasted text name tickets Jason did not
                    if txt and not txt.startswith(("Caveat", "[Request", "This session is being continued")):
                        if not s["first_prompt"]:
                            s["first_prompt"] = re.sub(r"\s+", " ", txt)[:140]
                        named = list(dict.fromkeys(NAME_RE.findall(txt) + [tmap[f"T{n}"] for n in TNUM_RE.findall(txt) if f"T{n}" in tmap]))
                        if 0 < len(named) <= 2:   # Jason named the ticket: strong signal
                            current, signal_t = named[-1], t or signal_t
                            s["tickets"][current] += 1
                        add_note(notes, current, "you", scrub(txt, 300))
                if role == "assistant":
                    u, mid = m.get("usage") or {}, m.get("id")
                    if u and mid not in seen_msg:
                        seen_msg.add(mid)
                        model = m.get("model", "?")
                        for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"):
                            v = int(u.get(k) or 0)
                            for b in (s, tickets[current]):
                                b["tokens"][k] += v
                                b["by_model"].setdefault(model, collections.Counter())[k] += v
                if not isinstance(content, list):
                    continue
                for c in content:
                    if not isinstance(c, dict):
                        continue
                    if c.get("type") == "tool_use":
                        name, inp = c.get("name", "?"), c.get("input") or {}
                        txt = tool_text(inp)
                        names = list(dict.fromkeys(NAME_RE.findall(txt) + [tmap[f"T{n}"] for n in TNUM_RE.findall(txt) if f"T{n}" in tmap]))
                        # the ticket file counts only when opened or changed by Read/Edit/Write; a grep / sed peek in a
                        # shell does not (12-08: one grep gave P1-DOC-unified-folder-structure 970M tokens)
                        strong = STRONG_RE.findall(txt) + (FILE_RE.findall(str(inp.get("file_path", "")))
                                                           if name in ("Read", "Edit", "Write") else [])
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
                                add_note(notes, current, "tool", scrub(f"{name}: {inp['description']}", 140))
                        b2 = (s, tickets[current])
                        for b in b2:
                            b["tools"][name] += 1
                            b["sessions"].add(sid)
                        if name in ("Bash", "PowerShell"):
                            for b in b2:
                                b["shell"] += 1
                                for py in PY_RE.findall(inp.get("command", "")):
                                    b["scripts"][os.path.basename(py)] += 1
                        if name == "Edit":
                            p, m_ = diff_count(inp.get("old_string"), inp.get("new_string"))
                            for b in b2:
                                add_lines(b, inp.get("file_path", ""), p, m_)
                                b["files_edited"].add(inp.get("file_path", ""))
                        elif name == "Write":
                            n = len((inp.get("content") or "").splitlines())
                            for b in b2:
                                add_lines(b, inp.get("file_path", ""), n, 0)
                                b["files_edited"].add(inp.get("file_path", ""))
                                b["made"].add(inp.get("file_path", ""))
                        elif name == "Read":
                            for b in b2:
                                b["files_read"][inp.get("file_path", "")] += 1
                        if name == "WebSearch" and inp.get("query"):
                            for b in b2:
                                b["searches"].add(inp["query"][:200])
                        for u_ in URL_RE.findall(txt):
                            cu = clean_url(u_)
                            if cu:
                                for b in b2:
                                    b["links"].add(cu)
                    elif c.get("type") == "text" and role == "assistant":
                        if not is_sub:
                            add_note(notes, current, "claude", scrub(c.get("text", ""), 400))
                        for u_ in URL_RE.findall(c.get("text", "")):
                            cu = clean_url(u_)
                            if cu:
                                s["links"].add(cu)
                                tickets[current]["links"].add(cu)
        if s["first"]:
            sessions[sid] = s
    return sessions, tickets, notes


def strip_blocks(txt):
    """Prompt text without harness blocks (system reminders, command output, pasted text) and tags."""
    t = re.sub(r"(?s)<(system-reminder|command-[a-z-]+|local-command-[a-z-]+|task-notification)>.*?</\1>", " ", str(txt or ""))
    t = re.sub(r"(?s)<pasted_content[^>]*>.*?</pasted_content[^>]*>", " [pasted text] ", t)
    return re.sub(r"<[^>]+>", " ", t).strip()


def scrub(txt, n):
    """Short, single-line, secret-free text or '' (dropped). Emails masked, URL query secrets redacted."""
    t = strip_blocks(txt)   # harness blocks inside a prompt are not Jason's words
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


def cost(by_model, prices):
    """USD from per-model token counts; None if any model has no price (never guessed)."""
    total = 0.0
    for model, c in by_model.items():
        p = prices.get(model)
        if not p:
            return None
        total += sum(c.get(k, 0) * v for k, v in p.items() if not k.startswith("_")) / 1e6
    return round(total, 2)


def to_json(b, prices):
    return {"first": b["first"].isoformat() if b["first"] else None, "last": b["last"].isoformat() if b["last"] else None,
            "active_min": round(b["active_s"] / 60), "tokens": dict(b["tokens"]),
            "tokens_total": sum(b["tokens"].values()), "cost_usd": cost(b["by_model"], prices),
            "models": sorted(b["by_model"]), "tools": dict(b["tools"]), "shell": b["shell"], "scripts": dict(b["scripts"]),
            "lines": b["lines"], "files_edited": sorted(x for x in b["files_edited"] if x),
            "files_read": dict(b["files_read"].most_common()), "links": sorted(b["links"]), "searches": sorted(b["searches"]),
            "made": sorted(x for x in b["made"] if x), "sessions": sorted(b["sessions"])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="")
    a = ap.parse_args()
    prices = {k: v for k, v in json.loads((HERE / "prices.json").read_text()).items() if not k.startswith("_")} if (HERE / "prices.json").exists() else {}
    files = sorted(glob.glob(os.path.expanduser("~/.claude/projects/*/*.jsonl")))
    sessions, tickets, notes = process(files, load_map(), a.since)
    OUT.mkdir(exist_ok=True)
    before = json.loads((OUT / "tickets.json").read_text(encoding="utf-8")) if (OUT / "tickets.json").exists() else {}
    sj = {}
    for sid, s in sessions.items():
        r = to_json(s, prices)
        r.update({"title": s["title"] or s["first_prompt"], "project": s["project"], "tickets": dict(s["tickets"])})
        sj[sid] = r
    tj = {k: to_json(v, prices) for k, v in tickets.items() if v["first"]}
    (OUT / "sessions.json").write_text(json.dumps(sj, indent=1), encoding="utf-8")
    (OUT / "tickets.json").write_text(json.dumps(tj, indent=1), encoding="utf-8")
    # round 6: short scrubbed work notes per ticket for the local-AI summary (ticket_brief.py on the NUC)
    (OUT / "notes.json").write_text(json.dumps({k: [[kd, tx] for _, kd, tx in v] for k, v in notes.items() if v},
                                               indent=1, ensure_ascii=False), encoding="utf-8")
    if before:
        ch = sorted(((before.get(k, {}).get("tokens_total", 0), tj.get(k, {}).get("tokens_total", 0), k)
                     for k in set(before) | set(tj) if not k.startswith("legacy:")), key=lambda x: -abs(x[1] - x[0]))[:10]
        print("biggest token changes (before -> after):")
        for b0, b1, k in ch:
            print(f"  {b0:>14,} -> {b1:>14,}  {k}")
    real = {k: v for k, v in tj.items() if not k.startswith("legacy:")}
    leg = {k: v for k, v in tj.items() if k.startswith("legacy:")}
    tot = lambda d, f: sum(f(v) for v in d.values())  # noqa: E731
    lines = [f"sessions: {len(sj)}  ({min(v['first'] for v in sj.values())[:10]} .. {max(v['last'] for v in sj.values())[:10]})",
             f"sessions with a title: {sum(1 for v in sj.values() if v['title'])}",
             f"sessions that named a ticket: {sum(1 for v in sj.values() if v['tickets'])}",
             f"tickets with recovered work: {len(real)}   legacy buckets (no ticket named): {len(leg)}",
             f"active hours: tickets {tot(real, lambda v: v['active_min']) / 60:.1f}  legacy {tot(leg, lambda v: v['active_min']) / 60:.1f}",
             f"tokens: tickets {tot(real, lambda v: v['tokens_total']):,}  legacy {tot(leg, lambda v: v['tokens_total']):,}",
             f"lines +/-: {tot(tj, lambda v: sum(x[0] for x in v['lines'].values())):,} / {tot(tj, lambda v: sum(x[1] for x in v['lines'].values())):,}",
             f"files made: {len(set(f for v in tj.values() for f in v['made']))}   files edited: {len(set(f for v in tj.values() for f in v['files_edited']))}",
             f"links: {len(set(u for v in tj.values() for u in v['links']))}   web searches: {len(set(q for v in tj.values() for q in v['searches']))}",
             f"cost: {'set prices.json' if any(v['cost_usd'] is None for v in tj.values()) else round(tot(tj, lambda v: v["cost_usd"]), 2)} USD (API-equivalent)"]
    (OUT / "summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
