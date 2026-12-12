"""Exercise an actual server reset by moving one workspace into empty local tables."""

import os
import secrets
import sqlite3
from pathlib import Path
import httpx
import pytest


@pytest.fixture()
def session():
    with httpx.Client(
        base_url="http://127.0.0.1:8000/api/",
        headers={"X-Workspace": secrets.token_hex(32)},
        trust_env=False,
    ) as client:
        yield client


@pytest.mark.skipif(
    os.getenv("ATLAS_TEST_DB") != "1", reason="requires isolated test data directory"
)
def test_restart_and_replay(session):
    c = session
    space = c.headers["x-workspace"]

    def post(route, **body):
        return c.post(route, json=body).raise_for_status().json()

    def save_scope():
        return post("scope", project="Example", transcript="Client: Add a new map.")

    mail = {
        "id": "a1",
        "subject": "Help",
        "body": "How do I change the search radius?",
        "name": "Demo",
    }
    c.post("inbox/import", json=[mail]).raise_for_status()
    d = post("inbox/draft", mail=mail)
    post("inbox/review", id=d["id"], text=d["text"], decision="Approve")
    post("inbox/toggle", enabled=True)
    first = save_scope()
    post("scope/" + first["id"] + "/approve")
    capsule = c.get("workspace/snapshot").raise_for_status().json()["capsule"]
    assert "Client:" not in capsule
    assert (
        c.post(
            "workspace/recover",
            headers={"x-workspace": secrets.token_hex(32)},
            json={"capsule": capsule},
        ).status_code
        == 422
    )
    altered = ("A" if capsule[0] != "A" else "B") + capsule[1:]
    assert c.post("workspace/recover", json={"capsule": altered}).status_code == 422
    assert not post("workspace/recover", capsule=capsule)["restored"]
    # Touch only records created by this test in the temporary CI database.
    assert os.environ.get("ATLAS_TEST_DB") == "1"
    for dbname, tables in [
        ("consultant", ["records"]),
        ("inbox", ["imports", "drafts", "deliveries", "counts", "options"]),
    ]:
        with sqlite3.connect(Path(os.environ["DATA_DIR"]) / (dbname + ".db")) as conn:
            for table in tables:
                conn.execute(f"DELETE FROM {table} WHERE space=?", (space,))
    assert post("workspace/recover", capsule=capsule)["restored"]
    inbox = c.get("inbox/list").json()
    assert (
        inbox["history"][0]["decision"] == "Approve" and inbox["counts"]["How-to"] == 1
    )
    assert inbox["samples"][0]["name"] == "Demo" and not inbox["enabled"]
    assert c.post("inbox/draft", json={"mail": mail}).status_code == 409
    assert c.get("scope").json()[0]["approved"]
    change = post(
        "scope",
        project="Example",
        transcript="Client: Add a logo.",
        baseline=first["id"],
    )
    assert change["version"] == 2
    assert not post("workspace/recover", capsule=capsule)["restored"]
    assert len(c.get("scope").json()) == 2


def test_stale_session(session):
    r = session.post(
        "inbox/toggle", headers={"x-instance": "replaced"}, json={"enabled": True}
    )
    assert r.status_code == 409
    assert not session.get("inbox/list").json()["enabled"]
