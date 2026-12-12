"""Small, authenticated browser backups for the single-container SQLite demo."""

import base64
import json
import os
import sqlite3
import time
import zlib
from contextlib import closing, contextmanager
from hashlib import sha256

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

import storage

router = APIRouter(prefix="/api/workspace")
# Only explicitly scoped tables are included. Global articles and operator keys
# never enter the snapshot. The automation switch stays off after recovery.
TABLES = {
    "main.records": "kind,id,payload,updated",
    "inbox.imports": "id,item",
    "inbox.drafts": "id,mail,body,decision,sent,reason,created,reviewed,kind",
    "inbox.deliveries": "mail",
    "inbox.counts": "kind,n",
}
LIMIT = 8_000_000


class Recovery(BaseModel):
    capsule: str = Field(min_length=40, max_length=580000)


def cipher() -> AESGCM | None:
    secret = os.getenv("RECOVERY_KEY", "")
    if len(secret) < 32 or storage.URL:
        return None
    return AESGCM(sha256(secret.encode()).digest())


@contextmanager
def databases(write=False):
    if not (storage.ROOT / "inbox.db").exists():
        raise HTTPException(503, "Inbox starting. Retry shortly.")
    with closing(sqlite3.connect(storage.ROOT / "consultant.db", timeout=6)) as db:
        db.execute("ATTACH DATABASE ? AS inbox", (str(storage.ROOT / "inbox.db"),))
        with db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db


@router.get("/snapshot")
def snapshot(request: Request):
    key = cipher()
    if key is None:
        return {"enabled": False}
    space = request.state.space
    data = {}
    size = 0
    with databases() as db:
        for table, fields in TABLES.items():
            entries = data[table] = []
            for row in db.execute(
                f"SELECT {fields} FROM {table} WHERE space=? ORDER BY rowid", (space,)
            ):
                size += sum(len(x) if isinstance(x, str) else 16 for x in row)
                if size > LIMIT:
                    raise HTTPException(413, "Workspace exceeds backup capacity.")
                entries.append(row)
    if not any(data.values()):
        return {"enabled": True, "empty": True}
    raw = json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode()
    if len(raw) > LIMIT:
        raise HTTPException(413, "Workspace exceeds backup capacity.")
    nonce = os.urandom(12)
    sealed = key.encrypt(nonce, zlib.compress(raw, 4), ("atlas1/" + space).encode())
    encoded = base64.urlsafe_b64encode(nonce + sealed).decode()
    if len(encoded) > 580000:
        raise HTTPException(413, "Workspace exceeds backup capacity.")
    return {"enabled": True, "saved": int(time.time()), "capsule": encoded}


@router.post("/recover")
def recover(body: Recovery, request: Request):
    key = cipher()
    if key is None:
        raise HTTPException(503, "Browser recovery is not configured.")
    space = request.state.space
    try:
        sealed = base64.b64decode(body.capsule, altchars=b"-_", validate=True)
        compressed = key.decrypt(sealed[:12], sealed[12:], ("atlas1/" + space).encode())
        data = json.loads(zlib.decompress(compressed))
        if set(data) != set(TABLES):
            raise ValueError
    except (ValueError, InvalidTag, zlib.error):
        raise HTTPException(422, "Cannot verify this workspace backup.") from None
    with databases(write=True) as db:
        for table in (*TABLES, "inbox.options"):
            if db.execute(
                f"SELECT 1 FROM {table} WHERE space=? LIMIT 1", (space,)
            ).fetchone():
                return {"restored": False}
        for table, fields in TABLES.items():
            marks = ",".join("?" for _ in fields.split(","))
            db.executemany(
                f"INSERT INTO {table}(space,{fields}) VALUES(?,{marks})",
                [(space, *row) for row in data[table]],
            )
    return {"restored": True}
