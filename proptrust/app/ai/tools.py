from pydantic import Field
from app.models.api import Model
from app.models.community import RankInput
from app.db import public
from app.errors import fail
from app.services.ranking import rank_reports


class SearchArgs(Model):
    city: str | None = None
    locality: str | None = None
    filters: dict = Field(default_factory=dict)


class PropertyArgs(Model):
    propertyId: str


class CompareArgs(Model):
    propertyIds: list[str] = Field(min_length=1, max_length=10)


TOOL_SCHEMAS = {"search_properties": SearchArgs, "get_property_report": PropertyArgs,
    "get_review_summary": PropertyArgs, "compare_properties": CompareArgs, "get_nearby_places": PropertyArgs,
    "get_questions_for_seller": PropertyArgs, "rank_properties": RankInput}


async def published_report(db, property_id):
    report = await db.inspections.find_one({"propertyId": property_id, "status": "published"}, sort=[("publishedAt", -1), ("_id", 1)])
    prop = await db.properties.find_one({"_id": property_id, "status": "verified"})
    if not report or not prop:
        fail("no_published_report", "Published report is missing", 404)
    return report, prop


async def execute_tool(db, name, args):
    if name not in TOOL_SCHEMAS:
        fail("unknown_tool", "Unsupported assistant tool", 422)
    parsed = TOOL_SCHEMAS[name].model_validate(args).model_dump(mode="json")
    if name == "search_properties":
        query = {"status": "verified"}
        query.update({key: parsed[key] for key in ("city", "locality") if parsed[key]})
        return [public(p) async for p in db.properties.find(query).sort("_id", 1).limit(20)]
    if name in ("compare_properties", "rank_properties"):
        reports = [(await published_report(db, pid))[0] for pid in dict.fromkeys(parsed["propertyIds"])]
        return rank_reports(reports, parsed["priorities"]) if name == "rank_properties" else [public(r) for r in reports]
    report, prop = await published_report(db, parsed["propertyId"])
    if name == "get_review_summary":
        return public(await db.review_summaries.find_one({"propertyId": prop["_id"]})) or {"insufficientData": True}
    if name == "get_nearby_places":
        return prop["nearby"]
    if name == "get_questions_for_seller":
        return {"propertyId": prop["_id"], "questionsForSeller": report["questionsForSeller"]}
    return {"property": public(prop), "inspection": public(report)}
