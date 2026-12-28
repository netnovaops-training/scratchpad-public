"""docs_mcp_http.py (12-22): the same document tools for Hermes, on the PC's private compose network. Token required; made files land in OUT."""
import hmac, os
from mcp.server.fastmcp import Context, FastMCP
import docs_mcp as D
TOK = os.environ["DOCS_TOKEN"]; mcp = FastMCP("docs", host="0.0.0.0", port=8652, stateless_http=True, json_response=True)
def ok(ctx):
    r = ctx.request_context.request; t = (r.headers.get("authorization", "") if r else "").removeprefix("Bearer ").strip()
    if not t or not hmac.compare_digest(t.encode(), TOK.encode()): raise PermissionError("unknown token")
def run(ctx, f, *a):
    ok(ctx)
    try: return f(*a)
    except ValueError as e: return str(e)
@mcp.tool()
def to_markdown(path: str, ctx: Context, save_copy: bool = False) -> str:
    """Read a PDF, scan, photo, Word, Excel or PowerPoint file as Markdown. path = file path inside the documents folder."""
    return run(ctx, D.to_markdown, path, save_copy)
@mcp.tool()
def make_pdf(markdown: str, ctx: Context, name: str = "document") -> str:
    """Make a clean PDF from Markdown."""
    return run(ctx, D.make_pdf, markdown, name)
@mcp.tool()
def make_word(markdown: str, ctx: Context, name: str = "document") -> str:
    """Make a Word file from Markdown."""
    return run(ctx, D.make_word, markdown, name)
@mcp.tool()
def machines(ctx: Context) -> str:
    """Which document machines are on."""
    return run(ctx, D.machines)
if __name__ == "__main__": mcp.run(transport="streamable-http")
