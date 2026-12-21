# abyss-rb (Abyss Stream member), 2026-11-24. One throwaway Chromium session per container life.
# Base pinned by digest: alpine 3.22.8 (supported to 2027-05), chromium 142.0.7444.59, novnc 1.6.0, websockify
# 0.13.0, x11vnc 0.9.17 (2026-11-24). Moved from 3.20 (past end of support, chromium 131) before going live.
FROM alpine:3.22@sha256:49340b346798875b5592e5d420241f2f9cfba5f47e62ebb1446a1b34734e898f
RUN apk add --no-cache chromium xvfb x11vnc websockify python3 font-dejavu \
 && adduser -D -H -u 1000 rb \
 && mkdir -p /etc/chromium/policies/managed
COPY policies.json /etc/chromium/policies/managed/abyss.json
COPY supervisor.py /opt/rb/supervisor.py
USER 1000:1000
EXPOSE 8090 6080
HEALTHCHECK --interval=60s --timeout=5s --start-period=10s --retries=3 \
  CMD python3 -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8090/healthz',timeout=3).status==200 else 1)"
CMD ["python3", "-u", "/opt/rb/supervisor.py"]
