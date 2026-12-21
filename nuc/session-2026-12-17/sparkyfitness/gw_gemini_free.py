"""Gateway: the free Gemini key (Jason renamed it "Gemini Free Tier API Key"; tested 200 on 12-17).
gemini-free   -> gemini/gemini-flash-latest (free tier, own rate limits)
gemini-search -> same model with Google Search grounding (web_search_options), for food / product lookups.
In place (single-file bind mounts); backups first; re-run is a no-op."""
import pathlib
import shutil

H = pathlib.Path.home() / "nuc-homelab"
A = pathlib.Path.home() / "archive/2026-12-17"
cfg, comp, env = H / "litellm-gw/config.yaml", H / "docker-compose.yml", H / ".env"
for f, n in ((cfg, "litellm-config.yaml"), (comp, "docker-compose.yml"), (env, "env")):
    shutil.copy2(f, A / f"{n}.before-geminifree")


def put(p, old, new):
    """Insert/replace once in file p, in place."""
    t = p.read_text()
    if new in t:
        return
    t = t.replace(old, new, 1) if old else t + new
    with open(p, "r+") as f:
        f.seek(0)
        f.write(t)
        f.truncate()


put(env, "", "GW_GEMINI_FREE_KEY=pass://API keys/Gemini Free Tier API Key/API Key\n")
a = "      - GW_GROQ_API_KEY=${GW_GROQ_API_KEY:-}\n"
put(comp, a, a + "      - GW_GEMINI_FREE_KEY=${GW_GEMINI_FREE_KEY:-}\n")
anchor = "  - model_name: cloud-vision\n"
put(cfg, anchor,
    "  # 12-17 free Gemini key: plain chat, and chat that searches Google first (grounding).\n"
    "  - model_name: gemini-free\n"
    "    litellm_params: {model: gemini/gemini-flash-latest, api_key: os.environ/GW_GEMINI_FREE_KEY, rpm: 10}\n"
    "  - model_name: gemini-search\n"
    "    litellm_params: {model: gemini/gemini-flash-latest, api_key: os.environ/GW_GEMINI_FREE_KEY, rpm: 10,"
    " web_search_options: {search_context_size: medium}}\n" + anchor)
print("ok", cfg.read_text().count("gemini-free"), comp.read_text().count("GW_GEMINI_FREE_KEY"))
