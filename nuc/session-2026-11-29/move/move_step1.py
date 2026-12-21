#!/usr/bin/env python3
"""move_step1.py -- move the NUC's cron scripts off zapto.org / duckdns.org (T1088 code move, step 1, 2026-11-29).

1. Caddyfile copy at /tmp/Caddyfile.new: add a loopback-only LiteLLM listener http://127.0.0.1:8547 (no public port).
   The NUC's own scripts POST to LiteLLM; the .com name goes through Cloudflare, which answers Python-urllib with 403,
   and the duckdns name may only ever answer a 308, which urllib does not follow on POST.
2. Scripts (paths under ~): LLM callers -> http://127.0.0.1:8547; page links -> https://example.com; the
   maint_notice sign-in check -> the loopback .com listener with a Host header.
Every replace is checked. The caller backs up first (~/archive/2026-11-29/move-step1/).
"""
import sys
from pathlib import Path

H = Path.home()


def patch(p, pairs):
    p = Path(p) if str(p).startswith("/") else H / p
    s = p.read_text()
    for a, b in pairs:
        assert s.count(a) == 1, (str(p), a[:60])
        s = s.replace(a, b)
    p.write_text(s)
    print("patched", p)


if "--caddy" in sys.argv:
    patch("/tmp/Caddyfile.new", [(
        "http://llm.example.com:8545 {",
        "# 2026-11-29 (move off old names, step 1): the NUC's own scripts reach LiteLLM here, loopback only, no public\n"
        "# port: plain http, no Cloudflare (403 for Python-urllib), no redirect (urllib does not follow a 308 on POST).\n"
        "# Callers: coach, digest, enrich_local, heal_reminders, llm_check, stock in ~/learning-src.\n"
        "http://127.0.0.1:8547 {\n\tbind 127.0.0.1\n\timport site_llm\n}\n"
        "http://llm.example.com:8545 {")])
    sys.exit()

LLM = "http://127.0.0.1:8547"
patch("learning-src/heal_reminders.py", [('LLM = "https://llm.home.example.net/v1/chat/completions"',
                                          f'LLM = "{LLM}/v1/chat/completions"  # 2026-11-29: loopback LiteLLM (Caddyfile.nuc :8547)')])
patch("learning-src/coach.py", [('LLM = "https://llm.home.example.net/v1/chat/completions"',
                                 f'LLM = "{LLM}/v1/chat/completions"  # 2026-11-29: loopback LiteLLM (Caddyfile.nuc :8547)')])
patch("learning-src/enrich_local.py", [('LLM = "https://llm.home.example.net/v1/chat/completions"',
                                        f'LLM = "{LLM}/v1/chat/completions"  # 2026-11-29: loopback LiteLLM (Caddyfile.nuc :8547)')])
patch("learning-src/digest.py", [('LLM_URL = "https://llm.home.example.net/v1"',
                                  f'LLM_URL = "{LLM}/v1"  # 2026-11-29: loopback LiteLLM (Caddyfile.nuc :8547)')])
patch("learning-src/stock.py", [('LLM_URL = "https://llm.home.example.net/v1"',
                                 f'LLM_URL = "{LLM}/v1"')])
patch("learning-src/llm_check.py", [('url = "https://llm.home.example.net/v1"', f'url = "{LLM}/v1"')])
patch("resume-nightly.sh", [("for u in https://example.org/secrets/ https://example.org/backlog/ \\\n"
                             "         https://example.org/reviews/ https://example.org/tickets/; do",
                             "for u in https://example.com/secrets/ https://example.com/backlog/ \\\n"
                             "         https://example.com/reviews/ https://example.com/tickets/; do")])
patch("learning-src/wall_ensure.sh", [("export ABS_URL=https://example.org/audiobookshelf",
                                       "export ABS_URL=https://example.com/audiobookshelf")])
patch("learning-src/make_share.py", [('SITE = "https://example.org/g"', 'SITE = "https://example.com/g"')])
patch("learning-src/maint_notice.py", [('''    code = sh("curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "-m", "10", "--resolve",
              "example.org:443:192.168.1.86", "https://example.org/auth/")''',
                                        '''    # 2026-11-29: the .com sign-in through the loopback listener cloudflared uses (zapto has no DNS since 11-28)
    code = sh("curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "-m", "10", "-H", "Host: example.com",
              "http://127.0.0.1:8545/auth/")''')])
patch("hwmon/hw_watch.py", [("Dashboard: https://example.org/grafana/d/hw-health/",
                             "Dashboard: https://example.com/grafana/d/hw-health/")])
