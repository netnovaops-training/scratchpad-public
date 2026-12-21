import json, subprocess, collections, re
out = subprocess.run(["docker","logs","--since","168h","caddy-nuc"],capture_output=True,text=True)
lines = (out.stdout+out.stderr).splitlines()
st=collections.Counter(); paths=collections.Counter(); bad=collections.Counter(); ua=collections.Counter(); days=collections.Counter(); first=None
for l in lines:
    if '"host":"tour.' not in l: continue
    try: j=json.loads(l)
    except: continue
    r=j.get("request",{}); u=r.get("uri",""); s=j.get("status")
    h=r.get("headers",{}); a=(h.get("User-Agent") or [""])[0]
    fam = "bot" if re.search(r"bot|crawl|spider|curl|python|Headless",a,re.I) else ("android" if "Android" in a else "iphone" if "iPhone" in a else "windows" if "Windows" in a else "mac" if "Mac" in a else "other")
    import datetime; d=datetime.datetime.utcfromtimestamp(j.get("ts",0)).strftime("%m-%d")
    first = first or d
    st[s]+=1; ua[fam]+=1
    p=u.split("?")[0]
    if not re.search(r"\.(woff2|css|js|json|ics|png|svg|ico|webp)$",p): paths[(p,fam)]+=1; days[(d,fam)]+=1
    if s and s>=400: bad[(s,p,fam)]+=1
print("since",first,"status",dict(st),"ua",dict(ua))
print("pages:",paths.most_common(25))
print("errors:",bad.most_common(20))
print("days:",sorted(days.items()))
