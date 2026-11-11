from app.config import FACTORS


def rank_reports(reports, priorities):
    weights = {k: priorities.get(k, 1 if not priorities else 0) for k in FACTORS}
    total = sum(weights.values())
    ranking = []
    for report in reports:
        scored = {k: report["factors"].get(k, {}).get("score") for k in FACTORS}
        for row in report.get("reconciliation", []):
            scored[row["factor"]] = row["finalScore"]
        present = {k: v for k, v in scored.items() if v is not None and weights[k] > 0}
        denominator = sum(weights[k] for k in present)
        contributions = {k: {"score": v, "weight": weights[k], "contribution": round(weights[k]*v/denominator, 4)} for k, v in present.items()} if denominator else {}
        ranking.append({"propertyId": report["propertyId"], "score": round(sum(v*weights[k] for k, v in present.items())/denominator, 3) if denominator else None,
                        "coverage": denominator/total if total else 0, "contributions": contributions, "provenance": "observed", "scoreProvenance": "code_computed"})
    return sorted(ranking, key=lambda r: (-(r["score"] if r["score"] is not None else -1), r["propertyId"]))
