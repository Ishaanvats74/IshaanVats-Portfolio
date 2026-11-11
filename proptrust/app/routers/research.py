from fastapi import APIRouter, BackgroundTasks, Depends, Query

from app.auth import require_role
from app.db import get_db, now, public
from app.errors import fail
from app.models.api import InspectionOut
from app.research.models import EntityConfirmation, ResolveFactor
from app.research.reconciliation import compute_reconciliation, final_report
from app.research.service import run_research
from app.services.inspections import owned_inspection, versioned_update
from app.services.locks import request_locks

router = APIRouter(tags=["Research and reconciliation"])


async def allowed_run(db, run_id, user):
    run = await db.research_runs.find_one({"_id": run_id})
    if not run:
        fail("not_found", "Research run not found", 404)
    req = await db.inspection_requests.find_one({"_id": run["inspectionRequestId"]})
    if user["role"] != "admin" and (not req or req["assignedInspectorId"] != user["_id"]):
        fail("forbidden", "Research run belongs to another inspector", 403)
    return run


@router.get("/research-runs/{run_id}")
async def get_run(run_id: str, user=Depends(require_role("inspector")), db=Depends(get_db)):
    run = await allowed_run(db, run_id, user)
    return {**public(run), "trace": [public(t) async for t in db.run_trace.find({"runId": run_id}).sort([("createdAt", 1), ("_id", 1)])]}


@router.post("/research-runs/{run_id}/confirm-entity")
async def confirm(run_id: str, body: EntityConfirmation, background: BackgroundTasks, user=Depends(require_role("inspector")), db=Depends(get_db)):
    run = await allowed_run(db, run_id, user)
    if run["status"] != "needs_confirmation":
        fail("invalid_state", "This run is not waiting for entity confirmation", 409)
    if body.candidateId not in {candidate["id"] for candidate in run["candidates"]}:
        fail("invalid_candidate", "Select an existing candidate", 422)
    await db.research_runs.update_one({"_id": run_id, "status": "needs_confirmation"},
        {"$set": {"confirmedCandidateId": body.candidateId, "confirmedBy": user["_id"], "status": "queued"}})
    background.add_task(run_research, db, run_id)
    return {"id": run_id, "status": "queued", "confirmedCandidateId": body.candidateId}


@router.get("/research-runs/{run_id}/evidence")
async def evidence(run_id: str, status: str = Query("verified", pattern="^(verified|rejected|unverified|all)$"),
                   user=Depends(require_role("inspector")), db=Depends(get_db)):
    await allowed_run(db, run_id, user)
    query = {"runId": run_id}
    if status != "all":
        query["status"] = status
    return {"items": [public(e) async for e in db.evidence_items.find(query).sort("_id", 1).limit(300)]}


@router.get("/inspections/{inspection_id}/agent-brief")
async def brief(inspection_id: str, user=Depends(require_role("inspector")), db=Depends(get_db)):
    inspection = await owned_inspection(db, inspection_id, user)
    # Explicit allow-list: no score, extracted signal, confidence/sentiment or inspector input leaks.
    fields = ("_id", "factor", "claim", "sourceUrl", "retrievedAt", "publishedAt", "criticNote", "provenance", "isSample")
    items = [{"id" if key == "_id" else key: e.get(key) for key in fields} async for e in db.evidence_items.find({"propertyId": inspection["propertyId"], "status": "verified"})]
    return {"propertyId": inspection["propertyId"], "researchRunId": inspection.get("researchRunId"), "items": items, "scoresHidden": True}


@router.get("/inspections/{inspection_id}/reconciliation")
async def reconciliation(inspection_id: str, user=Depends(require_role("inspector")), db=Depends(get_db)):
    inspection = await owned_inspection(db, inspection_id, user)
    if not inspection.get("scoresSubmitted"):
        fail("scores_not_submitted", "Save inspector scores before revealing agent scores", 403)
    if inspection["status"] == "published":
        return {"rows": inspection.get("reconciliation", []), "overallScore": inspection["overallScore"],
                "coverage": inspection["coverage"], "confidenceBand": inspection.get("confidenceBand")}
    await compute_reconciliation(db, inspection)
    return await final_report(db, inspection)


@router.put("/inspections/{inspection_id}/reconciliation", response_model=InspectionOut)
async def resolve(inspection_id: str, body: list[ResolveFactor], user=Depends(require_role("inspector")), db=Depends(get_db)):
    inspection = await owned_inspection(db, inspection_id, user)
    async with request_locks[inspection["requestId"]]:
        inspection = await owned_inspection(db, inspection_id, user)
        if not inspection.get("scoresSubmitted"):
            fail("scores_not_submitted", "Submit inspector scores first", 403)
        if inspection["status"] != "draft":
            fail("invalid_state", "Published reconciliation requires a new inspection", 409)
        rows = await compute_reconciliation(db, inspection)
        by_factor = {row["factor"]: row for row in rows}
        for item in body:
            if by_factor[item.factor.value]["status"] not in ("conflict", "resolved"):
                fail("not_conflict", "Only conflicting factors can be resolved", 422)
        for item in body:
            await db.reconciliations.update_one({"_id": f"{inspection_id}:{item.factor.value}"}, {"$set": {
                "finalScore": item.finalScore, "status": "resolved", "resolutionNote": item.note, "resolvedBy": user["_id"], "resolvedAt": now()}})
        report = await final_report(db, inspection)
        updated = await versioned_update(db, inspection, {"reconciliation": report["rows"], "confidenceBand": report["confidenceBand"],
            "aiDraft": None, "aiDraftReviewed": False, "finalSummary": "", "inspectorApproved": False}, user)
        return public(updated)
