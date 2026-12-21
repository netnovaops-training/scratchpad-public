"""Gateway: add Claude (Jason 12-17: "We can also integrate Claude"). Model names "claude" and "claude-vision" ->
anthropic/claude-haiku-5-5 (cheap; reads photos). Key = GW_ANTHROPIC_API_KEY, a pass:// ref to
"API keys/ai-stack ANTHROPIC_API_KEY/password". config.yaml is a single-file bind mount: edit in place.
Backups first; re-run is a no-op."""
import pathlib
import shutil

H = pathlib.Path.home() / "nuc-homelab"
A = pathlib.Path.home() / "archive/2026-12-17"
cfg, comp, env = H / "litellm-gw/config.yaml", H / "docker-compose.yml", H / ".env"
for f, n in ((cfg, "litellm-config.yaml"), (comp, "docker-compose.yml"), (env, "env")):
    shutil.copy2(f, A / f"{n}.before-claude")

t = cfg.read_text()
anchor = "  - model_name: cloud-vision\n"
add = ("  # 12-17 Jason: \"We can also integrate Claude\". Haiku 5.5: cheap, text + photos (food pictures in SparkyFitness).\n"
       "  - model_name: claude\n"
       "    litellm_params: {model: anthropic/claude-haiku-5-5, api_key: os.environ/GW_ANTHROPIC_API_KEY, rpm: 10, tpm: 100000}\n"
       "  - model_name: claude-vision\n"
       "    litellm_params: {model: anthropic/claude-haiku-5-5, api_key: os.environ/GW_ANTHROPIC_API_KEY, rpm: 10, tpm: 100000}\n")
if "model_name: claude\n" not in t:
    t = t.replace(anchor, add + anchor, 1)
    with open(cfg, "r+") as f:
        f.seek(0)
        f.write(t)
        f.truncate()

c = comp.read_text()
a2 = "      - GW_GEMINI_API_KEY=${GW_GEMINI_API_KEY:-}\n"
if "GW_ANTHROPIC_API_KEY" not in c:
    c = c.replace(a2, a2 + "      - GW_ANTHROPIC_API_KEY=${GW_ANTHROPIC_API_KEY:-}\n", 1)
    with open(comp, "r+") as f:
        f.seek(0)
        f.write(c)
        f.truncate()

e = env.read_text()
if "\nGW_ANTHROPIC_API_KEY=" not in "\n" + e:
    with open(env, "a") as f:
        f.write("GW_ANTHROPIC_API_KEY=pass://API keys/ai-stack ANTHROPIC_API_KEY/password\n")
print("ok", t.count("model_name: claude"), c.count("GW_ANTHROPIC_API_KEY"))
