import re, socket
site=None; rows=[]
for raw in open('/home/user/nuc-homelab/web/Caddyfile.nuc'):
    line=raw.split('#',1)[0].rstrip()
    if not line: continue
    if not raw[0].isspace() and line.endswith('{'):
        site=line[:-1].strip(); continue
    m=re.search(r'reverse_proxy\s+(.*?)\s*\{?$', line.strip())
    if m and site:
        for tok in m.group(1).split():
            if tok.startswith('@'): continue
            if re.search(r':\d+$', tok): rows.append((site, tok))
seen=set(); bad=[]
for site, up in rows:
    if (site,up) in seen: continue
    seen.add((site,up))
    hp=re.sub(r'^https?://','',up); host,port=hp.rsplit(':',1)
    if host=='localhost': host='127.0.0.1'
    try:
        s=socket.create_connection((host,int(port)),timeout=3); s.close(); ok='ok'
    except Exception as e: ok=type(e).__name__
    if ok!='ok': bad.append(f'DOWN {site} -> {up} ({ok})')
print(len(seen),'site->upstream pairs;',len(bad),'down')
print('\n'.join(bad))
