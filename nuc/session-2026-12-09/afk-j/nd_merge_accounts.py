"""Merge Navidrome account user1@example.com into Jason, then rename Jason to user1@example.com (2026-12-09).

Jason 2026-12-09: "All SSO needs to land on my user1@example.com. Merge move and blend the accounts for Jason and me to
this account." The household sign-in sends X-Auth-Email = user1@example.com and Navidrome looks the user up by
user_name, so the account that holds the 63 playlists and the password (Jason) takes that name. Phone apps then sign
in as user1@example.com with the same password.

Run on the Pi as root with the navidrome container STOPPED. Backup first (sqlite backup API, not into /tmp: /tmp is
RAM on the Pi). One transaction. Conflicting rows (user_library, ListenBrainz key) keep Jason's copy.
"""
import sqlite3
import sys

DB = "/var/lib/docker/volumes/alex_navidrome_data/_data/navidrome.db"
BACKUP = "/home/user/backups/afk-j-20261209/navidrome-pre-merge.db"
J, E = "2gpHTpV0MPjSNhMEzCXAsK", "6Sxdla52cWZKwDQJLWP8KH"
NEW_NAME = "user1@example.com"
USER_TABLES = ["annotation", "player", "share", "scrobbles", "user_props", "user_library",
               "bookmark", "playqueue", "scrobble_buffer", "api_grant"]

c = sqlite3.connect(DB, timeout=10)
names = dict(c.execute("select id, user_name from user").fetchall())
assert names.get(J) == "Jason" and names.get(E) == NEW_NAME, names
b = sqlite3.connect(BACKUP)
c.backup(b)
b.close()
print("backup written:", BACKUP)


def counts():
    out = {t: dict(c.execute(f"select user_id, count(*) from {t} group by user_id").fetchall()) for t in USER_TABLES}
    out["playlist"] = dict(c.execute("select owner_id, count(*) from playlist group by owner_id").fetchall())
    return out


print("before:", counts())
with c:
    for t in USER_TABLES:
        c.execute(f"update or ignore {t} set user_id=? where user_id=?", (J, E))
        c.execute(f"delete from {t} where user_id=?", (E,))
    c.execute("update playlist set owner_id=? where owner_id=?", (J, E))
    c.execute("delete from user where id=?", (E,))
    c.execute("update user set user_name=?, is_admin=1 where id=?", (NEW_NAME, J))
print("after:", counts())
print("users:", c.execute("select user_name, name, is_admin from user").fetchall())
print("quick_check:", c.execute("pragma quick_check").fetchone()[0])
c.close()
sys.exit(0)
