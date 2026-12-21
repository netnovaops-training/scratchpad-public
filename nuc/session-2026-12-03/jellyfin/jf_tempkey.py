# Temp Jellyfin admin key "claude-setup-guest" -> /o/jf-key (Jellyfin STOPPED). Deleted after use via DELETE /Auth/Keys.
import secrets, sqlite3, os, datetime
tok = secrets.token_hex(16); d = sqlite3.connect("/c/data/jellyfin.db")
now = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%d %H:%M:%S.%f")
d.execute("insert into ApiKeys (DateCreated, DateLastActivity, Name, AccessToken) values (?,?,?,?)", (now, now, "claude-setup-guest", tok))
d.commit(); d.close()
open("/o/jf-key", "w").write(tok); os.chmod("/o/jf-key", 0o600); os.chown("/o/jf-key", 1000, 1000); print("key ok")
