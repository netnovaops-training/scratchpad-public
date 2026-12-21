"""Write pat's /etc/ddclient.conf (No-IP, msdee.ddns.net) from the vault item Passwords/www.noip.com.
Jason 2026-12-10: "use noip" (account login). Values go vault -> ssh stdin -> root-only file; only lengths are printed."""
import os, subprocess
env = {**os.environ, "PROTON_PASS_KEY_PROVIDER": "fs"}
def field(f):
    p = subprocess.run(["pass-cli", "item", "view", "--vault-name", "Passwords", "--item-title", "www.noip.com", "--field", f],
                       capture_output=True, text=True, env=env, encoding="utf-8")
    return p.stdout.strip("\r\n")
user, pw = field("email"), field("password")
REMOTE = r"""umask 077; IFS= read -r U; IFS= read -r P; U=$(printf %s "$U" | tr -d '\r'); P=$(printf %s "$P" | tr -d '\r')
case "$P" in *"'"*) echo "password has a quote, stopping"; exit 3;; esac
command -v ddclient >/dev/null || sudo -n apt-get -y -qq install ddclient >/dev/null 2>&1
printf "daemon=300\nssl=yes\nuse=web, web=https://api.ipify.org/\nprotocol=dyndns2\nserver=dynupdate.no-ip.com\nlogin=%s\npassword='%s'\nmsdee.ddns.net\n" "$U" "$P" | sudo -n tee /etc/ddclient.conf >/dev/null
sudo -n chmod 600 /etc/ddclient.conf; sudo -n chown root:root /etc/ddclient.conf
echo "pat got login length ${#U}, password length ${#P}"; unset U P
sudo -n systemctl enable --now ddclient >/dev/null 2>&1; sudo -n systemctl restart ddclient; sleep 6
systemctl is-active ddclient; sudo -n ls -l /etc/ddclient.conf | cut -c1-30"""
r = subprocess.run(["ssh", "-o", "BatchMode=yes", "jason@pat-1", REMOTE], input=f"{user}\n{pw}\n",
                   capture_output=True, text=True)
user = pw = None
print(f"local lengths ok | ssh rc {r.returncode}")
print("\n".join(l for l in (r.stdout + r.stderr).splitlines() if "quantum" not in l and "store now" not in l and "pq.html" not in l and "upgraded" not in l))
