A=/usr/syno/bin/synoacltool
allow() { case "$1:$2" in
  paperless-svc:Paperless|media-svc:videos|media-svc:private|media-svc:Downloads|backup-svc:Computer\ backup) return 0;; esac; return 1; }
for u in paperless-svc media-svc backup-svc; do
  for d in /volume1/* /volume2/*; do
    [ -d "$d" ] || continue; s=$(basename "$d")
    case "$s" in @*|\#*|lost+found) continue;; esac
    $A -get "$d" >/dev/null 2>&1 || continue
    $A -get "$d" | grep -q "user:$u:" && continue
    if allow $u "$s"; then $A -add "$d" "user:$u:allow:rwxpdDaARWc--:fd--" >/dev/null && echo "ALLOW $u $s"
    else $A -add "$d" "user:$u:deny:rwxpdDaARWcCo:fd--" >/dev/null || echo "deny FAILED $u $s"; fi
  done
  echo "$u: denied on $(for d in /volume1/* /volume2/*; do $A -get "$d" 2>/dev/null | grep -q "user:$u:deny" && echo x; done | wc -l) shares"
done
