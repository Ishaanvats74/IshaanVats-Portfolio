from datetime import timedelta
import io

import pytest
from PIL import Image

from app.db import now
from app.services.ranking import rank_reports
from app.services.summaries import ground_summary
from tests.conftest import login
from tests.test_api import prepare
from tests.test_services import factors


async def test_full_phase1_demo(api):
    client, db = api
    buyer, admin, inspector, pid, rid, draft = await prepare(client)
    iid = draft["id"]
    assert (await client.get("/properties?city=Example%20City&locality=Cloud%20Orchard&search=Fable&sort=score", headers=buyer)).json()["total"] == 3
    assert (await client.get("/inspection-requests", headers=admin)).status_code == 200
    assert (await client.get("/users?role=inspector", headers=admin)).status_code == 200
    assert (await client.get("/inspector/assignments", headers=inspector)).status_code == 200
    link = await client.post(f"/inspections/{iid}/resident-link", headers=inspector, json={"maxResponses": 10})
    assert link.status_code == 201, link.text
    token = link.json()["token"]
    assert len((await client.get(f"/resident/{token}")).json()["factors"]) == 7
    for index in range(3):
        response = await client.post(f"/resident/{token}/reviews", headers={"User-Agent": f"sample-resident-{index}"},
            json={"factorRatings": {"water_supply": 1, "noise": 4}, "text": "Supply interruptions in this fictional home."})
        assert response.status_code == 201, response.text
    agg = await client.get(f"/inspections/{iid}/resident-aggregates", headers=inspector)
    assert agg.json()["factors"]["water_supply"] == {"count": 3, "meanRating": 1.0, "themes": ["0 positive; 3 low ratings; 0 neutral"]}
    summary = await client.post(f"/properties/{pid}/review-summary/regenerate", headers=admin)
    assert summary.status_code == 200 and summary.json()["content"]["mostAgree"][0]["count"] == 3
    image = io.BytesIO()
    Image.new("RGB", (20, 20), "teal").save(image, format="PNG")
    media = await client.post(f"/inspections/{iid}/media", headers=inspector,
        data={"factorKey": "water_supply", "takenAt": now().isoformat()}, files={"file": ("evidence.png", image.getvalue(), "image/png")})
    assert media.status_code == 201
    fs = factors()
    fs["water_supply"]["mediaIds"] = [media.json()["id"]]
    edit = await client.put(f"/inspections/{iid}", headers=inspector, json={"version": draft["version"], "factors": fs})
    assert edit.status_code == 200
    ai = await client.post(f"/inspections/{iid}/ai-draft", headers=inspector)
    assert ai.status_code == 200, ai.text
    final = await client.put(f"/inspections/{iid}/final", headers=inspector,
        json={"version": ai.json()["version"], "finalSummary": "Reviewed sample inspection", "aiDraftReviewed": True})
    assert final.status_code == 200
    assert (await client.post(f"/properties/{pid}/follow", headers=buyer)).status_code == 200
    published = await client.post(f"/inspections/{iid}/publish", headers=inspector, json={"inspectorApproved": True})
    assert published.status_code == 200, published.text
    assert (await client.get(f"/media/{media.json()['id']}")).status_code == 200
    assert (await client.get(f"/properties/{pid}", headers=buyer)).json()["residentRatings"]["reviewCount"] == 3
    assert (await client.get(f"/properties/{pid}/history", headers=buyer)).json()["total"] == 1
    assert (await client.get(f"/properties/compare?ids={pid},sample-property-2", headers=buyer)).status_code == 200
    reviews = await client.get(f"/properties/{pid}/reviews", headers=buyer)
    assert reviews.json()["total"] == 3 and "deviceHash" not in reviews.json()["items"][0]
    rank = await client.post("/rank", headers=buyer, json={"propertyIds": [pid, "sample-property-2"], "priorities": {"water_supply": 5}, "explain": True})
    assert rank.status_code == 200 and len(rank.json()["ranking"]) == 2
    assistant = await client.post("/assistant/chat", headers=buyer, json={"messages": [{"role": "user", "content": "Compare and rank these homes"}], "propertyIds": [pid, "sample-property-2"]})
    assert assistant.status_code == 200, assistant.text
    assert assistant.json()["citations"] and len(assistant.json()["toolTrace"]) == 2
    qc = await client.post(f"/admin/inspections/{iid}/qc-run", headers=admin)
    assert qc.status_code == 200, qc.text
    flag = next(f for f in qc.json()["flags"] if f["type"] == "inspector_resident_gap")
    assert (await client.patch(f"/admin/qc-flags/{flag['id']}", headers=admin, json={"status": "actioned", "resolutionNote": "Requested a follow-up visit"})).status_code == 200
    assert (await client.get("/admin/qc-flags?status=actioned&severity=high", headers=admin)).json()["total"] == 1
    assert (await client.post(f"/properties/{pid}/nearby/refresh", headers=admin)).status_code == 200
    notifications = (await client.get("/notifications", headers=buyer)).json()
    assert notifications["total"] == 1
    assert (await client.post(f"/notifications/{notifications['items'][0]['id']}/read", headers=buyer)).status_code == 200
    assert (await client.delete(f"/properties/{pid}/follow", headers=buyer)).status_code == 200
    assert (await client.post(f"/reviews/{reviews.json()['items'][0]['id']}/hide", headers=inspector)).status_code == 200


async def test_resident_limits_and_moderation(api):
    client, db = api
    inspector = await login(client, "sample-inspector-2")
    token = (await client.post("/inspections/sample-draft/resident-link", headers=inspector, json={"maxResponses": 2})).json()["token"]
    review = {"factorRatings": {"water_supply": 4}, "text": "Contact by email demo@example.invalid"}
    response = await client.post(f"/resident/{token}/reviews", json=review)
    assert response.status_code == 201 and response.json()["status"] == "pending"
    assert (await client.post(f"/resident/{token}/reviews", json=review)).json()["error"]["code"] == "duplicate_device"
    assert (await client.post(f"/resident/{token}/reviews", headers={"User-Agent": "other"}, json=review)).status_code == 201
    assert (await client.get(f"/resident/{token}")).json()["error"]["code"] == "link_full"
    await db.resident_links.update_one({"token": token}, {"$set": {"expiresAt": now()-timedelta(days=1)}})
    assert (await client.get(f"/resident/{token}")).status_code == 410


async def test_summary_insufficient_and_roles(api):
    client, _ = api
    buyer = await login(client)
    admin = await login(client, "sample-admin")
    assert (await client.post("/properties/sample-property-5/review-summary/regenerate", headers=admin)).json()["insufficientData"] is True
    for method, path, data in [("POST", "/admin/inspections/sample-inspection-1-1/qc-run", None),
        ("GET", "/admin/qc-flags", None), ("POST", "/properties/sample-property-1/nearby/refresh", None),
        ("POST", "/properties/sample-property-1/review-summary/regenerate", None),
        ("POST", "/inspections/sample-draft/resident-link", {}), ("GET", "/inspections/sample-draft/resident-aggregates", None)]:
        assert (await client.request(method, path, headers=buyer, json=data)).status_code == 403
    refusal = await client.post("/assistant/chat", headers=buyer, json={"messages": [{"role": "user", "content": "Give me investment advice"}]})
    assert "cannot provide" in refusal.json()["answer"] and refusal.json()["toolTrace"] == []
    assert (await client.post("/rank", headers=buyer, json={"propertyIds": ["sample-property-1"], "priorities": {"noise": 6}})).status_code == 422


def test_grounding_drops_unknown_ids_and_computes_counts():
    data = {"mostAgree": [{"theme": "Water", "factorKey": "water_supply", "reviewIds": ["valid", "valid", "fake"]},
                          {"theme": "Invented", "factorKey": "noise", "reviewIds": ["fake"]}], "mixed": []}
    result = ground_summary(data, [{"_id": "valid"}, {"_id": "second"}])
    assert len(result["mostAgree"]) == 1
    assert result["mostAgree"][0]["countLabel"] == "1 of 2 residents"


def test_ranking_missing_weight_and_tie_break():
    reports = [{"propertyId": pid, "factors": {"noise": {"score": 4}}} for pid in ("b", "a")]
    result = rank_reports(reports, {"noise": 5, "security": 5})
    assert [r["propertyId"] for r in result] == ["a", "b"]
    assert result[0]["score"] == 4 and result[0]["coverage"] == 0.5


async def test_moderation_invalidates_summary_even_if_ai_is_down(api, monkeypatch):
    from fastapi import HTTPException
    client, db = api
    admin = await login(client, "sample-admin")

    async def unavailable(*args, **kwargs):
        raise HTTPException(503, "unavailable")

    monkeypatch.setattr("app.services.summaries.regenerate_summary", unavailable)
    response = await client.post("/reviews/sample-review-1-0/hide", headers=admin)
    assert response.status_code == 200
    summary = await db.review_summaries.find_one({"propertyId": "sample-property-1"})
    assert summary["content"] is None and summary["basedOnReviewIds"] == []


async def test_qc_retains_rule_flags_if_ai_is_down(api, monkeypatch):
    from fastapi import HTTPException
    client, _ = api
    admin = await login(client, "sample-admin")

    async def unavailable(*args, **kwargs):
        raise HTTPException(503, "unavailable")

    monkeypatch.setattr("app.services.qc.generate_structured", unavailable)
    response = await client.post("/admin/inspections/sample-inspection-1-2/qc-run", headers=admin)
    assert response.status_code == 200
    assert {"inspector_resident_gap", "ai_check_unavailable"} <= {flag["type"] for flag in response.json()["flags"]}
