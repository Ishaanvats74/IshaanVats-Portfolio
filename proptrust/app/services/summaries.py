from app.ai.gemini_client import generate_structured
from app.ai.prompts import grounded_prompt
from app.ai.schemas import ReviewSummary
from app.config import get_settings
from app.db import now, public


async def safe_regenerate_summary(db, property_id):
    try:
        return await regenerate_summary(db, property_id)
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("summary_refresh error_type=%s", type(exc).__name__)
        return {"insufficientData": True, "content": None, "message": "Summary unavailable; read individual resident reviews"}


def ground_summary(output, reviews):
    valid = {r["_id"] for r in reviews}
    total = len(valid)
    content = output.model_dump(mode="json") if hasattr(output, "model_dump") else output
    agree, mixed = [], []
    for theme in content.get("mostAgree", []):
        ids = sorted(set(theme["reviewIds"]) & valid)
        if ids:
            agree.append({"theme": theme["theme"], "factorKey": theme["factorKey"], "reviewIds": ids, "count": len(ids), "total": total, "countLabel": f"{len(ids)} of {total} residents"})
    for theme in content.get("mixed", []):
        supporting = sorted(set(theme["supportingReviewIds"]) & valid)
        opposing = sorted((set(theme["opposingReviewIds"]) & valid) - set(supporting))
        if supporting and opposing:
            mixed.append({**theme, "supportingReviewIds": supporting, "opposingReviewIds": opposing,
                          "supportingCount": len(supporting), "opposingCount": len(opposing), "total": total})
    return {"mostAgree": agree, "mixed": mixed, "inspectorVsResidents": [], "overallTone": content.get("overallTone", ""), "provenance": "ai_generated"}


async def regenerate_summary(db, property_id):
    settings = get_settings()
    reviews = [r async for r in db.reviews.find({"propertyId": property_id, "status": "published"}).sort("_id", 1)]
    if len(reviews) < settings.min_reviews_for_summary:
        doc = {"_id": property_id, "propertyId": property_id, "insufficientData": True, "content": None,
               "message": "Not enough reviews", "basedOnReviewIds": [], "model": None, "generatedAt": now(), "provenance": "ai_generated"}
    else:
        data = [{"id": r["_id"], "factorRatings": r["factorRatings"], "text": r["text"]} for r in reviews]
        output = await generate_structured(grounded_prompt("Summarize agreement and mixed experiences. Cite exact review IDs per theme. No counts or uncited claims.", data),
                                          ReviewSummary, context={"reviews": reviews})
        content = ground_summary(output, reviews)
        latest = await db.inspections.find_one({"propertyId": property_id, "status": "published"}, sort=[("publishedAt", -1)])
        if latest:
            for key, factor in latest["factors"].items():
                ratings = [r["factorRatings"][key] for r in reviews if key in r["factorRatings"]]
                if ratings and factor.get("score") is not None:
                    content["inspectorVsResidents"].append({"factorKey": key, "inspectorScore": factor["score"],
                        "residentMean": round(sum(ratings)/len(ratings), 2), "reviewCount": len(ratings), "provenance": "resident_reported"})
            content["whereSourcesDiffer"] = [{"factorKey": row["factor"], "inspectorScore": row["inspectorScore"], "agentScore": row["agentScore"],
                "residentMean": row["residentAvg"], "evidenceIds": row["evidenceIds"], "provenance": "web_researched"} for row in latest.get("reconciliation", [])
                if row["agentScore"] is not None and (row["gap"] or 0) > 1]
        doc = {"_id": property_id, "propertyId": property_id, "insufficientData": False, "content": content,
               "basedOnReviewIds": [r["_id"] for r in reviews], "model": "mock" if settings.gemini_mock else settings.gemini_model,
               "generatedAt": now(), "promptVersion": "review-summary-v1", "provenance": "ai_generated"}
    prop = await db.properties.find_one({"_id": property_id})
    doc["isSample"] = bool(prop and prop["isSample"])
    await db.review_summaries.replace_one({"_id": property_id}, doc, upsert=True)
    return public(doc)
