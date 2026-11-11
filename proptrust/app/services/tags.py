from app.config import TAG_RULES, TAG_THRESHOLD


def best_for_tags(factors):
    result = []
    for tag, keys in TAG_RULES.items():
        if all(factors.get(k, {}).get("score") is not None and factors[k]["score"] >= TAG_THRESHOLD for k in keys):
            result.append({"tag": tag, "provenance": "observed", "reasons": [
                {"factorKey": k, "score": factors[k]["score"], "threshold": TAG_THRESHOLD,
                 "source": factors[k]["source"]} for k in keys]})
    return result
