"""pass_provider_notes.py - 2026-12-07: write "where to log in and how to change it" into the note of every Proton Pass
item that holds a key from an outside (cloud) provider. Jason: "put the login address to the pass APIs that are cloud
provider so I can easily login and change, like Google Cloud, instructions in the notes".

Touches ONLY the note field. An empty note (or one this script wrote) gets the block; a note Jason wrote is kept word for
word and the block is added under it. Never reads or prints a secret value. Run: py -3.14 -I pass_provider_notes.py [--dry-run]
"""
import json
import os
import subprocess
import sys

os.environ["PROTON_PASS_KEY_PROVIDER"] = "fs"
MARK = "WHERE TO MANAGE THIS KEY"
DRY = "--dry-run" in sys.argv

# provider: (login / key page, how to change it). Steps are the provider's own key page flow, as of 2026-12.
P = {
    "aistudio": ("https://aistudio.google.com/api-keys",
                 "Sign in with the Google account > API keys > Create API key (pick the same Cloud project) > copy it into this "
                 "item > delete the old key there. Billing / quota: https://console.cloud.google.com/billing"),
    "gcloud": ("https://console.cloud.google.com/apis/credentials",
               "Google Cloud console > pick the project (top bar) > APIs & Services > Credentials > the key > Regenerate key "
               "(or Create credentials > API key, then delete the old one). Restrict it to the one API it needs."),
    "appsscript": ("https://script.google.com/home",
                   "Apps Script > the ticket project > Deploy > Manage deployments (web app URL). The shared secret is in "
                   "Project settings > Script properties: set a new value there and here at the same time."),
    "gmailapp": ("https://myaccount.google.com/apppasswords",
                 "Google Account > Security > 2-Step Verification must be on > App passwords > create a new one, paste here, "
                 "then remove the old one from the list."),
    "anthropic": ("https://console.anthropic.com/settings/keys",
                  "Anthropic Console > Settings > API keys > Create key > paste here > Disable / delete the old key. "
                  "Spend limits: Settings > Limits."),
    "openai": ("https://platform.openai.com/api-keys",
               "OpenAI platform > API keys > Create new secret key (shown once) > paste here > revoke the old key. "
               "Usage limits: Settings > Limits."),
    "openrouter": ("https://openrouter.ai/settings/keys",
                   "OpenRouter > Settings > Keys > Create key (set a credit limit) > paste here > delete the old key."),
    "groq": ("https://console.groq.com/keys", "GroqCloud console > API Keys > Create API key > paste here > delete the old key."),
    "deepseek": ("https://platform.deepseek.com/api_keys",
                 "DeepSeek platform > API keys > Create new API key > paste here > delete the old key."),
    "hf": ("https://huggingface.co/settings/tokens",
           "Hugging Face > Settings > Access Tokens > New token (read-only unless it must write) > paste here > "
           "Invalidate the old token."),
    "tavily": ("https://app.tavily.com/home", "Tavily dashboard > API Keys > + (new key) > paste here > delete the old key."),
    "serper": ("https://serper.dev/api-key", "Serper dashboard > API Key > Regenerate > paste here (the old key stops at once)."),
    "brave": ("https://api-dashboard.search.brave.com/app/keys",
              "Brave Search API dashboard > API Keys > Add API key > paste here > delete the old key."),
    "browserbase": ("https://www.browserbase.com/settings",
                    "Browserbase > Settings > API Keys > create a new key > paste here > delete the old key."),
    "datagov": ("https://api.data.gov/signup/",
                "api.data.gov keys cannot be edited: sign up again with the same email for a new key (emailed), paste it "
                "here. Also used by USDA FoodData Central (KITCHEN_USDA_KEY)."),
    "plantnet": ("https://my.plantnet.org/account", "my.plantnet.org > sign in > Account / Settings > API key > regenerate > paste here."),
    "trefle": ("https://trefle.io/profile", "Trefle > sign in > Profile > Access token > regenerate > paste here."),
    "perenual": ("https://perenual.com/user/developer", "Perenual > sign in > Developer > API key > paste here."),
    "inat": ("https://www.inaturalist.org/users/api_token",
             "iNaturalist API token page (signed in) gives a JWT that expires in 24 h: open it again for a fresh one."),
    "flora": ("https://floraapi.com/", "FloraAPI > sign in > dashboard > API key > regenerate > paste here."),
    "plantbook": ("https://open.plantbook.io/", "Open Plantbook > sign in > API keys (client id + secret) > new pair > paste here."),
    "permapeople": ("https://permapeople.org/", "Permapeople > sign in > Account > API key id + secret > regenerate > paste here."),
    "twilio": ("https://console.twilio.com/",
               "Twilio console > Account > API keys & tokens > Auth tokens > Request a secondary token > promote it to "
               "primary > paste here (Account SID never changes)."),
    "telegram": ("https://t.me/BotFather",
                 "Telegram > @BotFather > /mybots > the bot > API Token > Revoke current token > paste the new one here."),
    "cloudflare": ("https://one.dash.cloudflare.com/",
                   "Cloudflare Zero Trust > Networks > Tunnels > the NUC tunnel > Configure > Refresh token, paste here, then "
                   "restart cloudflared on the NUC (~/bin/dc up -d cloudflared)."),
    "simplefin": ("https://beta-bridge.simplefin.org/",
                  "SimpleFIN Bridge > sign in > Apps > disconnect the old app > New token > claim it in Actual > save here."),
    "upc": ("https://upcdatabase.org/", "upcdatabase.org > sign in > Account > API key > regenerate > paste here."),
    "books": ("https://console.cloud.google.com/apis/credentials",
              "Google Cloud console > project > APIs & Services > Credentials > the Books key > Regenerate (or new key, "
              "restricted to Books API) > paste here."),
}

# item title (exact, or prefix when it ends with *) -> provider
MAP = {
    "Tier 1 https://aistudio.google.com/api-keys": "aistudio",
    "Gemini free tier https://aistudio.google.com/api-keys": "aistudio",
    "ai-stack GEMINI_API_KEY": "aistudio", "ai-stack GEMINI_API_KEY_PAID": "aistudio",
    "Google Books API": "books", "Google docs ticket ": "appsscript",
    "Gmail app password (weekly email)": "gmailapp",
    "claude.ai": "anthropic", "ai-stack ANTHROPIC_API_KEY": "anthropic",
    "OpenAi API": "openai", "Casey ChatGPT key*": "openai",
    "ai-stack OPENROUTER_API_KEY": "openrouter",
    "Groq api": "groq", "https://console.groq.com/keys": "groq",
    "Deepseek_Flash_4_1*": "deepseek", "ai-stack HF_TOKEN": "hf",
    "https://app.tavily.com": "tavily", "Serper.dev": "serper",
    "api-dashboard.search.brave.com": "brave", "api-Brave": "brave",
    "https://www.browserbase.com/search": "browserbase",
    "Api.data.gov": "datagov", "ai-stack KITCHEN_USDA_KEY": "datagov",
    "https://my.plantnet.org/": "plantnet", "Plant Net Api": "plantnet",
    "https://trefle.io/": "trefle", "Perenual Api": "perenual", "https://www.inaturalist.org": "inat",
    "https://floraapi.com/": "flora", "https://open.plantbook.io/": "plantbook", "https://permapeople.org": "permapeople",
    "ai-stack TWILIO_AUTH_TOKEN": "twilio", "PC ai-stack TWILIO_ACCOUNT_SID*": "twilio",
    "ai-stack TELEGRAM_BOT_TOKEN": "telegram", "Cloudflare tunnel token (NUC)": "cloudflare",
    "SimpleFin Bridge Apo": "simplefin", "upcdatabase.org": "upc", "UPC Database API": "upc",
}


def provider_for(title):
    if title in MAP:
        return MAP[title]
    return next((v for k, v in MAP.items() if k.endswith("*") and title.startswith(k[:-1])), None)


def run(args):
    return subprocess.run(["pass-cli"] + args, capture_output=True, text=True, encoding="utf-8", errors="replace")


done = skipped = 0
for vault in ("API keys", "NUC services"):
    items = json.loads(run(["item", "list", vault, "--output", "json"]).stdout or "[]")
    items = items if isinstance(items, list) else items.get("items", [])
    for it in items:
        title = it.get("title", "")   # the list gives title + ids only (no note): the note is read per matched item
        prov = provider_for(title)
        if not prov:
            continue
        note = run(["item", "view", f"--share-id={it['share_id']}", f"--item-id={it['id']}", "--field", "note"]).stdout.strip()
        keep = ""
        if note and not note.startswith((MARK, "Manage / rotate:")):  # the second = my one-item test, 12-07
            if MARK in note:
                print(f"SKIP (already has the block) {vault} | {title}")
                skipped += 1
                continue
            keep = note + "\n\n"   # Jason's own note stays word for word on top; the block is added below it
        url, how = P[prov]
        text = keep + f"{MARK} (added 2026-12-07)\nLog in: {url}\nChange it: {how}\nAfter changing: restart whatever reads it " \
               f"(see the item title) and check it still works."
        if DRY:
            print(f"DRY {vault} | {title} -> {url}")
        else:
            r = run(["item", "update", f"--share-id={it['share_id']}", f"--item-id={it['id']}", f"--field=note={text}"])  # = form: an id can start with "-c" (clap took it as a flag, 12-07)
            print(("OK  " if r.returncode == 0 else "FAIL") + f" {vault} | {title} -> {url}" + ("" if r.returncode == 0 else " :: " + r.stderr.strip().splitlines()[-1][:160]))
        done += 1
print(f"{done} items {'would get' if DRY else 'got'} a note, {skipped} skipped")
