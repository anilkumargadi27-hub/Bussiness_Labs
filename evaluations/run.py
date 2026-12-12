"""Offline measurements against a clean running stack. Store measured outputs with failures."""

import httpx, secrets, time, statistics, datetime, json, os
from pathlib import Path

folder = Path(__file__).parent
cases = json.loads((folder / "cases.json").read_text())
c = httpx.Client(
    base_url=os.getenv("BASE_URL", "http://127.0.0.1:8000") + "/api/",
    headers={"x-workspace": secrets.token_hex(32)},
    timeout=30,
    trust_env=False,
)


def post(path, **args):
    return c.post(path, json=args).raise_for_status().json()


def run(kind, n, case):
    text, expected, *base = case
    if kind.startswith("Knowledge"):
        r = post("knowledge/query", question=text, mode=kind.split()[-1])
        return r["sources"][0]["id"] if r["sources"] else "abstain"
    if kind == "Inbox":
        r = post(
            "inbox/draft",
            mail=dict(name="Reviewer", subject="Request", id=f"x{n}", body=text),
        )
        return r["kind"]
    project = f"Evaluation {n}"
    baseline = None
    if base:
        original = post("scope", project=project, transcript=base[0])
        baseline = post("scope/" + original["id"] + "/approve")["id"]
    d = post("scope", project=project, transcript=text, baseline=baseline)
    found = [r["topic"] for r in d["requirements"]]
    if d["removed"]:
        found.append("removed")
    if d["constraints"]:
        found.append("constraint")
    if d["deadline"] != "Unconfirmed":
        found.append("deadline")
    if any("?" in q for q in d["questions"]):
        found.append("question")
    found.extend(
        r["change"].lower()
        for r in d["requirements"]
        if r["change"] in ["Modified", "Added"]
    )
    return ",".join(sorted(found))


if __name__ == "__main__":
    groups = []
    results = []
    for group in [
        "Knowledge keyword",
        "Knowledge semantic",
        "Knowledge hybrid",
        "Inbox",
        "Scope",
    ]:
        entries = []
        for n, case in enumerate(cases[group.split()[0]], 1):
            start = time.perf_counter()
            try:
                actual = run(group, n, case)
            except Exception as e:
                actual = type(e).__name__
            entries.append(
                dict(
                    id=group[:2].upper() + f"-{n:02}",
                    group=group,
                    expected=case[1],
                    actual=actual,
                    passed=case[1] == actual,
                    ms=round((time.perf_counter() - start) * 1000, 2),
                )
            )
        metric = {
            "Knowledge": "First source or abstention",
            "Inbox": "Primary intent",
            "Scope": "Exact topics and change flags",
        }[group.split()[0]]
        times = [e["ms"] for e in entries]
        g = dict(
            name=group,
            metric=metric,
            total=len(entries),
            passed=sum(e["passed"] for e in entries),
            ms=round(statistics.median(times), 2),
            p95_ms=round(statistics.quantiles(times, n=20, method="inclusive")[18], 2),
            failures=[e["id"] for e in entries if not e["passed"]],
        )
        print(g)
        groups.append(g)
        results.extend(entries)
    (folder / "results" / "details.json").write_text(json.dumps(results, indent=1))
    (folder / "results" / "summary.json").write_text(
        json.dumps(
            dict(
                date=str(datetime.date.today()),
                groups=groups,
                mode="Offline · local HTTP · no provider calls",
                model_cost=None,
            ),
            indent=2,
        )
    )
