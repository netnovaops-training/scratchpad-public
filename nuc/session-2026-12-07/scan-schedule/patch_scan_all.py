"""patch_scan_all.py - 2026-12-07 one-off: OWASP rules + ZAP baseline + one script for NUC and PC (see the header text)."""
import pathlib

p = pathlib.Path(__file__).with_name("scan_all.sh")
s = p.read_text()
BS = "\\"


def rep(a, b):
    global s
    assert s.count(a) == 1, a[:60]
    s = s.replace(a, b)


rep("# Usage: scan_all.sh OUT_DIR REPO_DIR [REPO_DIR ...]\nset -u\n",
    "# Usage: scan_all.sh OUT_DIR REPO_DIR [REPO_DIR ...]\n"
    "#   ZAP_TARGETS=<file of URLs> also runs the OWASP ZAP baseline (passive only: it crawls ~1 min and reads the\n"
    "#   answers; it sends no attacks) against each URL. Only point it at Jason's own sites.\n"
    "# 2026-12-07 (Jason: \"what about the OWASP framework to be scanned in\"): semgrep now also runs the OWASP Top 10\n"
    "#   rule pack (p/owasp-top-ten) next to p/default, and the ZAP baseline (OWASP's web scanner) covers the live pages.\n"
    "#   One file for NUC and PC: on Git Bash the docker socket path needs a double slash (WAS a separate scan_all_pc.sh).\n"
    "set -u\n"
    "case \"$(uname -s)\" in MINGW*|MSYS*) SOCK=//var/run/docker.sock ;; *) SOCK=/var/run/docker.sock ;; esac\n")
rep("OSV=ghcr.io/google/osv-scanner:latest\n", "OSV=ghcr.io/google/osv-scanner:latest\nZAP=zaproxy/zap-stable:latest\n")
rep("-v /var/run/docker.sock:/var/run/docker.sock:ro", "-v \"$SOCK\":/var/run/docker.sock:ro")
rep("semgrep scan --config p/default " + BS, "semgrep scan --config p/default --config p/owasp-top-ten " + BS)
rep("# 5. CISA KEV",
    "# 5. OWASP ZAP baseline (passive) on the live pages, if a target list was given\n"
    "if [ -n \"${ZAP_TARGETS:-}\" ] && [ -f \"$ZAP_TARGETS\" ]; then\n"
    "  docker image inspect \"$ZAP\" >/dev/null 2>&1 || docker pull -q \"$ZAP\" >/dev/null\n"
    "  mkdir -p \"$OUT/zap\" && chmod 777 \"$OUT/zap\"   # the ZAP image runs as user zap (uid 1000) and writes here\n"
    "  while read -r url; do\n"
    "    case \"$url\" in https://*) ;; *) continue ;; esac\n"
    "    safe=$(printf %s \"$url\" | sed 's#https://##' | tr -c 'A-Za-z0-9._-' '_')\n"
    "    docker run --rm -v \"$OUT/zap\":/zap/wrk:rw \"$ZAP\" zap-baseline.py -t \"$url\" -m 1 -T 5 -I " + BS + "\n"
    "      -J \"$safe.json\" >/dev/null 2>> \"$OUT/zap/errors.log\" || echo \"$url\" >> \"$OUT/zap/failed.txt\"\n"
    "  done < \"$ZAP_TARGETS\"\n"
    "  log \"zap done: $(ls \"$OUT/zap\"/*.json 2>/dev/null | wc -l) pages\"\n"
    "fi\n\n"
    "# 6. CISA KEV")
p.write_text(s)
print("patched")
