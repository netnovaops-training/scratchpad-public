"""Test hermes-memory-mcp from inside its container (tokens from MEM_TOKENS env, never printed)."""
import asyncio, os
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
pairs = [p.split("=", 1) for p in os.environ["MEM_TOKENS"].split(",")]
async def call(tok, tool, args=None):
    async with streamablehttp_client("http://127.0.0.1:8650/mcp", headers={"Authorization": f"Bearer {tok}"}) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            res = await s.call_tool(tool, args or {})
            return res.isError, "".join(getattr(c, "text", "") for c in res.content)
async def main():
    for tok, email in pairs:
        err, txt = await call(tok, "list_facts")
        print(email, "list_facts err", err, "facts", txt.count("\n") + 1 if txt and not err else 0)
    err, txt = await call(pairs[0][0], "recall", {"query": "cpap machine"})
    print("mom recall cpap:", err, txt.splitlines()[0][:80] if txt else "")
    err, txt = await call("wrong-token", "list_facts")
    print("bad token err", err, txt[:60])
asyncio.run(main())
