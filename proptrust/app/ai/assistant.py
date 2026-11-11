import asyncio
import json
import re

from fastapi import HTTPException
from pydantic import ValidationError

from app.ai.gemini_client import generate_structured
from app.ai.prompts import GROUNDING, grounded_prompt
from app.ai.schemas import AssistantAnswer
from app.ai.tools import TOOL_SCHEMAS, execute_tool, published_report
from app.config import get_settings
from app.errors import fail


async def chat(db, body):
    settings = get_settings()
    text = body.messages[-1].content
    if re.search(r"\b(legal advice|financial advice|medical advice|mortgage|invest(?:ment)?|diagnos\w*|lawsuit|title deed|buy or sell)\b", text, re.I):
        return {"answer": "I cannot provide legal, financial or medical advice. I can explain the recorded property evidence.", "citations": [], "toolTrace": [], "provenance": "ai_generated"}
    trace, results = [], []

    async def run(name, args):
        try:
            result = await execute_tool(db, name, args)
            trace.append({"tool": name, "args": args, "ok": True})
        except (HTTPException, ValidationError):
            trace.append({"tool": name, "args": args, "ok": False})
            result = {"missing": True, "message": "Requested published data is unavailable"}
        results.append({"tool": name, "args": args, "result": result})
        return result

    client = None
    if settings.gemini_mock:
        if body.propertyIds:
            await run("compare_properties" if len(body.propertyIds) > 1 else "get_property_report",
                      {"propertyIds": body.propertyIds} if len(body.propertyIds) > 1 else {"propertyId": body.propertyIds[0]})
            if "rank" in text.lower():
                await run("rank_properties", {"propertyIds": body.propertyIds, "priorities": {"water_supply": 5, "power_backup": 4}})
        else:
            await run("search_properties", {})
    else:
        if not settings.gemini_api_key.get_secret_value():
            fail("ai_unavailable", "Gemini is not configured; use reports and comparison directly", 503)
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=settings.gemini_api_key.get_secret_value(), http_options=types.HttpOptions(timeout=int(settings.gemini_timeout_seconds*1000)))
        declarations = [types.FunctionDeclaration(name=name, description=f"Read published data: {name}", parameters_json_schema=schema.model_json_schema()) for name, schema in TOOL_SCHEMAS.items()]
        contents = [types.Content(role="user" if m.role == "user" else "model", parts=[types.Part.from_text(text=m.content)]) for m in body.messages]
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text="Selected property IDs: " + json.dumps(body.propertyIds))]))
        try:
            for _ in range(5):
                response = await asyncio.wait_for(client.aio.models.generate_content(model=settings.gemini_model, contents=contents,
                    config=types.GenerateContentConfig(system_instruction=GROUNDING + "Answer only from tool results. Cite property IDs, factor keys, inspection dates or review counts. Say when data is missing.",
                        tools=[types.Tool(function_declarations=declarations)], automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True))), settings.gemini_timeout_seconds)
                calls = response.function_calls or []
                if not calls:
                    break
                contents.append(response.candidates[0].content)
                parts = []
                for call in calls[:7]:
                    result = await run(call.name, dict(call.args or {}))
                    parts.append(types.Part.from_function_response(name=call.name, response={"data": json.loads(json.dumps(result, default=str))}))
                contents.append(types.Content(role="tool", parts=parts))
        except Exception:
            fail("ai_unavailable", "Assistant tools could not finish; use reports and comparison directly", 503)
        finally:
            await client.aio.aclose()
            client.close()
    citations = []
    ids = list(body.propertyIds)
    if not ids:
        for result in results:
            if result["tool"] == "search_properties" and isinstance(result["result"], list):
                ids += [p["id"] for p in result["result"]]
    for pid in dict.fromkeys(ids):
        try:
            report, prop = await published_report(db, pid)
            citations.append({"propertyId": pid, "inspectionId": report["_id"], "inspectionDate": report["visitedAt"].isoformat(), "reviewCount": prop["reviewCount"]})
        except HTTPException:
            pass
    output = await generate_structured(grounded_prompt("Answer the user's question only using the tool results. Every factual claim must refer to supplied citations. Missing data must be called missing.",
        {"question": text, "toolResults": results, "allowedCitations": citations}), AssistantAnswer, context={"citations": citations})
    allowed = {(c["propertyId"], c["inspectionId"]): c for c in citations}
    valid = []
    for citation in output.citations:
        canonical = allowed.get((citation.propertyId, citation.inspectionId))
        if canonical is None:
            continue
        report, _ = await published_report(db, citation.propertyId)
        refs = {ref for row in report.get("reconciliation", []) for ref in row.get("evidenceIds", [])}
        if citation.evidenceId and citation.evidenceId not in refs:
            continue
        # Dates and review counts come from the DB, never the model.
        data = dict(canonical)
        if citation.factorKey and citation.factorKey.value in report["factors"]:
            data["factorKey"] = citation.factorKey.value
        if citation.evidenceId:
            data["evidenceId"] = citation.evidenceId
        valid.append(data)
    return {"answer": output.answer if valid or not citations else "I could not validate the answer's citations. Please open the published reports directly.",
            "citations": valid, "toolTrace": trace, "provenance": "ai_generated"}
