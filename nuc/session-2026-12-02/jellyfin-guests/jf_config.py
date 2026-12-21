# LIVE (2026-12-02, Jason): Jellyfin access for Matt and Mikey. Runs with Jellyfin STOPPED, on its config volume.
# SSO plugin: RoleClaim=email (the IdP has no roles claim; the email claim works as a one-person role).
#   Roles (who may sign in by SSO) = Jason + the guests below; AdminRoles = Jason only.
#   Everyone signing in gets General + Private, read only; Live TV (IPTV) only for Jason.
#   Jason's own folder mapping also holds the Webcam library once it exists (added later).
# Branding: LoginDisclaimer/CustomCss held a Windows file PATH instead of the HTML/CSS (found 12-02), fixed.
# Also adds a temporary admin API key "claude-setup-20261202" (deleted after the test) - token to /o/jf-key.
import re, secrets, sqlite3, sys, os, shutil, datetime, html
C = "/c"; jason = "user1@example.com"; guests = sys.argv[1:]
GENERAL, PRIVATE = "60d23ebc-1a47-ad93-8e1d-c7bda591ffb4", "9ac817b6-650b-8ddc-de56-a5837d626973"
p = f"{C}/plugins/configurations/SSO-Auth.xml"
x = open(p).read()
def setv(tag, inner):
    global x
    n = len(re.findall(rf"<{tag}\s*/>|<{tag}>.*?</{tag}>", x, re.S))
    if n == 0:   # not written by the plugin yet: add before </PluginConfiguration> of the provider
        x = x.replace("          <DisableHttps>", f"          <{tag}>{inner}</{tag}>\n          <DisableHttps>", 1)
    else:
        assert n == 1, tag
        x = re.sub(rf"<{tag}\s*/>|<{tag}>.*?</{tag}>", lambda m: f"<{tag}>{inner}</{tag}>", x, flags=re.S)
s = lambda vals: "".join(f"<string>{v}</string>" for v in vals)
setv("RoleClaim", "email")
setv("Roles", s([jason] + guests))
setv("AdminRoles", s([jason]))
setv("EnableAllFolders", "false")
setv("EnabledFolders", s([GENERAL, PRIVATE]))
setv("EnableFolderRoles", "true")
setv("FolderRoleMappings", f"<FolderRoleMapping><Role>{jason}</Role><Folders>{s([GENERAL, PRIVATE])}</Folders></FolderRoleMapping>")
setv("EnableLiveTvRoles", "true")
setv("LiveTvRoles", s([jason]))
setv("LiveTvManagementRoles", s([jason]))
setv("EnableLiveTv", "false")
setv("EnableLiveTvManagement", "false")
open(p, "w").write(x)
b = f"{C}/config/branding.xml"
bx = open(b).read()
dis = html.escape(open("/s/login-disclaimer.html").read().strip(), quote=False)
css = html.escape(open("/s/custom.css").read().strip(), quote=False)
bx = re.sub(r"<LoginDisclaimer>.*?</LoginDisclaimer>", lambda m: f"<LoginDisclaimer>{dis}</LoginDisclaimer>", bx, flags=re.S)
bx = re.sub(r"<CustomCss>.*?</CustomCss>", lambda m: f"<CustomCss>{css}</CustomCss>", bx, flags=re.S)
open(b, "w").write(bx)
tok = secrets.token_hex(16)
d = sqlite3.connect(f"{C}/data/jellyfin.db")
now = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S.%f")
d.execute("insert into ApiKeys (DateCreated, DateLastActivity, Name, AccessToken) values (?,?,?,?)",
          (now, now, "claude-setup-20261202", tok))
d.commit(); d.close()
open("/o/jf-key", "w").write(tok); os.chmod("/o/jf-key", 0o600); os.chown("/o/jf-key", 1000, 1000)
print("sso + branding written; temp key added")
