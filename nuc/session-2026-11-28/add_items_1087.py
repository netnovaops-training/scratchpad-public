"""Add T1087 (Jason's checks) and T1088-T1090 (old-name removal, staged) to TODO-ALL.md; refuses duplicates."""
import re
P = "/home/user/nuc-homelab/TODO-ALL.md"
s = open(P, encoding="utf-8").read()
for t in ("T1087", "T1088", "T1089", "T1090"):
    assert f"**{t}**" not in s, t
checks = """- [ ] **T1087** [P1][30m][check][necessary][easy][rec] App logins on the .com: Audiobookshelf check, Synology DSM issuer, one login per app
  Where: Audiobookshelf (PC), Synology DSM SSO settings (NAS 192.168.1.68), every app that signs in through the household login
  Found: 2026-11-28: the household login moved to https://example.com/auth/oidc. Claude set it in Stirling, Homebox, Actual, Jellyfin, Kavita, Tandoor and Audiobookshelf (ABS by editing its settings in the database; backup D:/archive/2026-11-28/abs/).
  Do: 1) Audiobookshelf: Settings > Authentication: check the OpenID issuer reads https://example.com/auth/oidc; press auto-populate and save. 2) Synology DSM: SSO settings, change the issuer to the same address. 3) Log in once on Tandoor, Kavita (/read), Jellyfin (media.), Audiobookshelf, Actual (money.), Homebox, Stirling (/pdf), DSM. Tell Claude which fail; Claude checks that app's log.
"""
staged = """- [ ] **T1088** [P2][2h][cleanup][necessary][medium][rec] Retire example.org and *.home.example.net, staged, after the old links are proven
  Where: NUC web/Caddyfile.nuc (old-name blocks, zapto keep paths), duckdns + noip-duc containers, haproxy-relay.cfg, router forwards, PC web/Caddyfile, docs/com-migration-inventory.md
  Found: Jason 2026-11-28: stage the removal of .zapto and .duckdns after we verify end to end that all the old links work. Since 2026-11-28 every old name is a 308 to the same page on the .com; the old-address alert (T1085) runs until 2026-12-28.
  Do: 1) End-to-end check: a script requests every old URL people may hold (each subdomain root, share/album/invite/link paths, /todo, /done, /kitchen, app paths) and proves old -> 308 -> .com -> the right page (signed out: the .com sign-in with the right next=). Fix any miss. 2) Wait for 2026-12-28 and a quiet alert (T1085). 3) Needs T1089 (phone app) and T1090 (PC Caddy) first. 4) Then: remove the old-name blocks and zapto keep paths, stop duckdns + noip-duc, close the router forward for 80/443 to the NUC if nothing else needs it, update the code links in the inventory. Back up, one step at a time, 30-day rollback copies.
  Next (2h max): step 1 (the end-to-end check script + its first run).
- [ ] **T1089** [P2][1h][feature][necessary][easy] Cut the Fluff phone app: use example.com (sign-in, API, updater) and ship a new APK
  Where: AndroidStudioProjects/CutTheFluff app/src/main/kotlin (AuthConfig.kt, AppApi.kt, Updater.kt, TrialManager.kt, ChatClient.kt, ChatScreen.kt, VisionClient.kt); public copy jasons-website-public/apps/CutTheFluff
  Found: 2026-11-28: the app has https://example.org built in (/auth/oidc, /auth/app, /apps/version.json, /apps/cutthefluff.apk, /app/oauth2redirect). Its API calls would lose their Authorization header across the redirect, so zapto keeps those paths alive (Caddy comment in the zapto block).
  Do: 1) One BASE constant = https://example.com. 2) The oauth redirect https://example.com/app/oauth2redirect is already allowed in OIDC_CLIENTS. 3) Build, test sign-in + chat on a phone, publish the APK + version.json. 4) After phones updated, drop the zapto keep paths (T1088).
- [ ] **T1090** [P2][2h][cleanup][necessary][medium] PC Caddy: serve the apps without the old names (needed before duckdns/zapto go away)
  Where: PC C:/Jasons New Site/www/ai-stack/web/Caddyfile, NUC Caddyfile.nuc (upstream Host/SNI to 192.168.1.100 use the old names)
  Found: 2026-11-28: the PC Caddy only knows example.org and *.home.example.net, and gets their certificates from Let's Encrypt over the old names. The NUC therefore talks to the PC with the old names as Host/SNI (fixed 502s on llm, cloud, office, nights, collage). When the old DNS goes, those certificates stop renewing.
  Do: 1) PC Caddy: an internal name per app on a LAN-only listener with `tls internal` (or plain http on the LAN only), so nothing depends on public DNS. 2) NUC upstreams point at it. 3) Test each PC app signed in. 4) Then T1088 can remove the old names.
"""
i = s.index("#### Jason's checks\n") + len("#### Jason's checks\n")
s = s[:i] + checks + s[i:]
m = re.search(r"^- \[[ x]\] \*\*T1086\*\*.*?(?=^- \[|^#|\Z)", s, re.S | re.M)
s = s[:m.end()] + staged + s[m.end():]
open(P, "w", encoding="utf-8").write(s)
print("added T1087-T1090")
