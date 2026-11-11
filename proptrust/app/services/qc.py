import hashlib
import logging
from fastapi import HTTPException
from app.ai.gemini_client import generate_structured
from app.ai.prompts import grounded_prompt
from app.ai.schemas import QCResult
from app.db import now, public
from app.services.qc_rules import rule_flags
from app.services.summaries import regenerate_summary


async def run_qc(db, inspection):
    reviews = [r async for r in db.reviews.find({"propertyId": inspection["propertyId"], "status": "published"})]
    duplicates = []
    async for media in db.media.find({"inspectionId": inspection["_id"]}):
        async for other in db.media.find({"sha256": media["sha256"], "inspectionId": {"$ne": inspection["_id"]}}):
            parent = await db.inspections.find_one({"_id": other["inspectionId"]})
            if parent and parent["propertyId"] != inspection["propertyId"]:
                duplicates.append(media["_id"])
    flags = [(flag, "rule") for flag in rule_flags(inspection, reviews, duplicates)]
    evidence = [public(e) async for e in db.evidence_items.find({"propertyId": inspection["propertyId"], "status": "verified"})]
    valid_evidence = {e["id"] for e in evidence}
    for row in inspection.get("reconciliation", []):
        if any(ref not in valid_evidence for ref in row.get("evidenceIds", [])):
            flags.append(({"type": "missing_or_rejected_evidence", "severity": "high", "description": f"Published {row['factor']} references missing or rejected evidence.", "evidenceRefs": row["evidenceIds"]}, "rule"))
    from app.config import get_settings
    settings = get_settings()
    prior = [r async for r in db.inspections.find({"inspectorId": inspection["inspectorId"], "status": "published"}).sort("publishedAt", -1).limit(settings.persistent_gap_inspections)]
    for key in inspection["factors"]:
        gaps = [row["gap"] for report in prior for row in report.get("reconciliation", []) if row["factor"] == key and row["gap"] is not None]
        if len(gaps) >= settings.persistent_gap_inspections and sum(gaps)/len(gaps) > settings.persistent_gap_threshold:
            flags.append(({"type": "persistent_inspector_agent_divergence", "severity": "high", "description": f"{key}: average inspector/agent gap {sum(gaps)/len(gaps):.2f} across {len(gaps)} inspections.", "evidenceRefs": [r["_id"] for r in prior]}, "rule"))
    valid_refs = {r["_id"] for r in reviews} | set(inspection["factors"]) | {inspection["_id"]} | valid_evidence
    try:
        output = await generate_structured(grounded_prompt("Identify contradictions only. Each flag needs evidenceRefs drawn from supplied IDs or factor keys. Never edit scores.",
            {"inspection": public(inspection), "verifiedAgentEvidence": evidence, "reviews": [{"id": r["_id"], "factorRatings": r["factorRatings"], "text": r["text"]} for r in reviews]}), QCResult, context={})
    except HTTPException:
        output = QCResult(flags=[])
        flags.append(({"type": "ai_check_unavailable", "severity": "low", "description": "AI contradiction check was unavailable. Rule checks completed; an administrator can retry QC or review evidence manually.", "evidenceRefs": [inspection["_id"]]}, "rule"))
    flags += [(f.model_dump(), "ai") for f in output.flags if f.evidenceRefs and set(f.evidenceRefs) <= valid_refs]
    result = []
    for flag, source in flags:
        fid = hashlib.sha256(f"{inspection['_id']}:{source}:{flag['type']}:{flag['description']}".encode()).hexdigest()
        doc = {"_id": fid, **flag, "inspectionId": inspection["_id"], "propertyId": inspection["propertyId"], "source": source,
               "provenance": "ai_generated" if source == "ai" else "observed", "status": "open", "resolutionNote": "", "createdAt": now(), "isSample": inspection["isSample"]}
        await db.qc_flags.update_one({"_id": fid}, {"$setOnInsert": doc}, upsert=True)
        result.append(public(await db.qc_flags.find_one({"_id": fid})))
    return result


async def after_publish(db, inspection_id):
    inspection = await db.inspections.find_one({"_id": inspection_id})
    for name, task in (("qc", lambda: run_qc(db, inspection)), ("summary", lambda: regenerate_summary(db, inspection["propertyId"]))):
        try:
            await task()
        except Exception as exc:
            logging.getLogger(__name__).warning("publish_background task=%s error_type=%s", name, type(exc).__name__)
