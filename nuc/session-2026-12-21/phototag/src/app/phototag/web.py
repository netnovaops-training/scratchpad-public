"""web.py: Phototag page + API. No NAS mount: it only reads/writes the DB cache and serves crops from DATA/crops.

Who can use it: only requests that came through the NUC Caddy SSO gate. Caddy adds X-Phototag-Key (a secret from
Proton Pass) and X-Auth-Email; both must match or the answer is 404 (nothing here is revealed to anyone else).
The Windows firewall also allows port 8560 only from the NUC's tailnet address.
Every edit runs in one transaction with its outbox row, so the writer makes the files match within a few seconds.
Handlers are async on purpose: one user, one SQLite connection, so requests run one at a time on the event loop.
"""
import hmac
import os
import time

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field

import cluster
from common import CROPS, DATA, connect, log, new_id, queue_writes, tx

KEY = os.environ.get("PHOTOTAG_KEY", "")
ALLOWED = {e.strip().lower() for e in os.environ.get("PHOTOTAG_ALLOWED_EMAILS", "").split(",") if e.strip()}
STATIC = os.path.join(os.path.dirname(__file__), "static")
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
con = connect()
# Starting names for the name box (Jason 2026-12-21: "me, my mom, sister, Roman, EZ and my grandma"; household list).
# A name with no accepted crops writes nothing to any file.
with tx(con):
    for _n in [x.strip() for x in os.environ.get("PHOTOTAG_SEED_NAMES", "").split(",") if x.strip()]:
        con.execute("INSERT OR IGNORE INTO identities(name, kind) VALUES (?, 'face')", (_n,))


@app.middleware("http")
async def gate(request: Request, call_next):
    t0 = time.time()
    rid = request.headers.get("x-request-id") or new_id()
    if request.url.path != "/healthz":
        key = request.headers.get("x-phototag-key", "")
        email = request.headers.get("x-auth-email", "").strip().lower()
        if not KEY or not hmac.compare_digest(key, KEY) or email not in ALLOWED:
            log("warn", "http.denied", path=request.url.path, request_id=rid)
            return Response(status_code=404)
    request.state.rid = rid
    resp = await call_next(request)
    resp.headers["Cache-Control"] = "no-store" if not request.url.path.startswith("/crop/") else "private, max-age=86400"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Content-Security-Policy"] = ("default-src 'self'; img-src 'self' data:; style-src 'self'; "
                                               "script-src 'self'; frame-ancestors 'none'; base-uri 'none'")
    if request.method != "GET" or resp.status_code >= 400:
        log("info", "http", method=request.method, path=request.url.path, status=resp.status_code,
            duration_ms=int((time.time() - t0) * 1000), request_id=rid)
    return resp


@app.get("/healthz")
async def healthz():
    checks = {}
    try:
        con.execute("SELECT 1").fetchone()
        checks["db"] = True
    except Exception:
        checks["db"] = False
    checks["crops"] = os.path.isdir(CROPS) or not os.path.exists(DATA)
    oldest = con.execute("SELECT MIN(queued_at) FROM pending_writes WHERE state IN ('queued','failed')").fetchone()[0]
    checks["outbox_ok"] = oldest is None or time.time() - oldest < 600
    lst = os.path.join(DATA, "pending_paths.txt")
    checks["writer_alive"] = os.path.exists(lst) and time.time() - os.path.getmtime(lst) < 120
    ok = all(checks.values())
    return JSONResponse({"ok": ok, **checks}, status_code=200 if ok else 503)


@app.get("/")
async def page():
    return FileResponse(os.path.join(STATIC, "index.html"))


@app.get("/static/{name}")
async def static(name: str):
    if name not in {"app.js", "app.css"}:
        raise HTTPException(404)
    return FileResponse(os.path.join(STATIC, name))


@app.get("/crop/{did}")
async def crop(did: int):
    p = os.path.join(CROPS, f"{did // 1000:05d}", f"{did}.webp")
    if not os.path.exists(p):
        raise HTTPException(404)
    return FileResponse(p, media_type="image/webp")


@app.get("/api/status")
async def status():
    q = lambda s, *a: con.execute(s, a).fetchone()[0]
    return {
        "photos": q("SELECT COUNT(*) FROM photos WHERE kind='photo' AND status='ok'"),
        "videos": q("SELECT COUNT(*) FROM photos WHERE kind='video' AND status='ok'"),
        "errors": q("SELECT COUNT(*) FROM photos WHERE status='error'"),
        "faces": q("SELECT COUNT(*) FROM detections WHERE kind='face'"),
        "pets": q("SELECT COUNT(*) FROM detections WHERE kind='pet'"),
        "named": q("SELECT COUNT(*) FROM identities"),
        "accepted": q("SELECT COUNT(*) FROM assignments WHERE source='accepted'"),
        "auto": q("SELECT COUNT(*) FROM assignments WHERE source='auto'"),
        "pending_writes": q("SELECT COUNT(*) FROM pending_writes WHERE state IN ('queued','writing','failed')"),
        "parked_writes": q("SELECT COUNT(*) FROM pending_writes WHERE state='parked'"),
        "nsfw_flagged": q("SELECT COUNT(*) FROM photos WHERE nsfw=1"),
        "not_screened": q("SELECT COUNT(*) FROM v_gate WHERE state='unscreened'"),
        "quarantined": q("SELECT COUNT(*) FROM v_gate WHERE state='quarantined'"),
    }


def _kind(kind):
    if kind not in ("face", "pet"):
        raise HTTPException(400, "kind must be face or pet")
    return kind


@app.get("/api/groups")
async def groups(kind: str = "face", offset: int = 0, limit: int = 30):
    """Unnamed look-alike groups, biggest first, with up to 12 sample crops each."""
    _kind(kind)
    rows = con.execute(
        "SELECT d.cluster, COUNT(*) n FROM detections d LEFT JOIN assignments a ON a.detection_id=d.id "
        "WHERE d.kind=? AND d.cluster IS NOT NULL AND a.detection_id IS NULL GROUP BY d.cluster "
        "ORDER BY n DESC LIMIT ? OFFSET ?", (kind, min(limit, 100), max(offset, 0))).fetchall()
    out = []
    for r in rows:
        ids = [x[0] for x in con.execute(
            "SELECT d.id FROM detections d LEFT JOIN assignments a ON a.detection_id=d.id WHERE d.kind=? AND "
            "d.cluster=? AND a.detection_id IS NULL ORDER BY d.det_score DESC LIMIT 12", (kind, r["cluster"]))]
        out.append({"cluster": r["cluster"], "count": r["n"], "samples": ids})
    return out


@app.get("/api/group/{cid}")
async def group(cid: int, kind: str = "face"):
    _kind(kind)
    return [x[0] for x in con.execute(
        "SELECT d.id FROM detections d LEFT JOIN assignments a ON a.detection_id=d.id WHERE d.kind=? AND d.cluster=? "
        "AND a.detection_id IS NULL ORDER BY d.det_score DESC LIMIT 500", (kind, cid))]


@app.get("/api/ungrouped")
async def ungrouped(kind: str = "face", offset: int = 0):
    _kind(kind)
    return [x[0] for x in con.execute(
        "SELECT d.id FROM detections d LEFT JOIN assignments a ON a.detection_id=d.id WHERE d.kind=? AND "
        "d.cluster IS NULL AND a.detection_id IS NULL ORDER BY d.det_score DESC LIMIT 200 OFFSET ?",
        (kind, max(offset, 0)))]


@app.get("/api/hidden")
async def hidden(kind: str = "face", offset: int = 0):
    """Crops marked 'not a face' (Jason 2026-12-22 "I need to retag some not a face"): newest first, so recent
    mistakes are on top. Bring back = POST /api/undo; naming one = POST /api/accept (it overwrites 'rejected')."""
    _kind(kind)
    return [x[0] for x in con.execute(
        "SELECT d.id FROM detections d JOIN assignments a ON a.detection_id=d.id WHERE d.kind=? AND "
        "a.source='rejected' ORDER BY a.updated_at DESC LIMIT 200 OFFSET ?", (kind, max(offset, 0)))]


@app.post("/api/regroup")
async def regroup():
    """Rebuild the unnamed groups now (Jason 2026-12-22 "redo the unnamed pile"). Before this, groups were only
    rebuilt at the end of an index run, so names given since then left stale, half-empty groups. HDBSCAN over
    ~3.3k faces + ~400 pets takes seconds; then every name re-scores so the new groups hold only true leftovers."""
    groups = cluster.recluster(con)
    for kind in ("face", "pet"):
        cluster.auto_assign(con, kind=kind)   # 12-22: one pass per kind scores every name at once
    return {"groups": groups}


@app.get("/api/names")
async def names(kind: str = "face"):
    _kind(kind)
    return [dict(r) for r in con.execute(
        "SELECT i.id, i.name, i.threshold, SUM(a.source='accepted') accepted, SUM(a.source='auto') auto, "
        "MIN(CASE WHEN a.source='accepted' THEN a.detection_id END) face FROM identities i "
        "LEFT JOIN assignments a ON a.identity_id=i.id WHERE i.kind=? GROUP BY i.id ORDER BY i.name", (kind,))]


@app.get("/api/name/{iid}")
async def name_detail(iid: int, which: str = "auto", offset: int = 0):
    """which=auto: lowest scores first (most likely wrong); which=accepted."""
    if which not in ("auto", "accepted"):
        raise HTTPException(400)
    order = "a.score ASC" if which == "auto" else "a.updated_at DESC"
    return [dict(r) for r in con.execute(
        f"SELECT a.detection_id id, a.score FROM assignments a WHERE a.identity_id=? AND a.source=? "
        f"ORDER BY {order} LIMIT 200 OFFSET ?", (iid, which, max(offset, 0)))]


@app.get("/api/unsure")
async def unsure_pile(kind: str = "face"):
    _kind(kind)
    rows = cluster.unsure(con, kind)
    nm = {r[0]: r[1] for r in con.execute("SELECT id, name FROM identities")}
    return [{**r, "name": nm.get(r["identity_id"])} for r in rows]


class NameBody(BaseModel):
    detection_ids: list[int] = Field(min_length=1, max_length=500)
    name: str = Field(min_length=1, max_length=80)
    kind: str


class IdsBody(BaseModel):
    detection_ids: list[int] = Field(min_length=1, max_length=500)


class RenameBody(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class MergeBody(BaseModel):
    into_id: int


class ThresholdBody(BaseModel):
    value: float = Field(ge=0.30, le=0.95)


def _photos_of(ids):
    q = ",".join("?" * len(ids))
    return [r[0] for r in con.execute(f"SELECT DISTINCT photo_id FROM detections WHERE id IN ({q})", ids)]


def _check_kind(ids, kind):
    q = ",".join("?" * len(ids))
    bad = con.execute(f"SELECT COUNT(*) FROM detections WHERE id IN ({q}) AND kind<>?", (*ids, kind)).fetchone()[0]
    found = con.execute(f"SELECT COUNT(*) FROM detections WHERE id IN ({q})", ids).fetchone()[0]
    if bad or found != len(set(ids)):
        raise HTTPException(400, "unknown detection, or a face/pet mix")


@app.post("/api/accept")
async def accept(body: NameBody, request: Request):
    """Name these crops (creates the name if new). They become 'accepted'; the rest of the library re-scores."""
    kind = _kind(body.kind)
    name = " ".join(body.name.split())
    ids = list(set(body.detection_ids))
    _check_kind(ids, kind)
    with tx(con):
        con.execute("INSERT OR IGNORE INTO identities(name, kind) VALUES (?,?)", (name, kind))
        iid = con.execute("SELECT id FROM identities WHERE name=? AND kind=?", (name, kind)).fetchone()[0]
        con.executemany("INSERT INTO assignments(detection_id, identity_id, source, score, updated_at) "
                        "VALUES (?,?,'accepted',NULL,?) ON CONFLICT(detection_id) DO UPDATE SET "
                        "identity_id=excluded.identity_id, source='accepted', score=NULL, updated_at=excluded.updated_at",
                        [(d, iid, time.time()) for d in ids])
        queue_writes(con, _photos_of(ids), request.state.rid)
    touched = cluster.auto_assign(con, iid, request_id=request.state.rid)
    return {"identity_id": iid, "accepted": len(ids), "photos_changed_by_auto": touched}


@app.post("/api/reject/{iid}")
async def reject(iid: int, body: IdsBody, request: Request):
    """'Not this person': the crops leave this name and are never auto-proposed for it again."""
    ids = list(set(body.detection_ids))
    with tx(con):
        con.executemany("INSERT INTO assignments(detection_id, identity_id, source, score, updated_at) "
                        "VALUES (?,?,'rejected',NULL,?) ON CONFLICT(detection_id) DO UPDATE SET "
                        "identity_id=excluded.identity_id, source='rejected', score=NULL, updated_at=excluded.updated_at",
                        [(d, iid, time.time()) for d in ids])
        queue_writes(con, _photos_of(ids), request.state.rid)
    cluster.auto_assign(con, iid, request_id=request.state.rid)
    return {"rejected": len(ids)}


@app.post("/api/not-a-face")
async def not_a_face(body: IdsBody, request: Request):
    ids = list(set(body.detection_ids))
    with tx(con):
        old = [r[0] for r in con.execute(
            f"SELECT DISTINCT identity_id FROM assignments WHERE identity_id IS NOT NULL AND detection_id IN "
            f"({','.join('?' * len(ids))})", ids)]
        con.executemany("INSERT INTO assignments(detection_id, identity_id, source, score, updated_at) "
                        "VALUES (?,NULL,'rejected',NULL,?) ON CONFLICT(detection_id) DO UPDATE SET identity_id=NULL, "
                        "source='rejected', score=NULL, updated_at=excluded.updated_at", [(d, time.time()) for d in ids])
        queue_writes(con, _photos_of(ids), request.state.rid)
    for iid in old:
        cluster.auto_assign(con, iid, request_id=request.state.rid)
    return {"hidden": len(ids)}


@app.post("/api/undo")
async def undo(body: IdsBody, request: Request):
    """Back to unnamed (removes accepted/auto/rejected), files updated."""
    ids = list(set(body.detection_ids))
    q = ",".join("?" * len(ids))
    with tx(con):
        old = [r[0] for r in con.execute(f"SELECT DISTINCT identity_id FROM assignments WHERE detection_id IN ({q}) "
                                         f"AND identity_id IS NOT NULL", ids)]
        con.execute(f"DELETE FROM assignments WHERE detection_id IN ({q})", ids)
        queue_writes(con, _photos_of(ids), request.state.rid)
    for iid in old:
        cluster.auto_assign(con, iid, request_id=request.state.rid)
    return {"undone": len(ids)}


@app.post("/api/name/{iid}/rename")
async def rename(iid: int, body: RenameBody, request: Request):
    name = " ".join(body.name.split())
    with tx(con):
        row = con.execute("SELECT kind FROM identities WHERE id=?", (iid,)).fetchone()
        if not row:
            raise HTTPException(404)
        if con.execute("SELECT 1 FROM identities WHERE name=? AND kind=? AND id<>?", (name, row[0], iid)).fetchone():
            raise HTTPException(409, "that name exists; use merge")
        con.execute("UPDATE identities SET name=? WHERE id=?", (name, iid))
        photos = [r[0] for r in con.execute("SELECT DISTINCT d.photo_id FROM assignments a JOIN detections d ON "
                                            "d.id=a.detection_id WHERE a.identity_id=?", (iid,))]
        queue_writes(con, photos, request.state.rid)
    return {"files_to_update": len(photos)}


@app.post("/api/name/{iid}/merge")
async def merge(iid: int, body: MergeBody, request: Request):
    if iid == body.into_id:
        raise HTTPException(400)
    with tx(con):
        a = con.execute("SELECT kind FROM identities WHERE id=?", (iid,)).fetchone()
        b = con.execute("SELECT kind FROM identities WHERE id=?", (body.into_id,)).fetchone()
        if not a or not b or a[0] != b[0]:
            raise HTTPException(400, "both names must exist and be the same kind")
        photos = [r[0] for r in con.execute("SELECT DISTINCT d.photo_id FROM assignments a JOIN detections d ON "
                                            "d.id=a.detection_id WHERE a.identity_id=?", (iid,))]
        con.execute("UPDATE assignments SET identity_id=? WHERE identity_id=? AND source IN ('accepted','rejected')",
                    (body.into_id, iid))
        con.execute("DELETE FROM identities WHERE id=?", (iid,))
        queue_writes(con, photos, request.state.rid)
    cluster.auto_assign(con, body.into_id, request_id=request.state.rid)
    return {"merged_into": body.into_id}


@app.post("/api/name/{iid}/threshold")
async def set_threshold(iid: int, body: ThresholdBody, request: Request):
    with tx(con):
        if not con.execute("UPDATE identities SET threshold=? WHERE id=?", (body.value, iid)).rowcount:
            raise HTTPException(404)
    return {"photos_changed": cluster.auto_assign(con, iid, request_id=request.state.rid)}
