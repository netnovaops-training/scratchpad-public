# tor-proxy (2026-11-23): a plain Tor SOCKS proxy for Novashare .onion links, inside the gluetun-tor VPN
# network (Tor over VPN). Built from pinned Alpine + its tor package; no third-party image.
FROM alpine:3.20
RUN apk add --no-cache tor
COPY torrc /etc/tor/torrc
USER tor
CMD ["tor", "-f", "/etc/tor/torrc"]
