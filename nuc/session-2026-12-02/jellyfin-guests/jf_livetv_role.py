# LIVE (2026-12-02, Jason: Danilo "gets live TV too"): add the guest email (argv: files under /o holding "Label email")
# to SSO-Auth LiveTvRoles (watch only, not LiveTvManagementRoles) so each SSO sign-in keeps Live TV on.
# Jellyfin STOPPED. Also a temp admin key "claude-setup-guest" -> /o/jf-key (deleted after).
import secrets, sqlite3, os, shutil, datetime, sys
C = "/c"; p = f"{C}/plugins/configurations/SSO-Auth.xml"
shutil.copy2(p, p + ".bak-before-livetv-" + "-".join(sys.argv[1:]).replace("-email", "").lower())
x = open(p).read(); assert x.count("</LiveTvRoles>") == 1
for f in sys.argv[1:]:
    email = open(f"/o/{f}").read().split()[1]
    seg = x[x.index("<LiveTvRoles>"):x.index("</LiveTvRoles>")]
    if email not in seg:
        x = x.replace("</LiveTvRoles>", f"  <string>{email}</string>\n          </LiveTvRoles>", 1)
open(p, "w").write(x)
tok = secrets.token_hex(16); d = sqlite3.connect(f"{C}/data/jellyfin.db")
now = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%d %H:%M:%S.%f")
d.execute("insert into ApiKeys (DateCreated, DateLastActivity, Name, AccessToken) values (?,?,?,?)", (now, now, "claude-setup-guest", tok))
d.commit(); d.close()
open("/o/jf-key", "w").write(tok); os.chmod("/o/jf-key", 0o600); os.chown("/o/jf-key", 1000, 1000)
print("livetv role added", sys.argv[1:])
