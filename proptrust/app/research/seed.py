from app.config import FACTORS
from app.db import now
from app.research.memory import LocalMemoryStore
from app.research.reconciliation import compute_reconciliation, final_report
from app.research.service import append_trace, cached_evidence, create_run
from app.services.inspections import derived


async def seed_research(db):
    req = await db.inspection_requests.find_one({"_id": "sample-assigned-request"})
    run_id = await create_run(db, req)
    run = await db.research_runs.find_one({"_id": run_id})
    memory = LocalMemoryStore(db)
    for factor in FACTORS:
        await cached_evidence(db, memory, run, factor)
    async for item in db.evidence_items.find({"runId": run_id}):
        await db.evidence_items.update_one({"_id": item["_id"]}, {"$set": {"status": "verified", "criticNote": "Seeded SAMPLE fixture reviewed by cached Critic; not live web evidence."}})
        await memory.promote(item["_id"])
    await db.research_runs.update_one({"_id": run_id}, {"$set": {"status": "complete", "startedAt": now(), "finishedAt": now(),
        "confirmedCandidateId": "sample-confirmed", "memoryBackend": "local", "tokensSavedEstimate": 0}})
    for agent, action, detail in [("Orchestrator", "plan", "Seven sample factors scheduled"),
        ("EntityResolver", "confirmed", "Fictional seeded building; identity is a sample"),
        ("Researcher", "cached_replay", "14 explicitly labeled sample quotations; no live network or token usage"),
        ("Critic", "promote", "Verified sample fixtures promoted to property-scoped memory")]:
        await append_trace(db, run_id, agent, action, {"tool": "sample_cache", "resultSummary": detail, "memoryHits": 0})
    latest = await db.inspections.find_one({"_id": "sample-inspection-1-2"})
    factors = latest["factors"]
    await db.inspections.update_one({"_id": "sample-draft"}, {"$set": {"researchRunId": run_id, "scoresSubmitted": True,
        "factors": factors, "visitedAt": now(), "season": "monsoon", "timeOfDay": "morning", **derived(factors)}})
    inspection = await db.inspections.find_one({"_id": "sample-draft"})
    rows = await compute_reconciliation(db, inspection)
    report = await final_report(db, inspection)
    await db.inspections.update_one({"_id": "sample-draft"}, {"$set": {"reconciliation": rows, "confidenceBand": report["confidenceBand"]}})
