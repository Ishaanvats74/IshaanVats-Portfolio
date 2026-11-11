from datetime import timedelta

import pytest
from pydantic import ValidationError

from app.ai.schemas import InspectionDraft
from app.config import get_settings
from app.db import now, public
from app.research.memory import LocalMemoryStore, ResilientMemoryStore
from app.research.models import EvidenceItem
from app.research.reconciliation import agent_score, reconcile_factor
from app.research.service import put_evidence, run_research
from tests.conftest import login
from tests.test_api import prepare
from tests.test_services import factors


async def test_assign_research_blind_conflict_resolve_publish(api):
    client, db = api
    buyer = await login(client)
    admin = await login(client, "sample-admin")
    inspector = await login(client, "sample-inspector-1")
    rid = (await client.post("/properties/sample-property-1/inspection-requests", headers=buyer, json={})).json()["id"]
    assigned = await client.post(f"/inspection-requests/{rid}/assign", headers=admin,
        json={"inspectorId": "sample-inspector-1", "targetDate": now().isoformat()})
    run_id = assigned.json()["researchRunId"]
    run = (await client.get(f"/research-runs/{run_id}", headers=inspector)).json()
    assert run["status"] == "complete", run
    assert run["trace"] and run["tokensUsed"] == 0 and run["tokensSavedEstimate"] > 0
    draft = (await client.post("/inspections", headers=inspector, json={"requestId": rid})).json()
    iid = draft["id"]
    assert (await client.get(f"/inspections/{iid}/reconciliation", headers=inspector)).status_code == 403
    brief = (await client.get(f"/inspections/{iid}/agent-brief", headers=inspector)).json()
    assert brief["items"] and all("score" not in item and "signal" not in item for item in brief["items"])
    saved = await client.put(f"/inspections/{iid}", headers=inspector, json={"version": 1, "factors": factors(5),
        "visitedAt": now().isoformat(), "timeOfDay": "morning", "season": "monsoon"})
    assert saved.status_code == 200, saved.text
    reconciliation = (await client.get(f"/inspections/{iid}/reconciliation", headers=inspector)).json()
    assert next(row for row in reconciliation["rows"] if row["factor"] == "water_supply")["status"] == "conflict"
    final = await client.put(f"/inspections/{iid}/final", headers=inspector, json={"version": saved.json()["version"], "finalSummary": "Reviewed"})
    assert final.status_code == 200
    blocked = await client.post(f"/inspections/{iid}/publish", headers=inspector, json={"inspectorApproved": True})
    assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "unresolved_conflicts"
    resolved = await client.put(f"/inspections/{iid}/reconciliation", headers=inspector,
        json=[{"factor": "water_supply", "finalScore": 3, "note": "Visit and recent records show a limited daily schedule."}])
    assert resolved.status_code == 200, resolved.text
    version = resolved.json()["version"]
    final = await client.put(f"/inspections/{iid}/final", headers=inspector, json={"version": version, "finalSummary": "Reviewed both sources and resolved the supply discrepancy."})
    assert final.status_code == 200
    published = await client.post(f"/inspections/{iid}/publish", headers=inspector, json={"inspectorApproved": True})
    assert published.status_code == 200, published.text
    assert published.json()["factors"]["water_supply"]["score"] == 5
    detail = (await client.get("/properties/sample-property-1", headers=buyer)).json()
    water = detail["factorViews"]["water_supply"]
    assert water["finalScore"] == 3 and water["agreementStatus"] == "resolved" and water["agentView"]["score"] == 2
    assert water["resolutionNote"] and water["agentView"]["evidence"]
    assert detail["coverageBreakdown"]["both"] == 1
    assert (await client.get(f"/research-runs/{run_id}", headers=buyer)).status_code == 403


@pytest.mark.parametrize("inspector,agent,confidence,status,score", [
    (4, 4, "med", "agreement", 4), (5, 4, "high", "agreement", 4.5),
    (5, 2, "med", "conflict", None), (3.5, 2, "med", "conflict", None),
    (None, 3, "low", "agent_only", 3), (2, None, "low", "inspector_only", 2)])
def test_reconciliation_weights(inspector, agent, confidence, status, score):
    result = reconcile_factor(inspector, agent, confidence)
    assert result["status"] == status and result["finalScore"] == score
    assert 0.5 <= result["weightUsed"] <= 0.75


async def test_source_dedupe_staleness_caps_and_not_found(api):
    _, db = api
    sources = [item async for item in db.evidence_items.find({"factor": "security", "status": "verified"})]
    assert agent_score(sources, "security")["score"] == 4
    assert agent_score(sources[:1], "security")["score"] is None
    copied = [{**source, "contentHash": "same-content"} for source in sources]
    assert agent_score(copied, "security")["score"] is None
    stale = [{**source, "publishedAt": now()-timedelta(days=800)} for source in sources]
    assert agent_score(stale, "security")["score"] is None
    missing = [{**source, "outcome": "not_found"} for source in sources]
    assert agent_score(missing, "security")["score"] is None


async def test_meko_falls_back_and_is_visible(api, monkeypatch):
    client, db = api
    monkeypatch.setenv("MEMORY_BACKEND", "meko")
    monkeypatch.setenv("MEKO_API_KEY", "")
    get_settings.cache_clear()
    memory = ResilientMemoryStore(db)
    hits = await memory.search("water_supply", "sample-property-1")
    assert hits
    meta = (await client.get("/meta")).json()
    assert meta["memoryBackend"] == "local" and meta["mekoHealthy"] is False
    assert await memory.search("water_supply", "different-property") == []


async def test_failed_and_incomplete_run_blockers(api):
    client, db = api
    _, _, inspector, _, _, draft = await prepare(client)
    iid, run_id = draft["id"], draft["researchRunId"]
    final = await client.put(f"/inspections/{iid}/final", headers=inspector, json={"version": draft["version"], "finalSummary": "Manual review"})
    assert final.status_code == 200
    await db.research_runs.update_one({"_id": run_id}, {"$set": {"status": "running"}})
    response = await client.post(f"/inspections/{iid}/publish", headers=inspector, json={"inspectorApproved": True})
    assert response.json()["error"]["code"] == "research_incomplete"
    await db.research_runs.update_one({"_id": run_id}, {"$set": {"status": "failed"}})
    response = await client.post(f"/inspections/{iid}/publish", headers=inspector, json={"inspectorApproved": True})
    assert response.json()["error"]["code"] == "agent_acknowledgement_required"
    response = await client.post(f"/inspections/{iid}/publish", headers=inspector, json={"inspectorApproved": True, "agentEvidenceUnavailableAcknowledged": True})
    assert response.status_code == 200 and response.json()["confidenceBand"]["level"] == "low"


async def test_ambiguous_confirmation_and_timeout(api, monkeypatch):
    client, db = api
    inspector = await login(client, "sample-inspector-2")
    run_id = "research-sample-assigned-request"
    await db.research_runs.update_one({"_id": run_id}, {"$set": {"status": "needs_confirmation", "candidates": [{"id": "a"}, {"id": "b"}]}})
    assert (await client.post(f"/research-runs/{run_id}/confirm-entity", headers=inspector, json={"candidateId": "fake"})).status_code == 422
    response = await client.post(f"/research-runs/{run_id}/confirm-entity", headers=inspector, json={"candidateId": "a"})
    assert response.status_code == 200
    run = await db.research_runs.find_one({"_id": run_id})
    assert run["confirmedCandidateId"] == "a" and run["status"] == "complete"
    import app.research.service as service

    async def timeout(*args):
        raise TimeoutError()

    monkeypatch.setattr(service, "execute_run", timeout)
    await db.research_runs.update_one({"_id": run_id}, {"$set": {"status": "queued"}})
    await service.run_research(db, run_id)
    assert (await db.research_runs.find_one({"_id": run_id}))["status"] == "failed"


async def test_evidence_validation_dedupe_and_unknown_draft_refs(api, monkeypatch):
    client, db = api
    item = public(await db.evidence_items.find_one({"factor": "water_supply"}))
    with pytest.raises(ValidationError):
        EvidenceItem.model_validate({**item, "id": "", "sourceUrl": "invalid"})
    memory = LocalMemoryStore(db)
    assert (await put_evidence(db, memory, item))["id"] == item["id"]
    with pytest.raises(ValueError):
        await memory.add(item, "wrong-property")
    inspector = await login(client, "sample-inspector-2")

    async def fabricated(*args, **kwargs):
        return InspectionDraft(summary="Unsupported", observations=[{"factorKey": "noise", "text": "Fabricated", "basis": "web", "confidence": 1, "sourceRefs": ["unknown-id"]}], missingData=[], summarySourceRefs=["unknown-id"])

    monkeypatch.setattr("app.routers.inspections.generate_structured", fabricated)
    response = await client.post("/inspections/sample-draft/ai-draft", headers=inspector)
    assert response.status_code == 200
    assert response.json()["aiDraft"]["observations"] == []
    assert "could not be validated" in response.json()["aiDraft"]["summary"]
