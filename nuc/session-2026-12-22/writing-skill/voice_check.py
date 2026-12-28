#!/usr/bin/env python3
"""voice_check.py FILE... (12-22): flags machine-sounding writing in letters. Same list as the career-voice skill. Exit 1 when something is found."""
import re, sys
R = [("not just X but Y", r"\bnot (?:just|only|merely)\b|\bmore than just\b|\brather than simply\b"), ("deep-sounding closer", r"\bat its core\b|\bultimately\b|\bthat is what matters\b|\bwhat really matters\b"),
     ("run-up", r"\bI(?: am|'m) (?:thrilled|excited|delighted|writing to (?:express|apply))\b"), ("dash joining clauses", r"\w ?[—–] ?[a-z]| -- "), ("stacked maybe", r"\b(?:could|may|might) (?:potentially|possibly|arguably)\b"),
     ("AI word", r"\b(?:additionally|crucial|delv\w+|robust|leverag\w+|showcas\w+|underscor\w+|testament|landscape|pivotal|passionate|seamless\w*|spearhead\w*|synerg\w+|dynamic|tapestry|intricate|proven track record|cutting-edge|fast-paced)\b"),
     ("serves as", r"\b(?:serves|stands) as\b|\bboasts\b"), ("empty -ing tail", r", (?:ensuring|highlighting|underscoring|showcasing|reflecting|demonstrating)\b"), ("borrowed authority", r"\bexperts (?:say|agree)\b"), ("chat leftover", r"\bI hope this helps\b|\bhere is (?:your|the) (?:letter|draft)\b")]
def check(t):
    t = re.sub(r"<!--.*?-->", "", t); hits = [(n, m[0]) for n, x in R for m in re.finditer(x, t, re.I)]
    for para in t.split("\n\n"):
        s = [x.split()[0].lower() for x in re.split(r"(?<=[.!?])\s+", para.strip()) if x.split()]
        for i in range(len(s) - 2):
            if s[i] == s[i + 1] == s[i + 2]: hits.append(("three sentences start the same", s[i])); break
    return hits
def stats(t):
    b = [x for x in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", t)) if len(x.split()) > 2]; return round(sum(len(x.split()) for x in b) / max(1, len(b)), 1)
if __name__ == "__main__":
    bad = 0
    for f in sys.argv[1:]:
        t = open(f, encoding="utf-8").read(); body = t.split("Dear Hiring Team,")[-1].split("Sincerely")[0]; h = check(body); bad += len(h)
        print(f"{f[-60:]}: {stats(body)} words a sentence, {len(h)} to fix", "; ".join(f"{a}: {b[:50]!r}" for a, b in h[:8]))
    sys.exit(bool(bad))
