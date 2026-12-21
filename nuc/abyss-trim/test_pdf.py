#!/usr/bin/env python3
"""test_pdf.py - Abyss PDF viewing (PDF.js, 2026-11-24): the server side, plain script like test_trim.py.

    docker build --target test -t abyss-pdf-test . && docker run --rm abyss-pdf-test python test_pdf.py

The server only SERVES the vendored files (no route or rule changed for PDFs). Runs the app in-process (Starlette
TestClient) with a scratch data folder; talks to nothing live. Checks: /static/pdfjs.js, /static/pdfworker.js and
/static/pdfdoc.js are served as JavaScript, the two PDF.js files are the pinned pdfjs-dist 6.5.438 release byte for
byte (sha256), the Apache-2.0 licence ships next to them; the strict CSP is unchanged on them (script-src 'self',
no 'unsafe-eval', no CDN, no worker-src widening); a stream member may load them (RB_PATH_RE); the PDF.js scripting
sandbox and the full viewer are NOT shipped; pdfdoc.js turns eval and XFA off and makes no text/annotation layer;
the three viewers use pdfdoc.js and no <embed>/<iframe>/<object>; the old "not available yet" text is gone.
Prints PASS/FAIL per check; exit 1 if any fail. The browser half (render, watermark, burn, JS PDF, shareable
download) is test_pdf_pw.py.
"""
import hashlib
import os
import sys
import tempfile

ADMIN = "jason@example.test"
TEST_PROXY = "proxy-test-" + "p" * 24
DATA = tempfile.mkdtemp(prefix="abyss-pdf-test-")
os.environ.update({"ABYSS_DATA": DATA, "ABYSS_ADMIN_EMAILS": ADMIN, "ABYSS_ALLOWED_PEERS": "testclient,127.0.0.1",
                   "ABYSS_PUBLIC_URL": "https://abyss.example.test", "ABYSS_SWEEP_SECONDS": "3600",
                   "ABYSS_PROXY_SECRET": TEST_PROXY, "ABYSS_IP_LIMIT": "100000", "ABYSS_FIND_AUTO": "0"})
os.environ.pop("ABYSS_FIND", None)

import app as abyss                                       # noqa: E402  (env first)
from starlette.testclient import TestClient               # noqa: E402

# pdfjs-dist 6.5.438 (npm 2026-11-01, integrity sha512-vg8Pw1x+AFKy4AMDvhuWl5cOYV8d698UoEANoFFhc79hqXDnZQqnOXox
# w3HG907WHOg1JYOvLhP756boddFxpA==): build/pdf.min.mjs -> static/pdfjs.js, build/pdf.worker.min.mjs -> pdfworker.js.
PDFJS_SHA256 = "3a88402882cfa3e7e72c2c9b5149f52f0f88baf1c5b62aa11a41abdbc2072440"
WORKER_SHA256 = "1e64c8240e54735ec5913b37acd5134747799cb8c6bb3777c70adbc01232d2aa"
LICENSE_SHA256 = "0d542e0c8804e39aa7f37eb00da5a762149dc682d7829451287e11b938e94594"   # its LICENSE (Apache-2.0)
STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
ok_all = True


def check(name, cond, extra=""):
    global ok_all
    ok_all &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name + (("  [" + str(extra) + "]") if extra else ""), flush=True)


def src(name):
    with open(os.path.join(STATIC, name), encoding="utf-8") as f:
        return f.read()


with TestClient(abyss.app, headers={"Origin": "https://abyss.example.test"}) as c:
    got = {}
    for name in ("pdfjs.js", "pdfworker.js", "pdfdoc.js"):
        r = c.get("/static/" + name)
        got[name] = r
        check("/static/%s served as JavaScript (200, text/javascript)" % name,
              r.status_code == 200 and r.headers["content-type"].startswith("text/javascript"), r.status_code)
    check("vendored PDF.js = pdfjs-dist 6.5.438 build/pdf.min.mjs byte for byte",
          hashlib.sha256(got["pdfjs.js"].content).hexdigest() == PDFJS_SHA256)
    check("vendored PDF.js worker = pdfjs-dist 6.5.438 build/pdf.worker.min.mjs byte for byte",
          hashlib.sha256(got["pdfworker.js"].content).hexdigest() == WORKER_SHA256)
    lic = os.path.join(STATIC, "PDFJS-LICENSE.txt")
    check("PDF.js licence file ships (Apache-2.0, the package's LICENSE byte for byte)",
          os.path.isfile(lic) and hashlib.sha256(open(lic, "rb").read()).hexdigest() == LICENSE_SHA256)
    check("the PDF.js files carry their licence header", "Licensed under the Apache License, Version 2.0"
          in got["pdfjs.js"].text[:2000] and "Apache License" in got["pdfworker.js"].text[:2000])
    csp = got["pdfworker.js"].headers.get("content-security-policy", "")
    check("CSP unchanged on the worker: script-src 'self' only, no unsafe-eval, no worker-src widening",
          csp == abyss.CSP and "script-src 'self';" in csp and "unsafe-eval" not in csp and "worker-src" not in csp
          and "http" not in csp, csp)
    check("the same CSP on the viewer pages", c.get("/v/" + "A" * 22).headers.get("content-security-policy") == abyss.CSP)
    for bad in ("pdf.sandbox.min.mjs", "pdfsandbox.js", "pdf.min.mjs", "../app.py", "PDFJS-LICENSE.txt"):
        check("not served: /static/" + bad, c.get("/static/" + bad).status_code == 404)
    check("no PDF.js scripting sandbox or full viewer in static/",
          not any(("sandbox" in f or "viewer" in f) and f.endswith((".js", ".mjs")) for f in os.listdir(STATIC)),
          sorted(os.listdir(STATIC)))
    for name in ("pdfjs.js", "pdfworker.js", "pdfdoc.js"):
        check("a stream member may load /static/" + name, abyss.RB_PATH_RE.match("/static/" + name) is not None)

    doc = src("pdfdoc.js")
    code = "\n".join(ln.split("//")[0] if "://" not in ln else ln for ln in doc.splitlines()
                     if not ln.lstrip().startswith("//"))    # the code without its comments
    check("pdfdoc.js: isEvalSupported false, enableXfa false, worker from this origin",
          "isEvalSupported: false" in doc and "enableXfa: false" in doc and 'workerSrc = "/static/pdfworker.js"' in doc
          and 'import("/static/pdfjs.js")' in doc)
    check("pdfdoc.js: no text layer, no annotation layer, no scripting, no CDN",
          all(x not in code for x in ("TextLayer", "AnnotationLayer", "enableScripting", "sandbox", "https://", "http://")))
    for v in ("view.js", "aview.js", "sview.js"):
        s = src(v)
        check(v + " draws PDFs through pdfdoc.js, with no <embed>/<iframe>/<object>",
              'import("/static/pdfdoc.js")' in s and not any(t in s for t in ('"embed"', '"iframe"', '"object"', "<embed", "<iframe", "<object")))
    for v in ("view.js", "aview.js"):
        s = src(v)
        check(v + " burns on beforeprint", 'addEventListener("beforeprint", () => burn("print"))' in s)
        check(v + " no longer says 'not available yet' / 'not built yet'", "not available yet" not in s and "not built yet" not in s)
    check("the viewers print nothing (CSS)", "@media print{body.viewer>*{display:none!important}}" in src("abyss.css"))

print("ALL PASS" if ok_all else "SOME FAILED")
sys.exit(0 if ok_all else 1)
