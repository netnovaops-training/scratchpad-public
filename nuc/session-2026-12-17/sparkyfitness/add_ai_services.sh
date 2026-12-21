#!/bin/sh
# SparkyFitness shared AI services (is_public, user_id NULL = for everyone), all through the NUC gateway door on the
# sparkyfitness-net bridge (http://172.28.0.1:8553, Caddy -> litellm-gw) with the capped key "sparkyfitness" ($3/day).
# The key goes Pass -> stdin -> node in the app container, encrypted the app's way (aes-256-gcm, its
# SPARKY_FITNESS_API_ENCRYPTION_KEY); only ciphertext reaches the DB. Nothing is printed but names and ids.
# Re-run is safe: a service name that exists is skipped.
set -e
ENC=$(~/bin/pass item view --vault-name "NUC services" --item-title "LiteLLM gateway key sparkyfitness (NUC, 2026-12-17)" --field "API Key" |
  tr -cd '[:alnum:]_-' |
  docker exec -i sparkyfitness-server node -e '
const c=require("crypto");let s="";process.stdin.on("data",d=>s+=d).on("end",()=>{
const k=Buffer.from(process.env.SPARKY_FITNESS_API_ENCRYPTION_KEY,"hex");const iv=c.randomBytes(12);
const x=c.createCipheriv("aes-256-gcm",k,iv);let e=x.update(s,"utf8","base64");e+=x.final("base64");
process.stdout.write([e,iv.toString("base64"),x.getAuthTag().toString("base64")].join(" "));});')
set -- $ENC
[ -n "$3" ] || { echo "encrypt failed"; exit 1; }
URL=http://172.28.0.1:8553/v1
add() {  # name model
  docker exec sparkyfitness-db psql -U sparky -d sparkyfitness_db -tAc "
    insert into ai_service_settings (user_id,is_public,service_name,service_type,custom_url,is_active,model_name,
      encrypted_api_key,api_key_iv,api_key_tag,created_at,updated_at)
    select NULL,TRUE,'$1','openai_compatible','$URL',TRUE,'$2','$E','$I','$T',now(),now()
    where not exists (select 1 from ai_service_settings where is_public and service_name='$1') returning service_name"
}
E=$1 I=$2 T=$3
add "House AI (local, Ollama)" chat
add "House AI fast (light)" fast
add "House vision (local)" vision
add "Claude" claude
add "Claude vision" claude-vision
add "Gemini vision" cloud-vision
add "Groq (fast, free tier)" groq-fast
add "Groq (large)" groq
docker exec sparkyfitness-db psql -U sparky -d sparkyfitness_db -tAc "select service_name, model_name from ai_service_settings where is_public order by created_at"
