# LIVE (2026-12-02, Jason): Josh = Jellyfin guest, General ONLY (no Private, no Live TV/IPTV, no Recordings or
# Webcam, read only). Runs with Jellyfin STOPPED on its config volume. Adds Josh's placeholder email to the SSO
# Roles, a FolderRoleMapping Josh -> General (so if the plugin applies folders at sign-in he still gets General
# only), and a temporary admin API key "claude-setup-josh" (deleted after) - token to /o/jf-key.
import re, secrets, sqlite3, os, shutil, datetime
C = "/c"; email = open("/o/josh-email").read().split()[1]
GENERAL = "60d23ebc-1a47-ad93-8e1d-c7bda591ffb4"
p = f"{C}/plugins/configurations/SSO-Auth.xml"
shutil.copy2(p, p + ".bak-before-josh")
x = open(p).read()
assert x.count("</Roles>") == 1 and x.count("<FolderRoleMappings />") == 1
if email not in x:
    x = x.replace("</Roles>", f"  <string>{email}</string>\n          </Roles>", 1)
x = x.replace("<FolderRoleMappings />", f"<FolderRoleMappings><FolderRoleMapping><Role>{email}</Role><Folders><string>{GENERAL}</string></Folders></FolderRoleMapping></FolderRoleMappings>", 1)
open(p, "w").write(x)
tok = secrets.token_hex(16)
d = sqlite3.connect(f"{C}/data/jellyfin.db")
now = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S.%f")
d.execute("insert into ApiKeys (DateCreated, DateLastActivity, Name, AccessToken) values (?,?,?,?)", (now, now, "claude-setup-josh", tok))
d.commit(); d.close()
open("/o/jf-key", "w").write(tok); os.chmod("/o/jf-key", 0o600); os.chown("/o/jf-key", 1000, 1000)
print("roles + mapping + temp key done")
