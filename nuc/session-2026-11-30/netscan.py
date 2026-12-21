import os, socket, struct, subprocess, ipaddress, collections
def dec(h, v6):
    ip, port = h.split(':')
    if v6:
        b = bytes.fromhex(ip); b = b''.join(b[i:i+4][::-1] for i in range(0,16,4))
        a = ipaddress.ip_address(b)
        if a.ipv4_mapped: a = a.ipv4_mapped
    else:
        a = ipaddress.ip_address(struct.pack('<I', int(ip,16)))
    return a, int(port,16)
names = subprocess.run(['docker','ps','--format','{{.Names}}'],capture_output=True,text=True).stdout.split()
seen_ns = {}
for n in sorted(names):
    pid = subprocess.run(['docker','inspect','-f','{{.State.Pid}}',n],capture_output=True,text=True).stdout.strip()
    mode = subprocess.run(['docker','inspect','-f','{{.HostConfig.NetworkMode}}',n],capture_output=True,text=True).stdout.strip()
    try: ns = os.readlink(f'/proc/{pid}/ns/net')
    except Exception as e: ns = f'?{pid}'
    seen_ns.setdefault(ns, []).append((n, pid, mode))
for ns, members in seen_ns.items():
    n, pid, mode = members[0]
    out, lis = collections.Counter(), set()
    for f, v6 in (('tcp',0),('tcp6',1),('udp',0),('udp6',1)):
        try: lines = open(f'/proc/{pid}/net/{f}').read().splitlines()[1:]
        except Exception: continue
        for l in lines:
            p = l.split(); (la, lp), (ra, rp), st = dec(p[1], v6), dec(p[2], v6), p[3]
            if f.startswith('tcp') and st == '0A' or f.startswith('udp') and st == '07' and int(ra)==0:
                if not la.is_loopback: lis.add(f'{f[:3]}:{la}:{lp}')
            elif f.startswith('tcp') and st == '01' and not ra.is_loopback and not ra.is_private and not str(ra).startswith('100.'):
                if lp > rp: out[f'{ra}:{rp}'] += 1
    label = ','.join(m[0] for m in members)[:90]
    print(f'## {label} [{mode}]')
    if lis: print('  LISTEN', ' '.join(sorted(lis))[:400])
    for k, c in out.most_common(8):
        try: h = socket.gethostbyaddr(k.rsplit(':',1)[0])[0]
        except Exception: h = '-'
        print(f'  OUT {k} x{c} {h}')
