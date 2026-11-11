if __name__ == "__main__":
    raise SystemExit(
        "Start PropTrust from the proptrust directory with:\n"
        "  python -m uvicorn app.main:create_app --factory --reload\n"
        "Or run: python run.py --offline (seeded demo without MongoDB)\n"
        "If you are in proptrust/app, run cd .. first."
    )

import logging
import time
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.exceptions import HTTPException

from app.config import get_settings
from app.db import connect, create_indexes, now
from app.rate_limiter import limiter
from app.models.api import ErrorOut
from app.routers import auth, community, inspections, intelligence, properties, requests, research
from app.services.scoring import rubric

logger = logging.getLogger("proptrust")


def create_app(database=None):
    @asynccontextmanager
    async def lifespan(app):
        settings = get_settings()
        client = None
        if database is None:
            client = connect(settings)
            app.state.db = client[settings.mongodb_db]
            await app.state.db.command("ping")
        else:
            app.state.db = database
        await create_indexes(app.state.db)
        await app.state.db.research_runs.update_many({"status": {"$in": ["running", "queued"]}}, {"$set": {
            "status": "failed", "error": "Research interrupted by server restart; partial evidence retained", "finishedAt": now()}})
        try:
            yield
        finally:
            if client is not None:
                client.close()

    app = FastAPI(title="PropTrust", version="0.1.0", lifespan=lifespan,
        description="P0 demo API. AI output is a draft. Inspector scores and resident ratings remain separate.",
        responses={code: {"model": ErrorOut} for code in (400, 401, 403, 404, 409, 413, 422, 429, 502, 503)})
    app.state.limiter = limiter
    app.add_middleware(SlowAPIMiddleware)
    # Settings are read at construction, so a missing JWT secret fails before serving traffic.
    settings = get_settings()
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                       allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH"], allow_headers=["Authorization", "Content-Type"], expose_headers=["X-Request-ID"])

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request_id = uuid4().hex
        started = time.monotonic()
        request.state.request_id = request_id
        # Bound streamed/chunked bodies as well as Content-Length, before multipart parsing.
        chunks = []
        size = 0
        async for chunk in request.stream():
            size += len(chunk)
            if size > settings.max_request_bytes:
                return JSONResponse({"error": {"code": "request_too_large", "message": "Request body exceeds configured limit"}},
                                    status_code=413, headers={"X-Request-ID": request_id})
            chunks.append(chunk)
        request._body = b"".join(chunks)
        try:
            response = await call_next(request)
        except Exception as exc:
            logger.error("request_id=%s exception_type=%s", request_id, type(exc).__name__)
            response = JSONResponse({"error": {"code": "internal_error", "message": "Request failed; retry with the request ID"}}, status_code=500)
        response.headers["X-Request-ID"] = request_id
        logger.info("request_id=%s method=%s status=%s latency_ms=%d", request_id, request.method,
                    response.status_code, (time.monotonic() - started) * 1000)
        return response

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        detail = exc.detail if isinstance(exc.detail, dict) else {"code": "http_error", "message": str(exc.detail)}
        return JSONResponse({"error": detail}, status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request, exc):
        messages = [f"{'.'.join(str(v) for v in e['loc'])}: {e['msg']}" for e in exc.errors()]
        return JSONResponse({"error": {"code": "validation_error", "message": "; ".join(messages)}}, status_code=422)

    @app.exception_handler(RateLimitExceeded)
    async def rate_error(request, exc):
        return JSONResponse({"error": {"code": "rate_limited", "message": "Too many requests; try again shortly"}}, status_code=429)

    @app.get("/health", tags=["Meta"])
    async def health():
        return {"status": "ok"}

    @app.get("/meta", tags=["Meta"])
    async def meta(request: Request):
        state = await request.app.state.db.system_state.find_one({"_id": "memory"}) or {}
        savings = sum([run.get("tokensSavedEstimate", 0) async for run in request.app.state.db.research_runs.find({})])
        return {"sampleData": True, "phase": "research", "aiDraftOnly": True, "geminiMock": settings.gemini_mock,
                "memoryBackend": state.get("memoryBackend", settings.memory_backend), "mekoHealthy": state.get("mekoHealthy", None), "tokensSaved": savings,
                "provenance": ["observed", "resident_reported", "ai_generated"],
                "demoAuthEnabled": settings.demo_auth_enabled, "storageBackend": settings.storage_backend,
                "minFactorsScored": settings.min_factors_scored,
                "deferred": ["spot_checks", "disputes", "s3"]}

    @app.get("/rubric", tags=["Meta"])
    async def get_rubric():
        return rubric()

    for router in (auth.router, properties.router, requests.router, inspections.router, community.router, intelligence.router, research.router):
        app.include_router(router)
    return app


# Uvicorn uses --factory app.main:create_app, avoiding import-time secret validation in tooling.
