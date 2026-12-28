#!/usr/bin/env python3
"""trends.py (12-22): counts which skills the saved postings ask for (skills_lex, no AI) -> market/trends.md, gaps.md,
and writes each job's Match line = share of the skills it asks for that skills.md proves."""
import datetime as dt, json, re, sys
from collections import Counter, defaultdict
from pathlib import Path
from skills_lex import LEX, PEOPLE
KB = Path(sys.argv[1] if len(sys.argv) > 1 else "."); sk = KB / "skills.md"
# skills.md rows read "- <LEX name> | level | proof: path"; anything not listed there is a gap
have = {m.strip() for m in re.findall(r"^- ([^|\n]+)\|", sk.read_text(encoding="utf-8"), re.M)} if sk.is_file() else set()
RX = {n: re.compile(p, re.I if n not in ("AV systems", "Active Directory") else 0) for n, (p, _) in LEX.items()}
RX["AV systems"] = re.compile(r"(?i:audio-?\s?visual|audiovisual|crestron|extron|projection)|\bAV\b"); RX["Active Directory"] = re.compile(r"(?i:active directory|domain controller)|\bAD\b")
WEIGHT = {"certified": 1.0, "used at work": 1.0, "used in home lab": 0.7, "studied": 0.4}
lvl = {a.strip(): b.strip() for a, b in re.findall(r"^- ([^|\n]+)\|([^|\n]+)\|", sk.read_text(encoding="utf-8"), re.M)} if sk.is_file() else {}
def match(want, levels):
    """Honest score: proof from a job or certificate counts full, home lab 0.7, coursework 0.4 (12-22: a plain count gave 100% to jobs he only partly fits)."""
    hard = [x for x in want if x not in PEOPLE]   # people skills only count when the job is mostly about people
    want = hard if len(hard) >= 3 and len(hard) >= len(want) - len(hard) else want
    return round(100 * sum(WEIGHT.get(levels.get(x, ""), 0) for x in want) / len(want)) if want else 0
def stretch(text):
    """'asks for N years' when the posting wants 3+ years of something; a range that starts below 3 is fine."""
    text = re.sub(r"(?i)\b\d+ years (of age|old)\b", "", text)   # "21 years of age" is not experience
    y = [int(a) for a, b in re.findall(r"(?i)\b(\d{1,2})\)?\s?(?:\+|-|–|to)?\s?(\d{0,2})\+?\s?(?:or more )?years?\b[^.\n]{0,60}(?:experience|in |of )", text)] + [int(a) for a in re.findall(r"(?i)minimum[^.\n]{0,12}\((\d)\) years", text)]
    return f"asks for {max(y)} years" if y and max(y) >= 3 else ""
def asks(text): return [n for n, r in RX.items() if r.search(text)]
if __name__ == "__main__":
    tot, cnt, pay = Counter(), defaultdict(Counter), defaultdict(list)
    for p in KB.glob("jobs/*.md"):
        t = p.read_text(encoding="utf-8"); head, _, body = t.partition("## Posting")
        g = (re.search(r"^- Group: (\w+)", head, re.M) or [0, "other"])[1]; a = asks(body); tot[g] += 1; cnt[g].update(a)
        m = re.search(r"^- Pay: (.*\$.*)$", head, re.M)
        if m: pay[g].append(m[1])
        score = match(a, lvl) if len(a) >= 2 else 0; st = stretch(body); score = round(score * .8) if st else score
        miss = [x for x in a if x not in have]
        new = re.sub(r"^- Match: .*$", f"- Match: {score}% of {len(a)} skills asked" + (f" (missing: {', '.join(miss[:5])})" if miss else "") + (f" [stretch: {st}]" if st else ""), t, count=1, flags=re.M)
        if new != t and re.search(r"^- Status: (new|blocked)", head, re.M): p.write_text(new, encoding="utf-8")
    (KB / "market").mkdir(exist_ok=True); day = dt.date.today().isoformat()
    L = [f"# What the job market asks for ({day})", "", f"Counted from {sum(tot.values())} saved postings. A star means it is already proven in skills.md.", ""]
    names = {"helpdesk": "Help desk / IT support", "cyber": "Cyber / SOC / network", "sysadmin": "Sysadmin / DevOps", "av": "AV technician"}
    for g, n in tot.most_common():
        L += [f"## {names.get(g, g)} ({n} jobs)", ""] + [f"- {round(100 * c / n)}% {s}{' *' if s in have else ''}" for s, c in cnt[g].most_common(12)] + [""]
    (KB / "market/trends.md").write_text("\n".join(L), encoding="utf-8")
    al = Counter(); [al.update(c) for c in cnt.values()]
    G = [f"# Skills jobs ask for that are not proven yet ({day})", "", "Most asked first, with the fastest way to prove each.", ""]
    G += [f"- {s} (in {c} jobs): {LEX[s][1] or 'Add one paper, ticket or project that shows it.'}" for s, c in al.most_common() if s not in have][:15]
    (KB / "market/gaps.md").write_text("\n".join(G) + "\n", encoding="utf-8")
    print(json.dumps({"step": "trends", "jobs": sum(tot.values()), "proven": len(have), "gaps": sum(s not in have for s in al)}))
