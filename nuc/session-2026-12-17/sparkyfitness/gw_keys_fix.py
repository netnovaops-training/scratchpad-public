"""Gateway keys fix (Jason 12-17: new "Anthropic API" item; use the saved Gemini keys; try Groq).
Tested 12-17 (status codes only): Anthropic API 200 (old ai-stack ANTHROPIC_API_KEY 401); Gemini Tier 1 403,
ai-stack GEMINI_API_KEY_PAID 200, Gemini free tier 200 (title has a URL, so it cannot be a pass:// ref); Groq api 200.
.env refs repointed / added; config.yaml gets groq + groq-fast. Single-file bind mounts: edit in place. Backups first."""
import pathlib
import re
import shutil

H = pathlib.Path.home() / "nuc-homelab"
A = pathlib.Path.home() / "archive/2026-12-17"
cfg, comp, env = H / "litellm-gw/config.yaml", H / "docker-compose.yml", H / ".env"
for f, n in ((cfg, "litellm-config.yaml"), (comp, "docker-compose.yml"), (env, "env")):
    shutil.copy2(f, A / f"{n}.before-gwkeys")

REFS = {"GW_ANTHROPIC_API_KEY": "pass://API keys/Anthropic API/API Key",
        "GW_GEMINI_API_KEY": "pass://API keys/ai-stack GEMINI_API_KEY_PAID/password",
        "GW_GROQ_API_KEY": "pass://API keys/Groq api/API Key"}
e = env.read_text()
for k, v in REFS.items():
    if re.search(rf"^{k}=", e, re.M):
        e = re.sub(rf"^{k}=.*$", f"{k}={v}", e, flags=re.M)
    else:
        e += f"{k}={v}\n"
with open(env, "r+") as f:
    f.seek(0)
    f.write(e)
    f.truncate()

c = comp.read_text()
a2 = "      - GW_ANTHROPIC_API_KEY=${GW_ANTHROPIC_API_KEY:-}\n"
if "GW_GROQ_API_KEY" not in c:
    c = c.replace(a2, a2 + "      - GW_GROQ_API_KEY=${GW_GROQ_API_KEY:-}\n", 1)
    with open(comp, "r+") as f:
        f.seek(0)
        f.write(c)
        f.truncate()

t = cfg.read_text()
anchor = "  - model_name: cloud-vision\n"
add = ("  # 12-17 Groq (Jason: \"see if groq will allow me\"): key works; free tier has its own rate limits.\n"
       "  - model_name: groq\n"
       "    litellm_params: {model: groq/openai/gpt-oss-120b, api_key: os.environ/GW_GROQ_API_KEY, rpm: 20, tpm: 100000}\n"
       "  - model_name: groq-fast\n"
       "    litellm_params: {model: groq/openai/gpt-oss-20b, api_key: os.environ/GW_GROQ_API_KEY, rpm: 20, tpm: 100000}\n")
if "model_name: groq\n" not in t:
    t = t.replace(anchor, add + anchor, 1)
    with open(cfg, "r+") as f:
        f.seek(0)
        f.write(t)
        f.truncate()
print("ok", c.count("GW_GROQ_API_KEY"), t.count("model_name: groq"))
