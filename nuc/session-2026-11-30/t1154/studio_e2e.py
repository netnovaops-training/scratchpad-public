"""studio_e2e.py - T1154 end-to-end test from the PC: starts the studio MCP over the real ssh path (same command Claude
Code uses), lists tools, and runs the checks. Prints only results, never a key. Spends at most one low image (~$0.002).

Run: python -I studio_e2e.py   (needs the `mcp` package on the PC: pip install mcp==1.30.0)
Checks: 5 tools listed; make_image ok + cost; same call again cached with cost 0; md_to_pdf with the image (PDF
bytes); md_to_docx; traversal/https/raw-HTML refs removed; oversize Markdown rejected; bad size rejected; usage.
OUTCOME: results recorded in T1154 Review in TODO-ALL.md.
"""
import asyncio
import json

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SSH = StdioServerParameters(command="ssh", args=["-T", "-o", "ConnectTimeout=10", "-p", "1143",
                                                 "jason@100.64.0.11", "/home/user/bin/studio-mcp-stdio"])


def show(name, res):
    """Print one tool result compactly (structured content if present, else text)."""
    if res.isError:
        print(f"{name}: ERROR {res.content[0].text[:160] if res.content else ''}")
        return None
    data = res.structuredContent or json.loads(res.content[0].text)
    if isinstance(data, dict) and "result" in data and len(data) == 1:
        data = data["result"]
    print(f"{name}: {json.dumps(data)[:300]}")
    return data


async def main():
    async with stdio_client(SSH) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            print("tools:", sorted(t.name for t in (await s.list_tools()).tools))
            img = show("make_image", await s.call_tool("make_image", {"prompt": "a watercolor sprout in a clay pot",
                                                                       "size": "1024x1024", "quality": "low"}))
            show("make_image again", await s.call_tool("make_image", {"prompt": "a watercolor sprout in a clay pot",
                                                                      "size": "1024x1024", "quality": "low"}))
            md = (f"# Studio test\n\nA test page from the Pi.\n\n![sprout](gen:{img['id']})\n\n"
                  "![bad](../../etc/passwd) ![web](https://example.com/x.png) <img src=\"file:///etc/passwd\">\n\n"
                  "![ref style][r]\n\n[r]: /etc/passwd\n\n| a | b |\n|---|---|\n| 1 | 2 |\n")
            show("md_to_pdf", await s.call_tool("md_to_pdf", {"markdown": md, "title": "Studio test"}))
            show("md_to_docx", await s.call_tool("md_to_docx", {"markdown": md, "title": "Studio test"}))
            show("oversize", await s.call_tool("md_to_pdf", {"markdown": "x" * 2_000_001}))
            show("bad size", await s.call_tool("make_image", {"prompt": "x", "size": "9999x9999"}))
            show("usage", await s.call_tool("usage", {}))
            show("list_outputs", await s.call_tool("list_outputs", {"limit": 3}))


asyncio.run(main())
