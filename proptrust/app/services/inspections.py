from app.config import get_settings
from app.db import now
from app.errors import fail
from app.services.notifications import notify_publish
from app.services.questions import seller_questions
from app.services.scoring import score_report
from app.services.tags import best_for_tags


async def owned_inspection(db, inspection_id, user):
    inspection = await db.inspections.find_one({"_id": inspection_id})
    if not inspection:
        fail("not_found", "Inspection not found", 404)
    if user["role"] != "admin" and inspection["inspectorId"] != user["_id"]:
        fail("forbidden", "Only the assigned inspector or admin can edit this inspection", 403)
    return inspection


async def validate_media(db, inspection_id, factors):
    for key, factor in factors.items():
        for media_id in factor.get("mediaIds", []):
            media = await db.media.find_one({"_id": media_id, "inspectionId": inspection_id, "factorKey": key})
            if not media:
                fail("invalid_media", "Evidence must belong to this inspection and factor", 422)


def derived(factors):
    return {**score_report(factors), "bestForTags": best_for_tags(factors)}


async def versioned_update(db, old, updates, user):
    revision = {"editedBy": user["_id"], "editedAt": now(), "changedFields": sorted(updates),
                "previousVersion": old["version"], "previousValues": {k: old.get(k) for k in updates}}
    result = await db.inspections.update_one({"_id": old["_id"], "version": old["version"]},
        {"$set": {**updates, "lastEditedAt": now()}, "$inc": {"version": 1}, "$push": {"revisions": revision}})
    if result.modified_count != 1:
        fail("version_conflict", "Inspection changed. Reload before saving.", 409)
    return await db.inspections.find_one({"_id": old["_id"]})


async def reconcile_publish(db, inspection):
    # Side effects use deterministic IDs / conditional updates, so a retry repairs an interrupted publish.
    property_id = inspection["propertyId"]
    latest = await db.inspections.find_one({"propertyId": property_id, "status": "published"},
                                           sort=[("publishedAt", -1), ("_id", 1)])
    await db.properties.update_one({"_id": property_id}, {"$set": {
        "status": "verified", "latestInspectionId": latest["_id"], "overallScore": latest["overallScore"],
        "bestForTags": latest["bestForTags"]}})
    await db.inspection_requests.update_one({"_id": inspection["requestId"], "status": "assigned"},
                                             {"$set": {"status": "completed"}})
    await notify_publish(db, inspection)


async def publish(db, inspection, user, approved, agent_unavailable_ack=False):
    if not approved:
        fail("approval_required", "Explicit inspectorApproved=true is required", 422)
    if inspection["status"] == "published":
        await reconcile_publish(db, inspection)
        return inspection
    if not inspection["finalSummary"].strip():
        fail("summary_required", "Enter and review the final summary first", 422)
    if not all(inspection.get(k) for k in ("visitedAt", "season", "timeOfDay")):
        fail("visit_required", "Visit date, season and time of day are required", 422)
    if inspection["aiDraft"] and not inspection["aiDraftReviewed"]:
        fail("ai_review_required", "Review the AI draft and confirm or remove its observations", 422)
    if len([f for f in inspection["factors"].values() if f.get("score") is not None]) < get_settings().min_factors_scored:
        fail("insufficient_factors", "Not enough factors have scores", 422)
    req = await db.inspection_requests.find_one({"_id": inspection["requestId"]})
    if not req or req["status"] != "assigned" or req["assignedInspectorId"] != inspection["inspectorId"]:
        fail("request_inactive", "The inspection request is no longer assigned to this inspector", 409)
    run_id = inspection.get("researchRunId") or req.get("researchRunId")
    if run_id:
        run = await db.research_runs.find_one({"_id": run_id})
        if not run or run["status"] == "failed":
            if not agent_unavailable_ack:
                fail("agent_acknowledgement_required", "Acknowledge agent evidence unavailable before publishing", 422)
        elif run["status"] != "complete":
            fail("research_incomplete", "Complete research and resolve entity confirmation before publishing", 409)
    from app.research.reconciliation import compute_reconciliation, final_report
    await compute_reconciliation(db, inspection)
    final = await final_report(db, inspection)
    if any(row["status"] == "conflict" for row in final["rows"]):
        fail("unresolved_conflicts", "Resolve all inspector/agent conflicts with a note before publishing", 409)
    final_factors = {row["factor"]: {**inspection["factors"].get(row["factor"], {"source": "observed"}), "score": row["finalScore"]} for row in final["rows"]}
    updates = {**derived(final_factors), "status": "published", "publishedAt": now(), "inspectorApproved": True,
               "questionsForSeller": inspection["questionsForSeller"] if inspection["questionsForSeller"] is not None else seller_questions(final_factors)}
    updates.update({"overallScore": final["overallScore"], "coverage": final["coverage"], "missingFactors": final["missingFactors"],
        "reconciliation": final["rows"], "confidenceBand": final["confidenceBand"], "agentEvidenceUnavailableAcknowledged": agent_unavailable_ack})
    if agent_unavailable_ack:
        updates["confidenceBand"]["level"] = "low"
        updates["confidenceBand"]["agentUnavailable"] = True
    result = await versioned_update(db, inspection, updates, user)
    await reconcile_publish(db, result)
    return result
