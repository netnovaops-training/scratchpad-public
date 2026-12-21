"""12-19 patch for ~/learning-src/vpn_watch.py: second IP lookup site before reporting "no internet"."""
import pathlib
p = pathlib.Path.home() / "learning-src/vpn_watch.py"; s = p.read_text()
def rep(a, b):
    global s; assert s.count(a) == 1, a[:50]; s = s.replace(a, b)
rep('IPINFO = "https://ipinfo.io/ip"\n', 'IPINFO = "https://ipinfo.io/ip"\n'
    '# 12-19: ipinfo alone sometimes refuses the shared Proton exit IP, which mailed "no internet" every 5-10 min\n'
    '# all night. A second lookup site is asked before calling it down.\nIPINFO2 = "https://ipv4.icanhazip.com"\n')
rep('''    rc, ip = run(["docker", "exec", "nuc-homelab-gluetun-tor-1", "wget", "-qO-", "-T", "15", IPINFO])
    if rc != 0 or not ip:''', '''    rc, ip = run(["docker", "exec", "nuc-homelab-gluetun-tor-1", "wget", "-qO-", "-T", "15", IPINFO])
    if rc != 0 or not ip:
        rc, ip = run(["docker", "exec", "nuc-homelab-gluetun-tor-1", "wget", "-qO-", "-T", "15", IPINFO2])
    if rc != 0 or not ip:''')
rep('f"ip=$(docker exec gluetun wget -qO- -T 15 {IPINFO} 2>/dev/null); echo',
    'f"ip=$(docker exec gluetun wget -qO- -T 15 {IPINFO} 2>/dev/null || docker exec gluetun wget -qO- -T 15 {IPINFO2} 2>/dev/null); echo')
p.write_text(s); print("ok")
