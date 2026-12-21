#!/usr/bin/env python3
"""insert_findings.py - put the 11-26 review items (T1023-T1037) at the top of the Now block's first project.
Refuses if any of those ids already exist. Usage: python3 insert_findings.py findings_items.md"""
import re
import sys

PATH = "/home/user/nuc-homelab/TODO-ALL.md"
new = open(sys.argv[1], encoding="utf-8").read().rstrip("\n") + "\n"
t = open(PATH, encoding="utf-8").read()
ids = re.findall(r"\*\*(T\d+)\*\*", new)
clash = [i for i in ids if f"**{i}**" in t]
if clash:
    sys.exit(f"ids already in the list: {clash}")
anchor = "### Tonight: finish Abyss + Novashare\n\n"
if t.count(anchor) != 1:
    sys.exit("Now/Tonight anchor not found")
t = t.replace(anchor, anchor + new + "\n", 1)
open(PATH, "w", encoding="utf-8").write(t)
print("inserted", len(ids), ids[0], "-", ids[-1])
