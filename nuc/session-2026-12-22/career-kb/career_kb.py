#!/usr/bin/env python3
"""career_kb.py (2026-12-22, P1-OPS-career-kb-4-read-only-mcp): one person's Career KB as read-only MCP tools.

One core, two doors, standard library only here:
  stdio  : Claude Code runs `ssh server@100.64.0.10 ~/bin/career-kb-mcp` (Jason's files only, no port).
  hermes : career_mcp_http.py wraps the same KB class on the PC's private compose network; the bearer token picks the
           person, so no tool has a "who" argument a model could fill in wrong (same rule as memory_mcp.py).
Search is sqlite FTS5 built in memory from the .md files at start and again when a file changed (a few hundred small
files, milliseconds), so there is no index file that can go stale. Nothing here can write.
"""
import argparse
import json
import re
import sqlite3
import sys
import time
from pathlib import Path

KINDS = ["guides", "templates", "voice", "skills", "education", "projects", "market", "jobs", "packs", "recruiter", "samples", "evidence"]
MAX = 12000


class KB:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.stamp, self.checked, self.db = None, 0, None

    def files(self):
        return [p for p in self.root.rglob("*.md") if ".git" not in p.parts and not p.is_symlink()]

    def index(self):
        """(Re)build the in-memory index when any file changed; looked at most every 10 s."""
        if self.db and time.time() - self.checked < 10:
            return self.db
        fs = self.files()
        stamp = (len(fs), max((p.stat().st_mtime_ns for p in fs), default=0))
        self.checked = time.time()
        if stamp != self.stamp:
            db = sqlite3.connect(":memory:", check_same_thread=False)
            db.execute("create virtual table kb using fts5(path, kind unindexed, body, tokenize='porter unicode61')")
            for p in fs:
                rel = p.relative_to(self.root).as_posix()
                db.execute("insert into kb values(?,?,?)", (rel, self.kind(rel), p.read_text(encoding="utf-8", errors="replace")))
            self.db, self.stamp = db, stamp
        return self.db

    @staticmethod
    def kind(rel):
        top = rel.split("/")[0]
        return top if "/" in rel else ("recruiter" if top.startswith("recruiter") else top.removesuffix(".md"))

    def get(self, path):
        """One file in full. Only .md files inside the KB; anything else is refused."""
        p = (self.root / str(path)).resolve()
        if not p.is_relative_to(self.root) or p.suffix != ".md" or not p.is_file() or ".git" in p.parts:
            raise ValueError("No such file in this Career KB.")
        return p.read_text(encoding="utf-8", errors="replace")[:MAX]

    def profile(self):
        """Who this person is for a job: recruiter brief, writing voice and skills."""
        return "\n\n".join(self.get(n) for n in ("recruiter-brief.md", "voice.md", "skills.md")
                           if (self.root / n).is_file())[:MAX] or "Nothing in this Career KB yet."

    def search(self, query, kind=""):
        """Best 8 passages for the words (any word may match, better matches first)."""
        words = re.findall(r"[\w+#.]*\w[+#]*", str(query))[:12]
        if not words:
            raise ValueError("Give at least one word to look for.")
        q = " OR ".join('"' + w.replace('"', "") + '"' for w in words)
        if kind and kind not in KINDS:
            raise ValueError("kind must be one of: " + ", ".join(KINDS))
        sql = ("select path, snippet(kb, 2, '', '', ' … ', 40) from kb where kb match ?" + (" and kind = ?" if kind else " and kind <> 'samples'")
               + " order by bm25(kb, 4.0, 0, 1.0) limit 8")
        rows = self.index().execute(sql, (q, kind) if kind else (q,)).fetchall()
        return "\n\n".join(f"[{p}]\n{s}" for p, s in rows) or "Nothing found."

    def jobs(self, status=""):
        """Jobs, best match first: score, status, title, file."""
        out = []
        for p in (self.root / "jobs").glob("*.md"):
            t = p.read_text(encoding="utf-8", errors="replace")
            f = dict(re.findall(r"^- (Status|Match|Group|Apply|Posted): *(.*)$", t.partition("## Posting")[0], re.M))   # header only: a posting can hold a line like "- Apply: ..."
            if status and f.get("Status", "").lower() != str(status).lower():
                continue
            m = re.search(r"\d+", f.get("Match", ""))
            out.append((int(m[0]) if m else 0, f"{f.get('Match', '?')} | {f.get('Status', '?')} | {t.splitlines()[0].lstrip('# ')} | {f.get('Apply', '')} | jobs/{p.name}"))
        return "\n".join(x for _, x in sorted(out, key=lambda x: -x[0])[:40]) or "No jobs with that status."

    def pack(self, job):
        """The newest résumé, cover letter and answers made for one job (file name from jobs_list)."""
        stem = Path(str(job)).name.removesuffix(".md")
        d = (self.root / "packs" / stem).resolve()
        if not d.is_relative_to(self.root / "packs") or not d.is_dir():
            raise ValueError("No pack made for that job yet.")
        return "\n\n".join(f"== {p.name}\n{p.read_text(encoding='utf-8')}" for p in sorted(d.glob("*.md")))[:MAX]

    def trends(self):
        """What the job market asks for now, and which of it this person can not prove yet."""
        return "\n\n".join(self.get(f"market/{n}") for n in ("trends.md", "gaps.md")
                           if (self.root / "market" / n).is_file())[:MAX] or "No market pull has run yet."


S = {"type": "string"}
TOOLS = {  # name: (description, properties, required, call)
    "kb_profile": ("Start here: this person's recruiter brief, writing voice and proven skills.", {}, [], lambda k, a: k.profile()),
    "kb_search": ("Find courses, projects, skills, jobs and packs by words. kind (optional): " + ", ".join(KINDS),
                  {"query": S, "kind": S}, ["query"], lambda k, a: k.search(a["query"], a.get("kind", ""))),
    "kb_get": ("Read one file in full, by the path kb_search shows in [brackets].", {"path": S}, ["path"], lambda k, a: k.get(a["path"])),
    "jobs_list": ("Jobs found, best match first. status (optional): new, packed, sent, applied, skipped, reply.",
                  {"status": S}, [], lambda k, a: k.jobs(a.get("status", ""))),
    "job_pack": ("The résumé, cover letter and answers made for one job (job = file name from jobs_list).",
                 {"job": S}, ["job"], lambda k, a: k.pack(a["job"])),
    "market_trends": ("Skills the job market asks for now, and the gaps.", {}, [], lambda k, a: k.trends()),
}


def handle(kb, m):
    """One JSON-RPC message -> reply dict, or None for a notification."""
    mid, method, p = m.get("id"), m.get("method"), m.get("params") or {}
    ok = lambda r: {"jsonrpc": "2.0", "id": mid, "result": r}  # noqa: E731
    err = lambda c, t: {"jsonrpc": "2.0", "id": mid, "error": {"code": c, "message": t}}  # noqa: E731
    if mid is None:
        return None
    if method == "initialize":
        return ok({"protocolVersion": p.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                   "serverInfo": {"name": "career-kb", "version": "1.0"}})
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": [{"name": n, "description": d, "annotations": {"readOnlyHint": True},
                              "inputSchema": {"type": "object", "properties": pr, "required": rq}} for n, (d, pr, rq, _) in TOOLS.items()]})
    if method == "tools/call":
        if p.get("name") not in TOOLS:
            return err(-32602, "unknown tool")
        a = p.get("arguments") or {}
        missing = [r for r in TOOLS[p["name"]][2] if not a.get(r)]
        try:
            if missing:
                raise ValueError("Missing: " + ", ".join(missing))
            text, bad = TOOLS[p["name"]][3](kb, a), False
        except (ValueError, OSError, sqlite3.Error) as e:
            text, bad = (str(e) if isinstance(e, ValueError) else "That did not work."), True
        return ok({"content": [{"type": "text", "text": text}], "isError": bad})
    return err(-32601, "unknown method")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, help="the person's folder")
    kb = KB(ap.parse_args().root)
    if not kb.root.is_dir():
        sys.exit("career-kb: folder not found")
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            m = json.loads(line)
            r = handle(kb, m) if isinstance(m, dict) else {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "bad request"}}
        except ValueError:
            r = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "bad JSON"}}
        if r:
            print(json.dumps(r, ensure_ascii=True), flush=True)


if __name__ == "__main__":
    main()
