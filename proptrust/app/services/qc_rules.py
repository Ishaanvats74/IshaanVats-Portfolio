from app.config import get_settings


def rule_flags(inspection, reviews, duplicate_media_ids=()):
    settings = get_settings()
    flags = []
    for key, factor in inspection["factors"].items():
        ratings = [r["factorRatings"][key] for r in reviews if key in r["factorRatings"]]
        if factor.get("score") is not None and len(ratings) >= settings.qc_min_reviews and abs(factor["score"] - sum(ratings)/len(ratings)) >= settings.qc_gap_threshold:
            flags.append({"type": "inspector_resident_gap", "severity": "high", "description": f"{key}: inspector {factor['score']}, resident mean {sum(ratings)/len(ratings):.2f} across {len(ratings)} reviews.", "evidenceRefs": [r["_id"] for r in reviews if key in r["factorRatings"]]})
        if factor.get("score") == 5 and not factor.get("mediaIds"):
            flags.append({"type": "perfect_score_without_photo", "severity": "medium", "description": f"{key} scored 5 without photo evidence.", "evidenceRefs": [key]})
        if not factor.get("source"):
            flags.append({"type": "missing_source", "severity": "high", "description": f"{key} has no source label.", "evidenceRefs": [key]})
        if key == "noise" and inspection.get("timeOfDay") == "night":
            flags.append({"type": "limited_visit_context", "severity": "low", "description": "Noise observed only at a night visit; daytime conditions remain missing.", "evidenceRefs": [key]})
    for media_id in duplicate_media_ids:
        flags.append({"type": "duplicate_photo", "severity": "high", "description": "Photo hash also occurs at another property.", "evidenceRefs": [media_id]})
    return flags
