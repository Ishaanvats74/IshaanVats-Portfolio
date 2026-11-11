import re

from fastapi import APIRouter, Depends, Query

from app.auth import current_user, optional_user
from app.db import get_db, new_id, now, public
from app.errors import fail
from app.models.api import InspectionOut, Page, PropertyCreate, PropertyDetail, PropertyOut
from app.services.scoring import score_report

router = APIRouter(prefix="/properties", tags=["Properties"])


def visibility(user):
    if user and user["role"] == "admin":
        return {}
    return {"$or": [{"status": "verified"}, {"createdBy": user["_id"]}]} if user else {"status": "verified"}


async def visible_property(db, property_id, user):
    prop = await db.properties.find_one({"_id": property_id, **visibility(user)})
    if not prop:
        fail("not_found", "Property not found", 404)
    return prop


async def detail(db, prop):
    latest = await db.inspections.find_one({"propertyId": prop["_id"], "status": "published"}, sort=[("publishedAt", -1), ("_id", 1)])
    # Read authoritative published data even if a publish-side aggregate update was interrupted.
    if latest:
        prop = {**prop, "latestInspectionId": latest["_id"], "overallScore": latest["overallScore"], "bestForTags": latest["bestForTags"]}
    from app.services.reviews import resident_aggregates
    summary = await db.review_summaries.find_one({"propertyId": prop["_id"]})
    views = {}
    for row in (latest or {}).get("reconciliation", []):
        evidence = [public(item) async for item in db.evidence_items.find({"_id": {"$in": row.get("evidenceIds", [])}, "status": "verified"})]
        views[row["factor"]] = {"inspectorView": {"score": row["inspectorScore"], "provenance": "observed"},
            "agentView": {"score": row["agentScore"], "confidence": row["agentConfidence"], "provenance": "web_researched",
                "evidence": [{k: e.get(k) for k in ("id", "claim", "sourceUrl", "retrievedAt", "publishedAt", "criticNote", "isSample")} for e in evidence]},
            "finalScore": row["finalScore"], "agreementStatus": row["status"], "resolutionNote": row["resolutionNote"], "residentAvg": row["residentAvg"]}
    confidence = (latest or {}).get("confidenceBand")
    return {"property": public(prop), "latestInspection": public(latest), "factorViews": views,
            "confidenceBand": confidence, "coverageBreakdown": (confidence or {}).get("coverage", {}),
            "inspectorScore": score_report(latest["factors"])["overallScore"] if latest else None,
            "residentRatings": await resident_aggregates(db, prop["_id"]),
            "reviewSummary": public(summary) if summary else {"provenance": "ai_generated", "insufficientData": True, "content": None},
            "questionsForSeller": (latest["questionsForSeller"] or []) if latest else []}


@router.get("", response_model=Page[PropertyOut])
async def properties(city: str | None = Query(None, max_length=100), locality: str | None = Query(None, max_length=100),
                     q: str | None = Query(None, max_length=100), sort: str = "title", page: int = Query(1, ge=1),
                     pageSize: int = Query(20, ge=1, le=100), search: str | None = Query(None, max_length=100), user=Depends(optional_user), db=Depends(get_db)):
    q = search or q
    query = visibility(user)
    for key, value in (("city", city), ("locality", locality)):
        if value:
            query[key] = {"$regex": f"^{re.escape(value)}$", "$options": "i"}
    if q:
        query = {"$and": [query, {"$or": [{k: {"$regex": re.escape(q), "$options": "i"}} for k in ("title", "address", "locality")]}]}
    sorts = {"title": ("title", 1), "score": ("overallScore", -1), "newest": ("createdAt", -1)}
    if sort not in sorts:
        fail("invalid_sort", "sort must be title, score or newest", 422)
    items = [PropertyOut.model_validate(public(p)).model_dump() async for p in db.properties.find(query).sort([sorts[sort], ("_id", 1)]).skip((page-1)*pageSize).limit(pageSize)]
    return {"items": items, "page": page, "pageSize": pageSize, "total": await db.properties.count_documents(query)}


@router.get("/compare", response_model=list[PropertyDetail])
async def compare(ids: str = Query(max_length=1000), user=Depends(optional_user), db=Depends(get_db)):
    property_ids = list(dict.fromkeys(ids.split(",")))
    if not 2 <= len(property_ids) <= 10:
        fail("invalid_comparison", "Provide 2 to 10 distinct property IDs", 422)
    return [await detail(db, await visible_property(db, pid, user)) for pid in property_ids]


@router.post("", response_model=PropertyOut, status_code=201)
async def create(body: PropertyCreate, user=Depends(current_user), db=Depends(get_db)):
    prop = {"_id": new_id(), **body.model_dump(), "status": "unverified", "createdBy": user["_id"],
            "isSample": False, "nearby": {"fetchedAt": None, "items": []}, "latestInspectionId": None,
            "overallScore": None, "bestForTags": [], "reviewCount": 0, "createdAt": now(), "provenance": "observed"}
    await db.properties.insert_one(prop)
    return public(prop)


@router.get("/{property_id}", response_model=PropertyDetail)
async def get_property(property_id: str, user=Depends(optional_user), db=Depends(get_db)):
    return await detail(db, await visible_property(db, property_id, user))


@router.get("/{property_id}/history", response_model=Page[InspectionOut])
async def history(property_id: str, page: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100),
                  user=Depends(optional_user), db=Depends(get_db)):
    await visible_property(db, property_id, user)
    query = {"propertyId": property_id, "status": "published"}
    return {"items": [InspectionOut.model_validate(public(i)).model_dump() async for i in db.inspections.find(query).sort([("visitedAt", 1), ("_id", 1)]).skip((page-1)*pageSize).limit(pageSize)],
            "page": page, "pageSize": pageSize, "total": await db.inspections.count_documents(query)}
