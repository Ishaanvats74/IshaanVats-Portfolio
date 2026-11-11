from fastapi import APIRouter, Depends, Query, Request

from app.ai.assistant import chat
from app.ai.gemini_client import generate_structured
from app.ai.prompts import grounded_prompt
from app.ai.schemas import Explanation
from app.ai.tools import published_report
from app.auth import require_role
from app.config import get_settings
from app.db import get_db, now, public
from app.errors import fail
from app.models.api import Page
from app.models.community import AssistantOut, ChatInput, QCResolution, RankInput, RankOut
from app.rate_limiter import limiter
from app.routers.properties import visible_property
from app.services.nearby import fetch_nearby
from app.services.qc import run_qc
from app.services.ranking import rank_reports

router = APIRouter(tags=["Ranking, assistant and QC"])


@router.post("/rank", response_model=RankOut)
@limiter.limit(lambda: get_settings().ai_rate_limit)
async def rank(body: RankInput, request: Request, user=Depends(require_role("buyer")), db=Depends(get_db)):
    reports = [(await published_report(db, pid))[0] for pid in dict.fromkeys(body.propertyIds)]
    ranking = rank_reports(reports, body.model_dump(mode="json")["priorities"])
    explanation = None
    if body.explain:
        output = await generate_structured(grounded_prompt("Explain this computed order and trade-offs only. Do not change the order or numbers.", ranking), Explanation, context={})
        explanation = {"text": output.text, "provenance": "ai_generated"}
    return {"ranking": ranking, "explanation": explanation}


@router.post("/assistant/chat", response_model=AssistantOut)
@limiter.limit(lambda: get_settings().ai_rate_limit)
async def assistant(body: ChatInput, request: Request, user=Depends(require_role("buyer")), db=Depends(get_db)):
    return await chat(db, body)


@router.post("/properties/{property_id}/nearby/refresh")
async def nearby(property_id: str, user=Depends(require_role("admin")), db=Depends(get_db)):
    return await fetch_nearby(db, await visible_property(db, property_id, user))


@router.post("/admin/inspections/{inspection_id}/qc-run")
@limiter.limit(lambda: get_settings().ai_rate_limit)
async def qc(inspection_id: str, request: Request, user=Depends(require_role("admin")), db=Depends(get_db)):
    inspection = await db.inspections.find_one({"_id": inspection_id})
    if not inspection:
        fail("not_found", "Inspection not found", 404)
    return {"flags": await run_qc(db, inspection)}


@router.get("/admin/qc-flags", response_model=Page[dict])
async def flags(status: str | None = None, severity: str | None = None, type: str | None = None,
                page: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100),
                user=Depends(require_role("admin")), db=Depends(get_db)):
    query = {key: value for key, value in (("status", status), ("severity", severity), ("type", type)) if value}
    return {"items": [public(f) async for f in db.qc_flags.find(query).sort([("createdAt", -1), ("_id", 1)]).skip((page-1)*pageSize).limit(pageSize)],
            "page": page, "pageSize": pageSize, "total": await db.qc_flags.count_documents(query)}


@router.patch("/admin/qc-flags/{flag_id}")
async def resolve_flag(flag_id: str, body: QCResolution, user=Depends(require_role("admin")), db=Depends(get_db)):
    result = await db.qc_flags.update_one({"_id": flag_id}, {"$set": {**body.model_dump(), "resolvedBy": user["_id"], "resolvedAt": now()}})
    if not result.matched_count:
        fail("not_found", "QC flag not found", 404)
    return public(await db.qc_flags.find_one({"_id": flag_id}))
