from app.config import FACTORS, RUBRIC_VERSION, WEIGHTS

# Every scale describes increasing liveability, including noise (5 = quiet).
RUBRICS = {
    "water_supply": ["No usable supply", "Rare/unreliable supply", "Frequent interruptions", "Daily supply with gaps", "Reliable daily supply", "Continuous reliable supply observed"],
    "power_backup": ["No backup", "Minimal emergency lighting", "Partial common-area backup", "Common areas and limited home backup", "Most essential loads backed up", "All stated essential loads tested successfully"],
    "cleanliness": ["Severe waste accumulation", "Widespread litter", "Several dirty common areas", "Generally maintained with issues", "Clean common areas", "All inspected common areas clean and maintained"],
    "drainage_waterlogging": ["Severe observed flooding", "Standing water and blocked drains", "Multiple drainage issues", "Minor pooling", "Clear drains, no pooling observed", "Drainage tested or observed during rain without pooling"],
    "noise": ["Extreme persistent disturbance", "Very loud frequent disturbance", "Frequent intrusive noise", "Some intermittent disturbance", "Mostly quiet at visit", "Quiet throughout representative observation period"],
    "security": ["No access safeguards", "Uncontrolled access", "Inconsistent access checks", "Basic access control", "Staffed controlled access", "Access controls and stated safety procedures verified"],
    "amenities_commute": ["Stated essentials inaccessible", "Very limited access", "Several access gaps", "Basic essentials accessible", "Most stated essentials accessible", "Stated essential amenities and transport access verified"],
}


def score_report(factors):
    scored = {k: f["score"] for k, f in factors.items() if k in FACTORS and f.get("score") is not None}
    denominator = sum(WEIGHTS[k] for k in scored)
    return {"overallScore": round(sum(WEIGHTS[k] * s for k, s in scored.items()) / denominator, 3) if denominator else None,
            "coverage": len(scored) / len(FACTORS),
            "missingFactors": [k for k in FACTORS if k not in scored]}


def rubric():
    from app.research.reconciliation import AGENT_ANCHORS
    return {"version": "1.1", "provenance": "observed", "weights": WEIGHTS,
            "overallFormula": "sum(weight * score) / sum(weights for non-null scores)",
            "coverageFormula": "number of scored factors / 7", "direction": "5 is best for every factor",
            "factors": {k: {str(i): text for i, text in enumerate(v)} for k, v in RUBRICS.items()},
            "tracks": {"inspector": {"provenance": "observed"}, "agent": {"provenance": "web_researched", "maxScore": 4, "minVerifiedSources": 2}},
            "agentFactors": {key: {str(i+1): anchor for i, anchor in enumerate(anchors)} for key, anchors in AGENT_ANCHORS.items()},
            "reconciliation": {"agreementMaxGap": 1, "conflictMinGap": 2, "inspectorWeight": {"default": 0.6, "min": 0.5, "max": 0.75},
                "recencyMonths": 24, "rules": ["Agreement: weighted mean; residents remain a separate reference", "Conflicts require inspector note and confirmed score",
                    "Fractional gaps between 1 and 2 are conservatively conflicts", "Agent scores require two distinct nonduplicate verified sources; conservative lowest supported anchor wins",
                    "Re-inspection searches only evidence older than 12 months or missing", "Unknown publication dates lower source confidence"]},
            "coverageBreakdown": ["inspector", "agent", "both"],
            "confidenceBand": "High requires broad both-track coverage, agreement, diverse recent sources and no strong resident divergence; otherwise medium or low. Not a guarantee."}
