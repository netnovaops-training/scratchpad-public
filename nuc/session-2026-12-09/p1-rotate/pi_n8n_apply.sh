#!/bin/sh
# Apply the rotated Pi n8n key (2026-12-09). Run under: ~/bin/pass run --env-file ~/stack/secrets.refs -- sh this
# Writes the n8n config via stdin (printf is a shell builtin, so the key never hits argv), drops the
# encrypted deployment_key rows (guard trigger dropped and re-made in one transaction), prints names only.
set -e
V=$(docker inspect n8n -f '{{range .Mounts}}{{if eq .Destination "/home/node/.n8n"}}{{.Name}}{{end}}{{end}}')
docker stop n8n >/dev/null
printf '{\n\t"encryptionKey": "%s"\n}' "$N8N_ENCRYPTION_KEY" | docker run --rm -i -v "$V":/d alpine sh -c 'cat > /d/config; chown 1000:1000 /d/config; chmod 600 /d/config'
docker run --rm -i -v "$V":/d alpine sh -c 'apk add -q sqlite >/dev/null 2>&1; sqlite3 /d/database.sqlite; chown 1000:1000 /d/database.sqlite*' <<'SQL'
begin;
drop trigger if exists prevent_deployment_key_delete;
delete from deployment_key where type not in ('instance.id','install.id');
CREATE TRIGGER "prevent_deployment_key_delete"
				BEFORE DELETE ON "deployment_key"
				BEGIN
					SELECT RAISE(ABORT, 'Deployment keys must not be deleted');
				END;
commit;
select 'kept: ' || group_concat(type, ' ') from deployment_key;
SQL
echo "config + deployment keys done on $V"
