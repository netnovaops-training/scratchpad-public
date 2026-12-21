#!/bin/sh
# Which saved AI keys work? For each Pass item: read the key (first field that has a value), call the provider's
# free "list models" endpoint with the key in a HEADER (never a URL), print item, field, length and HTTP status only.
try_item() {  # vault title kind
  for f in password "API Key" "API key" apiKey key; do
    v=$(~/bin/pass item view --vault-name "$1" --item-title "$2" --field "$f" 2>/dev/null | tr -cd '[:alnum:]_.-')
    [ -n "$v" ] && break
  done
  [ -n "$v" ] || { echo "$1 | $2 | no key field"; return; }
  case $3 in
    gemini) code=$(printf 'header = "x-goog-api-key: %s"\n' "$v" | curl -s -o /tmp/k.out -w '%{http_code}' -K - https://generativelanguage.googleapis.com/v1beta/models) ;;
    groq) code=$(printf 'header = "Authorization: Bearer %s"\n' "$v" | curl -s -o /tmp/k.out -w '%{http_code}' -K - https://api.groq.com/openai/v1/models) ;;
    anthropic) code=$(printf 'header = "x-api-key: %s"\n' "$v" | curl -s -o /tmp/k.out -w '%{http_code}' -K - -H 'anthropic-version: 2023-06-01' https://api.anthropic.com/v1/models) ;;
  esac
  echo "$1 | $2 | field=$f len=${#v} | HTTP $code"
  v=""
}
try_item "API keys" "Anthropic API" anthropic
try_item "API keys" "ai-stack ANTHROPIC_API_KEY" anthropic
try_item "API keys" "Gemini Tier 1 (aistudio.google.com api-keys)" gemini
try_item "API keys" "Gemini free tier https://aistudio.google.com/api-keys" gemini
try_item "API keys" "ai-stack GEMINI_API_KEY" gemini
try_item "API keys" "ai-stack GEMINI_API_KEY_PAID" gemini
try_item "NUC services" "NUC env GEMINI_API_KEY (2026-12-07)" gemini
try_item "API keys" "Groq api" groq
try_item "NUC services" "https://console.groq.com/keys" groq
/bin/rm -f /tmp/k.out
grep -n 'GW_GEMINI_API_KEY=' /home/user/nuc-homelab/.env | sed -E 's#pass://([^/]*)/([^/]*)/.*#\1 | \2#'
