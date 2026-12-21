#!/usr/bin/env python3
"""add_batch1130.py - file the 2026-11-30 security + reliability batch as T1111-T1138 in TODO-ALL.md.

Inserts one Now section right before "### Next: sign-in on every browser". Refuses to run if any of the ids
already exist (no duplicates) or the anchor heading is missing. The caller backs up the file first.
Source: Jason's 11-30 request + the read-only NUC/PC scan the same night (plan file
pure-jumping-frog-of-f58e4971...md). No secrets in this file.
OUTCOME: written 2026-11-30; result recorded in the session README next to this file.
"""
import re
import sys

PATH = "/home/user/nuc-homelab/TODO-ALL.md"
ANCHOR = "### Next: sign-in on every browser"
F = "(2026-11-30 scan)"

ITEMS = [
    ("Portainer: docker control port", "[P1][30m][security][necessary][easy][rec]",
     "Portainer agent listens on the LAN with full Docker access",
     "NUC compose service portainer-agent; ss shows 192.168.1.86:9001",
     f"{F} agent mounts docker.sock and is reachable by anyone on the shared Wi-Fi. This is the 'bot runs a miner' path.",
     "Check if a Portainer server still uses it. Unused: stop + remove from compose. Used: bind to 127.0.0.1 or the tailnet IP, set AGENT_SECRET from Pass."),
    ("Gitea", "[P1][15m][security][necessary][easy][rec]",
     "Gitea: turn sign-up off and keep the Docker runner to Jason's repos",
     "gitea app.ini [service]; ci-act-runner (docker.sock)",
     f"{F} DISABLE_REGISTRATION = false (reverse-proxy sign-up behind SSO). Runner nuc-scan has docker.sock, so any Gitea user with a repo can start containers.",
     "Set DISABLE_REGISTRATION = true, restart, confirm SSO login still maps to Jason. Re-register the runner at repo/org level, not instance."),
    ("Old DDNS names", "[P1][1h][security][necessary][easy][rec]",
     "Repoint every duckdns/zapto reference to the .com before the DDNS ports close",
     "grep -rEn 'duckdns|zapto' ~/nuc-homelab ~/learning-src, PC ai-stack, D:/scratchpad, HANDOFF.md",
     f"{F} Novashare /routes sends Abyss shares to https://abyss.home.example.net; HANDOFF table lists duckdns addresses.",
     "Change each hit to the .com (or the internal 127.0.0.1 upstream), test the Novashare Abyss route, then unblock T1114."),
    ("Old DDNS names", "[P1][1h][security][necessary][medium][rec]",
     "Close home ports 80/443: retire the old DDNS names (decided 11-30: now)",
     "Caddyfile.nuc :8543/:8480 site blocks; haproxy-relay, duckdns, noip-duc containers",
     f"{F} haproxy binds 192.168.1.86:80/443, Caddy *:8480 and *:8543; DDNS still publishes the home IP. Blocked: T1113 first.",
     "Back up Caddyfile, remove the :8543/:8480 blocks, stop + remove the 3 containers, reload. Jason removes the 80/443 forward on the router that has it. Check from the phone on cellular: home IP 80/443 closed."),
    ("LAN ports", "[P1][1h][security][necessary][easy][rec]",
     "Stop app ports skipping sign-in on the LAN: jellyfin, intake, find, paperless, rpcbind",
     "compose ports for jellyfin 8096, intake 8100, find 8087, paperless-proxy 8000; rpcbind 111",
     f"{F} all bound to 192.168.1.86, so a roommate reaches them without SSO.",
     "Rebind to 127.0.0.1 (Caddy uses lo), update Caddy upstreams that use .86.86, test each .com route. rpcbind: keep only if NFS needs it. Ask: does a TV use Jellyfin on the LAN? Default: no, lo + tailnet only."),
    ("Novashare to Jellyfin", "[P1][30m][broken][necessary][easy][rec]",
     "Novashare videos never reach Jellyfin: Jason lacks the jellyfin grant",
     "intake log 'held: jason has no access to jellyfin'; /srv/unsorted/.pending/jason/video/",
     f"{F} 6171.mp4, 6173.mp4 and others are held, not filed. Cause is the SSO grant, not the network.",
     "Give Jason 'full' on the jellyfin app in admin-nuc, release the held files into the chosen library (private/general), run a library scan, check they play."),
    ("Abyss", "[P1][1h][broken][necessary][medium][rec]",
     "Abyss page shows an error text and falls back to the album view in tiny print",
     "Abyss static pages; live since the T1084 pieces swap 11-29",
     f"{F} Jason sees it on the phone; container healthy, route answers 302 to sign-in.",
     "Reproduce in Jason's Brave (claude-in-chrome), read the console + network, fix, test in the sandbox, swap with :before-errfix."),
    ("Routes", "[P2][1h][broken][necessary][easy]",
     "Routes page: Tor row red, grey rows have no check, go.example.com 404",
     "intake gateway.py table(); Caddyfile go. block",
     f"{F} Tor (gluetun-tor) red, YouTube off, 6 rows grey. All 50 Caddy upstreams answer TCP.",
     "Fix gluetun-tor or mark Tor off; add a real check per grey row; fix or remove go."),
    ("Novashare uploads", "[P1][2h][broken][necessary][medium][rec]",
     "Novashare uploads say 'Signal lost' hundreds of times on the phone",
     "intake resumable.py, relay.py, page JS",
     f"{F} 147 ClientDisconnect tracebacks in 7 days; chunks 4-16 MB, so not the Cloudflare 100 MB cap. Files do finish later.",
     "Screen Wake Lock while uploading, resume on 'online'/visibility, back-off retry, log a disconnect as one line. Test on the phone with Wi-Fi toggling."),
    ("Novashare uploads", "[P2][2h][feature][wanted][medium]",
     "Novashare 'My uploads': each person sees what they sent or got and where it went",
     "intake jobs table; new page behind sign-in",
     f"{F} asked by Jason: no way for a user to see their downloads.",
     "List per X-Auth-Email: file, size, date, route, status, link to Jellyfin/Abyss/Paperless."),
    ("Jellyfin", "[P2][30m][feature][wanted][easy]",
     "Jellyfin API key in Pass; intake asks for a library scan right after filing",
     "intake jobs.py JELLYFIN_SCAN_SECS (waits 900 s); secrets.refs",
     f"{F} Jason made the key on 11-30 (never paste it in chat).",
     "Jason saves it in Pass; add a secrets.refs line; intake POSTs /Library/Refresh after a video lands."),
    ("Secrets page", "[P3][30m][ui][optional][easy]",
     "Secrets page: show 'rotation worker off on purpose' instead of the red error",
     "Pi /secrets page; T0093 turns the worker off",
     f"{F} screenshot shows 3 red/yellow 'worker not running' banners.",
     "One grey note when the worker is disabled on purpose; red only when it should run and does not."),
    ("Containers", "[P2][1h][broken][necessary][easy]",
     "Four containers restart forever: garden-weather-collector, wv-forecast-logger, wv-nightly, wv-reference-loader",
     "docker logs for each",
     f"{F} 'Restarting (1)' at scan time.",
     "Read the last error of each; fix or stop them (archive the compose bits)."),
    ("Docker socket", "[P1][2h][security][necessary][medium][rec]",
     "Read-only docker-socket-proxy for diun, crowdsec, vector + a miner alert",
     "compose: diun, crowdsec, garden-vector mount docker.sock read-write",
     f"{F} 5 containers hold full Docker control.",
     "Add tecnativa/docker-socket-proxy (GET only, CONTAINERS=1), point the 3 at it. Prometheus alert: host CPU > 80% for 15 min or an unknown container name -> ntfy."),
    ("CrowdSec", "[P1][2h][security][necessary][medium]",
     "CrowdSec: revive the bouncer, read the real visitor IP, push bans to Cloudflare",
     "nuc-homelab-crowdsec-1; Caddy logs; Cloudflare IP list",
     f"{F} bouncer nuc-firewall last pulled 2026-11-24. Tunnel traffic shows as 127.0.0.1.",
     "Fix the bouncer; parse Cf-Connecting-IP from the Caddy log; sync decisions to a Cloudflare IP list used by a block rule (free plan)."),
    ("Cloudflare edge", "[P1][2h][security][necessary][medium][rec]",
     "Cloudflare Access (free) in front of private subdomains + sign-in rate limit + Bot Fight Mode",
     "Cloudflare Zero Trust + WAF (free plan; Pro later when selling, decided 11-30)",
     f"{F} scanners reach the apps' sign-in today. Free plan: 1 rate-limit rule, 5 custom rules, Bot Fight Mode.",
     "Access app per private subdomain (passkey/email), bypass share links, join, help, tour. Rate-limit /auth login. Test from a fresh browser."),
    ("Public pages", "[P2][2h][feature][wanted][medium]",
     "Move the public pages (tour, help, guide) to Cloudflare Pages",
     "Caddyfile tour./help. blocks (T1092); free *.pages.dev",
     f"{F} static pages share the NUC with private apps.",
     "Pages project from a public folder, custom domain or pages.dev, then remove the Caddy blocks. A separate cheap domain gives full cookie separation (Ask before buying)."),
    ("LAN guard", "[P1][1h][security][necessary][easy][rec]",
     "PC + Pi firewalls: app ports only from the NUC and the tailnet",
     "PC Windows Firewall; Pi nftables",
     f"{F} PC Private profile (= shared LAN) allows sshd 22, SMB 445, Docker 80/443/8033, windows_exporter 9182; Pi qbittorrent 8080 open on the LAN.",
     "Scope rules to 192.168.1.86 + 100.64.0.0/10. Test each Caddy route that goes to the PC/Pi after."),
    ("Egress", "[P2][2h][security][necessary][medium]",
     "Watch outbound traffic from containers (miner / data theft check)",
     "NUC nftables (sudo), Loki; scan script D:/scratchpad/nuc/session-2026-11-30/netscan.py",
     f"{F} snapshot: only :443 to Tailscale, AWS, NetActuate; no mining-pool ports. A snapshot misses short connections.",
     "Log new outbound from Docker bridges, alert on ports other than 53/80/443/7844/41641; run netscan.py weekly."),
    ("Tailscale", "[P1][1h][security][necessary][medium][rec]",
     "Tailscale ACL: least privilege between phone, PC, NUC, Pi, NAS",
     "Tailscale admin policy file",
     f"{F} Tailscale is already the VPN; no extra VPN needed in the NAS.",
     "Tags server/nas/admin-device; phone + PC -> SSH + admin GUIs; NUC -> NAS backup ports only; NAS starts nothing; default deny. Jason pastes the file; test each SSH path."),
    ("MCP", "[P2][2h][security][wanted][medium]",
     "Secure MCP: local or SSH-only servers, never a public route",
     "PC Docker MCP gateway; actual-mcp over SSH pattern",
     f"{F} 'MCP-everywhere' was parked; reopened 11-30 security-first.",
     "Rules: stdio over SSH or 127.0.0.1 + tailnet; remote HTTP MCP only behind Access + OAuth; read-only tools by default; secrets from Pass. Check the Docker MCP gateway binds 127.0.0.1."),
    ("NAS", "[P1][30m][security][necessary][easy][rec]",
     "NAS off the internet: QuickConnect, UPnP, DDNS, external access off; firewall",
     "DSM over Tailscale (100.64.0.12)",
     f"{F} asked by Jason.",
     "Jason checks the 4 DSM settings; DSM firewall allows NUC + tailnet only. Verify Kopia still backs up."),
    ("Secrets", "[P1][1h][security][necessary][easy]",
     "Plain-text secrets to Pass: PC ai-stack/.env, old secrets folder, gh login file",
     "PC; HANDOFF step 10 (gh auth login)",
     f"{F} listed in the 11-28 brief.",
     "Move each to Pass refs, archive the files (literal paths), check apps still start."),
    ("Jellyfin Live TV", "[P2][2h][feature][wanted][medium]",
     "Jellyfin Live TV from free legal channels, set up by API and tested nightly",
     "jellyfin container; new jellyfin_livetv.py + test_livetv.py",
     f"{F} asked by Jason. Legal FAST sources only (Pluto, Samsung TV Plus, Plex free, local news); no pirated playlists.",
     "Back up config. Script: POST /LiveTv/TunerHosts (M3U) + /LiveTv/ListingProviders (XMLTV), refresh guide. Test: channels > 0, guide 6 h ahead, one stream opens and ffprobe reads a frame; Playwright page check; nightly cron + ntfy. Ask: HDHomeRun antenna later? Default: M3U only."),
    ("Network", "[P2][2h][plan][necessary][hard]",
     "pfSense in front of Jason's gear only: own segment + own DNS",
     "ProDesk pfSense .86.50; upstream router owns DNS (1.1.1.1 + AdGuard), Google Wifi has no VLANs",
     f"{F} roommates share the flat LAN. Never a rogue DHCP on the shared LAN.",
     "Next (2h max): count NICs, draw Wifi -> pfSense WAN -> switch -> NUC/PC/NAS/Pi, move Caddy LAN upstreams to tailnet IPs first, pfSense Unbound -> Control D. Cutover in a window Jason picks."),
    ("Phone", "[P2][30m][check][wanted][easy]",
     "Termius drops: battery settings + saved script snippets",
     "phone: Termius, Tailscale; PC D:/scratchpad/tools/",
     f"{F} Termius already uses mosh + tmux. Termux is not more stable, only handier for scripts.",
     "Exempt Termius + Tailscale from battery optimization, Tailscale always-on VPN; Termius Snippets for the PC scripts."),
    ("AI workers", "[P2][2h][plan][wanted][medium]",
     "Cheap parallel AI workers (OpenAI key, OpenRouter, Ollama, Hermes) supervised by Claude",
     "PC ai-stack (check LiteLLM); keys in Pass",
     f"{F} asked by Jason: more tasks in parallel without burning Claude usage.",
     "One OpenAI-compatible router; workers in git worktrees; Claude reviews diffs + runs tests; daily $ cap. Plan first, then a 1-task pilot."),
    ("GitHub", "[P3][15m][plan][optional][easy]",
     "GitHub + Claude: decide on Claude Code GitHub Action vs Copilot Pro",
     "netnovaops-training repos",
     f"{F} Claude Code GitHub Action works on the free plan (/install-github-app); GitHub Pro ($4) is not needed for it; Copilot Pro is the plan with Claude models.",
     "Check current prices, pick one, note it in PLAN.md."),
]


def main():
    text = open(PATH, encoding="utf-8").read()
    if ANCHOR not in text:
        sys.exit("anchor heading not found; nothing written")
    first = 1111
    ids = [f"T{first + i}" for i in range(len(ITEMS))]
    clash = [t for t in ids if re.search(rf"\*\*{t}\*\*", text)]
    if clash:
        sys.exit(f"ids already used: {clash}; nothing written")
    out = ["### Now too: security + reliability (asked 2026-11-30; plan in D:/scratchpad/nuc/session-2026-11-30/README.md)"]
    section = None
    for tid, (sec, tags, title, where, found, do) in zip(ids, ITEMS):
        if sec != section:
            out.append(f"#### {sec}")
            section = sec
        out.append(f"- [ ] **{tid}** {tags} {title}")
        out.append(f"  Where: {where}")
        out.append(f"  Found: {found}")
        out.append(f"  Do: {do}")
    block = "\n".join(out) + "\n"
    text = text.replace(ANCHOR, block + ANCHOR, 1)
    open(PATH, "w", encoding="utf-8").write(text)
    print(f"added {ids[0]}-{ids[-1]} ({len(ids)} items)")


if __name__ == "__main__":
    main()
