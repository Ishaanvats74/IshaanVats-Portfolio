from app.ai.schemas import InspectionDraft


def structured(schema, context):
    if schema is InspectionDraft:
        return draft(context)
    if schema.__name__ == "ReviewSummary":
        reviews = context["reviews"]
        return schema(mostAgree=[{"theme": "Residents reported their water supply experience.", "factorKey": "water_supply",
                                 "reviewIds": [r["_id"] for r in reviews if "water_supply" in r["factorRatings"]]}],
                      mixed=[], inspectorVsResidents=[], overallTone="Mixed experiences; see recorded ratings.")
    if schema.__name__ == "Explanation":
        return schema(text="The order uses only your selected weights and available published factor scores. Missing factors reduce coverage.")
    if schema.__name__ == "QCResult":
        return schema(flags=[])
    if schema.__name__ == "AssistantAnswer":
        return schema(answer="Use the published reports below to compare recorded scores, coverage and visit dates. Conditions outside those visits are missing.", citations=context.get("citations", []))
    if schema.__name__ == "Plan":
        return schema(factors=context["factors"], note="Research stale or missing factors only; inspector scores remain hidden.")
    if schema.__name__ == "ResearchExtraction":
        return schema(claims=[])
    if schema.__name__ == "CriticOutput":
        return schema(decisions=[{"evidenceId": item["id"], "supported": item.get("outcome") != "not_found",
                                  "entityMatches": True, "note": "Checked against explicitly labeled sample source text."} for item in context["items"]], gaps=[])
    if schema.__name__ == "EntityResult":
        candidates = context["candidates"]
        return schema(candidates=candidates, confirmedCandidateId=candidates[0]["id"] if len(candidates) == 1 else None,
                      reasoning="Requires inspector confirmation when identity is ambiguous.")
    raise ValueError(f"Unsupported mock schema: {schema.__name__}")


def draft(inspection):
    keys = sorted(inspection["factors"])
    return InspectionDraft(summary="Draft based on the recorded visit. Conditions at other times are missing.",
        observations=[{"factorKey": k, "text": f"Inspector recorded {k} with score {inspection['factors'][k]['score']}; verify the input.",
                       "basis": "inspector_input", "confidence": 0.8, "sourceRefs": [f"inspector:{k}"]} for k in keys],
        missingData=list(inspection["missingFactors"]), summarySourceRefs=[f"inspector:{k}" for k in keys])
