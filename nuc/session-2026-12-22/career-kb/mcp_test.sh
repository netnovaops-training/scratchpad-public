#!/bin/bash
# mcp_test.sh (12-22): piped MCP test of career-kb over ssh. Every line must say PASS.
c(){ printf '{"jsonrpc":"2.0","id":%s,"method":"tools/call","params":{"name":"%s","arguments":%s}}\n' "$1" "$2" "$3"; }
{ echo '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18"}}'
echo '{"jsonrpc":"2.0","method":"notifications/initialized"}'
echo '{"jsonrpc":"2.0","id":2,"method":"tools/list"}'
c 3 kb_search '{"query":"SOC analyst SIEM"}'; c 4 kb_get '{"path":"../.ssh/config"}'; c 5 kb_get '{"path":"/etc/passwd"}'; c 6 kb_get '{"path":".git/config"}'
c 7 jobs_list '{}'; c 8 market_trends '{}'; c 9 job_pack '{"job":"../../x"}'; c 10 nope '{}'; c 11 kb_search '{"query":"\" OR 1=1 --","kind":"bad"}'; c 12 kb_search '{}'
c 13 kb_get '{"path":"../career-kb-mom/README.md"}'; echo 'not json'; echo '[1]'; echo '{"jsonrpc":"2.0","id":14,"method":"bogus"}'; c 15 kb_search '{"query":"C++ \"AND\" NEAR("}'; } |
ssh -p 850 server@100.64.0.10 /home/user/bin/career-kb-mcp | py -3 -c '
import sys,json
R=[json.loads(l) for l in sys.stdin]; D={r.get("id"):r for r in R if r.get("id")}; E=[r["error"]["code"] for r in R if r.get("id") is None]
err=lambda i:D[i]["result"]["isError"]; txt=lambda i:D[i]["result"]["content"][0]["text"]
T=[("initialize",D[1]["result"]["serverInfo"]["name"]=="career-kb"),("6 read-only tools",len(D[2]["result"]["tools"])==6 and all(t["annotations"]["readOnlyHint"] for t in D[2]["result"]["tools"])),
("search finds jobs",not err(3) and "jobs/" in txt(3)),("escape ../ refused",err(4)),("absolute path refused",err(5)),(".git refused",err(6)),("jobs list",not err(7) and "%" in txt(7)),("trends",not err(8)),
("pack escape refused",err(9)),("unknown tool",D[10]["error"]["code"]==-32602),("bad kind",err(11)),("missing query",err(12)),("Mom folder refused",err(13)),("bad JSON + bad shape answered",sorted(E)==[-32700,-32600]),("unknown method",D[14]["error"]["code"]==-32601),("odd characters ok",not err(15))]
for n,o in T: print("PASS" if o else "FAIL",n)
print(txt(7)[:600])'
