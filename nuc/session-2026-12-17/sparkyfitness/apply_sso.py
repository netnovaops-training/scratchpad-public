"""SparkyFitness SSO via the house login (provider "household"):
- .env: OIDC_SECRET_FITNESS = pass:// ref (Pass item "SparkyFitness OIDC client secret")
- auth-nuc OIDC_CLIENTS: + fitness client, callback /api/auth/sso/callback/household
- sparkyfitness-server: SPARKY_FITNESS_OIDC_* env (secret from the same ref)
Backups first; in-place writes; re-run is a no-op."""
import pathlib
import shutil

H = pathlib.Path.home() / "nuc-homelab"
A = pathlib.Path.home() / "archive/2026-12-17"
comp, env = H / "docker-compose.yml", H / ".env"
shutil.copy2(comp, A / "docker-compose.yml.before-fitness-sso")
shutil.copy2(env, A / "env.before-fitness-sso")

e = env.read_text()
if "\nOIDC_SECRET_FITNESS=" not in "\n" + e:
    with open(env, "a") as f:
        f.write("OIDC_SECRET_FITNESS=pass://NUC services/SparkyFitness OIDC client secret/password\n")

t = comp.read_text()
client = ('        {"id":"fitness","secret":"${OIDC_SECRET_FITNESS:-}","redirect_uris":'
          '["https://fitness.example.com/api/auth/sso/callback/household"]},\n')
anchor = '        {"id":"jellyfin",'
if '"id":"fitness"' not in t:
    t = t.replace(anchor, client + anchor, 1)
oidc_env = """      # 12-17 SSO through the house login (client "fitness" in auth-nuc OIDC_CLIENTS). Password login stays on
      # until SSO is proven; then SPARKY_FITNESS_DISABLE_SIGNUP=true.
      SPARKY_FITNESS_OIDC_AUTH_ENABLED: "true"
      SPARKY_FITNESS_OIDC_PROVIDER_SLUG: household
      SPARKY_FITNESS_OIDC_PROVIDER_NAME: House sign-in
      SPARKY_FITNESS_OIDC_ISSUER_URL: ${OIDC_ISSUER:?}
      SPARKY_FITNESS_OIDC_CLIENT_ID: fitness
      SPARKY_FITNESS_OIDC_CLIENT_SECRET: ${OIDC_SECRET_FITNESS:?}
      SPARKY_FITNESS_OIDC_SCOPE: openid email profile
      SPARKY_FITNESS_OIDC_AUTO_REGISTER: "true"
      SPARKY_FITNESS_OIDC_DOMAIN: example.com
"""
a2 = '      ALLOW_PRIVATE_NETWORK_AI: "true"'
if "SPARKY_FITNESS_OIDC_AUTH_ENABLED" not in t:
    i = t.index(a2)
    t = t[:i] + oidc_env + t[i:]
with open(comp, "r+") as f:
    f.seek(0)
    f.write(t)
    f.truncate()
print("ok", t.count('"id":"fitness"'), t.count("SPARKY_FITNESS_OIDC_AUTH_ENABLED"))
