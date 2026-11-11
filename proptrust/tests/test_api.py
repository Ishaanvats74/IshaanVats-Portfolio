import io

from PIL import Image

from app.db import now
from scripts.seed import seed
from tests.conftest import login
from tests.test_services import factors


async def prepare(client):
    buyer = await login(client)
    admin = await login(client, "sample-admin")
    inspector = await login(client, "sample-inspector-1")
    prop = await client.post("/properties", headers=buyer, json={"title": "Test Home", "address": "Fictional Street", "locality": "Fable", "city": "Example City", "type": "apartment"})
    assert prop.status_code == 201, prop.text
    pid = prop.json()["id"]
    req = await client.post(f"/properties/{pid}/inspection-requests", headers=buyer, json={})
    assert req.status_code == 201, req.text
    rid = req.json()["id"]
    assigned = await client.post(f"/inspection-requests/{rid}/assign", headers=admin, json={"inspectorId": "sample-inspector-1", "targetDate": now().isoformat()})
    assert assigned.status_code == 200, assigned.text
    draft = await client.post("/inspections", headers=inspector, json={"requestId": rid})
    assert draft.status_code == 201, draft.text
    iid = draft.json()["id"]
    edited = await client.put(f"/inspections/{iid}", headers=inspector, json={"version": 1, "factors": factors(), "visitedAt": now().isoformat(), "season": "monsoon", "timeOfDay": "morning"})
    assert edited.status_code == 200, edited.text
    return buyer, admin, inspector, pid, rid, edited.json()


async def test_roles_and_visibility(api):
    client, db = api
    assert (await client.get("/auth/me")).status_code == 401
    buyer = await login(client)
    assert (await client.get("/users", headers=buyer)).status_code == 403
    assert (await client.post("/inspections", headers=buyer, json={"requestId": "sample-assigned-request"})).status_code == 403
    assert (await client.get("/inspections/sample-draft")).status_code == 404
    assert (await client.get("/properties/sample-property-1/history")).json()["total"] == 2
    assert (await client.get("/properties/compare?ids=sample-property-1,sample-property-2")).status_code == 200
    assert (await client.get("/meta")).json()["sampleData"] is True
    assert (await client.get("/health")).headers["X-Request-ID"]


async def test_full_p0_workflow_and_idempotency(api):
    client, db = api
    buyer, admin, inspector, pid, rid, draft = await prepare(client)
    iid = draft["id"]
    other = await login(client, "sample-buyer-2")
    assert (await client.get(f"/properties/{pid}", headers=other)).status_code == 404
    assert (await client.get(f"/properties/{pid}", headers=buyer)).status_code == 200
    assert (await client.get(f"/properties/{pid}")).status_code == 404
    assert (await db.notifications.count_documents({"type": "inspection_assigned", "userId": "sample-inspector-1"})) == 1
    stranger = await login(client, "sample-inspector-2")
    assert (await client.put(f"/inspections/{iid}", headers=stranger, json={"version": draft["version"]})).status_code == 403
    await db.follows.insert_one({"_id": "test-follow", "userId": "sample-buyer-1", "propertyId": pid, "isSample": False})
    assert (await client.post(f"/inspections/{iid}/publish", headers=inspector, json={})).status_code == 422
    ai = await client.post(f"/inspections/{iid}/ai-draft", headers=inspector)
    assert ai.status_code == 200, ai.text
    draft = ai.json()
    assert draft["aiDraft"]["provenance"] == "ai_generated"
    assert {k: v["score"] for k, v in draft["factors"].items()} == {k: v["score"] for k, v in factors().items()}
    assert (await client.put(f"/inspections/{iid}/final", headers=inspector, json={"version": draft["version"], "finalSummary": "Reviewed"})).status_code == 422
    finalized = await client.put(f"/inspections/{iid}/final", headers=inspector, json={"version": draft["version"], "finalSummary": "Inspector reviewed fictional evidence.", "aiDraftReviewed": True, "confirmedObservationIds": [draft["aiDraft"]["observations"][0]["id"]]})
    assert finalized.status_code == 200, finalized.text
    assert len(finalized.json()["aiDraft"]["observations"]) == 1
    assert finalized.json()["finalSummaryProvenance"] == "ai_generated"
    published = await client.post(f"/inspections/{iid}/publish", headers=inspector, json={"inspectorApproved": True})
    assert published.status_code == 200, published.text
    report = published.json()
    assert report["overallScore"] == 4 and report["coverage"] == 1
    assert (await client.get(f"/properties/{pid}")).json()["latestInspection"]["id"] == iid
    assert (await db.inspection_requests.find_one({"_id": rid}))["status"] == "completed"
    retry = await client.post(f"/inspections/{iid}/publish", headers=inspector, json={"inspectorApproved": True})
    assert retry.json()["version"] == report["version"]
    assert await db.notifications.count_documents({"type": "inspection_published", "propertyId": pid}) == 1
    assert (await client.post(f"/inspection-requests/{rid}/cancel", headers=buyer)).status_code == 409
    correction = await client.put(f"/inspections/{iid}", headers=inspector, json={"version": report["version"], "finalSummary": "Reviewed correction", "inspectorApproved": True})
    assert correction.status_code == 200, correction.text
    assert correction.json()["version"] == report["version"] + 1
    assert correction.json()["revisions"][-1]["editedBy"] == "sample-inspector-1"
    assert "finalSummary" in correction.json()["revisions"][-1]["changedFields"]
    assert correction.json()["lastEditedAt"] >= report["lastEditedAt"]
    stale = await client.put(f"/inspections/{iid}", headers=inspector, json={"version": report["version"], "inspectorApproved": True, "finalSummary": "Stale update"})
    assert stale.status_code == 409


async def test_media_access_and_validation(api):
    client, db = api
    _, _, inspector, _, _, draft = await prepare(client)
    iid = draft["id"]
    image = io.BytesIO()
    Image.new("RGB", (30, 30), "blue").save(image, format="PNG")
    data = {"factorKey": "water_supply", "takenAt": now().isoformat()}
    bad = await client.post(f"/inspections/{iid}/media", headers=inspector, data=data, files={"file": ("fake.png", b"not an image", "image/png")})
    assert bad.status_code == 422, bad.text
    upload = await client.post(f"/inspections/{iid}/media", headers=inspector, data=data, files={"file": ("photo.png", image.getvalue(), "image/png")})
    assert upload.status_code == 201, upload.text
    mid = upload.json()["id"]
    assert len(upload.json()["sha256"]) == 64
    assert (await client.get(f"/media/{mid}")).status_code == 404
    assert (await client.get(f"/media/{mid}", headers=inspector)).content == image.getvalue()
    fs = factors()
    fs["water_supply"]["mediaIds"] = [mid]
    edit = await client.put(f"/inspections/{iid}", headers=inspector, json={"version": draft["version"], "factors": fs})
    assert edit.status_code == 200, edit.text
    final = await client.put(f"/inspections/{iid}/final", headers=inspector, json={"version": edit.json()["version"], "finalSummary": "Manually reviewed"})
    assert final.status_code == 200
    assert (await client.post(f"/inspections/{iid}/publish", headers=inspector, json={"inspectorApproved": True})).status_code == 200
    assert (await client.get(f"/media/{mid}")).status_code == 200


async def test_cancel_prevents_publish(api):
    client, db = api
    buyer, _, inspector, _, rid, draft = await prepare(client)
    iid = draft["id"]
    final = await client.put(f"/inspections/{iid}/final", headers=inspector, json={"version": draft["version"], "finalSummary": "Reviewed"})
    assert final.status_code == 200
    assert (await client.post(f"/inspection-requests/{rid}/cancel", headers=buyer)).status_code == 200
    result = await client.post(f"/inspections/{iid}/publish", headers=inspector, json={"inspectorApproved": True})
    assert result.status_code == 409


async def test_seed_idempotent_preserves_non_sample(api):
    client, db = api
    await db.users.insert_one({"_id": "real-user", "name": "Not sample", "role": "buyer", "isSample": False})
    await seed(db)
    assert await db.users.count_documents({}) == 6
    assert await db.properties.count_documents({"isSample": True}) == 6
    assert await db.inspections.count_documents({"status": "published", "isSample": True}) == 12
    for name in ("users", "properties", "inspections", "inspection_requests", "media"):
        async for record in db[name].find({"_id": {"$regex": "^sample-"}}):
            assert record["isSample"] is True


async def test_openapi_and_validation(api):
    client, _ = api
    schema = (await client.get("/openapi.json")).json()
    assert "/properties/compare" in schema["paths"]
    assert "InspectionOut" in schema["components"]["schemas"]
    buyer = await login(client)
    result = await client.post("/properties", headers=buyer, json={"title": ""})
    assert result.status_code == 422
    assert set(result.json()) == {"error"}
    assert (await client.get("/does-not-exist")).json()["error"]["code"] == "http_error"


async def test_minimum_factors_and_final_summary_required(api):
    client, db = api
    _, _, inspector, _, _, draft = await prepare(client)
    iid = draft["id"]
    response = await client.post(f"/inspections/{iid}/publish", headers=inspector, json={"inspectorApproved": True})
    assert response.json()["error"]["code"] == "summary_required"
    edited = await client.put(f"/inspections/{iid}", headers=inspector,
        json={"version": draft["version"], "factors": {"water_supply": factors()["water_supply"]}})
    finalized = await client.put(f"/inspections/{iid}/final", headers=inspector,
        json={"version": edited.json()["version"], "finalSummary": "Manual review"})
    assert finalized.status_code == 200
    response = await client.post(f"/inspections/{iid}/publish", headers=inspector, json={"inspectorApproved": True})
    assert response.json()["error"]["code"] == "insufficient_factors"


async def test_ai_rate_limit_has_consistent_error(api, monkeypatch):
    from app.config import get_settings
    client, db = api
    _, _, inspector, _, _, draft = await prepare(client)
    monkeypatch.setenv("AI_RATE_LIMIT", "1/minute")
    get_settings.cache_clear()
    path = f"/inspections/{draft['id']}/ai-draft"
    assert (await client.post(path, headers=inspector)).status_code == 200
    limited = await client.post(path, headers=inspector)
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "rate_limited"


async def test_oversize_request_and_malformed_auth(api, monkeypatch):
    from app.config import get_settings
    from app.main import create_app
    from httpx import ASGITransport, AsyncClient
    client, db = api
    invalid = await client.get("/auth/me", headers={"Authorization": "Bearer invalid"})
    assert invalid.status_code == 401
    monkeypatch.setenv("MAX_REQUEST_BYTES", "10")
    get_settings.cache_clear()
    app = create_app(db)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as tiny:
        response = await tiny.post("/auth/demo-login", content=b"x" * 11)
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "request_too_large"


async def test_draft_media_foreign_attachment_rejected(api):
    client, db = api
    _, _, inspector, _, _, draft = await prepare(client)
    fs = factors()
    fs["water_supply"]["mediaIds"] = ["sample-media-1-1"]
    response = await client.put(f"/inspections/{draft['id']}", headers=inspector,
        json={"version": draft["version"], "factors": fs})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_media"
