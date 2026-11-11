from urllib.parse import urlparse

from app.config import FACTORS, get_settings
from app.db import now, public
from app.services.reviews import resident_aggregates
from app.services.scoring import score_report

SIGNALS = {"severe_issues": 1, "frequent_issues": 2, "some_gaps": 3, "reliable": 4}
AGENT_ANCHORS = {
    "water_supply": ["Verified reports of severe supply gaps", "Frequent reported interruptions", "Some reported schedule gaps", "Multiple sources report reliable scheduled supply"],
    "power_backup": ["Verified reports of absent/failed backup", "Frequent backup gaps", "Partial essential-load backup reported", "Essential backup consistently described by independent sources"],
    "cleanliness": ["Severe maintenance failures reported", "Repeated common-area cleanliness issues", "Some maintenance gaps reported", "Consistent reports of maintained common areas"],
    "drainage_waterlogging": ["Severe localized flooding reported", "Repeated local pooling reported", "Occasional drainage gaps reported", "Multiple recent sources support maintained drainage"],
    "noise": ["Severe recurring noise reported", "Frequent disturbance reported", "Intermittent disturbance reported", "Consistent reports of quiet conditions; observation still required"],
    "security": ["Severe access-control issues reported", "Repeated access-control failures reported", "Basic or partial controls described", "Consistent descriptions of controlled access"],
    "amenities_commute": ["Severe access gaps documented", "Limited essential access documented", "Some essentials documented nearby", "Multiple verified sources document essential access"],
}


def agent_score(items, factor):
    settings = get_settings()
    cutoff = now().timestamp() - settings.evidence_scoring_months*30.4375*86400
    unique = {}
    for item in items:
        if item["factor"] != factor or item["status"] != "verified" or item.get("outcome") == "not_found" or item.get("signal") not in SIGNALS:
            continue
        date = item.get("publishedAt") or item["retrievedAt"]
        if date.timestamp() < cutoff:
            continue
        # Identical content, even at another URL, is not independent corroboration.
        unique.setdefault(item.get("contentHash") or item["sourceUrl"], item)
    sources = {item["sourceUrl"]: item for item in unique.values()}
    if len(sources) < settings.min_verified_sources:
        return {"score": None, "confidence": "low", "sourceCount": len(sources), "evidence": list(sources.values()), "stale": False}
    values = [SIGNALS[item["signal"]] for item in sources.values()]
    score = min(settings.agent_max_score, min(values))
    diversity = len({urlparse(item["sourceUrl"]).hostname for item in sources.values()})
    recent = sum(bool(item.get("publishedAt")) and (now() - item["publishedAt"]).days <= 365 for item in sources.values())
    confidence = "high" if len(sources) >= 3 and diversity >= 2 and recent >= 2 and max(values)-min(values) <= 1 else "med" if diversity >= 2 and recent >= 1 else "low"
    return {"score": score, "confidence": confidence, "sourceCount": len(sources), "evidence": list(sources.values()), "stale": recent == 0}


def reconcile_factor(inspector, agent, confidence="med"):
    settings = get_settings()
    weight = {"high": settings.inspector_weight_min, "med": settings.inspector_weight_default, "low": settings.inspector_weight_max}[confidence]
    gap = abs(inspector-agent) if inspector is not None and agent is not None else None
    if inspector is None:
        status, final = "agent_only", agent
    elif agent is None:
        status, final = "inspector_only", inspector
    elif gap <= settings.reconciliation_max_gap:
        status, final = "agreement", round(weight*inspector + (1-weight)*agent, 3)
    else:
        # Fractional scores between gaps 1 and 2 are conservatively conflicts too.
        status, final = "conflict", None
    return {"inspectorScore": inspector, "agentScore": agent, "gap": gap, "status": status, "finalScore": final, "weightUsed": weight}


async def compute_reconciliation(db, inspection, persist=True):
    items = [item async for item in db.evidence_items.find({"propertyId": inspection["propertyId"], "status": "verified"})]
    residents = await resident_aggregates(db, inspection["propertyId"])
    rows = []
    for factor in FACTORS:
        agent = agent_score(items, factor)
        inspector_score = inspection["factors"].get(factor, {}).get("score")
        computed = reconcile_factor(inspector_score, agent["score"], agent["confidence"])
        rid = f"{inspection['_id']}:{factor}"
        prior = await db.reconciliations.find_one({"_id": rid})
        preserve = prior and prior["status"] == "resolved" and prior["inspectorScore"] == inspector_score and prior["agentScore"] == agent["score"]
        doc = {"_id": rid, "inspectionId": inspection["_id"], "factor": factor, **computed,
            "propertyId": inspection["propertyId"], "agentConfidence": agent["confidence"], "sourceCount": agent["sourceCount"],
            "residentAvg": residents["factors"][factor]["meanRating"], "evidenceIds": [i["_id"] for i in agent["evidence"]],
            "resolutionNote": "", "resolvedBy": None, "resolvedAt": None, "isSample": inspection["isSample"]}
        if preserve:
            doc.update({key: prior[key] for key in ("status", "finalScore", "resolutionNote", "resolvedBy", "resolvedAt")})
        if persist:
            await db.reconciliations.replace_one({"_id": rid}, doc, upsert=True)
        rows.append(public(doc))
    return rows


def report_confidence(rows, unavailable=False):
    both = sum(row["inspectorScore"] is not None and row["agentScore"] is not None for row in rows)
    agreement = sum(row["status"] == "agreement" for row in rows)
    resident_disagreements = sum(row["residentAvg"] is not None and row["inspectorScore"] is not None and abs(row["residentAvg"]-row["inspectorScore"]) >= 2 for row in rows)
    high_sources = sum(row["agentConfidence"] == "high" for row in rows)
    level = "high" if both >= 5 and agreement >= 5 and high_sources >= 3 and not resident_disagreements else "medium" if both >= 3 and not resident_disagreements else "low"
    if unavailable:
        level = "low"
    return {"level": level, "agreementCount": agreement, "residentDivergenceCount": resident_disagreements,
        "agentUnavailable": unavailable, "description": "Evidence coverage and agreement indicator, not a guarantee of property condition.",
        "coverage": {"inspector": sum(r["inspectorScore"] is not None for r in rows)/7,
                     "agent": sum(r["agentScore"] is not None for r in rows)/7, "both": both/7}}


async def final_report(db, inspection):
    rows = [public(row) async for row in db.reconciliations.find({"inspectionId": inspection["_id"]})]
    if not rows:
        return None
    factors = {row["factor"]: {"score": row["finalScore"]} for row in rows}
    return {**score_report(factors), "confidenceBand": report_confidence(rows, inspection.get("agentEvidenceUnavailableAcknowledged", False)), "rows": rows}
