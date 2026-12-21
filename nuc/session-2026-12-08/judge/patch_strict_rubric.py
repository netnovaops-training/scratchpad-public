"""12-08 Jason picked "stricter judge": 267 of 303 AI-judged badges were Gold (Silver 1, Bronze 0), so the trophy
said nothing. New rubric: Gold needs a named check that passed for THIS claim; most work lands 70-89.
Run on the NUC: python3 patch_strict_rubric.py  (edits ~/nuc-homelab/bin/ticket_judge.py)"""
from pathlib import Path

p = Path.home() / "nuc-homelab/bin/ticket_judge.py"
s = p.read_text(encoding="utf-8")
old = ('''    "left = something NOT done). Score how well the EVIDENCE supports a good outcome for that claim, 0-100:\\n"
    "90-100 fully done and proven: the evidence shows it works and nothing is left.\\n"
    "80-89 done, small gaps (a minor item left or a check missing).\\n"
    "70-79 mostly done, but a real gap is left.\\n"
    "50-69 partly done, or done but unproven (no test, no evidence).\\n"
    "0-49 not done, made worse, or no evidence at all.\\n"''')
new = ('''    "left = something NOT done). Score how well the EVIDENCE supports a good outcome for that claim, 0-100. "
    "Be strict: most finished work scores 70-89, and 90+ is rare.\\n"
    "90-100 proven: the evidence names a specific check that passed for THIS claim (a test run, a measurement, a "
    "live check and its result) and nothing related is left.\\n"
    "80-89 done and checked, but the check is general (not about this claim) or a small item is left.\\n"
    "70-79 done, but the only proof is weak ('works', 'looks fine', a restart, a page loads) or a real gap is left.\\n"
    "50-69 partly done, or claimed done with no check at all.\\n"
    "0-49 not done, made worse, or no evidence at all.\\n"
    "If the Resolved note's 'Not fixed' touches this claim, score at most 85. A badge that only restates the title "
    "with no check scores at most 75.\\n"''')
assert s.count(old) == 1, "rubric not found"
s = s.replace(old, new)
s = s.replace('LEFT_CAP = 69\n', 'LEFT_CAP = 69\n# 12-08: rubric made stricter (Jason): 267/303 judged badges were Gold; all judged badges re-judged after.\n', 1)
p.write_text(s, encoding="utf-8")
print("patched")
