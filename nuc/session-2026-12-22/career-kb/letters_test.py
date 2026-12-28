"""Every ready-written block must pass the same truth and cliche checks as the model's own words."""
import json, sys
sys.argv = ["x"]
import packs
L = json.load(open("data/library.json", encoding="utf-8")); L["all"] = {b["id"]: b for x in L["jobs"] + L["projects"] for b in x["bullets"]}
B = json.load(open("data/letters-jason.json", encoding="utf-8")); have = {k for b in L["all"].values() for k in b["k"]} | {"Security+", "A+", "Customer service"}; f = 0
T = [(f"{g}.{k}", v[k]) for g, v in B["groups"].items() for k in ("headline", "summary", "open")] + list(B["stories"].items()) + [("close", B["close"])]
OK = ("achiever for three years", "years of face-to-face service", "Marketing works when", "I haven't worked in a SOC yet")   # each read by hand 12-22: papers 105 and 3733 (sales 2005-2007, counter work 2018-2023); a general remark; an honest no
for n, t in T:
    for o in OK: t = t.replace(o, "")
    r = packs.claims_ok(t, L, "SOC", have) or ((m := packs.CLICHE.search(t)) and m[0]) or ""; f += bool(r)
    if r: print("CHECK", n, "->", r)
for g, v in B["groups"].items():
    w = v["open"].split() + sum((B["stories"][s].split() for s in v["stories"]), []) + B["close"].split(); print(g, "letter words", len(w))
print("problems", f)
