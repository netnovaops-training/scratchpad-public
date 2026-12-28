"""career_mcp_http.py (2026-12-22): the Career KB for Hermes Agent, on the PC's private compose network only.
The bearer token picks the person (CAREER_TOKENS "<token>=<folder>,..."), the same tokens as hermes-memory-mcp, so
Mom's Hermes can only read Mom's folder and Jason's only Jason's. Read-only mounts, no published port."""
import hmac
import os

from mcp.server.fastmcp import Context, FastMCP

from career_kb import KB

KBS = [(t, KB("/kb/" + d)) for t, d in (p.split("=", 1) for p in os.environ.get("CAREER_TOKENS", "").split(",") if "=" in p) if t]
MAIL = {}
mcp = FastMCP("career-kb", host="0.0.0.0", port=8651, stateless_http=True, json_response=True)


def kb(ctx: Context) -> KB:
    """The caller's own KB from the bearer token (constant-time compare); raises if unknown."""
    req = ctx.request_context.request
    tok = (req.headers.get("authorization", "") if req else "").removeprefix("Bearer ").strip()
    for t, k in KBS:
        if tok and hmac.compare_digest(tok.encode(), t.encode()):
            return k
    raise PermissionError("unknown token")


@mcp.tool()
def kb_profile(ctx: Context) -> str:
    """Start here: the person's recruiter brief, writing voice and proven skills."""
    return kb(ctx).profile()


@mcp.tool()
def kb_search(query: str, ctx: Context, kind: str = "") -> str:
    """Find courses, projects, skills, jobs and packs by words. kind (optional): guides, templates, voice, skills, education, projects, market, jobs, packs."""
    return kb(ctx).search(query, kind)


@mcp.tool()
def kb_get(path: str, ctx: Context) -> str:
    """Read one file in full, by the path kb_search shows in [brackets]."""
    return kb(ctx).get(path)


@mcp.tool()
def jobs_list(ctx: Context, status: str = "") -> str:
    """Jobs found, best match first. status (optional): new, packed, sent, applied, skipped, reply."""
    return kb(ctx).jobs(status)


@mcp.tool()
def job_pack(job: str, ctx: Context) -> str:
    """The resume, cover letter and answers made for one job (job = file name from jobs_list)."""
    return kb(ctx).pack(job)


@mcp.tool()
def market_trends(ctx: Context) -> str:
    """Skills the job market asks for now, and the gaps."""
    return kb(ctx).trends()


@mcp.tool()
def kb_contacts(query: str, ctx: Context) -> str:
    """People and companies this person has e-mailed: search by name, company or topic (recruiters, schools, agencies)."""
    k = kb(ctx); p = k.root.parent / (k.root.name + "-mail")
    if not p.is_dir():
        return "No e-mail index for this person."
    if str(p) not in MAIL:
        MAIL[str(p)] = KB(p)
    return MAIL[str(p)].search(query)


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
