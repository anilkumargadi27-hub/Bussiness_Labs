import httpx, pytest, secrets, concurrent.futures, os, sys

sys.path[:0] = [".", "task1-knowledge-brain", "task3-meeting-to-scope"]
import crawl, agents


@pytest.fixture
def client():
    with httpx.Client(
        base_url="http://127.0.0.1:" + os.getenv("PORT", "8000") + "/api/",
        headers={"x-workspace": secrets.token_hex(32)},
        trust_env=False,
    ) as c:
        yield c


def post(c, p, **body):
    return c.post(p, json=body).raise_for_status().json()


def draft(c, i, text="How do I change the default search radius?", version="v2"):
    return post(
        c,
        "inbox/draft",
        mail=dict(name="Alex", subject="Request", id="message" + str(i), body=text),
        version=version,
    )


def test_sample_count(client):
    samples = client.get("inbox/list").json()["samples"]
    assert len({m["body"] for m in samples}) >= 50 and "expected" not in samples[0]


def test_permissions(client):
    assert client.post("knowledge/ingestion/run").status_code == 403
    assert client.get("scope", headers={"x-workspace": "bad"}).status_code == 401
    assert client.post("knowledge/query", json={"question": " "}).status_code == 422


def test_teach_and_isolate(client):
    q = "Do we rent expedition bicycles on Neptune?"
    a = post(client, "knowledge/query", question=q)
    assert a["needs_human"]
    path = f"knowledge/escalations/{a['escalation_id']}/resolve"
    for v in [1, 2]:
        assert post(client, path, answer="No rentals " + str(v))["version"] == v
    assert post(client, "knowledge/query", question=q)["answer"] == "No rentals 2"
    assert client.post(
        "knowledge/query",
        json={"question": q},
        headers={"x-workspace": secrets.token_hex(32)},
    ).json()["needs_human"]
    assert draft(client, 1, q)["text"].find("No rentals 2") != -1


def test_streak(client):
    for n in range(1, 22):
        d = draft(client, n)
        r = post(client, "inbox/review", id=d["id"], decision="Approve", text=d["text"])
        assert r["streak"] == n and r["eligible"] == (n >= 20)
    d = draft(client, 22)
    assert (
        post(client, "inbox/review", id=d["id"], decision="Reject", text=d["text"])[
            "streak"
        ]
        == 0
    )


def test_concurrent_review(client):
    d = draft(client, 1)

    def review(_):
        return client.post(
            "inbox/review", json=dict(id=d["id"], decision="Approve", text=d["text"])
        ).status_code

    with concurrent.futures.ThreadPoolExecutor(2) as ex:
        assert sorted(ex.map(review, [0, 1])) == [200, 409]


def test_superseded(client):
    d = draft(client, 1)
    draft(client, 1)
    assert (
        client.post(
            "inbox/review", json=dict(id=d["id"], decision="Approve", text=d["text"])
        ).status_code
        == 409
    )


def test_feedback_rollback(client):
    a = draft(client, 0)
    for i in [1, 2]:
        d = draft(client, i)
        post(
            client,
            "inbox/review",
            id=d["id"],
            decision="Approve",
            text="Shorter version",
            reason="Too long",
        )
    b = draft(client, 3)
    assert len(b["text"]) < len(a["text"])
    assert draft(client, 4, version="v1")["text"] == a["text"]


def test_integration_trace(client):
    samples = client.get("scope/samples").json()
    mail = draft(client, 1)
    scope = post(client, "scope", **samples[1])
    ids = {e.get("request") for e in client.get("activity").json()}
    assert mail["request"] in ids and all(
        r["request_id"] in ids for r in scope["requirements"]
    )


def test_scope(client):
    a, _, c = client.get("scope/samples").json()
    first = post(client, "scope", **a)
    assert client.post("scope", json=dict(**c, baseline=first["id"])).status_code == 409
    post(client, "scope/" + first["id"] + "/approve")
    change = post(client, "scope", **c, baseline=first["id"])
    assert {r["change"] for r in change["requirements"]} == {
        "Added",
        "Unchanged",
        "Modified",
    }
    assert change["removed"][0]["id"] == "REQ-GRID"
    assert round(change["total"] - first["total"], 2) == change["delta"]
    assert change["deadline"] != first["deadline"] and not change["approved"]
    assert client.get("scope/" + change["id"] + "/pdf").content.startswith(b"%PDF")
    assert (
        client.get(
            "scope/" + change["id"] + "/pdf",
            headers={"x-workspace": secrets.token_hex(32)},
        ).status_code
        == 404
    )


def test_long(client):
    t = (
        "Client: Add a logo.\n"
        + ("Hello everyone.\n" * 3000)
        + "Client: Add a map.\n"
        + ("Thanks for that.\n" * 3000)
        + "Client: Show a grid."
    )
    assert len(post(client, "scope", project="Long", transcript=t)["requirements"]) == 3


def test_sitemap():
    source = (
        "https://support.brilliantdirectories.com/support/solutions/articles/113-guide"
    )
    xml = f"<urlset><url><loc>{source}</loc></url><url><loc>{source}#x</loc></url><url><loc>https://example.org/articles/19</loc></url></urlset>"
    assert crawl.parse_map(xml) == {"113": (source, "")}


def test_image():
    d = crawl.parse(
        '<title>Guide</title><article><h2>Steps</h2><p>Settings menu</p><img src="/example.png"></article>',
        "https://support.brilliantdirectories.com",
    )
    assert "Settings menu" in d["images"][0]["context"]


def test_pert():
    for t in agents.estimate("test", "Configuration candidate"):
        assert t["low"] <= t["likely"] <= t["high"]
        assert t["hours"] == round((t["low"] + 4 * t["likely"] + t["high"]) / 6, 2)


def test_screenshot(client):
    r = post(
        client, "knowledge/query", question="Which controls show Logo Font Family?"
    )
    assert (
        r["sources"][0]["image"].startswith("https://") and "Font Family" in r["answer"]
    )


def test_auto_control(client):
    post(client, "inbox/toggle", enabled=True)
    for i in range(20):
        d = draft(client, i)
        assert not d.get("decision")
        post(client, "inbox/review", id=d["id"], decision="Approve", text=d["text"])
    assert draft(client, 21)["decision"] == "Automatic"
    assert not draft(client, 22, "How do I reset a member password?").get("decision")
    assert not draft(client, 23).get("decision")
    assert client.get("inbox/list").json()["counts"]["How-to"] == 0
    assert not post(client, "inbox/toggle", enabled=False)["enabled"]


def test_import(client):
    incoming = [
        dict(id="m", subject="Questions", name="Alex", body="What is a category?")
    ]
    assert client.post("inbox/import", json=incoming).json()["count"] == 1
    assert client.get("inbox/list").json()["samples"][0]["id"].startswith("import-")


def test_compound_requests(client):
    scope = post(
        client,
        "scope",
        project="Shop",
        transcript="Client: Update the checkout and connect Stripe, send order notifications.",
    )
    assert [r["topic"] for r in scope["requirements"]] == [
        "checkout",
        "payment",
        "notice",
    ]
    assert "merchant regions" in scope["requirements"][1]["follow_up"]


def test_article_search(client):
    response = client.get(
        "knowledge/articles", params={"q": "DEFAULT radius", "include_catalog": True}
    ).json()
    assert any(row["id"] == "5000682672" for row in response)
    assert not client.get("knowledge/articles", params={"q": "saturn rings"}).json()


def test_classification_report(client):
    baseline = client.get("evaluations").raise_for_status().json()["baselines"]
    assert len(baseline) == 6
    for name, expected in [("Knowledge", 24), ("Inbox", 22), ("Scope", 22)]:
        group = [item for item in baseline if item["group"] == name]
        assert len({item["model"] for item in group}) == 2
        assert all(
            item["total"] == expected and item["provider_calls"] == 0 for item in group
        )
