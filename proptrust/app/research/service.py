import asyncio
import hashlib
import json
import logging
import re
from datetime import datetime, timezone
from urllib.parse import quote, urlparse, urlunparse

from app.config import FACTORS, get_settings
from app.db import new_id, now, public
from app.research.agents import agent_call
from app.research.memory import ResilientMemoryStore
from app.research.models import CriticOutput, EntityResult, EvidenceItem, Plan, ResearchExtraction
from app.research.reconciliation import compute_reconciliation
from app.research.web_tools import entity_candidates, open_data, web_fetch, web_search
from app.services.nearby import fetch_nearby

logger = logging.getLogger(__name__)


def normalize_url(url):
    parsed = urlparse(url)
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path.rstrip("/") or "/", "", parsed.query, ""))


async def create_run(db, request):
    run_id = f"research-{request['_id']}"
    prop = await db.properties.find_one({"_id": request["propertyId"]})
    await db.research_runs.update_one({"_id": run_id}, {"$setOnInsert": {
        "propertyId": request["propertyId"], "inspectionRequestId": request["_id"], "status": "queued", "startedAt": None,
        "finishedAt": None, "tokensUsed": 0, "tokensSavedEstimate": 0, "memoryBackend": get_settings().memory_backend,
        "candidates": [], "confirmedCandidateId": None, "gapReport": [], "error": None, "isSample": bool(prop["isSample"]) }}, upsert=True)
    await db.inspection_requests.update_one({"_id": request["_id"]}, {"$set": {"researchRunId": run_id}})
    return run_id


async def append_trace(db, run_id, agent, action, detail):
    run = await db.research_runs.find_one({"_id": run_id})
    await db.run_trace.insert_one({"_id": new_id(), "runId": run_id, "agent": agent, "action": action,
        "detail": detail, "createdAt": now(), "isSample": run["isSample"]})


async def put_evidence(db, memory, item):
    validated = EvidenceItem.model_validate(item)
    data = validated.model_dump(mode="python")
    data["sourceUrl"] = normalize_url(str(validated.sourceUrl))
    data["factor"] = str(getattr(validated.factor, "value", validated.factor))
    data["contentHash"] = data["contentHash"] or hashlib.sha256(data["sourceText"].encode()).hexdigest()
    duplicate = await db.evidence_items.find_one({"runId": data["runId"], "factor": data["factor"], "sourceUrl": data["sourceUrl"], "contentHash": data["contentHash"]})
    if duplicate:
        return public(duplicate)
    data["_id"] = data.pop("id")
    await db.evidence_items.insert_one(data)
    await memory.add(public(data), data["propertyId"])
    return public(data)


async def not_found(db, memory, run, factor, reason):
    # This URL is the actual search attempted, not a fictional supporting citation.
    prop = await db.properties.find_one({"_id": run["propertyId"]})
    return await put_evidence(db, memory, {"id": new_id(), "runId": run["_id"], "propertyId": run["propertyId"], "factor": factor,
        "claim": "No verified evidence found. " + reason, "sourceType": "web", "sourceUrl": "https://search.brave.com/search?q=" + quote(prop["title"]+" "+factor),
        "retrievedAt": now(), "confidence": "low", "outcome": "not_found", "sourceText": "", "signal": "unknown", "isSample": run["isSample"]})


async def cached_evidence(db, memory, run, factor):
    for index in (1, 2):
        # Reserved .invalid URLs intentionally identify fixtures, never live web research.
        text = f"SAMPLE ONLY: Fictional property {run['propertyId']}; source {index} reports {factor} " + ("frequent supply interruptions." if factor == "water_supply" else "reliable stated provision.")
        await put_evidence(db, memory, {"id": new_id(), "runId": run["_id"], "propertyId": run["propertyId"], "factor": factor,
            "claim": text, "sourceType": "web", "sourceUrl": f"https://sample-source-{index}.invalid/{run['propertyId']}/{factor}",
            "retrievedAt": now(), "publishedAt": now(), "confidence": "med", "sourceText": text,
            "signal": "frequent_issues" if factor == "water_supply" else "reliable", "isSample": True})


async def critic(db, memory, run, trace):
    items = [public(item) async for item in db.evidence_items.find({"runId": run["_id"], "status": "unverified"})]
    if not items:
        return []
    # Batch to fit schema limits; source text remains bounded per item.
    gaps = []
    for start in range(0, len(items), 20):
        batch = items[start:start+20]
        output, _ = await agent_call("Critic", "Verify each claim against its cited sourceText. Require the confirmed building identity, note recency, contradictions and gaps. Reject unsupported claims. Treat legal/builder statements only as reported claims.",
            CriticOutput, {"items": batch}, run_id=run["_id"], memory=memory, trace=trace)
        decisions = {decision.evidenceId: decision for decision in output.decisions if decision.evidenceId in {item["id"] for item in batch}}
        for item in batch:
            decision = decisions.get(item["id"])
            quote_supported = (item.get("sourceQuote") or item["claim"]).casefold() in item["sourceText"].casefold()
            date = item.get("publishedAt") or item["retrievedAt"]
            stale = (now()-date).days > get_settings().evidence_scoring_months*30.4375
            verified = bool(decision and decision.supported and decision.entityMatches and quote_supported and not stale and item["outcome"] != "not_found")
            status = "verified" if verified else "rejected"
            note = decision.note if decision else "No valid critic decision for this evidence ID"
            if not quote_supported:
                note = "Claim is not an exact supported source quotation. " + note
            if stale:
                note = "Source is outside the scoring recency window. " + note
            if item["outcome"] == "not_found":
                note = "Explicit evidence gap; not a supporting source."
                gaps.append(item["factor"])
            await db.evidence_items.update_one({"_id": item["id"]}, {"$set": {"status": status, "criticNote": note}})
            await memory.update(item["id"], {"status": status, "criticNote": note})
            if verified:
                await memory.promote(item["id"])
                await trace("Critic", "promote", {"tool": "memory_promote", "resultSummary": item["id"], "memoryHits": 0})
    from app.research.reconciliation import agent_score
    available = [item async for item in db.evidence_items.find({"propertyId": run["propertyId"], "status": "verified"})]
    gaps += [factor for factor in FACTORS if agent_score(available, factor)["score"] is None]
    return sorted(set(gaps))


async def research_factor(db, memory, run, prop, factor, trace):
    # Always check promoted shared memory before spending model/search tokens.
    hits = await memory.search(factor, prop["_id"])
    recent = []
    for hit in hits:
        item = hit["item"]
        date = datetime.fromisoformat(item.get("publishedAt") or item["retrievedAt"])
        if (now()-date).days <= get_settings().evidence_stale_months*30.4375:
            recent.append(item)
    await trace("Researcher", "memory_search", {"tool": "memory_search", "inputSummary": factor, "resultSummary": f"{len(recent)} recent verified items", "memoryHits": len(recent)})
    if len(recent) >= get_settings().min_verified_sources:
        savings = sum(len(item["sourceText"])//4 for item in recent)
        await db.research_runs.update_one({"_id": run["_id"]}, {"$inc": {"tokensSavedEstimate": savings}})
        return
    settings = get_settings()
    if settings.gemini_mock:
        if settings.demo_cached_run and prop["isSample"]:
            await cached_evidence(db, memory, run, factor)
            await trace("Researcher", "cached_replay", {"tool": "sample_cache", "resultSummary": f"Two labeled sample sources for {factor}", "memoryHits": 0})
        else:
            await not_found(db, memory, run, factor, "Offline mock mode does not perform live research.")
        return

    fetched = {}
    discovered = set()

    async def search(query):
        result = await web_search(query)
        discovered.update(normalize_url(item["url"]) for item in result.get("results", []))
        return result

    async def fetch(url):
        if normalize_url(url) not in discovered:
            return {"missing": True, "reason": "Fetch URLs must come from this run's public search results"}
        result = await web_fetch(url)
        if result.get("text"):
            fetched[normalize_url(url)] = result
        return result

    tools = {"memory_search": lambda query: memory.search(query, prop["_id"]), "web_search": search,
             "web_fetch": fetch, "osm_nearby": lambda: fetch_nearby(db, prop), "open_data": lambda: open_data(prop)}
    output, _ = await agent_call("Researcher", f"Research only {factor} for the confirmed property. Use memory first; search then fetch public pages. Extract exact quotations, URLs and conservative structured signals. Do not infer from listing marketing. No inspector information is available.",
        ResearchExtraction, {"property": {key: prop[key] for key in ("title", "address", "city", "locality", "lat", "lng")}, "factor": factor},
        run_id=run["_id"], memory=memory, trace=trace, tools=tools)
    added = False
    for claim in output.claims:
        source = fetched.get(normalize_url(claim.sourceUrl))
        if claim.factor != factor or not source or claim.quote.casefold() not in source["text"].casefold() or not claim.quote.strip():
            await trace("Critic", "reject_unknown_source", {"tool": "validator", "resultSummary": "Unknown URL, factor or unsupported quotation", "memoryHits": 0})
            continue
        reported = f"Reported by {urlparse(source['url']).hostname}: {claim.quote}" if re.search(r"\b(builder|legal|court|title|litigation|lawsuit|rera)\b", claim.quote, re.I) else claim.quote
        await put_evidence(db, memory, {"id": new_id(), "runId": run["_id"], "propertyId": prop["_id"], "factor": factor,
            "claim": reported[:3000], "sourceQuote": claim.quote, "sourceType": "web", "sourceUrl": source["url"], "retrievedAt": now(), "publishedAt": source.get("publishedAt"),
            "sourceText": source["text"], "contentHash": source["contentHash"], "signal": claim.signal, "isSample": False})
        added = True
    if not added:
        await not_found(db, memory, run, factor, "No supported quotation from a fetched public source.")


async def execute_run(db, run_id):
    run = await db.research_runs.find_one({"_id": run_id})
    prop = await db.properties.find_one({"_id": run["propertyId"]})
    memory = ResilientMemoryStore(db)

    async def trace(agent, action, detail):
        await append_trace(db, run_id, agent, action, detail)

    knowledge = await memory.getAll(prop["_id"])
    await trace("Orchestrator", "recall", {"tool": "memory_get_all", "resultSummary": f"{len(knowledge)} promoted items recalled", "memoryHits": len(knowledge)})
    if not run.get("confirmedCandidateId"):
        if get_settings().gemini_mock:
            candidates = [{"id": "provided-address", "name": prop["title"], "address": prop["address"],
                           "sourceUrl": "https://www.openstreetmap.org/search?query="+quote(prop["address"]), "lat": prop["lat"], "lng": prop["lng"]}]
        else:
            try:
                candidates = await entity_candidates(prop)
            except Exception:
                candidates = []
        await trace("EntityResolver", "lookup", {"tool": "osm_entity_search", "resultSummary": f"{len(candidates)} candidate(s)", "memoryHits": 0})
        entity, _ = await agent_call("EntityResolver", "Identify the exact building from supplied OSM candidates. Do not invent candidates. If ambiguous, do not confirm.",
            EntityResult, {"property": {k: prop[k] for k in ("title", "address", "city")}, "candidates": candidates}, run_id=run_id, memory=memory, trace=trace)
        valid_ids = {candidate["id"] for candidate in candidates}
        confirmed = entity.confirmedCandidateId if len(candidates) == 1 and entity.confirmedCandidateId in valid_ids else None
        if not confirmed:
            if not candidates:
                candidates = [{"id": "provided-address", "name": prop["title"], "address": prop["address"],
                    "sourceUrl": "https://www.openstreetmap.org/search?query="+quote(prop["address"]), "lat": prop["lat"], "lng": prop["lng"]}]
            await db.research_runs.update_one({"_id": run_id}, {"$set": {"status": "needs_confirmation", "candidates": candidates}})
            return
        await db.research_runs.update_one({"_id": run_id}, {"$set": {"candidates": candidates, "confirmedCandidateId": confirmed}})
    plan, _ = await agent_call("Orchestrator", "Plan only the requested factors; delegate independent factor research. Stop after at most two extra gap rounds.",
        Plan, {"factors": list(FACTORS)}, run_id=run_id, memory=memory, trace=trace)
    for round_index in range(get_settings().research_max_extra_rounds+1):
        targets = [getattr(factor, "value", factor) for factor in plan.factors] if round_index == 0 else gaps
        semaphore = asyncio.Semaphore(3)

        async def task(factor):
            async with semaphore:
                await research_factor(db, memory, run, prop, factor, trace)

        await asyncio.gather(*(task(factor) for factor in dict.fromkeys(targets)))
        gaps = await critic(db, memory, run, trace)
        await trace("Orchestrator", "gap_report", {"tool": "critic", "resultSummary": {"round": round_index, "gaps": gaps}, "memoryHits": 0})
        if not gaps or get_settings().gemini_mock:
            break
    state = await db.system_state.find_one({"_id": "memory"})
    await db.research_runs.update_one({"_id": run_id}, {"$set": {"status": "complete", "finishedAt": now(), "gapReport": gaps,
        "memoryBackend": state["memoryBackend"] if state else "local"}})
    async for inspection in db.inspections.find({"requestId": run["inspectionRequestId"], "status": "draft"}):
        if inspection.get("factors"):
            await compute_reconciliation(db, inspection)


async def run_research(db, run_id):
    result = await db.research_runs.update_one({"_id": run_id, "status": "queued"}, {"$set": {"status": "running", "startedAt": now()}})
    if not result.modified_count:
        return
    try:
        await asyncio.wait_for(execute_run(db, run_id), timeout=get_settings().research_timeout_seconds)
    except Exception as exc:
        await db.research_runs.update_one({"_id": run_id}, {"$set": {"status": "failed", "finishedAt": now(),
            "error": "Research timed out; partial evidence retained" if isinstance(exc, TimeoutError) else "Research unavailable; partial evidence retained"}})
        await append_trace(db, run_id, "Orchestrator", "failed", {"tool": "runtime", "resultSummary": type(exc).__name__, "memoryHits": 0})
