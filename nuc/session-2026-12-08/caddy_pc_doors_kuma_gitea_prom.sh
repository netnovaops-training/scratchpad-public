#!/bin/bash
# P1-OPS-pc-compose-env-nuc-lan-address (2026-12-08): PC-only tailnet doors for Kuma (8555), Gitea (8556),
# Prometheus (8557). Same shape as 8551/8552 (T1115): bind the NUC tailnet IP, only the PC's IP passes, rest 403.
# The PC's hermes/hermes-http/homepage used 192.168.1.86:3001/3000/9090, which are 127.0.0.1-only now.
# Appends 3 blocks, validates, reloads, compares other hosts' status codes, rolls back on any change.
set -u
F=/home/user/nuc-homelab/web/Caddyfile.nuc
B=/home/user/nuc-homelab/web/Caddyfile.nuc.bak-pc-doors-20261208
st() { for h in music drop abyss grab; do printf "%s %s\n" $h "$(curl -s -o /dev/null -w '%{http_code}' -H "Host: $h.example.com" http://127.0.0.1:8545/)"; done
       for p in 8551 8552 8553; do printf "door%s %s\n" $p "$(curl -s -o /dev/null -w '%{http_code}' http://100.64.0.10:$p/)"; done; }
grep -q "^http://:8555 {" "$F" && { echo "already present"; exit 0; }
cp -p "$F" "$B"; st > /tmp/pd_before.txt
cat >> "$F" <<'EOF'

# P1-OPS-pc-compose-env-nuc-lan-address (2026-12-08): PC-only tailnet doors for the PC's hermes (house tools) and
# homepage widgets. Kuma, Gitea and Prometheus listen on 127.0.0.1 only. Everyone but the PC: 403.
http://:8555 {
	bind 100.64.0.10
	@pc remote_ip 100.92.184.4/32
	handle @pc {
		reverse_proxy 127.0.0.1:3001
	}
	handle {
		respond 403
	}
}

http://:8556 {
	bind 100.64.0.10
	@pc remote_ip 100.92.184.4/32
	handle @pc {
		reverse_proxy 127.0.0.1:3000
	}
	handle {
		respond 403
	}
}

http://:8557 {
	bind 100.64.0.10
	@pc remote_ip 100.92.184.4/32
	handle @pc {
		reverse_proxy 127.0.0.1:9090
	}
	handle {
		respond 403
	}
}
EOF
if ! docker exec caddy-nuc caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/tmp/pd_val.txt 2>&1; then
  grep -i error /tmp/pd_val.txt | tail -3; cat "$B" > "$F"; echo "VALIDATE FAILED - restored"; exit 1; fi
docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile 2>&1 | grep -v -i "not formatted" | tail -1
sleep 3; st > /tmp/pd_after.txt; paste /tmp/pd_before.txt /tmp/pd_after.txt
if ! diff /tmp/pd_before.txt /tmp/pd_after.txt >/dev/null; then
  cat "$B" > "$F"; docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile; echo "CHANGED - rolled back"; exit 1; fi
for p in 8555 8556 8557; do echo "nuc-self $p $(curl -s -o /dev/null -w '%{http_code}' http://100.64.0.10:$p/)"; done
echo OK
