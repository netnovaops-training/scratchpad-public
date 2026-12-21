#!/bin/sh
# Set the Synology 'homelab' password from env NAS_HOMELAB_PASSWORD (run under ~/bin/pass run on the NUC).
# 2026-12-09: the first attempt piped from Windows Python and the NAS got a trailing \r; this strips
# everything but [:alnum:] on the NAS side and prints the length only (pass-cli-safety rule 8).
printf '%s\n' "$NAS_HOMELAB_PASSWORD" | ssh -o BatchMode=yes -p 850 root@192.168.1.68 \
  'read -r P; P=$(printf %s "$P" | tr -cd "[:alnum:]"); echo "nas len ${#P}"; /usr/syno/sbin/synouser --setpw homelab "$P" >/dev/null; echo "nas rc $?"'
