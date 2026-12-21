# Hash (never print) WireGuard-key-shaped strings in today's user chat messages. Prints file, time, hash prefix.
import json, re, glob, hashlib, sys, os
pat = re.compile(r'(?<![A-Za-z0-9+/])[A-Za-z0-9+/]{42}[AEIMQUYcgkosw048]=')
seen = {}
for f in glob.glob(os.path.expanduser('~/.claude/projects/*/*.jsonl')):
    if os.path.getmtime(f) < 1765900000: continue
    for line in open(f, encoding='utf-8', errors='ignore'):
        if '"type":"user"' not in line.replace(' ', ''): continue
        try: d = json.loads(line)
        except Exception: continue
        ts = d.get('timestamp', '')
        if not ts.startswith(('2026-12-16', '2026-12-17')): continue
        for k in set(pat.findall(json.dumps(d.get('message', '')))):
            h = hashlib.sha256(k.encode()).hexdigest()[:12]
            seen.setdefault(h, []).append((ts[:19], os.path.basename(f)[:8]))
for h, v in seen.items(): print(h, len(v), sorted(v)[0], sorted(v)[-1][0])
