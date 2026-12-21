# Tor Browser in a browser tab (2026-11-23). Jason: "I need a safe browser for the VPN and the downloads for Tor".
# The real Tor Browser (anti-fingerprinting, letterboxing, NoScript) in a KasmVNC web desktop. It runs inside the
# gluetun-tor VPN container's network (Tor over VPN, kill switch), behind Caddy SSO + admin_only at tor.<domain>.
# Build check: the tarball must carry a VALID signature from the Tor Browser Developers signing key (primary
# fingerprint pinned below, key fetched by WKD from torproject.org); anything else fails the build.
# Amnesic by design: the browser lives in the image, so a container recreate starts clean. Downloads go to
# /downloads (the NAS Downloads share), where download_scan.py checks them with ClamAV.
FROM lscr.io/linuxserver/baseimage-kasmvnc:debianbookworm
ARG TOR_VERSION=16.0.1
# Public fingerprint of the Tor Browser Developers signing key (not a secret; listed in .gitleaksignore).
ARG TOR_SIGNER_FINGERPRINT=EF6E286DDA85EA2A4BA7DE684E2C6E8793298290
ENV TITLE="Tor Browser"
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl gnupg dirmngr xz-utils libdbus-glib-1-2 libgtk-3-0 libx11-xcb1 libasound2 \
 && rm -rf /var/lib/apt/lists/*
RUN set -eux; mkdir -p /tmp/tbuild/gnupg; chmod 700 /tmp/tbuild/gnupg; cd /tmp/tbuild; \
    base="https://dist.torproject.org/torbrowser/${TOR_VERSION}/tor-browser-linux-x86_64-${TOR_VERSION}.tar.xz"; \
    curl -fsSL -o tb.tar.xz "$base"; curl -fsSL -o tb.tar.xz.asc "$base.asc"; \
    gpg --homedir /tmp/tbuild/gnupg --batch --auto-key-locate nodefault,wkd --locate-keys torbrowser@torproject.org; \
    gpg --homedir /tmp/tbuild/gnupg --batch --status-fd 1 --verify tb.tar.xz.asc tb.tar.xz > status.txt; \
    awk '$2=="VALIDSIG"{print $NF}' status.txt | grep -qx "${TOR_SIGNER_FINGERPRINT}"; \
    tar -xJf tb.tar.xz -C /opt; \
    cd /; rm -rf /tmp/tbuild; \
    mkdir -p /opt/tor-browser/Browser/TorBrowser/Data/Browser/profile.default; \
    printf '%s\n' 'user_pref("torbrowser.settings.quickstart.enabled", true);' \
      'user_pref("browser.download.dir", "/downloads");' 'user_pref("browser.download.folderList", 2);' \
      'user_pref("browser.download.useDownloadDir", true);' \
      > /opt/tor-browser/Browser/TorBrowser/Data/Browser/profile.default/user.js; \
    chown -R 1000:1000 /opt/tor-browser
COPY root/ /
