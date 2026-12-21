#!/usr/bin/env bash
# Keep home_cal.py (the /home Calendar card's stateless ICS proxy, 127.0.0.1:8793) running.
# Cron every 5 minutes and at boot; flock = one copy only. The log holds failure types only, never a link.
export PATH=/usr/bin:/bin
exec /usr/bin/flock -n /home/user/.home-cal.lock \
  /usr/bin/python3 /home/user/learning-src/home_cal.py >> /home/user/home-cal.log 2>&1
