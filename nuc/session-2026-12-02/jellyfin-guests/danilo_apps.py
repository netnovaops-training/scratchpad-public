# LIVE (2026-12-02, Jason): Danilo gets the LGBT lending shelf ("lgbt") and the book library ("read"). Backup .bak-danilo-apps.
import json, shutil, os
p = "/d/people.json"; shutil.copy2(p, p + ".bak-danilo-apps2")
d = json.load(open(p)); L = d if isinstance(d, list) else d["people"]
u = next(x for x in L if x.get("name") == "Danilo"); print("before", u.get("apps"))
u["apps"] = ["home", "lgbt", "recipe:view", "read"]   # kept what he had, added read
t = "/d/.people.json.tmp"; json.dump(d, open(t, "w"), indent=2); st = os.stat(p)
os.chmod(t, st.st_mode & 0o777); os.chown(t, st.st_uid, st.st_gid); os.replace(t, p)
print("after", u["apps"])
