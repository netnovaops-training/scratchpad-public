#!/usr/bin/env bash
# Keep pdf_share.py (public ticket share links, /ticket-pdf/*) running on 127.0.0.1:8789. Cron every 5 min + boot; flock = one
# copy. Same pattern as todo_api_ensure.sh. Log: ~/pdf-share.log (status + method only, never the token). 2026-12-08.
exec /usr/bin/flock -n /home/user/.pdf-share.lock \
  /usr/bin/python3 /home/user/learning-src/pdf_share.py >> /home/user/pdf-share.log 2>&1
