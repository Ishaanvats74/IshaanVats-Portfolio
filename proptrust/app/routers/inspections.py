from typing import Annotated
import asyncio

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import AwareDatetime
from pymongo.errors import DuplicateKeyError

from app.ai.gemini_client import generate_structured
from app.ai.prompts import draft_prompt, grounded_prompt
from app.ai.schemas import InspectionDraft
from app.auth import optional_user, require_role
from app.config import PROMPT_VERSION, get_settings
from app.db import get_db, new_id, now, public
from app.errors import fail
from app.rate_limiter import limiter
from app.models.api import FactorKey, FinalInput, InspectionCreate, InspectionEdit, InspectionOut, MediaOut, PublishInput
from app.services.inspections import derived, owned_inspection, publish, reconcile_publish, validate_media, versioned_update
from app.services.locks import property_locks, request_locks
from app.services.storage import store_image

router = APIRouter(tags=["Inspections"])


@router.post("/inspections", response_model=InspectionOut, status_code=201)
async def create(body: InspectionCreate, user=Depends(require_role("inspector")), db=Depends(get_db)):
    async with request_locks[body.requestId]:
        req = await db.inspection_requests.find_one({"_id": body.requestId})
        if not req:
            fail("not_found", "Request not found", 404)
        if user["role"] != "admin" and req["assignedInspectorId"] != user["_id"]:
            fail("forbidden", "This request is assigned to another inspector", 403)
        if req["status"] != "assigned":
            fail("invalid_state", "Request must be assigned", 409)
        existing = await db.inspections.find_one({"requestId": body.requestId})
        if existing:
            return public(existing)
        doc = {"_id": new_id(), "propertyId": req["propertyId"], "requestId": body.requestId,
            "inspectorId": req["assignedInspectorId"], "visitedAt": None, "timeOfDay": None, "season": None,
            "factors": {}, **derived({}), "questionsForSeller": None, "aiDraft": None,
            "aiDraftReviewed": False, "confirmedObservationIds": [], "inspectorApproved": False,
            "finalSummary": "", "finalSummaryProvenance": "observed", "status": "draft", "publishedAt": None, "version": 1, "revisions": [],
            "lastEditedAt": now(), "isSample": False, "provenance": "observed"}
        doc["researchRunId"] = req.get("researchRunId")
        prop = await db.properties.find_one({"_id": req["propertyId"]})
        doc["propertyContext"] = {key: prop[key] for key in ("title", "address", "city", "locality")}
        doc["scoresSubmitted"] = False
        try:
            await db.inspections.insert_one(doc)
        except DuplicateKeyError:
            doc = await db.inspections.find_one({"requestId": body.requestId})
        return public(doc)


@router.get("/inspections/{inspection_id}", response_model=InspectionOut)
async def get_inspection(inspection_id: str, user=Depends(optional_user), db=Depends(get_db)):
    inspection = await db.inspections.find_one({"_id": inspection_id})
    if not inspection:
        fail("not_found", "Inspection not found", 404)
    if inspection["status"] != "published":
        if not user or (user["role"] != "admin" and inspection["inspectorId"] != user["_id"]):
            fail("not_found", "Inspection not found", 404)
    prop = await db.properties.find_one({"_id": inspection["propertyId"]})
    inspection["propertyContext"] = {key: prop[key] for key in ("title", "address", "city", "locality")} if prop else None
    return public(inspection)


@router.put("/inspections/{inspection_id}", response_model=InspectionOut)
async def edit(inspection_id: str, body: InspectionEdit, user=Depends(require_role("inspector")), db=Depends(get_db)):
    old = await owned_inspection(db, inspection_id, user)
    async with request_locks[old["requestId"]]:
        old = await owned_inspection(db, inspection_id, user)
        if old["version"] != body.version:
            fail("version_conflict", "Reload the inspection before editing", 409)
        updates = body.model_dump(mode="json", exclude_unset=True, exclude={"version", "inspectorApproved"})
        # Keep datetime values as BSON dates, not JSON strings.
        if body.visitedAt is not None:
            updates["visitedAt"] = body.visitedAt
        if "factors" in updates:
            await validate_media(db, inspection_id, updates["factors"])
            updates.update(derived(updates["factors"]))
        if old["status"] == "published":
            if not body.inspectorApproved or not body.finalSummary:
                fail("approval_required", "Published corrections require inspectorApproved=true and a reviewed finalSummary", 422)
            factors = updates.get("factors", old["factors"])
            if len([f for f in factors.values() if f.get("score") is not None]) < get_settings().min_factors_scored:
                fail("insufficient_factors", "Published corrections must retain minimum coverage", 422)
            updates.update({"inspectorApproved": True, "aiDraft": None, "aiDraftReviewed": False, "confirmedObservationIds": [], "finalSummaryProvenance": "observed"})
            if "questionsForSeller" not in updates:
                from app.services.questions import seller_questions
                updates["questionsForSeller"] = seller_questions(factors)
            from app.research.reconciliation import compute_reconciliation, report_confidence
            staged = {**old, **updates}
            rows = await compute_reconciliation(db, staged, persist=False)
            if any(row["status"] == "conflict" for row in rows):
                fail("unresolved_conflicts", "This correction creates a source conflict. Start a new inspection to resolve it before publication.", 409)
            final_factors = {row["factor"]: {**factors.get(row["factor"], {"source": "observed"}), "score": row["finalScore"]} for row in rows}
            updates.update({**derived(final_factors), "reconciliation": rows, "confidenceBand": report_confidence(rows)})
            if body.questionsForSeller is None:
                updates["questionsForSeller"] = seller_questions(final_factors)
        elif any(k in updates for k in ("factors", "visitedAt", "timeOfDay", "season")):
            updates.update({"aiDraft": None, "aiDraftReviewed": False, "confirmedObservationIds": [],
                            "inspectorApproved": False, "finalSummary": "", "finalSummaryProvenance": "observed", "questionsForSeller": None})
        updated = await versioned_update(db, old, updates, user)
        if "factors" in updates and old["status"] == "draft":
            from app.research.reconciliation import compute_reconciliation, final_report
            submitted = any(f.get("score") is not None for f in updated["factors"].values())
            await db.inspections.update_one({"_id": inspection_id}, {"$set": {"scoresSubmitted": submitted}})
            updated["scoresSubmitted"] = submitted
            rows = await compute_reconciliation(db, updated)
            report = await final_report(db, updated)
            updated.update({"reconciliation": rows, "confidenceBand": report["confidenceBand"]})
            await db.inspections.update_one({"_id": inspection_id}, {"$set": {"reconciliation": rows, "confidenceBand": report["confidenceBand"]}})
        if updated["status"] == "published":
            async with property_locks[old["propertyId"]]:
                await reconcile_publish(db, updated)
        return public(updated)


@router.post("/inspections/{inspection_id}/ai-draft", response_model=InspectionOut)
@limiter.limit(lambda: get_settings().ai_rate_limit)
async def ai_draft(inspection_id: str, request: Request, user=Depends(require_role("inspector")), db=Depends(get_db)):
    old = await owned_inspection(db, inspection_id, user)
    if old["status"] != "draft":
        fail("invalid_state", "AI drafting is available only for drafts", 409)
    from app.services.reviews import resident_aggregates
    evidence = [public(e) async for e in db.evidence_items.find({"propertyId": old["propertyId"], "status": "verified"}).limit(40)]
    residents = await resident_aggregates(db, old["propertyId"])
    refs = {f"inspector:{key}" for key in old["factors"]} | {e["id"] for e in evidence}
    refs |= {f"resident:{key}" for key, value in residents["factors"].items() if value["count"]}
    images = []
    media_refs = []
    root = get_settings().upload_dir.resolve()
    async for media_doc in db.media.find({"inspectionId": inspection_id}).limit(4):
        path = (root / media_doc["path"]).resolve()
        if path.parent == root and path.is_file():
            images.append((await asyncio.to_thread(path.read_bytes), media_doc["contentType"]))
            refs.add(media_doc["_id"])
            media_refs.append({"id": media_doc["_id"], "factorKey": media_doc["factorKey"]})
    prompt = grounded_prompt("Write a draft only. Each observation must cite sourceRefs from allowedRefs. summarySourceRefs must cite the summary. Photo claims use basis photo and the corresponding media ID; they need inspector confirmation. Never invent observations or change scores.",
        {"inspection": public(old), "verifiedEvidence": evidence, "residentAggregates": residents,
         "reconciliation": old.get("reconciliation", []), "allowedRefs": sorted(refs), "photosInOrder": media_refs})
    output = await generate_structured(prompt, InspectionDraft, context=old, image_inputs=images)
    output.observations = [o for o in output.observations if o.sourceRefs and set(o.sourceRefs) <= refs and
        (o.basis != "photo" or bool(set(o.sourceRefs) & {m["id"] for m in media_refs}))]
    if not output.summarySourceRefs or not set(output.summarySourceRefs) <= refs:
        output.summary = "AI summary citations could not be validated. Enter a manual summary using the recorded evidence."
        output.summarySourceRefs = []
    content = output.model_dump(mode="json")
    for index, observation in enumerate(content["observations"]):
        observation.update({"id": f"{old['version']}-{index}", "provenance": "ai_generated",
                            "label": "AI-observed, needs inspector confirmation" if observation["basis"] == "photo" else "AI-generated, needs inspector confirmation"})
    content.update({"model": "mock" if get_settings().gemini_mock else get_settings().gemini_model,
                    "promptVersion": PROMPT_VERSION, "generatedAt": now(), "provenance": "ai_generated", "status": "draft"})
    async with request_locks[old["requestId"]]:
        return public(await versioned_update(db, old, {"aiDraft": content, "aiDraftReviewed": False,
            "confirmedObservationIds": [], "finalSummary": "", "finalSummaryProvenance": "observed", "inspectorApproved": False}, user))


@router.put("/inspections/{inspection_id}/final", response_model=InspectionOut)
async def finalize(inspection_id: str, body: FinalInput, user=Depends(require_role("inspector")), db=Depends(get_db)):
    old = await owned_inspection(db, inspection_id, user)
    async with request_locks[old["requestId"]]:
        old = await owned_inspection(db, inspection_id, user)
        if old["status"] != "draft":
            fail("invalid_state", "Use a reviewed versioned correction for a published report", 409)
        if old["version"] != body.version:
            fail("version_conflict", "Reload the inspection before saving", 409)
        ids = {o["id"] for o in old["aiDraft"]["observations"]} if old["aiDraft"] else set()
        if not set(body.confirmedObservationIds) <= ids:
            fail("invalid_observation", "An observation ID does not belong to this draft", 422)
        if old["aiDraft"] and not body.aiDraftReviewed:
            fail("ai_review_required", "Confirm that the AI draft was reviewed; omitted observation IDs are removed", 422)
        updates = body.model_dump(exclude={"version"})
        # Conservatively retain AI provenance when the final text follows an AI draft.
        updates["finalSummaryProvenance"] = "ai_generated" if old["aiDraft"] else "observed"
        if old["aiDraft"]:
            updates["aiDraft"] = {**old["aiDraft"], "observations": [o for o in old["aiDraft"]["observations"] if o["id"] in body.confirmedObservationIds]}
        return public(await versioned_update(db, old, updates, user))


@router.post("/inspections/{inspection_id}/publish", response_model=InspectionOut)
async def publish_inspection(inspection_id: str, body: PublishInput, background: BackgroundTasks, user=Depends(require_role("inspector")), db=Depends(get_db)):
    old = await owned_inspection(db, inspection_id, user)
    async with request_locks[old["requestId"]]:
        async with property_locks[old["propertyId"]]:
            old = await owned_inspection(db, inspection_id, user)
            result = await publish(db, old, user, body.inspectorApproved, body.agentEvidenceUnavailableAcknowledged)
            from app.services.qc import after_publish
            background.add_task(after_publish, db, inspection_id)
            return public(result)


@router.post("/inspections/{inspection_id}/media", response_model=MediaOut, status_code=201)
async def upload(inspection_id: str, factorKey: Annotated[FactorKey, Form()], takenAt: Annotated[AwareDatetime, Form()],
                 file: Annotated[UploadFile, File()], user=Depends(require_role("inspector")), db=Depends(get_db)):
    old = await owned_inspection(db, inspection_id, user)
    if old["status"] != "draft":
        fail("invalid_state", "Evidence uploads require a draft inspection", 409)
    data = await file.read(get_settings().max_upload_bytes + 1)
    await file.close()
    if len(data) > get_settings().max_upload_bytes:
        fail("upload_too_large", "Image exceeds MAX_UPLOAD_BYTES", 413)
    media_id = new_id()
    filename, sha, content_type = await store_image(media_id, data)
    doc = {"_id": media_id, "inspectionId": inspection_id, "factorKey": factorKey.value, "path": filename,
           "sha256": sha, "takenAt": takenAt, "contentType": content_type, "geotag": None,
           "isSample": False, "provenance": "observed"}
    async with request_locks[old["requestId"]]:
        latest = await owned_inspection(db, inspection_id, user)
        if latest["version"] != old["version"] or latest["status"] != "draft":
            (get_settings().upload_dir / filename).unlink(missing_ok=True)
            fail("version_conflict", "Inspection changed during upload; retry", 409)
        await db.media.insert_one(doc)
        # Explicit factor attachment through PUT makes the evidence link reviewable.
    return public(doc)


@router.get("/media/{media_id}", response_class=FileResponse, responses={200: {"content": {"image/png": {}, "image/jpeg": {}, "image/webp": {}}}})
async def media(media_id: str, user=Depends(optional_user), db=Depends(get_db)):
    doc = await db.media.find_one({"_id": media_id})
    if not doc:
        fail("not_found", "Media not found", 404)
    inspection = await db.inspections.find_one({"_id": doc["inspectionId"]})
    if not inspection or (inspection["status"] != "published" and
            (not user or (user["role"] != "admin" and user["_id"] != inspection["inspectorId"]))):
        fail("not_found", "Media not found", 404)
    root = get_settings().upload_dir.resolve()
    path = (root / doc["path"]).resolve()
    if path.parent != root or not path.is_file():
        fail("not_found", "Media file unavailable", 404)
    return FileResponse(path, media_type=doc["contentType"], headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})
