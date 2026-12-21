"""Add the .com host settings + owner email to auth-nuc in ~/nuc-homelab/docker-compose.yml (T1081)."""
p = "/home/user/nuc-homelab/docker-compose.yml"
s = open(p, encoding="utf-8").read()
a = "      - AUTH_PASSKEY_FILE=/data/passkeys-com.json\n"
assert s.count(a) == 1 and "AUTH_SITE_HOST" not in s
s = s.replace(a, a + (
    "      # T1081 (2026-11-28): sign-in and the subdomain bridge live on the .com (image ai-stack/auth:t1081b reads\n"
    "      # these; older images ignore them). Old duckdns/zapto names no longer bridge. Owner = the account email.\n"
    "      - AUTH_SITE_HOST=example.com\n"
    "      - AUTH_SUB_SUFFIX=.example.com\n"
    "      - AUTH_OWNER_EMAILS=user1@example.com\n"))
open(p, "w", encoding="utf-8").write(s)
print("env ok")
