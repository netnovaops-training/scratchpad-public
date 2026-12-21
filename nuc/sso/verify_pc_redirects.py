"""verify_pc_redirects.py - Tandoor and Audiobookshelf (PC) send the right client_id + redirect_uri.

Neither publishes a port, so each request runs from a
throwaway python container on ai-stack_default. No secrets involved. (2026-11-24)
"""
import subprocess
import urllib.parse as u

PROBE = r'''
import http.client,sys
host,port,path,vhost=sys.argv[1],int(sys.argv[2]),sys.argv[3],sys.argv[4]
c=http.client.HTTPConnection(host,port,timeout=20)
c.request("GET",path,headers={"Host":vhost,"X-Forwarded-Proto":"https","X-Forwarded-Host":vhost})
r=c.getresponse(); print(r.status, r.getheader("Location") or "")
'''


def show(name, out):
    code, _, url = out.strip().partition(" ")
    p = u.urlparse(url)
    q = u.parse_qs(p.query)
    print(f"{name}: {code} {p.netloc}{p.path} client_id={','.join(q.get('client_id', []))} "
          f"redirect_uri={','.join(q.get('redirect_uri', []))}")


r = subprocess.run(["docker", "run", "--rm", "--network", "ai-stack_default", "python:3.12-slim",
                    "python", "-c", PROBE, "tandoor", "80",
                    "/accounts/oidc/household/login/?process=login", "example.org"],
                   capture_output=True, text=True)
show("tandoor", r.stdout or r.stderr[-200:])
r = subprocess.run(["docker", "run", "--rm", "--network", "ai-stack_default", "python:3.12-slim",
                    "python", "-c", PROBE, "audiobookshelf", "80",
                    "/audiobookshelf/auth/openid?callback=https://example.org/audiobookshelf/login",
                    "example.org"], capture_output=True, text=True)
show("audiobookshelf", r.stdout or r.stderr[-200:])
