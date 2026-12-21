"""Shared test helpers: fixtures, fake HTTP client, in-memory database stand-in, real-DB fixtures."""
from __future__ import annotations

import dataclasses
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import schema                       # noqa: E402
from common import Config, DbError, load_config, load_secrets   # noqa: E402
from http_client import HttpError  # noqa: E402

FIX = Path(__file__).parent / "fixtures"
UTC = timezone.utc


def fx_json(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


def fx_text(name):
    return (FIX / name).read_text(encoding="utf-8")


def make_cfg(stations=None, **env) -> Config:
    cfg = load_config(ROOT / "config.toml", env={"WEATHER_CONTACT": "tests", **env})
    if stations is not None:
        cfg = dataclasses.replace(cfg, stations=tuple(stations))
    return cfg


def small_stations():
    """KALB with every source, plus one CoCoRaHS station (daily only)."""
    full = {s["id"]: s for s in make_cfg().stations}
    return [full["KALB"], full["US1NYSC0002"]]


class FakeClient:
    """Stands in for http_client.Client: routes = list of (url substring, data | Exception | callable(url))."""

    def __init__(self, routes):
        self.routes = list(routes.items()) if isinstance(routes, dict) else list(routes)
        self.calls = []

    def _answer(self, url):
        self.calls.append(url)
        for key, val in self.routes:
            if key in url:
                if callable(val):
                    val = val(url)
                if isinstance(val, Exception):
                    raise val
                return val
        raise AssertionError(f"unexpected request {url}")

    def get_json(self, url, accept="application/json", allow_empty=False):
        return self._answer(url)

    def get_text(self, url, accept="text/plain"):
        return self._answer(url)

    def urls(self, part):
        return [u for u in self.calls if part in u]


class FakeDb:
    """In-memory stand-in for common.Db (only what the loaders use)."""

    def __init__(self, open_error=None):
        self.tables, self.state, self.fetch_log = {}, {}, []
        self.open_error, self.opened, self.closed = open_error, 0, 0

    def open(self):
        self.opened += 1
        if self.open_error:
            raise DbError(self.open_error)

    def close(self):
        self.closed += 1

    def run_script(self, sql):
        pass

    def upsert(self, table, rows, key_cols, columns):
        t = self.tables.setdefault(table, {})
        n = 0
        for r in rows:
            vals = {k: v for k, v in r.items() if k in columns and k not in key_cols and v is not None}
            if vals:
                t.setdefault(tuple(r[k] for k in key_cols), {}).update(vals)
                n += 1
        return n

    def query(self, sql, args=None):
        if "FROM load_state" in sql:
            v = self.state.get((args[0], args[1]))
            return [(v["through"],)] if v else []
        return []

    def execute(self, sql, args=None):
        if "INSERT INTO load_state" in sql:
            job, sid, through, rows = args[:4]
            old = self.state.get((job, sid), {"rows": 0})
            self.state[(job, sid)] = {"through": through, "rows": old["rows"] + rows, "status": args[5]}
        elif "INSERT INTO fetch_log" in sql:
            self.fetch_log.append(args)

    def count(self, table):
        return len(self.tables.get(table, {}))


def http_err(kind="http_503"):
    return HttpError(kind)


# ---- real throwaway databases (only when the test script provides them) -------------------------------------

HAVE_DB = bool(os.environ.get("WEATHER_SECRETS_FILE"))
needs_db = pytest.mark.skipif(not HAVE_DB, reason="no throwaway databases configured")


@pytest.fixture
def dbcfg():
    """Config pointing at the throwaway reference/forecast/garden-read-only databases."""
    return make_cfg(WEATHER_SECRETS_FILE=os.environ["WEATHER_SECRETS_FILE"])


def admin_db(prefix):
    """Open a full-rights connection (used to seed/clean test data) from WV_TEST_ADMIN_SECRETS."""
    import pymysql
    s = load_secrets(os.environ["WV_TEST_ADMIN_SECRETS"])
    c = pymysql.connect(host=s[f"{prefix}_DB_HOST"], user=s[f"{prefix}_DB_USER"], password=s[f"{prefix}_DB_PASSWORD"],
                        database=s[f"{prefix}_DB_NAME"], autocommit=True)
    return c


def sql(prefix, statement, args=None):
    c = admin_db(prefix)
    try:
        with c.cursor() as cur:
            cur.execute(statement, args)
            return cur.fetchall() if cur.description else None
    finally:
        c.close()


@pytest.fixture
def clean_dbs(dbcfg):
    """Fresh, schema-ready reference and forecast databases; garden weather table emptied."""
    from common import Db
    for which, key in (("reference", "ref"), ("forecast", "fc")):
        with Db(dbcfg.need(key)) as d:
            tables = [r[0] for r in d.query("SHOW TABLES")]
            d.execute("SET FOREIGN_KEY_CHECKS=0")
            for t in tables:
                d.execute(f"DROP TABLE `{t}`")
            d.execute("SET FOREIGN_KEY_CHECKS=1")
            schema.ensure(d, which)
    sql("GARDEN", "DELETE FROM weather")
    yield dbcfg
