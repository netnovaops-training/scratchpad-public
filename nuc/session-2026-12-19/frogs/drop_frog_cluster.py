"""12-19 Jason: "The cluster of frogs doesnt look natural" + "Keep the alligator just the cluster had to go".
Removes the "frogs" moment and the frog steps of the alligator story (show cluster, hop, hide) from a scene manifest.
The alligator still rises, looks, smiles and sinks. Usage: python3 drop_frog_cluster.py <living/manifest.json>"""
import json, sys
p = sys.argv[1]
raw = open(p, encoding="utf-8").read(); m = json.loads(raw)
def walk(o):
    if isinstance(o, dict):
        if "moments" in o:
            o["moments"] = [x for x in o["moments"] if x.get("id") != "frogs"]
            for x in o["moments"]:
                if x.get("id") == "gator" and x.get("story"):
                    st = [s for s in x["story"] if not (s.get("show") == "frogs" or "hop" in s or s.get("hide") == "frog-rest")]
                    out = []                                  # drop the waits left back-to-back by the removed steps
                    for s in st:
                        if out and "wait" in s and "wait" in out[-1]: continue
                        out.append(s)
                    x["story"] = out; x["label"] = "Alligator"
        for v in o.values(): walk(v)
    elif isinstance(o, list):
        for v in o: walk(v)
walk(m)
s = json.dumps(m, indent=1, ensure_ascii=False) + ("\n" if raw.endswith("\n") else "")
f = open(p, "r+", encoding="utf-8"); f.write(s); f.truncate(); f.close()
print("ok", p, "frog refs left:", s.count('"frogs"'), "hop steps:", s.count('"hop"'))
