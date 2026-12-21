#!/bin/sh
# 12-18 signed-out status of the Novashare photo routes (must stay 3xx/401/403/404, never 200)
for u in /photos /photos/api/list "/photos/api/file?id=jason/x.jpg" "/photos/api/thumb?id=jason/x.jpg" /photos/static/photos.js /pending / ; do
  printf '%s %s\n' "$(curl -s -o /dev/null -w '%{http_code}' "https://drop.example.com$u")" "$u"
done
