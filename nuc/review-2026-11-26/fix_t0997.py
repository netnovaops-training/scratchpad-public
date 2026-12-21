p = "/home/user/nuc-homelab/TODO-ALL.md"
t = open(p, encoding="utf-8").read()
bad = "D:\scratchpad\tools\pc_share_nucreader.ps1"   # a real TAB where "\t" of "\tools" was
n = t.count(bad)
t = t.replace(bad, "D:/scratchpad/tools/pc_share_nucreader.ps1")
open(p, "w", encoding="utf-8").write(t)
print("fixed tab paths:", n)
