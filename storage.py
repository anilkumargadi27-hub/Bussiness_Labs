"""Workspace-isolated append-only events and transactional materialized state."""

import json, os, time, uuid, contextlib, sqlite3
from pathlib import Path
from fastapi import HTTPException

ROOT = Path(os.getenv("DATA_DIR", "data"))
ROOT.mkdir(exist_ok=True, parents=True)
URL = os.getenv("DATABASE_URL")


def uid():
    return uuid.uuid4().hex[:16]


@contextlib.contextmanager
def transaction(write=False):
    if URL:
        import psycopg

        db = psycopg.connect(URL, connect_timeout=6)
    else:
        db = sqlite3.connect(ROOT / "consultant.db", timeout=8)

    def sql(query, *args):
        return db.execute(query.replace("?", "%s") if URL else query, args)

    try:
        if write:
            if URL:
                sql("SELECT pg_advisory_xact_lock(260315)")
            else:
                sql("BEGIN IMMEDIATE")
        yield sql
        db.commit()
    finally:
        db.close()


def initialize():
    with transaction(True) as sql:
        sql(
            "CREATE TABLE IF NOT EXISTS records (space TEXT, kind TEXT, id TEXT, payload TEXT NOT NULL, updated DOUBLE PRECISION, PRIMARY KEY(space,kind,id))"
        )
        sql("CREATE INDEX IF NOT EXISTS recent ON records(space,kind,updated DESC)")
        sql("CREATE TABLE IF NOT EXISTS migrations (version INTEGER PRIMARY KEY)")
        sql("INSERT INTO migrations VALUES(1) ON CONFLICT DO NOTHING")


def put(sql, space, kind, key, data):
    sql(
        "INSERT INTO records VALUES(?,?,?,?,?) ON CONFLICT(space,kind,id) DO UPDATE SET payload=excluded.payload,updated=excluded.updated",
        space,
        kind,
        key,
        json.dumps(data),
        time.time(),
    )


def get(sql, space, kind, key, default=None):
    row = sql(
        "SELECT payload FROM records WHERE space=? AND kind=? AND id=?",
        space,
        kind,
        key,
    ).fetchone()
    if row:
        return json.loads(row[0])
    if default is not None:
        return default
    raise HTTPException(404, "Record unavailable in this workspace")


def rows(sql, space, kind, limit=200, offset=0):
    return [
        json.loads(r[0])
        for r in sql(
            "SELECT payload FROM records WHERE space=? AND kind=? ORDER BY updated DESC LIMIT ? OFFSET ?",
            space,
            kind,
            limit,
            offset,
        )
    ]


def event(sql, space, action, label, **extra):
    key = uid()
    put(
        sql,
        space,
        "activity",
        key,
        dict(id=key, time=int(time.time()), action=action, label=label, **extra),
    )
