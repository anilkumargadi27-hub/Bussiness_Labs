"""One public gateway. HTTP loopback is the only knowledge interface for both clients."""

import asyncio, sys, os, re, json, contextlib, collections, time
from pathlib import Path
import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

sys.path[:0] = ["task1-knowledge-brain", "task3-meeting-to-scope"]
import brain, scopes, models
import recovery
from storage import transaction, rows, initialize, uid, URL

inbox = "http://127.0.0.1:" + os.getenv("INBOX_PORT", "8101")


@contextlib.asynccontextmanager
async def lifespan(app):
    initialize()
    brain.reload()
    timer = asyncio.create_task(brain.schedule())
    yield
    timer.cancel()


app = FastAPI(
    title="Business Labs · AI Tech Consultant", version="1.0", lifespan=lifespan
)
app.include_router(brain.router)
app.include_router(scopes.router)
app.include_router(recovery.router)
limits = collections.Counter()
instance = uid()


@app.middleware("http")
async def isolate(request: Request, call_next):
    path = request.url.path
    if path.startswith("/api/"):
        if int(request.headers.get("content-length") or "0") > 600000:
            return JSONResponse({"detail": "Input too large"}, 413)
        token = request.headers.get("x-workspace", "")
        if not re.fullmatch("[a-f0-9]{64}", token) and path not in [
            "/api/health",
            "/api/readiness",
            "/api/knowledge/stats",
            "/api/knowledge/articles",
            "/api/knowledge/ingestion/status",
            "/api/knowledge/ingestion/run",
            "/api/evaluations",
            "/api/scope/samples",
        ]:
            return JSONResponse(
                {
                    "detail": "Use a private X-Workspace token of 64 random hex characters."
                },
                401,
            )
        if (
            request.method == "POST"
            and request.headers.get("x-instance", instance) != instance
        ):
            return JSONResponse(
                {
                    "detail": "Server restarted. Reload this page to recover your saved work."
                },
                409,
            )
        secret = request.headers.get("x-admin", "")
        operator = models.admin(secret)
        if request.method == "POST" and not operator and request.client:
            bucket = (request.client.host, int(time.time() // 60))
            if len(limits) > 4096:
                limits.clear()
            limits[bucket] += 1
            if limits[bucket] > int(os.getenv("REQUESTS_PER_MINUTE", "180")):
                return JSONResponse({"detail": "Please try again in one minute."}, 429)
        request.state.space = token
        request.state.operator = operator
        request.state.live = bool(
            operator and models.KEY and request.headers.get("x-live") == "true"
        )
        request.state.internal = {
            "x-workspace": token,
            "x-live": str(request.state.live).lower(),
            "x-admin": secret if operator else "",
        }
    resp = await call_next(request)
    resp.headers["X-Instance"] = instance
    resp.headers["X-Request-Id"] = uid()
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    if path.startswith("/api"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


@app.get("/api/health")
@app.get("/api/readiness")
async def health(request: Request):
    try:
        with transaction() as sql:
            sql("SELECT 1").fetchone()
        async with httpx.AsyncClient(trust_env=False, timeout=2) as c:
            (await c.get(inbox + "/health")).raise_for_status()
    except Exception:
        return JSONResponse({"status": "starting"}, 503)
    return dict(
        status="ok",
        version=os.getenv("RENDER_GIT_COMMIT", "local"),
        claude=bool(models.KEY),
        live=request.state.live,
        operator=request.state.operator,
        database="PostgreSQL + inbox SQLite" if URL else "SQLite",
        daily=int(os.getenv("DAILY_LIMIT", "0")),
    )


@app.get("/api/activity")
def activity(request: Request):
    with transaction() as sql:
        return rows(sql, request.state.space, "activity", 80)


@app.get("/api/evaluations")
def evaluations():
    p = Path("evaluations/results/summary.json")
    report = json.loads(p.read_text()) if p.exists() else {}
    baselines = p.with_name("local_models.json")
    if baselines.exists():
        report["baselines"] = [
            {k: v for k, v in record.items() if k != "rows"}
            for record in json.loads(baselines.read_text())
        ]
    return report


@app.api_route("/api/inbox/{action}", methods=["GET", "POST"])
async def proxy(action: str, request: Request):
    if (action, request.method) not in [
        ("list", "GET"),
        ("draft", "POST"),
        ("review", "POST"),
        ("import", "POST"),
        ("toggle", "POST"),
    ]:
        return JSONResponse({"detail": "Invalid action"}, 404)
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=120) as c:
            r = await c.request(
                request.method,
                inbox + "/" + action,
                content=await request.body(),
                headers=request.state.internal,
            )
            return Response(
                r.content, status_code=r.status_code, media_type="application/json"
            )
    except httpx.HTTPError:
        return JSONResponse({"detail": "Inbox unavailable. Retry shortly."}, 503)


if Path("frontend/dist").is_dir():
    app.mount("/", StaticFiles(directory="frontend/dist", html=True), name="ui")
