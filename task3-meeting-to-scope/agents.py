"""Transcript analyst, consultant, feasibility, scope, estimate and change-review stages."""

import asyncio, re, hashlib, os, httpx
from typing import Literal
from pydantic import BaseModel, Field
from fastapi import HTTPException
import models

TOPICS = [
    ("deadline", r"deadline|launch|delivery date|due date", ""),
    ("radius", r"\bradius\b|mile[s]?\b", "default search radius"),
    ("filters", r"filter", "membership plan search filters"),
    ("map", r"\bmaps?\b", "google map search results"),
    ("grid", r"grid", "mobile grid view results"),
    ("mobile", r"mobile|responsive", "mobile table columns"),
    ("notice", r"notifications?|order emails", "form email notifications"),
    ("payment", r"payment gateway|stripe|paypal", "stripe paypal gateway"),
    ("checkout", r"checkout", "checkout fields"),
    ("search", r"search", "search results design"),
    ("logo", r"logo", "logo designer"),
    ("coupon", r"coupon|discount", "coupon codes"),
]


class Item(BaseModel):
    line: int
    description: str
    action: Literal["request", "remove", "question", "deadline", "constraint"]


class Extract(BaseModel):
    items: list[Item]


class Narrative(BaseModel):
    executive_summary: str
    questions: list[str]


class Meeting(BaseModel):
    project: str = Field(min_length=1, max_length=100)
    transcript: str = Field(min_length=12, max_length=120000)
    baseline: str | None = None


def topic(s):
    for key, pattern, query in TOPICS:
        if re.search(pattern, s, re.I):
            return key, query
    return hashlib.sha1(re.sub(r"[^a-z0-9 ]", "", s.lower()).encode()).hexdigest()[
        :10
    ], s[:300]


def segments(text):
    parts = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        for pos in range(0, len(line), 2600):
            parts.append((number, line[max(pos - 120, 0) : pos + 2600]))
    return parts


def extract(part):
    result = []
    for line, raw in part:
        text = re.sub(r"^(?:\[[\d:]+\]\s*)?[^:]{1,70}:\s*", "", raw).strip()
        consultant = bool(re.search(r"consultant:|developer:", raw, re.I))
        for s in re.split(
            r"(?<=[.?!])\s+|;\s*|(?:,\s*|\s+and\s+)(?=(?:add|remove|enable|change|connect|drop|show|send|update|modify|set|include)\b)",
            text,
            flags=re.I,
        ):
            if len(s) < 4:
                continue
            verb = "request"
            if s.endswith("?") or re.search("maybe|not sure|possibly", s, re.I):
                verb = "question"
            elif consultant:
                continue
            elif re.search(
                r"\b(no longer|remove|drop|exclude|scrap|cancel|skip|don.t need)\b",
                s,
                re.I,
            ):
                verb = "remove"
            elif topic(s)[0] == "deadline":
                verb = "deadline"
            elif re.search(r"\bbudget|constraint|cannot exceed", s, re.I):
                verb = "constraint"
            elif not re.search(
                r"need|would|should|want|add|change|modify|make|build|use |integrat|show|send|display|connect|update|set |create|improve|must|enable|allow|include|require|implement|support|provide|design|replace|increase|develop",
                s,
                re.I,
            ):
                continue
            result.append(Item(line=line, description=s, action=verb))
    return result


async def analyze(space, text, live):
    parts = segments(text)
    items = []
    for i in range(0, len(parts), 12):
        part = parts[i : i + 12]
        if live:
            group = await models.generate(
                space,
                "transcript",
                "Extract explicit, atomic client requests, deadlines, constraints, removals and unresolved questions. Preserve numeric line numbers. Do not turn suggestions into commitments.",
                part,
                Extract,
            )
            extracted = group.items
        else:
            extracted = extract(part)
        for it in extracted:
            if it.line in {n for n, _ in part} and it not in items:
                items.append(it)
    return items


def estimate(label, level):
    base = {
        "Configuration candidate": 2,
        "Partial evidence": 5,
        "Needs clarification": 8,
    }[level]
    out = []
    for work, h in [
        ("Confirm requirements", 1),
        ("Configure or implement", base),
        ("Test and hand over", max(1, base // 2)),
    ]:
        a, b, c = max(0.5, h * 0.5), h, h * 2
        out.append(
            dict(
                task=work, low=a, likely=b, high=c, hours=round((a + 4 * b + c) / 6, 2)
            )
        )
    return out


async def check(client, row, headers):
    url = (
        os.getenv("KNOWLEDGE_API_URL")
        or "http://127.0.0.1:" + os.getenv("PORT", "8000") + "/api/knowledge/query"
    )
    for attempt in range(2):
        try:
            res = await client.post(
                url, json={"question": row["query"], "origin": "scope"}, headers=headers
            )
            kb = res.raise_for_status().json()
            if not isinstance(kb["sources"], list):
                raise ValueError
            break
        except (httpx.HTTPError, KeyError, ValueError):
            if attempt:
                raise HTTPException(
                    503, "Knowledge check failed. Retry analysis before approving."
                )
            await asyncio.sleep(0.3)
    level = "Needs clarification" if kb["needs_human"] else "Partial evidence"
    if level == "Partial evidence" and row["topic"] in (
        "radius",
        "filters",
        "grid",
        "logo",
        "coupon",
        "map",
        "checkout",
    ):
        level = "Configuration candidate"
    tasks = estimate(row["description"], level)
    return dict(
        **row,
        feasibility=level,
        follow_up={
            "payment": "Which currencies, merchant regions and payment methods must the provider support?",
            "notice": "Which events should trigger notifications, and who receives them?",
        }.get(row["topic"]),
        sources=kb["sources"],
        evidence=kb["answer"],
        request_id=kb["id"],
        tasks=tasks,
        hours=round(sum(t["hours"] for t in tasks), 2),
        acceptance="Demonstrate in staging and get client sign-off on “"
        + row["description"].strip(".")
        + "”.",
        dependency="Confirm settings, add-on access and any provider credentials with the client."
        if kb["sources"]
        else "Confirm capability with a product expert before pricing.",
    )


def changes(items, baseline, lines):
    approved = {x["id"]: x for x in baseline.get("requirements", [])}
    current = approved.copy()
    deadline = baseline.get("deadline", "Unconfirmed")
    questions = []
    removed = []
    seen = set()
    constraints = list(baseline.get("constraints", []))
    for item in items:
        s = item.description.strip()
        key, q = topic(s)
        source = f"L{item.line} · " + lines[item.line - 1][:360]
        if item.action == "question":
            questions.append(s)
            continue
        if item.action == "constraint":
            constraints.append(s)
            continue
        if item.action == "deadline":
            if "deadline" in seen and deadline != s:
                questions.append("Reconcile launch dates: " + deadline + " / " + s)
            deadline = s
            seen.add("deadline")
            continue
        rid = "REQ-" + key.upper()
        if item.action == "remove":
            if rid in current:
                old = current.pop(rid)
                removed.append(
                    dict(id=rid, description=old["description"], source=source)
                )
            else:
                questions.append("Confirm which baseline item to remove: " + s)
            continue
        if rid in seen:
            if current.get(rid, {}).get("description") == s:
                continue
            questions.append("Check overlapping requests: " + s)
            rid += "-" + str(item.line) + "-" + str(len(current))
        seen.add(rid)
        if re.search("better|faster|improve|easy|nice", s, re.I):
            questions.append(
                "What measurable target defines success for " + s.rstrip(".") + "?"
            )
        current[rid] = dict(
            id=rid,
            topic=key,
            description=s,
            source=source,
            query=q,
            priority="Required" if re.search("need|must", s, re.I) else "Review",
        )
    for rid, r in current.items():
        previous = approved.get(rid)
        change = (
            "Initial"
            if not baseline
            else "Added"
            if not previous
            else "Unchanged"
            if r["description"] == previous["description"]
            else "Modified"
        )
        current[rid] = {
            k: v
            for k, v in r.items()
            if k in ["id", "description", "topic", "source", "query", "priority"]
        }
        current[rid].update(
            change=change,
            extra=change in ["Added", "Modified"],
            before=previous["description"] if previous and change == "Modified" else "",
        )
    return list(current.values()), questions, deadline, removed, constraints


async def build(space, body, baseline, headers, live):
    items = await analyze(space, body.transcript, live)
    reqs, questions, deadline, removed, constraints = changes(
        items, baseline, body.transcript.splitlines()
    )
    if not reqs and not removed:
        raise HTTPException(
            422,
            "No actionable request found. Include a client request and a desired outcome.",
        )
    if len(reqs) > 60:
        raise HTTPException(
            422, "Split this scope into projects with at most 60 requirements."
        )
    async with httpx.AsyncClient(timeout=75, trust_env=False) as client:
        checked = []
        for i in range(0, len(reqs), 4):
            checked.extend(
                await asyncio.gather(
                    *(check(client, r, headers) for r in reqs[i : i + 4])
                )
            )
    for r in checked:
        if r["feasibility"] != "Configuration candidate":
            questions.append(
                "Confirm technical support and acceptance criteria for " + r["id"] + "."
            )
    total = round(sum(r["hours"] for r in checked), 2)
    summary = f"For {body.project}, we propose {len(checked)} deliverables. Start by confirming the documented settings with your team. Review any gaps before authorizing custom development."
    if live:
        note = await models.generate(
            space,
            "proposal",
            "Draft a concise client summary of the confirmed requests and unresolved issues. Do not quote prices or dates or promise feasibility.",
            [(r["description"], r["feasibility"]) for r in checked],
            Narrative,
        )
        summary = note.executive_summary
        questions += note.questions
    return dict(
        **body.model_dump(),
        requirements=checked,
        deadline=deadline,
        previous_deadline=baseline.get("deadline"),
        questions=list(dict.fromkeys(questions)),
        removed=removed,
        constraints=constraints,
        summary=summary,
        total=total,
        delta=round(total - baseline.get("total", 0), 2),
        model=models.MODEL if live else "Local rules",
        terms="First confirm open questions, then configure or implement, then test in staging. The client supplies access and test data. Estimates assume one environment and one review cycle. Third-party charges and unlisted work are excluded. Changes flagged for quotation require separate approval. Dates are requested targets.",
    )
