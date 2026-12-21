"""patch_brief2.py - round 6b (2026-12-08): the in-depth summary comes back.
Jason 12-08: "The old tickets was able to build in-depth summarize and everything can we go back and do that like it was";
picked "Longer summary". Found: 981 of 1005 ticket files still carry the 12-06 local-model "## Brief" (Scope / Problem /
Steps / Checks / Pages + code, from llm_brief.py + apply_briefs.py) but the beta page never showed it.
1. ticket_brief.draft(t): that ## Brief parsed to a dict (beta_preview sends it as "draft"; the page shows it).
2. The AI brief gets longer: summary (gist) + done + left + test, each a few plain sentences; the draft Brief goes into
   the prompt too. Still the "private" tier only.
3. beta_preview.ticket_json adds "draft".
Run on the NUC: python3 patch_brief2.py"""
import pathlib
import shutil

H = pathlib.Path.home()


def patch(p, pairs):
    """Apply exact unique replacements to one file (backup .bak-r6b first)."""
    shutil.copy(p, p.with_suffix(p.suffix + ".bak-r6b"))
    s = p.read_text(encoding="utf-8")
    for a, b in pairs:
        assert s.count(a) == 1, (p.name, a[:60])
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")
    print("patched", p)


patch(H / "nuc-homelab/bin/ticket_brief.py", [
    (r'''legacy_recover.py and copied by refresh.ps1). The hash covers ticket file + notes. --prompt ID prints sizes only.''',
     r'''legacy_recover.py and copied by refresh.ps1). The hash covers ticket file + notes. --prompt ID prints sizes only.
Round 6b (12-08, Jason: "in-depth like it was"): the AI brief adds done / left / test (a few sentences each) next to the
gist, and draft(t) returns the ticket's 12-06 local-model "## Brief" (Scope / Problem / Steps / Checks / Pages + code)
for the page, which never showed it.'''),
    (r'''    "{\"summary\": \"...\", \"keywords\": [\"...\"]}. summary: 2 or 3 short plain sentences at a high level: what is "
    "wrong or wanted, why it matters, and where it stands now. If''',
     r'''    "{\"summary\": \"...\", \"done\": \"...\", \"left\": \"...\", \"test\": \"...\", \"keywords\": [\"...\"]}. "
    "summary: 2 or 3 short plain sentences at a high level: what is wrong or wanted, why it matters, and where it stands "
    "now. done: 2 to 4 plain sentences on what was actually done so far, with the concrete pieces (what was built, fixed, "
    "tested); empty string if nothing yet. left: 1 to 3 sentences on what is still left and who it waits on. test: 1 or "
    "2 sentences on how to check it works, in words Jason can follow. If'''),
    (r'''No dates, times, stamps like 'autopilot', IP addresses, "
    "ports, file paths or secrets in the summary.''',
     r'''No dates, times, stamps like 'autopilot', IP addresses, "
    "ports, file paths or secrets in summary, done, left or test.'''),
    (r'''def digest(t):''', r'''BRIEF_FIELD = re.compile(r"^- \*\*(Scope|Problem|Steps|Checks|Pages \+ code):\*\*\s*(.*)$")


def draft(t):
    """The ticket's '## Brief' section (12-06 local-model draft) as {scope, problem, steps[], checks, pages}, or None."""
    out, steps, on, key = {}, [], False, None
    for line in t["text"].splitlines():
        if line.startswith("## "):
            if on:
                break
            on = line.strip() == "## Brief"
            continue
        if not on:
            continue
        m = BRIEF_FIELD.match(line)
        if m:
            key = {"Pages + code": "pages"}.get(m.group(1), m.group(1).lower())
            if m.group(2).strip():
                out[key] = m.group(2).strip()[:600]
        elif key == "steps" and re.match(r"^\s+\d+\.\s+\S", line):
            steps.append(re.sub(r"^\s+\d+\.\s+", "", line).strip()[:300])
    if steps:
        out["steps"] = steps[:5]
    return out or None


def digest(t):'''),
    (r'''                      f"Plan: {f.get('Plan', '')}", "History (newest last):", *t["history"][-10:]])[:9000]
    n = notes_for(t)''',
     r'''                      f"Plan: {f.get('Plan', '')}", *draft_lines(t), "History (newest last):",
                      *t["history"][-10:]])[:9000]
    n = notes_for(t)'''),
    (r'''def prompt(t):''', r'''def draft_lines(t):
    """The draft Brief as prompt lines ('' list when the ticket has none)."""
    d = draft(t) or {}
    out = [f"Draft brief {k}: {d[k]}" for k in ("scope", "problem", "checks", "pages") if d.get(k)]
    return out + [f"Draft brief step {i}: {s}" for i, s in enumerate(d.get("steps", []), 1)]


def prompt(t):'''),
    (r'''"max_tokens": 600,''', r'''"max_tokens": 1400,'''),
    (r'''    return {"summary": summary, "keywords": kws, "source": "ai", "model": d.get("model", "private")}''',
     r'''    more = {k: re.sub(r"\s+", " ", str(j.get(k, "") or "")).strip()[:700] for k in ("done", "left", "test")}
    return dict({"summary": summary, "keywords": kws, "source": "ai", "model": d.get("model", "private")}, **more)'''),
])

patch(H / "learning-src/beta_preview.py", [
    (r'''        out["brief"] = ticket_brief.get(str(tid), t)''',
     r'''        out["brief"] = ticket_brief.get(str(tid), t)
        out["draft"] = ticket_brief.draft(t)   # round 6b: the 12-06 local-model ## Brief, shown in the Summary'''),
])
