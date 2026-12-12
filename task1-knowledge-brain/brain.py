"""HTTP interface for chat, review and ingestion. A workspace token is a private demo capability."""

import asyncio, time, re, os, hashlib
from typing import Literal
from fastapi import APIRouter, Request, HTTPException, Query
from pydantic import BaseModel, Field
import search, crawl, models, catalog
from storage import event, rows, transaction, put, get, uid

router = APIRouter(prefix="/api/knowledge")
index: search.Index
job = None


def reload():
    global index
    index = search.load()


def stats():
    with transaction() as sql:
        status = get(sql, "kb", "job", "latest", {"status": "Starter collection"})
    return dict(
        articles=len(index.docs),
        catalog_entries=len(catalog.catalog),
        chunks=len(index.items),
        images=sum("image" in c for _, c, *_ in index.items),
        categories=sorted(set(d["category"] for d in index.docs)),
        folders=sorted(set(d["folder"] for d in index.docs)),
        ingestion=status,
    )


router.get("/stats")(stats)


@router.get("/articles")
def articles(
    offset: int = Query(0, ge=0),
    limit: int = Query(40, ge=1, le=100),
    category: str = "",
    folder: str = "",
    q: str = Query("", max_length=160),
    include_catalog: bool = False,
):
    documents = {d["id"]: d for d in index.docs}
    if include_catalog and os.getenv("USE_CATALOG") == "1":
        with transaction() as sql:
            removed = {
                row[0]
                for row in sql(
                    "SELECT id FROM records WHERE space=? AND kind=? AND payload LIKE ?",
                    "kb",
                    "article",
                    '%"removed": true%',
                )
            }
        for id, doc in catalog.catalog.items():
            if id not in removed:
                documents.setdefault(id, doc)
    terms = q.lower().split()
    return [
        {k: d[k] for k in ["id", "title", "url", "category", "folder"]}
        for d in documents.values()
        if (not category or category == d["category"])
        and (not folder or folder == d["folder"])
        and all(
            t in " ".join((d["title"], d["category"], d["folder"])).lower()
            for t in terms
        )
    ][offset : offset + limit]


class Question(BaseModel):
    question: str = Field(min_length=2, max_length=3000)
    context: str = Field("", max_length=500)
    origin: Literal["chat", "scope", "inbox"] = "chat"
    mode: Literal["hybrid", "semantic", "keyword"] = "hybrid"


class Answer(BaseModel):
    supported: bool
    answer: str
    source_ids: list[str]


def teach_key(q):
    return hashlib.sha256(search.clean(q).encode()).hexdigest()


def escalate(sql, space, q, sources):
    key = teach_key(q)
    current = get(sql, space, "review", key, {})
    if not current or current.get("answer"):
        put(
            sql,
            space,
            "review",
            key,
            dict(
                id=key,
                question=q,
                sources=sources,
                reason="No verified answer",
                time=int(time.time()),
            ),
        )
        event(sql, space, "Expert review requested", q[:100])
    return key


@router.post("/query")
async def query(body: Question, request: Request):
    space = request.state.space
    q = body.question.strip()
    if len(q) < 2:
        raise HTTPException(422, "Enter a question")
    t = time.monotonic()
    context = (
        body.context
        if re.search(r"\b(it|this|that|those|they|there|its|them)\b", q, re.I)
        else ""
    )
    with transaction() as sql:
        expert = get(sql, space, "expert", teach_key(q), {})
    sources = index.find(q + " " + context, body.mode)
    if not sources and not expert:
        sources = await catalog.lookup(q)
    answer = ""
    model = "Local retrieval"
    if expert:
        answer = expert["answer"]
        model = "Reviewed answer"
        sources = [
            dict(
                id=expert["id"],
                title="Workspace expert · version " + str(expert["version"]),
                text=answer,
                url="",
            )
        ]
    elif sources:
        if request.state.live:
            result = await models.generate(
                space,
                "knowledge",
                "Answer only from the supplied documents. If any requested claim lacks evidence return supported=false. Include IDs of supporting articles only.",
                dict(question=q, context=context, evidence=sources),
                Answer,
            )
            model = models.MODEL
            sources = [s for s in sources if s["id"] in result.source_ids]
            if result.supported and sources:
                answer = result.answer
        else:
            hit = sources[0]
            answer = hit["text"] + (" " + hit["caption"] if hit.get("caption") else "")
            sources = sources[:1]
    with transaction(True) as sql:
        key = (
            escalate(sql, space, q, sources)
            if not answer and body.origin == "chat"
            else None
        )
        result = dict(
            id=uid(),
            question=q,
            status="answered" if answer else "unanswered",
            answer=answer or "I could not verify this from the indexed documentation.",
            sources=sources,
            needs_human=not answer,
            escalation_id=key,
            model=model,
            origin=body.origin,
            latency_ms=round((time.monotonic() - t) * 1000, 1),
        )
        put(sql, space, "query", result["id"], result)
        event(sql, space, "Knowledge · " + body.origin, q[:110], request=result["id"])
    return result


@router.get("/history")
def history(request: Request):
    with transaction() as sql:
        return [
            q
            for q in rows(sql, request.state.space, "query", 150)
            if q["origin"] == "chat"
        ][:25]


@router.get("/escalations")
def reviews(request: Request):
    with transaction() as sql:
        return rows(sql, request.state.space, "review")


@router.post("/escalations")
def add_review(body: Question, request: Request):
    with transaction(True) as sql:
        return dict(id=escalate(sql, request.state.space, body.question, []))


class Resolution(BaseModel):
    answer: str = Field(min_length=3, max_length=2400)


@router.post("/escalations/{key}/resolve")
def resolve(key: str, body: Resolution, request: Request):
    space = request.state.space
    if not body.answer.strip():
        raise HTTPException(422, "Missing expert answer")
    with transaction(True) as sql:
        entry = get(sql, space, "review", key)
        entry.update(answer=body.answer.strip(), version=entry.get("version", 0) + 1)
        for kind, id in [("review", key), ("expert", key), ("revision", uid())]:
            put(sql, space, kind, id, entry)
        event(
            sql,
            space,
            "Demo expert · answer saved",
            entry["question"][:100],
            version=entry["version"],
        )
    return entry


@router.get("/ingestion/status")
def status():
    return stats()["ingestion"]


async def refresh(limit):
    try:
        result = await crawl.run(limit)
        await asyncio.to_thread(reload)
        return result
    except Exception as exc:
        with transaction(True) as sql:
            put(
                sql,
                "kb",
                "job",
                "latest",
                dict(status="Failed", error=type(exc).__name__),
            )


def start(limit):
    global job
    if job and not job.done():
        return False
    job = asyncio.create_task(refresh(limit))
    return True


@router.post("/ingestion/run")
async def ingest(request: Request, limit: int = Query(0, ge=0)):
    if not request.state.operator:
        raise HTTPException(403, "Operator access required")
    return dict(started=start(limit))


async def schedule():
    limit = int(os.getenv("DAILY_LIMIT", "0"))
    while True:
        if limit:
            last = status()
            if (
                time.time() - last.get("finished", 0) > 86400
                and time.time() - last.get("started", 0) > 3600
            ):
                start(limit)
        await asyncio.sleep(1800)
