"""patch_compose_mem.py (2026-12-21, P2-OPS-memory-limits-containers-have-none-57). Jason's answers: cap the risky
ones now, generous caps on auth-nuc + caddy-nuc, voice stops when unused. Adds mem_limit after each service's
restart: line (peaks from cgroup memory.peak on 12-21 in the comment); voice also moves to 127.0.0.1:18091 behind
the user systemd socket voice-gate (127.0.0.1:8091) and gets profile on-demand so a plain `dc up -d` leaves it off.
In place; backup ~/archive/2026-12-21/docker-compose.yml.before-mem-limits."""
import pathlib, shutil
p = pathlib.Path.home() / "nuc-homelab" / "docker-compose.yml"
arc = pathlib.Path.home() / "archive" / "2026-12-21" / "docker-compose.yml.before-mem-limits"
if not arc.exists():
    shutil.copy2(p, arc)
LIM = {  # service: (limit, why)
    "jellyfin": ("4g", "peak 1590 MB on 12-21 (short window); ffmpeg transcodes"),
    "abyss": ("2g", "peak 628 MB; takes 90 MB pieces"),
    "stirling-pdf": ("3g", "peak 781 MB; Java heap = 25% of the limit"),
    "tika": ("2g", "peak 299 MB; Java heap = 25% of the limit"),
    "gotenberg": ("2g", "peak 768 MB; Chromium + LibreOffice"),
    "paperless-ngx": ("5g", "real need 1.3 GB; 7.1 GB peak was mostly file cache"),
    "auth-nuc": ("1g", "peak 223 MB; generous so a runaway can't freeze the NUC (Jason 12-21)"),
    "caddy-nuc": ("1g", "peak 127 MB; generous (Jason 12-21)"),
    "voice": ("3g", "peak 2328 MB; model lives in RAM"),
}
lines = p.read_text().split("\n")
out, svc = [], None
for ln in lines:
    head = ln.split("#")[0].rstrip()          # a service line may carry a comment ("  abyss:   # ...")
    if ln.startswith("  ") and not ln.startswith("   ") and head.endswith(":") and head.strip():
        svc = head.strip()[:-1]
    out.append(ln)
    if svc in LIM and ln == "    restart: unless-stopped":
        lim, why = LIM.pop(svc)
        out.append("    mem_limit: %s   # 2026-12-21 P2-OPS-memory-limits: %s" % (lim, why))
assert not LIM, LIM
s = "\n".join(out)
old = '      - "127.0.0.1:8091:8091"   # 2026-11-28 Jason: closed (no LAN client in 7 days); reopen = 192.168.1.86'
assert s.count(old) == 1
s = s.replace(old, '      # 2026-12-21 Jason: stop when unused. 127.0.0.1:8091 is the user systemd socket voice-gate, which starts this\n'
                   '      # container on the first connection, waits for /health, proxies, and stops it after 30 idle minutes\n'
                   '      # (~/.config/systemd/user/voice-gate.{socket,service}). Was "127.0.0.1:8091:8091" (closed to the LAN 11-28).\n'
                   '      - "127.0.0.1:18091:8091"')
old = "    container_name: voice-cpu\n"
assert s.count(old) == 1
s = s.replace(old, old + '    profiles: ["on-demand"]   # a plain `dc up -d` leaves it off; `dc up -d voice` still builds/creates it\n')
p.write_text(s)
print("compose patched")
