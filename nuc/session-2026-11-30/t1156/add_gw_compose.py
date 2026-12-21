#!/usr/bin/env python3
"""add_gw_compose.py - T1156: add litellm-gw + litellm-gw-db to ~/nuc-homelab/docker-compose.yml, and the gateway's
pass:// refs to secrets.refs (read by ~/bin/dc). Caller backs both files up first and runs `dc config -q` after.

Design (Jason 12-01 "Move litellm"): an always-on LiteLLM on the NUC.
- litellm-gw: host network so it can reach the PC LiteLLM through Caddy's loopback :8547; listens on 127.0.0.1:4100
  only (--host 127.0.0.1). Pinned v1.97.0 (same as the PC). Tailnet door is Caddy :8553 (separate step).
- litellm-gw-db: postgres 17.6-alpine, published on 127.0.0.1:5434 only (the gateway is on the host network).
No values in either file: secrets.refs holds pass:// references only.
Refuses if litellm-gw already exists or the anchors are missing. OUTCOME: see T1156 Review in TODO-ALL.md.
"""
import sys

COMPOSE = "/home/user/nuc-homelab/docker-compose.yml"
REFS = "/home/user/nuc-homelab/secrets.refs"
SERVICES = '''
  # --- T1156 (2026-12-01): always-on LiteLLM gateway (config: litellm-gw/config.yaml) ------------------------------
  # Jason: "Move litellm". The PC LiteLLM stays for PC apps and local-only NUC jobs (:8547); this one is for the Pi
  # studio MCP, team MCP, Hermes and n8n, with per-key daily caps. Loopback 4100 only; tailnet door Caddy :8553.
  litellm-gw-db:
    image: postgres:17.6-alpine
    container_name: litellm-gw-db
    restart: unless-stopped
    environment:
      - POSTGRES_USER=litellm
      - POSTGRES_DB=litellm
      - POSTGRES_PASSWORD=${GW_DB_PASSWORD:?run through ~/bin/dc (Pass)}
    volumes:
      - litellm_gw_db:/var/lib/postgresql/data
    ports:
      - "127.0.0.1:5434:5432"
    mem_limit: 512m
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U litellm -d litellm"]
      interval: 10s
      timeout: 5s
      retries: 10
  litellm-gw:
    image: ghcr.io/berriai/litellm:v1.97.0
    container_name: litellm-gw
    restart: unless-stopped
    network_mode: host
    depends_on:
      litellm-gw-db:
        condition: service_healthy
    volumes:
      - ./litellm-gw/config.yaml:/app/config.yaml:ro
    command: ["--config", "/app/config.yaml", "--host", "127.0.0.1", "--port", "4100", "--num_workers", "1"]
    environment:
      - DATABASE_URL=postgresql://litellm:${GW_DB_PASSWORD}@127.0.0.1:5434/litellm
      - GW_MASTER_KEY=${GW_MASTER_KEY:?run through ~/bin/dc (Pass)}
      - GW_PC_KEY=${GW_PC_KEY:-}
      - GW_DEEPSEEK_API_KEY=${GW_DEEPSEEK_API_KEY:-}
      - GW_OPENAI_API_KEY=${GW_OPENAI_API_KEY:-}
      - GW_GEMINI_API_KEY=${GW_GEMINI_API_KEY:-}
      - LITELLM_LOG=INFO
      - DISABLE_ADMIN_UI=True
    mem_limit: 1500m
    healthcheck:
      test: ["CMD-SHELL", "python -c \\"import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:4100/health/liveliness',timeout=3).status==200 else 1)\\""]
      interval: 30s
      timeout: 5s
      retries: 5
      start_period: 60s
'''
VOLUME = "  litellm_gw_db:   # T1156 gateway Postgres\n"
REF_LINES = """# T1156 (2026-12-01) NUC LiteLLM gateway
GW_MASTER_KEY=pass://NUC services/LiteLLM gateway master key (NUC, 2026-12-01)/API Key
GW_DB_PASSWORD=pass://NUC services/LiteLLM gateway DB password (NUC, 2026-12-01)/API Key
GW_PC_KEY=pass://NUC services/LiteLLM PC key for NUC gateway (2026-12-01)/API Key
GW_DEEPSEEK_API_KEY=pass://API keys/Deepseek_Flash_4_1(Nov_30_26)/API Key
GW_OPENAI_API_KEY=pass://API keys/OpenAi API/API Key
GW_GEMINI_API_KEY=pass://API keys/ai-stack GEMINI_API_KEY/password
"""

text = open(COMPOSE, encoding="utf-8").read()
if "litellm-gw:" in text:
    sys.exit("litellm-gw already in compose; nothing written")
if text.count("\nvolumes:\n") != 1:
    sys.exit("top-level volumes: anchor not found once; nothing written")
text = text.replace("\nvolumes:\n", SERVICES + "\nvolumes:\n" + VOLUME, 1)
open(COMPOSE, "w", encoding="utf-8").write(text)
refs = open(REFS, encoding="utf-8").read()
if "GW_MASTER_KEY=" not in refs:
    open(REFS, "a", encoding="utf-8").write(("" if refs.endswith("\n") else "\n") + REF_LINES)
print("compose: litellm-gw + litellm-gw-db + volume added; secrets.refs: GW_* refs added")
