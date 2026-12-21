"""patch4c_rebased.py - 2026-12-07: part 4c (work counters) fitted onto the live 4b2 files + the /todo -> /tickets move.

Source: D:/scratchpad/nuc/session-2026-12-06/tickets-v2/part4c/4c-*.diff (made against the pre-4b2 files, so the
diffs no longer applied). Same changes, re-made by exact-string replace; every anchor must occur once.
Run in a folder holding case_page.py, todo_api.py, progress_page.py, work_stats.py.
"""
import pathlib
import sys

D = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def rep(name, pairs):
    p = D / name
    s = p.read_text("utf-8")
    for a, b in pairs:
        assert s.count(a) == 1, (name, a[:70], s.count(a))
        s = s.replace(a, b)
    p.write_text(s, "utf-8")


rep("case_page.py", [
    ("      Efficiency) plus problems hit, every commit tied to the ticket, AI version on top and Jason's notes at the bottom.\n",
     "      Efficiency) plus problems hit, AI version on top and Jason's notes at the bottom.\n"
     "  4c (Jason 12-06, live 12-07): NO commit list. WAS a \"Commits\" list from `git log --grep NAME` in the Docs tab;\n"
     "      replaced by work_stats counters (time, tokens, cost, files, tool runs, +/- lines per language with a logo), the\n"
     "      tool and script run counts in Docs, and the research links the ticket's sessions used added to Sources.\n"),
    ("import tickets_perf as tp  # noqa: E402\n",
     "import tickets_perf as tp  # noqa: E402\n"
     "try:\n"
     "    import work_stats as ws   # 4c counters; a broken module only hides them, the case view still loads\n"
     "except Exception:  # noqa: BLE001\n"
     "    ws = None\n"),
    ("    urls = sorted(set(u.rstrip(\".,;\") for u in URL_RE.findall(t[\"text\"])))\n    return {\n",
     "    urls = sorted(set(u.rstrip(\".,;\") for u in URL_RE.findall(t[\"text\"])))\n"
     "    used = [u for u in (ws.links_for(name) if ws else []) if u not in urls]\n    return {\n"),
    ("        \"commits\": commits(name, tid),\n",
     "        \"work\": ws.for_ticket(name) if ws else None, \"work_asof\": ws.asof() if ws else \"\",\n"),
    ("        \"sources\": urls, \"pics\": pics(tid),",
     "        \"sources\": urls, \"sources_used\": used, \"pics\": pics(tid),"),
    ('</main><script src="/tickets/case.js"></script>',
     '</main><script src="/tickets/work.js"></script><script src="/tickets/case.js"></script>'),
    ("  // Overview\n  const ov=el(\"div\");ov.append(dl([",
     "  // Overview: 4c work counters first\n  const ov=el(\"div\");\n"
     "  if(c.work&&typeof workStrip===\"function\"){ov.append(el(\"h2\",null,\"Work so far\"),workStrip(c.work),el(\"p\",\"small\",\"From Claude Code sessions that named this ticket (as of \"+c.work_asof+\"). Cost is API-equivalent. All pages: \"));\n"
     "    const a=el(\"a\",null,\"work by domain and page\");a.href=\"/tickets/stats\";ov.lastChild.append(a)}\n"
     "  ov.append(dl(["),
    ('  const dc=el("div");dc.append(el("h2",null,"Commits ("+c.commits.length+")"));\n'
     '  if(c.commits.length){const u=el("ul","log");c.commits.forEach(k=>u.append(el("li",null,k.hash+"  "+k.date+"  "+k.subject)));dc.append(u)}\n'
     '  else dc.append(empty("No nuc-homelab commit names this ticket yet."));\n',
     '  const dc=el("div"),w=c.work;dc.append(el("h2",null,"Tool and script runs"));\n'
     '  if(w){const runs=w.tools.concat(w.scripts.map(([k,v])=>[k+" (script)",v]));const u=el("ul","log");\n'
     '    runs.forEach(([k,v])=>u.append(el("li",null,v+"\u00d7  "+k)));dc.append(u,dl([["Sessions",String(w.sessions)],["Files made",String(w.made)],\n'
     '    ["Files touched",String(w.files)],["Web searches",String(w.searches)],["Links used",String(w.links)]]))}\n'
     '  else dc.append(empty("No recorded session named this ticket yet."));\n'),
    ('  else so.append(empty("No links recorded in this ticket yet."));\n',
     '  else so.append(empty("No links recorded in this ticket yet."));\n'
     '  if(c.sources_used.length){so.append(el("h2",null,"Used during the work ("+c.sources_used.length+")"));const u=el("ul","log");\n'
     '    c.sources_used.forEach(s=>{if(!/^https?:\/\//.test(s))return;const a=el("a",null,s);a.href=s;a.rel="noopener noreferrer";a.target="_blank";const li=el("li");li.append(a);u.append(li)});so.append(u)}\n'),
])

rep("todo_api.py", [
    ("except Exception:\n    case_page = None\n",
     "except Exception:\n    case_page = None\n"
     "try:\n"
     "    import work_stats             # v2 part 4c: /stats roll-up + /work.js counters; broken = hidden, not down\n"
     "except Exception:\n"
     "    work_stats = None\n"),
    ("            self.send(*case_page.handle_get(path), csp=case_page.CSP)   # strict: no inline script\n",
     "            self.send(*case_page.handle_get(path), csp=case_page.CSP)   # strict: no inline script\n"
     "        elif work_stats and work_stats.handle_get(path):\n"
     "            # P2-OPS-ticket-system-v2-parts-1-n part 4c: work counters by domain > page, see work_stats.py (read-only)\n"
     "            self.send(*work_stats.handle_get(path), csp=work_stats.CSP)   # strict: no inline script\n"),
])

rep("progress_page.py", [
    ('<header><h1>Tickets</h1><span class="kpi" id="kpi"></span>',
     '<header><h1>Tickets</h1><span class="kpi" id="kpi"></span><a href="/tickets/stats">Work by page</a>'),
])

# work_stats.py was written for /todo/*; the ticket pages moved to /tickets/ on 2026-12-07.
p = D / "work_stats.py"
s = p.read_text("utf-8")
s = s.replace('"/todo/', '"/tickets/').replace("'/todo/", "'/tickets/").replace("href=\"/todo/", "href=\"/tickets/")
p.write_text(s, "utf-8")
print("4c applied")
