"""common.py: settings, JSON logging and the SQLite schema shared by Phototag's web, indexer and writer.

Files on the NAS are the truth; this database is a cache that rebuild.py can recreate from the files.
Schema invariants (enforced here, not only in code):
  - one assignment per detection (PRIMARY KEY), source in accepted/auto/rejected (CHECK)
  - one outbox row per photo (pending_writes PRIMARY KEY), so repeated edits coalesce into one write
  - an identity name is unique per kind (face/pet)
"""
import json
import os
import sqlite3
import sys
import time
import uuid

PHOTOS = os.environ.get("PHOTOTAG_PHOTOS", "/photos")      # NAS Photos folder (ro in indexer, rw in writer)
DATA = os.environ.get("PHOTOTAG_DATA", "/data")            # M:\phototag\data: crops, logs, pending_paths.txt
DB_PATH = os.environ.get("PHOTOTAG_DB", "/db/phototag.db")  # Docker named volume (SQLite WAL is unsafe on a Windows bind)
CROPS = os.path.join(DATA, "crops")
LOGS = os.path.join(DATA, "logs")
PENDING_LIST = os.path.join(DATA, "pending_paths.txt")
BACKUP_DIR = ".phototag-backup"                            # inside PHOTOS; first-write originals, kept BACKUP_DAYS
BACKUP_DAYS = int(os.environ.get("PHOTOTAG_BACKUP_DAYS", "14"))
EXIFTOOL = os.environ.get("PHOTOTAG_EXIFTOOL", "exiftool")
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp")
VIDEO_EXT = (".mp4", ".mov", ".m4v")
SKIP_DIRS = ("@", "#", ".")                                # @eaDir thumbnails, #recycle, .phototag-backup
FACE_THRESHOLD = float(os.environ.get("PHOTOTAG_FACE_THRESHOLD", "0.55"))
PET_THRESHOLD = float(os.environ.get("PHOTOTAG_PET_THRESHOLD", "0.60"))
OWN_PREFIXES = ("accepted", "auto ")                       # region Description values Phototag owns

# Same list as webp_convert.SKIP_TAGS (D:\scratchpad\nuc\session-2026-12-19\photos): photos STAG tagged with any
# of these were held back for Jason (people/animals). They are the photos Phototag indexes.
SKIP_TAGS = {
    "person", "people", "man", "woman", "boy", "girl", "child", "kid", "baby", "toddler", "teen", "bride",
    "groom", "couple", "crowd", "family", "face", "selfie", "portrait", "smile", "laugh", "hug", "kiss",
    "hand", "finger", "foot", "leg", "arm", "head", "hair", "player", "swimmer", "athlete", "student",
    "dancer", "soldier", "audience", "spectator", "rider", "skier", "surfer", "worker", "chef", "nurse",
    "doctor", "police", "musician", "singer", "actor", "model", "lady", "gentleman", "beard", "pose",
    "animal", "pet", "cat", "kitten", "tabby", "dog", "puppy", "bird", "horse", "cow", "sheep", "goat",
    "pig", "chicken", "duck", "goose", "fish", "rabbit", "squirrel", "deer", "bear", "lion", "tiger",
    "elephant", "monkey", "turtle", "frog", "snake", "lizard", "insect", "butterfly", "bee", "spider",
    "parrot", "pigeon", "seagull", "owl", "eagle", "hamster", "mouse", "rat", "guinea pig", "fox",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS photos (
  id INTEGER PRIMARY KEY,
  path TEXT NOT NULL UNIQUE,                 -- relative to PHOTOS, forward slashes
  kind TEXT NOT NULL CHECK (kind IN ('photo','video')),
  size INTEGER NOT NULL,
  mtime REAL NOT NULL,
  width INTEGER, height INTEGER,             -- oriented (as displayed)
  indexed_at REAL,
  status TEXT NOT NULL DEFAULT 'ok' CHECK (status IN ('ok','error','gone')),
  error TEXT,
  error_count INTEGER NOT NULL DEFAULT 0,
  -- NSFW screen (Jason 2026-12-21: required before anything is shared with Hermes). NULL = not screened yet.
  nsfw INTEGER CHECK (nsfw IN (0,1)),
  nsfw_labels TEXT,                          -- e.g. "MALE_BREAST_EXPOSED 0.71"
  minor_seen INTEGER CHECK (minor_seen IN (0,1))   -- a face estimated under 18: never placed in a private area
);
CREATE TABLE IF NOT EXISTS detections (
  id INTEGER PRIMARY KEY,
  photo_id INTEGER NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
  frame_ts REAL,                             -- seconds into a video; NULL for photos
  kind TEXT NOT NULL CHECK (kind IN ('face','pet')),
  species TEXT,                              -- pets: cat/dog/...
  x REAL NOT NULL, y REAL NOT NULL, w REAL NOT NULL, h REAL NOT NULL,   -- normalized, top-left based
  det_score REAL NOT NULL,
  emb BLOB NOT NULL,                         -- float32, L2-normalized
  cluster INTEGER                            -- HDBSCAN label among unassigned detections, NULL = noise
);
CREATE INDEX IF NOT EXISTS det_photo ON detections(photo_id);
CREATE INDEX IF NOT EXISTS det_cluster ON detections(kind, cluster);
CREATE TABLE IF NOT EXISTS identities (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL CHECK (length(trim(name)) > 0),
  kind TEXT NOT NULL CHECK (kind IN ('face','pet')),
  threshold REAL,                            -- NULL = default for the kind
  UNIQUE (name, kind)
);
CREATE TABLE IF NOT EXISTS assignments (
  detection_id INTEGER PRIMARY KEY REFERENCES detections(id) ON DELETE CASCADE,
  identity_id INTEGER REFERENCES identities(id) ON DELETE CASCADE,   -- NULL only for 'rejected' = not a face/pet
  source TEXT NOT NULL CHECK (source IN ('accepted','auto','rejected')),
  score REAL,
  updated_at REAL NOT NULL,
  CHECK (source = 'rejected' OR identity_id IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS asg_identity ON assignments(identity_id, source);
CREATE TABLE IF NOT EXISTS file_regions (    -- regions read from the file at index time (rebuild + foreign regions)
  photo_id INTEGER NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
  name TEXT, type TEXT, description TEXT,
  x REAL, y REAL, w REAL, h REAL
);
CREATE INDEX IF NOT EXISTS fr_photo ON file_regions(photo_id);
CREATE TABLE IF NOT EXISTS pending_writes (  -- outbox: the writer makes the file match the DB
  photo_id INTEGER PRIMARY KEY REFERENCES photos(id) ON DELETE CASCADE,
  state TEXT NOT NULL CHECK (state IN ('queued','writing','failed','parked')),
  attempts INTEGER NOT NULL DEFAULT 0,
  last_error TEXT,
  queued_at REAL NOT NULL,
  request_id TEXT
);
"""

# ---- Safety gate (Jason 2026-12-21, design approved) -----------------------------------------------------------------
# Rule: "If my face is in a NSFW photo, or someone slips in an AI photo of a family member in NSFW, it must not be
# emailed or go to private." Fakes cannot be detected, so the rule holds for any photo. Fails closed: unscreened,
# screen error, unknown face and file changed all count as blocked. Enforced in SQL (view + triggers) so a Python
# bug cannot leak; send-time code re-checks on top of this.
GATE_NSFW = 0.25          # stricter than the 0.45 flag the converter/purge use (NSFW_MIN_SCORE in index.py)

MIGRATIONS = [            # (table, column, definition) added to databases made before the gate existed
    ("photos", "nsfw_max", "REAL"),                     # highest NudeNet score of any NSFW class; NULL = not screened
    ("identities", "protected", "INTEGER NOT NULL DEFAULT 1 CHECK (protected IN (0,1))"),  # family/owner: default ON
]

# family face = a face nobody has decided yet (unknown blocks), a face named as a protected person, or a region
# in the file itself naming a protected person (foreign XMP can only block, never clear).
_FAM = """(EXISTS (SELECT 1 FROM detections d LEFT JOIN assignments a ON a.detection_id=d.id
                  LEFT JOIN identities i ON i.id=a.identity_id
                  WHERE d.photo_id=p.id AND d.kind='face'
                    AND (a.detection_id IS NULL OR (a.source IN ('accepted','auto') AND i.protected=1)))
        OR EXISTS (SELECT 1 FROM file_regions fr JOIN identities i ON i.name=fr.name AND i.kind='face'
                  WHERE fr.photo_id=p.id AND i.protected=1))"""
_UNSCREENED = "(p.status<>'ok' OR p.nsfw IS NULL OR p.nsfw_max IS NULL)"
_NSFW = f"(p.nsfw=1 OR p.nsfw_max>={GATE_NSFW})"

GATE_SQL = f"""
DROP VIEW IF EXISTS v_gate;
CREATE VIEW v_gate AS
SELECT p.id AS photo_id, p.kind, p.minor_seen, {_FAM} AS family_face,
  CASE WHEN ({_UNSCREENED} OR {_NSFW}) AND {_FAM} THEN 'quarantined'
       WHEN {_UNSCREENED} THEN 'unscreened'
       WHEN {_NSFW} THEN 'nsfw_review'
       WHEN p.kind<>'photo' THEN 'unscreened'          -- v1: videos are never clear for email/Hermes
       ELSE 'clear' END AS state
FROM photos p;

CREATE TABLE IF NOT EXISTS private_items (           -- approved for the shared private area
  photo_id INTEGER PRIMARY KEY REFERENCES photos(id) ON DELETE CASCADE,
  state TEXT NOT NULL CHECK (state IN ('approved','revoked')),
  approved_size INTEGER NOT NULL, approved_mtime REAL NOT NULL, approved_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS mail_items (              -- weekly family email
  issue_id INTEGER NOT NULL,
  photo_id INTEGER NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
  caption TEXT,
  state TEXT NOT NULL CHECK (state IN ('draft','approved','revoked','dropped')),
  approved_size INTEGER, approved_mtime REAL,
  PRIMARY KEY (issue_id, photo_id)
);
CREATE TABLE IF NOT EXISTS hermes_jobs (             -- anything sent to Hermes (pixels or captions)
  id INTEGER PRIMARY KEY,
  photo_id INTEGER NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
  state TEXT NOT NULL CHECK (state IN ('queued','sent','done','revoked')),
  created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS mail_photo ON mail_items(photo_id);
CREATE INDEX IF NOT EXISTS hermes_photo ON hermes_jobs(photo_id);
"""


def _guard(table, ok_sql, live_states):
    """BEFORE INSERT/UPDATE triggers: abort unless the photo passes the gate for this table."""
    live = ",".join(f"'{s}'" for s in live_states)
    out = []
    for ev, ref in (("INSERT", "NEW"), ("UPDATE", "NEW")):
        out.append(f"""DROP TRIGGER IF EXISTS gate_{table}_{ev.lower()};
CREATE TRIGGER gate_{table}_{ev.lower()} BEFORE {ev} ON {table}
WHEN {ref}.state IN ({live}) AND NOT EXISTS (SELECT 1 FROM v_gate g WHERE g.photo_id={ref}.photo_id AND {ok_sql})
BEGIN SELECT RAISE(ABORT, 'phototag gate: photo blocked for {table}'); END;""")
    return "\n".join(out)


PRIVATE_OK = "g.state='nsfw_review' AND g.minor_seen=0 AND g.kind='photo'"   # NULL minor_seen blocks
CLEAR_OK = "g.state='clear'"


def _revoke(pid_sql):
    """Statements that revoke every approval of one photo that no longer passes the gate."""
    return f"""
  UPDATE private_items SET state='revoked' WHERE photo_id=({pid_sql}) AND state='approved'
    AND NOT EXISTS (SELECT 1 FROM v_gate g WHERE g.photo_id=({pid_sql}) AND {PRIVATE_OK});
  UPDATE mail_items SET state='revoked' WHERE photo_id=({pid_sql}) AND state IN ('draft','approved')
    AND NOT EXISTS (SELECT 1 FROM v_gate g WHERE g.photo_id=({pid_sql}) AND {CLEAR_OK});
  UPDATE hermes_jobs SET state='revoked' WHERE photo_id=({pid_sql}) AND state='queued'
    AND NOT EXISTS (SELECT 1 FROM v_gate g WHERE g.photo_id=({pid_sql}) AND {CLEAR_OK});"""


def gate_triggers():
    parts = [_guard("private_items", PRIVATE_OK, ["approved"]),
             _guard("mail_items", CLEAR_OK, ["draft", "approved"]),
             _guard("hermes_jobs", CLEAR_OK, ["queued", "sent"])]
    det_pid = "SELECT photo_id FROM detections WHERE id=NEW.detection_id"
    old_pid = "SELECT photo_id FROM detections WHERE id=OLD.detection_id"
    for name, ev, pid in (("asg_ins", "AFTER INSERT ON assignments", det_pid),
                          ("asg_upd", "AFTER UPDATE ON assignments", det_pid),
                          ("asg_del", "AFTER DELETE ON assignments", old_pid),
                          ("det_ins", "AFTER INSERT ON detections", "NEW.photo_id"),
                          ("fr_ins", "AFTER INSERT ON file_regions", "NEW.photo_id"),
                          ("photo_upd", "AFTER UPDATE ON photos", "NEW.id")):
        parts.append(f"DROP TRIGGER IF EXISTS gate_revoke_{name};\n"
                     f"CREATE TRIGGER gate_revoke_{name} {ev} BEGIN{_revoke(pid)}\nEND;")
    # a changed file (size/mtime) revokes approvals made on the old bytes
    parts.append("""DROP TRIGGER IF EXISTS gate_revoke_changed;
CREATE TRIGGER gate_revoke_changed AFTER UPDATE OF size, mtime ON photos BEGIN
  UPDATE private_items SET state='revoked' WHERE photo_id=NEW.id AND state='approved'
    AND (approved_size<>NEW.size OR approved_mtime<>NEW.mtime);
  UPDATE mail_items SET state='revoked' WHERE photo_id=NEW.id AND state IN ('draft','approved')
    AND approved_size IS NOT NULL AND (approved_size<>NEW.size OR approved_mtime<>NEW.mtime);
END;""")
    # a person switched back to protected revokes everything they are in
    parts.append(f"""DROP TRIGGER IF EXISTS gate_revoke_protect;
CREATE TRIGGER gate_revoke_protect AFTER UPDATE OF protected ON identities WHEN NEW.protected=1 BEGIN
  UPDATE private_items SET state='revoked' WHERE state='approved' AND photo_id IN
    (SELECT photo_id FROM v_gate g WHERE NOT ({PRIVATE_OK}));
  UPDATE mail_items SET state='revoked' WHERE state IN ('draft','approved') AND photo_id IN
    (SELECT photo_id FROM v_gate g WHERE NOT ({CLEAR_OK}));
END;""")
    return "\n".join(parts)


def connect(path=None):
    path = path or DB_PATH
    if path != ":memory:":
        os.makedirs(os.path.dirname(path), exist_ok=True)
    con = sqlite3.connect(path, timeout=30, isolation_level=None, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA busy_timeout=30000")
    con.executescript(SCHEMA)
    for table, col, ddl in MIGRATIONS:   # additive only; safe while other processes use the DB
        if col not in {r[1] for r in con.execute(f"PRAGMA table_info({table})")}:
            try:
                con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")
            except sqlite3.OperationalError as e:   # another process added it first
                if "duplicate column" not in str(e):
                    raise
    con.executescript("BEGIN IMMEDIATE;" + GATE_SQL + gate_triggers() + "COMMIT;")
    return con


class tx:
    """BEGIN IMMEDIATE ... COMMIT/ROLLBACK around a block (autocommit connection)."""

    def __init__(self, con):
        self.con = con

    def __enter__(self):
        self.con.execute("BEGIN IMMEDIATE")
        return self.con

    def __exit__(self, et, ev, tb):
        self.con.execute("ROLLBACK" if et else "COMMIT")
        return False


def queue_writes(con, photo_ids, request_id=None):
    """Upsert outbox rows (inside the caller's transaction). A row already 'writing' is re-queued after it ends."""
    now = time.time()
    con.executemany(
        "INSERT INTO pending_writes(photo_id, state, attempts, queued_at, request_id) VALUES (?, 'queued', 0, ?, ?) "
        "ON CONFLICT(photo_id) DO UPDATE SET state=CASE WHEN state='writing' THEN 'writing' ELSE 'queued' END, "
        "attempts=0, queued_at=excluded.queued_at, request_id=excluded.request_id",
        [(pid, now, request_id) for pid in set(photo_ids)])


_svc = os.environ.get("PHOTOTAG_SVC", os.path.basename(sys.argv[0]).replace(".py", ""))


def log(level, op, **kw):
    """One JSON line to stdout and to DATA/logs/<svc>-<date>.log. Never pass secrets or embeddings."""
    rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "level": level, "svc": _svc, "op": op, **kw}
    line = json.dumps(rec, ensure_ascii=False, default=str)
    print(line, flush=True)
    try:
        os.makedirs(LOGS, exist_ok=True)
        with open(os.path.join(LOGS, f"{_svc}-{time.strftime('%Y-%m-%d')}.log"), "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def new_id():
    return uuid.uuid4().hex[:12]


def rel_of(abs_path):
    return os.path.relpath(abs_path, PHOTOS).replace(os.sep, "/")


def abs_of(rel):
    """Map a DB-relative path to PHOTOS, refusing anything that escapes it."""
    p = os.path.realpath(os.path.join(PHOTOS, rel))
    root = os.path.realpath(PHOTOS)
    if p != root and not p.startswith(root + os.sep):
        raise ValueError("path escapes the photo root")
    return p
