import sys,time; sys.path.insert(0,r"D:\scratchpad\nuc\session-2026-12-22\docs-host")
import docs_mcp as M, docs_client as C, base64
print(M.machines())
for h in ("nuc","laptop"):
    for op,kw in (("pdf",{"md":"# Test\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n<script>alert(1)</script>"}),("docx",{"md":"# Test\n\nHead\n\nx | y\n\n## Work\n\n- one"})):
        t=time.time()
        try: r=C.job(op,only=h,timeout=90,**kw); print(h,op,"ok",len(base64.b64decode(r["data"])),"bytes, job",r["secs"],"s, trip",round(time.time()-t,2),"s")
        except ValueError as e: print(h,op,"FAIL",e)
        C.DOWN.clear()
