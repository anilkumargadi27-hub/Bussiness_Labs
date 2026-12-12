import httpx, secrets, json, statistics

c = httpx.Client(
    base_url="http://127.0.0.1:8000/api/",
    headers={"x-workspace": secrets.token_hex(32)},
    trust_env=False,
)


def draft(i, t, v):
    return (
        c.post(
            "inbox/draft",
            json=dict(
                mail=dict(name="Test", subject="Message", body=t, id=str(i)), version=v
            ),
        )
        .raise_for_status()
        .json()
    )


for i in range(2):
    d = draft(i, "How do I edit the logo?", "v2")
    c.post(
        "inbox/review",
        json=dict(
            id=d["id"], decision="Approve", text="Use Logo Designer.", reason="Too long"
        ),
    ).raise_for_status()
data = []
for i, (q, expected) in enumerate(
    json.load(open("evaluations/cases.json"))["Knowledge"]
):
    a, b = [draft(1000 + i, q, v) for v in ["v1", "v2"]]
    data.append(
        dict(
            id=i + 1,
            v1=len(a["text"].split()),
            v2=len(b["text"].split()),
            same_sources=a["sources"] == b["sources"],
        )
    )
print(
    sum(x["v1"] > x["v2"] for x in data),
    sum(x["same_sources"] for x in data),
    [statistics.mean(x[v] for x in data) for v in ["v1", "v2"]],
)
json.dump(data, open("evaluations/results/feedback.json", "w"), indent=2)
