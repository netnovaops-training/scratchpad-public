"""hermes_e2e.py (12-22): ask Jason's Hermes for a PDF the way a person would. Run: docker exec -i hermes-agent-jason python3 - < hermes_e2e.py"""
import json, os, time, urllib.request
t = time.time(); b = {"model": "hermes-agent", "stream": False, "messages": [{"role": "user", "content": "Use your docs tools. Make a PDF named 'Hermes made this' with a heading 'Home machines' and a 2-row table of the machines you can use. Then tell me which machine made it."}]}
r = urllib.request.Request("http://127.0.0.1:8642/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["API_SERVER_KEY"]})
try: print(json.load(urllib.request.urlopen(r, timeout=1500))["choices"][0]["message"]["content"][:600])
except Exception as e: print("FAILED", type(e).__name__, str(e)[:200])
print(round(time.time() - t), "s")
