from fastapi import APIRouter, BackgroundTasks, Depends, Query
from pymongo import ReturnDocument

from app.auth import require_role
from app.db import get_db, new_id, now, public
from app.errors import fail
from app.models.api import Assignment, Page, RequestCreate, RequestOut
from app.routers.properties import visible_property
from app.services.locks import request_locks
from app.services.notifications import notify_assignment

router = APIRouter(tags=["Inspection requests"])


async def request_view(db, doc):
    prop = await db.properties.find_one({"_id": doc["propertyId"]})
    return {**public(doc), "propertyTitle": prop["title"] if prop else None, "propertyAddress": prop["address"] if prop else None}


@router.post("/properties/{property_id}/inspection-requests", response_model=RequestOut, status_code=201)
async def create_request(property_id: str, body: RequestCreate, user=Depends(require_role("buyer")), db=Depends(get_db)):
    await visible_property(db, property_id, user)
    doc = {"_id": new_id(), "propertyId": property_id, "requestedBy": user["_id"], "status": "pending",
           "assignedInspectorId": None, "targetDate": body.targetDate, "createdAt": now(), "isSample": False}
    await db.inspection_requests.insert_one(doc)
    return public(doc)


@router.get("/inspection-requests", response_model=Page[RequestOut])
async def list_requests(page: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100),
                        user=Depends(require_role("buyer")), db=Depends(get_db)):
    query = {} if user["role"] == "admin" else {"requestedBy": user["_id"]}
    return {"items": [await request_view(db, r) async for r in db.inspection_requests.find(query).sort([("createdAt", -1), ("_id", 1)]).skip((page-1)*pageSize).limit(pageSize)],
            "page": page, "pageSize": pageSize, "total": await db.inspection_requests.count_documents(query)}


@router.post("/inspection-requests/{request_id}/assign", response_model=RequestOut)
async def assign(request_id: str, body: Assignment, background: BackgroundTasks, user=Depends(require_role("admin")), db=Depends(get_db)):
    inspector = await db.users.find_one({"_id": body.inspectorId, "role": "inspector"})
    if not inspector:
        fail("invalid_inspector", "Choose an existing inspector", 422)
    async with request_locks[request_id]:
        req = await db.inspection_requests.find_one({"_id": request_id})
        if not req:
            fail("not_found", "Request not found", 404)
        if req["status"] == "assigned" and req["assignedInspectorId"] == body.inspectorId:
            await notify_assignment(db, req)
            return public(req)
        if req["status"] != "pending":
            fail("invalid_state", "Only pending requests can be assigned", 409)
        req = await db.inspection_requests.find_one_and_update({"_id": request_id, "status": "pending"},
            {"$set": {"status": "assigned", "assignedInspectorId": body.inspectorId, "targetDate": body.targetDate}}, return_document=ReturnDocument.AFTER)
        if not req:
            fail("state_conflict", "Request changed; reload", 409)
        await notify_assignment(db, req)
        from app.research.service import create_run, run_research
        req["researchRunId"] = await create_run(db, req)
        background.add_task(run_research, db, req["researchRunId"])
        return public(req)


@router.post("/inspection-requests/{request_id}/cancel", response_model=RequestOut)
async def cancel(request_id: str, user=Depends(require_role("buyer")), db=Depends(get_db)):
    async with request_locks[request_id]:
        req = await db.inspection_requests.find_one({"_id": request_id})
        if not req:
            fail("not_found", "Request not found", 404)
        if user["role"] != "admin" and req["requestedBy"] != user["_id"]:
            fail("forbidden", "Only the requester or admin can cancel", 403)
        if req["status"] not in ("pending", "assigned"):
            fail("invalid_state", "Only pending or assigned requests can be cancelled", 409)
        req = await db.inspection_requests.find_one_and_update({"_id": request_id, "status": {"$in": ["pending", "assigned"]}},
            {"$set": {"status": "cancelled"}}, return_document=ReturnDocument.AFTER)
        if not req:
            fail("state_conflict", "Request changed; reload", 409)
        return public(req)


@router.get("/inspector/assignments", response_model=Page[RequestOut])
async def assignments(page: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100),
                      user=Depends(require_role("inspector")), db=Depends(get_db)):
    query = {"status": "assigned"}
    if user["role"] != "admin":
        query["assignedInspectorId"] = user["_id"]
    return {"items": [await request_view(db, r) async for r in db.inspection_requests.find(query).sort([("targetDate", 1), ("_id", 1)]).skip((page-1)*pageSize).limit(pageSize)],
            "page": page, "pageSize": pageSize, "total": await db.inspection_requests.count_documents(query)}
