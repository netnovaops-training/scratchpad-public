#!/usr/bin/env python3
"""ticket_web.py - what a ticket touches and which other tickets it connects to (the "spider web"), for the case view.

Jason 2026-12-07 (on the table's raw-Markdown popup): "This is meant for AI to use. I need a human version for me to
review ... like a domain, page, dependency or container or code the ticket affects. I need to know how far the issue
goes, and I want to link them back together to that issue like a spider web, so I am able to find other issues buried
in the pile."

    affects(t)    -> {"domain", "page", "containers", "files", "deps"}: read from the ticket text, nothing guessed
                     beyond exact names (container names come from the NUC compose files' container_name lines).
    related(t)    -> up to 15 other tickets, strongest link first, each with WHY it is linked:
                     names this ticket / named by it (explicit link)       weight 10
                     same container                                       weight 4 each
                     same file                                            weight 4 each
                     same page (Address, all levels)                      weight 3
                     same dependency or CVE id                            weight 3 each
                     same domain (Address first level)                    weight 1
Read-only. Rebuilt only when a ticket file changes (same key as case_page). Used by case_page.case().
"""
import pathlib
import re
from collections import Counter
import sys

sys.path.insert(0, str(pathlib.Path.home() / "nuc-homelab" / "bin"))
import tickets_lib as tl  # noqa: E402
import tickets_v2 as tv  # noqa: E402

COMPOSE = [pathlib.Path.home() / "nuc-homelab" / "docker-compose.yml",
           pathlib.Path.home() / "nuc-homelab" / "ci" / "docker-compose.yml"]
CNAME = re.compile(r"^\s*container_name:\s*['\"]?([A-Za-z0-9_.-]+)", re.M)
# a path-looking token with a file extension, or ~/ and /home paths; kept short (last two parts) for display
FILE_RE = re.compile(r"(?:~|/home/\w+|[A-Za-z]:[\\/])?[\w.\-/\\]*[\w-]+\.(?:py|rs|js|ts|sh|ps1|yml|yaml|toml|json|md|html|css|"
                     r"conf|env|service|timer|Caddyfile|nuc)\b")
CVE_RE = re.compile(r"\bCVE-\d{4}-\d{4,7}\b")
# only a back-quoted name counts ("package `x`"): unquoted matched plain words ("image has", "package swap"), 12-07 test
DEP_RE = re.compile(r"\b(?:crate|package|npm|pip|cargo|image)\s+`([a-z0-9][a-z0-9_.\-/:]{2,60})`", re.I)
COMMON = 0.04   # a file / container / dep named in more than 4% of tickets links nothing (DONE-LOG.md, secret_scan.py)
NAME_IN_TEXT = re.compile(r"\bP[0-3]-[A-Z]+-[a-z0-9-]{4,}\b")
_CACHE = {"key": None, "index": None}


def _containers():
    names = set()
    for p in COMPOSE:
        try:
            names |= set(CNAME.findall(p.read_text("utf-8", "replace")))
        except OSError:
            pass
    return {n for n in names if len(n) >= 4}


def _short(path):
    parts = re.split(r"[\\/]", path)
    return "/".join(parts[-2:]) if len(parts) > 1 else path


def affects(t, containers=None):
    """What this ticket touches, from its own text."""
    containers = containers if containers is not None else _containers()
    text = t["text"]
    addr = tv.address(t)
    words = set(re.findall(r"[A-Za-z0-9_.-]+", text))
    files = sorted({_short(m) for m in FILE_RE.findall(t["fields"].get("Affected Files", "") + "\n" + text)
                    if not m.startswith("http") and ".ts.net" not in m and "tail" not in m})[:25]   # tailnet hostnames
    deps = sorted(set(CVE_RE.findall(text)) | {d.lower() for d in DEP_RE.findall(text)})[:20]
    return {"domain": addr[0] if addr else "", "page": " > ".join(addr[1:]) if len(addr) > 1 else "",
            "address": " > ".join(addr), "containers": sorted(c for c in containers if c in words)[:20],
            "files": files, "deps": deps}


def _index():
    k = (len(list(tl.ROOT.glob("P*.md"))) + len(list(tl.CLOSED.glob("P*.md"))),
         max((f.stat().st_mtime_ns for f in list(tl.ROOT.glob("P*.md")) + list(tl.CLOSED.glob("P*.md"))), default=0))
    if _CACHE["key"] == k:
        return _CACHE["index"]
    cont = _containers()
    idx = []
    for t in tl.all_tickets(closed=True):
        a = affects(t, cont)
        idx.append({"name": t["name"], "id": t["fields"].get("ID", ""), "title": t["fields"].get("Title", ""),
                    "closed": t["closed"], "status": t["fields"].get("Status", ""), "a": a,
                    "mentions": set(NAME_IN_TEXT.findall(t["text"])) - {t["name"]}})
    # drop the names much of the pile shares: they made every ticket look related (first test 12-07: DONE-LOG.md,
    # secret_scan.py, docker-compose.yml and the container "find" linked almost everything)
    for key in ("containers", "files", "deps"):
        n = Counter(v for x in idx for v in set(x["a"][key]))
        common = {v for v, c in n.items() if c > COMMON * len(idx)}
        for x in idx:
            x["a"][key] = [v for v in x["a"][key] if v not in common]
    _CACHE["key"], _CACHE["index"] = k, idx
    return idx


def affects_of(name):
    """affects() of a ticket after the too-common names are dropped (what the page shows), or None."""
    return next((x["a"] for x in _index() if x["name"] == name), None)


def related(t, limit=15):
    """Other tickets linked to this one, strongest first, each with the reasons."""
    me = next((x for x in _index() if x["name"] == t["name"]), None)
    if me is None:
        return []
    out = []
    for o in _index():
        if o["name"] == me["name"]:
            continue
        why, score = [], 0
        if o["name"] in me["mentions"] or me["name"] in o["mentions"]:
            why.append("named in the ticket"); score += 10
        for key, label, w in (("containers", "container", 4), ("files", "file", 4), ("deps", "dependency", 3)):
            same = sorted(set(me["a"][key]) & set(o["a"][key]))
            if same:
                why.append(f"same {label}: {', '.join(same[:3])}"); score += w * len(same)
        if me["a"]["page"] and me["a"]["address"] == o["a"]["address"]:
            why.append(f"same page: {me['a']['address']}"); score += 3
        elif me["a"]["domain"] and me["a"]["domain"] == o["a"]["domain"]:
            score += 1
            if score > 1:
                why.append(f"same domain: {me['a']['domain']}")
        if score >= 3:   # domain alone (1) is too loose: hundreds share example.com
            out.append({"id": o["id"], "name": o["name"], "title": o["title"], "closed": o["closed"],
                        "status": o["status"], "score": score, "why": why})
    out.sort(key=lambda r: (-r["score"], r["closed"], r["name"]))
    return out[:limit]
