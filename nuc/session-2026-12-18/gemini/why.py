"""Show why a Gemini key is refused (error text only; the key is blanked out of anything printed)."""
import os, urllib.request, urllib.error
k = os.environ["GEMINI_API_KEY"].strip()
for how in ("header", "query"):
    url = "https://generativelanguage.googleapis.com/v1beta/models?pageSize=1" + ("&key=" + k if how == "query" else "")
    req = urllib.request.Request(url, headers={"x-goog-api-key": k} if how == "header" else {})
    try:
        urllib.request.urlopen(req, timeout=30); print(how, "OK")
    except urllib.error.HTTPError as e:
        print(how, e.code, e.read().decode()[:400].replace(k, "<key>"))
print("prefix-class", k[:3].isalpha(), "has dot", "." in k)
