import time, json
from io import BytesIO
from xml.sax.saxutils import escape
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import Response
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from storage import get, put, rows, uid, transaction, event
from agents import Meeting, build

router = APIRouter(prefix="/api/scope")


@router.get("/samples")
def samples():
    return json.load(open("datasets/meetings.json"))


@router.get("")
def list_scopes(request: Request):
    with transaction() as sql:
        return rows(sql, request.state.space, "scope", 40)


@router.post("")
async def create(body: Meeting, request: Request):
    space = request.state.space
    with transaction() as sql:
        base = get(sql, space, "scope", body.baseline) if body.baseline else {}
        latest = get(sql, space, "baseline", body.project, {})
        if latest.get("id") != body.baseline or (
            base and (not base["approved"] or base["project"] != body.project)
        ):
            raise HTTPException(
                409, "Select the latest approved scope for this project."
            )
    data = await build(space, body, base, request.state.internal, request.state.live)
    data.update(
        id=uid(),
        approved=False,
        version=base.get("version", 0) + 1,
        created=int(time.time()),
    )
    with transaction(True) as sql:
        put(sql, space, "scope", data["id"], data)
        event(sql, space, "Scope drafted", body.project, scope=data["id"])
    return data


@router.post("/{id}/approve")
def approve(id: str, request: Request):
    space = request.state.space
    with transaction(True) as sql:
        d = get(sql, space, "scope", id)
        current = get(sql, space, "baseline", d["project"], {})
        if d["approved"] or current.get("id") != d["baseline"]:
            raise HTTPException(409, "This draft is already approved or out of date.")
        d.update(
            approved=True,
            approved_at=int(time.time()),
            reviewer="Demo reviewer " + space[:6],
        )
        put(sql, space, "scope", id, d)
        put(sql, space, "baseline", d["project"], {"id": id})
        event(sql, space, "Scope approved", d["project"], scope=id)
    return d


@router.get("/{id}/pdf")
def pdf(id: str, request: Request):
    with transaction() as sql:
        d = get(sql, request.state.space, "scope", id)
    f = BytesIO()
    doc = SimpleDocTemplate(f, title="Scope and proposal")
    ss = getSampleStyleSheet()
    parts = []

    def add(text, style="BodyText"):
        parts.extend([Paragraph(escape(str(text)), ss[style]), Spacer(1, 6)])

    add(
        "BUSINESS LABS    /    "
        + ("DEMO APPROVED" if d["approved"] else "DRAFT · REVIEW REQUIRED")
        + "    /    V"
        + str(d["version"]),
        "Heading3",
    )
    add(d["project"], "Title")
    add(d["summary"])
    add(d["terms"])
    add("Target: " + d["deadline"])
    add(f"Scope of work · {d['total']} h   ({d['delta']:+} h)", "Heading1")
    for r in d["requirements"]:
        add(
            r["id"]
            + " · "
            + r["change"]
            + (" · Quote separately" if r["extra"] else ""),
            "Heading2",
        )
        add(r["description"])
        add(r["feasibility"] + " · " + r["dependency"])
        add(r["acceptance"])
        if r.get("follow_up"):
            add(r["follow_up"], "Italic")
        if r["before"]:
            add("Previously: " + r["before"])
        for t in r["tasks"]:
            add(
                f"{t['task']}  |  {t['low']} / {t['likely']} / {t['high']} h  |  PERT {t['hours']} h"
            )
        add(r["source"], "Italic")
        for s in r["sources"]:
            add(s["url"])
    for r in d["removed"]:
        add("Removed: " + r["description"])
    add("Constraints and open questions", "Heading2")
    for q in d["constraints"] + d["questions"]:
        add(q)
    add(
        "Next step: review this scope, confirm assumptions and approve the current revision."
    )
    doc.build(parts)
    return Response(
        f.getvalue(),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="scope-{id}.pdf"'},
    )
