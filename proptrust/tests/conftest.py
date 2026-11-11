import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from mongomock_motor import AsyncMongoMockClient

from app.config import get_settings
from app.rate_limiter import limiter
from app.main import create_app
from scripts.seed import seed


@pytest_asyncio.fixture
async def api(tmp_path, monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-only-" + "x" * 48)
    monkeypatch.setenv("GEMINI_MOCK", "true")
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("DEMO_AUTH_ENABLED", "true")
    get_settings.cache_clear()
    limiter.reset()
    db = AsyncMongoMockClient(tz_aware=True).proptrust
    app = create_app(db)
    async with app.router.lifespan_context(app):
        await seed(db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            yield client, db
    get_settings.cache_clear()


async def login(client, user="sample-buyer-1"):
    response = await client.post("/auth/demo-login", json={"userId": user})
    assert response.status_code == 200, response.text
    return {"Authorization": "Bearer " + response.json()["access_token"]}
