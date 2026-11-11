import secrets
from collections import defaultdict
import asyncio
from datetime import timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request
from pymongo.errors import DuplicateKeyError

from app.auth import current_user, optional_user, require_role
from app.config import FACTORS, get_settings
from app.db import get_db, new_id, now, public
from app.errors import fail
from app.models.api import Page
from app.models.community import ResidentLinkInput, ReviewInput, ResidentFormOut, ReviewSubmissionOut, ReviewOut, ResidentAggregatesOut
from app.rate_limiter import limiter
from app.routers.properties import visible_property
from app.services.inspections import owned_inspection
from app.services.reviews import device_hash, privacy_flags, refresh_review_count, resident_aggregates, review_public
from app.services.summaries import regenerate_summary, safe_regenerate_summary

router = APIRouter(tags=["Residents and community"])
review_locks = defaultdict(asyncio.Lock)


async def active_link(db, token):
    link = await db.resident_links.find_one({"token": token})
    if not link:
        fail("not_found", "Resident link not found", 404)
    if link["status"] != "open":
        fail("link_closed", "This resident link is closed", 410)
    if link["expiresAt"] <= now():
        fail("link_expired", "This resident link has expired", 410)
    if link.get("responseCount", 0) >= link["maxResponses"]:
        fail("link_full", "This resident link has reached its response limit", 409)
    return link


@router.post("/inspections/{inspection_id}/resident-link", status_code=201)
async def create_link(inspection_id: str, body: ResidentLinkInput, user=Depends(require_role("inspector")), db=Depends(get_db)):
    inspection = await owned_inspection(db, inspection_id, user)
    link = {"_id": new_id(), "propertyId": inspection["propertyId"], "inspectionId": inspection_id,
            "token": secrets.token_urlsafe(32), "expiresAt": now()+timedelta(days=body.expiresInDays),
            "maxResponses": body.maxResponses, "responseCount": 0, "status": "open", "isSample": False}
    await db.resident_links.insert_one(link)
    return {**public(link), "url": f"/resident/{link['token']}"}


@router.get("/resident/{token}", response_model=ResidentFormOut)
async def resident_form(token: str, db=Depends(get_db)):
    link = await active_link(db, token)
    prop = await db.properties.find_one({"_id": link["propertyId"]})
    return {"propertyId": prop["_id"], "title": prop["title"], "factors": list(FACTORS), "ratingMin": 1, "ratingMax": 5,
            "expiresAt": link["expiresAt"], "provenance": "resident_reported", "privacyNote": "Do not include phone numbers, emails or personal names."}


@router.post("/resident/{token}/reviews", status_code=201, response_model=ReviewSubmissionOut)
@limiter.limit(lambda: get_settings().resident_rate_limit)
async def submit_review(token: str, body: ReviewInput, request: Request, background: BackgroundTasks, db=Depends(get_db)):
    async with review_locks[token]:
        link = await active_link(db, token)
        hashed = device_hash(request)
        if await db.reviews.find_one({"linkId": link["_id"], "deviceHash": hashed}):
            fail("duplicate_device", "One review per device is allowed for this link", 409)
        flags = privacy_flags(body.text)
        doc = {"_id": new_id(), "propertyId": link["propertyId"], "linkId": link["_id"], **body.model_dump(mode="json"),
            "status": "pending" if flags else "published", "flags": flags, "deviceHash": hashed, "createdAt": now(),
            "isSample": False, "provenance": "resident_reported"}
        try:
            await db.reviews.insert_one(doc)
        except DuplicateKeyError:
            fail("duplicate_device", "One review per device is allowed for this link", 409)
        await db.resident_links.update_one({"_id": link["_id"]}, {"$inc": {"responseCount": 1}})
        count = await refresh_review_count(db, link["propertyId"])
        if count >= get_settings().min_reviews_for_summary and count % get_settings().review_summary_batch == 0:
            background.add_task(safe_regenerate_summary, db, link["propertyId"])
        return {"id": doc["_id"], "status": doc["status"], "flags": flags, "provenance": "resident_reported",
                "message": "Held for privacy moderation" if flags else "Thank you for sharing your experience"}


@router.get("/properties/{property_id}/reviews", response_model=Page[ReviewOut])
async def reviews(property_id: str, page: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100),
                  moderation: bool = False, user=Depends(optional_user), db=Depends(get_db)):
    if moderation:
        if not user or user["role"] not in ("inspector", "admin"):
            fail("forbidden", "Moderation requires an inspector or admin", 403)
        if user["role"] != "admin" and not await db.inspections.find_one({"propertyId": property_id, "inspectorId": user["_id"]}):
            fail("forbidden", "This property is assigned to another inspector", 403)
    else:
        await visible_property(db, property_id, user)
    query = {"propertyId": property_id}
    if not moderation:
        query["status"] = "published"
    return {"items": [review_public(r) async for r in db.reviews.find(query).sort([("createdAt", -1), ("_id", 1)]).skip((page-1)*pageSize).limit(pageSize)],
            "total": await db.reviews.count_documents(query), "page": page, "pageSize": pageSize}


@router.get("/inspections/{inspection_id}/resident-aggregates", response_model=ResidentAggregatesOut)
async def aggregates(inspection_id: str, user=Depends(require_role("inspector")), db=Depends(get_db)):
    inspection = await owned_inspection(db, inspection_id, user)
    return await resident_aggregates(db, inspection["propertyId"])


@router.post("/reviews/{review_id}/hide")
async def hide_review(review_id: str, user=Depends(require_role("inspector")), db=Depends(get_db)):
    review = await db.reviews.find_one({"_id": review_id})
    if not review:
        fail("not_found", "Review not found", 404)
    if user["role"] != "admin" and not await db.inspections.find_one({"propertyId": review["propertyId"], "inspectorId": user["_id"]}):
        fail("forbidden", "This property is assigned to another inspector", 403)
    await db.reviews.update_one({"_id": review_id}, {"$set": {"status": "hidden"}})
    await refresh_review_count(db, review["propertyId"])
    # Invalidate cached themes immediately, even if live AI regeneration fails.
    await db.review_summaries.update_one({"propertyId": review["propertyId"]}, {"$set": {"insufficientData": True, "content": None,
        "basedOnReviewIds": [], "message": "Summary refreshing after moderation"}})
    await safe_regenerate_summary(db, review["propertyId"])
    return {"id": review_id, "status": "hidden"}


@router.post("/properties/{property_id}/review-summary/regenerate")
@limiter.limit(lambda: get_settings().ai_rate_limit)
async def summary(property_id: str, request: Request, user=Depends(require_role("admin")), db=Depends(get_db)):
    await visible_property(db, property_id, user)
    return await regenerate_summary(db, property_id)


@router.post("/properties/{property_id}/follow")
async def follow(property_id: str, user=Depends(require_role("buyer")), db=Depends(get_db)):
    await visible_property(db, property_id, user)
    await db.follows.update_one({"userId": user["_id"], "propertyId": property_id},
        {"$setOnInsert": {"_id": new_id(), "isSample": False}}, upsert=True)
    return {"following": True}


@router.delete("/properties/{property_id}/follow")
async def unfollow(property_id: str, user=Depends(require_role("buyer")), db=Depends(get_db)):
    await db.follows.delete_one({"userId": user["_id"], "propertyId": property_id})
    return {"following": False}


@router.get("/follows")
async def follows(user=Depends(require_role("buyer")), db=Depends(get_db)):
    return {"propertyIds": [f["propertyId"] async for f in db.follows.find({"userId": user["_id"]}).limit(200)]}


@router.get("/notifications", response_model=Page[dict])
async def notifications(page: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100), user=Depends(current_user), db=Depends(get_db)):
    query = {"userId": user["_id"]}
    return {"items": [public(n) async for n in db.notifications.find(query).sort([("createdAt", -1), ("_id", 1)]).skip((page-1)*pageSize).limit(pageSize)],
            "page": page, "pageSize": pageSize, "total": await db.notifications.count_documents(query)}


@router.post("/notifications/{notification_id}/read")
async def read_notification(notification_id: str, user=Depends(current_user), db=Depends(get_db)):
    result = await db.notifications.update_one({"_id": notification_id, "userId": user["_id"]}, {"$set": {"read": True}})
    if not result.matched_count:
        fail("not_found", "Notification not found", 404)
    return {"id": notification_id, "read": True}
