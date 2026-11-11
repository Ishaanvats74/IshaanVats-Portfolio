from datetime import datetime, timezone
from uuid import uuid4

from fastapi import Request
from motor.motor_asyncio import AsyncIOMotorClient


def now():
    return datetime.now(timezone.utc)


def new_id():
    return uuid4().hex


def public(doc):
    if doc is None:
        return None
    return {"id" if k == "_id" else k: v for k, v in doc.items()}


def get_db(request: Request):
    return request.app.state.db


def connect(settings):
    return AsyncIOMotorClient(settings.mongodb_uri, serverSelectionTimeoutMS=5000, tz_aware=True)


async def create_indexes(db):
    await db.users.create_index("role")
    await db.properties.create_index([("city", 1), ("locality", 1), ("status", 1)])
    await db.inspection_requests.create_index([("requestedBy", 1), ("status", 1)])
    await db.inspection_requests.create_index([("assignedInspectorId", 1), ("status", 1)])
    await db.inspections.create_index([("propertyId", 1), ("status", 1), ("publishedAt", -1)])
    await db.inspections.create_index("requestId", unique=True)
    await db.media.create_index("inspectionId")
    await db.media.create_index("sha256")
    await db.follows.create_index([("userId", 1), ("propertyId", 1)], unique=True)
    await db.notifications.create_index([("userId", 1), ("createdAt", -1)])
    await db.resident_links.create_index("token", unique=True)
    await db.reviews.create_index([("linkId", 1), ("deviceHash", 1)], unique=True)
    await db.reviews.create_index([("propertyId", 1), ("status", 1), ("createdAt", -1)])
    await db.review_summaries.create_index("propertyId", unique=True)
    await db.qc_flags.create_index([("inspectionId", 1), ("status", 1)])
    await db.research_runs.create_index("inspectionRequestId", unique=True)
    await db.research_runs.create_index([("propertyId", 1), ("status", 1)])
    await db.run_trace.create_index([("runId", 1), ("createdAt", 1)])
    await db.evidence_items.create_index([("propertyId", 1), ("factor", 1), ("status", 1)])
    await db.evidence_items.create_index([("runId", 1), ("factor", 1), ("sourceUrl", 1), ("contentHash", 1)], unique=True)
    await db.agent_memory.create_index([("scope", 1), ("promoted", 1)])
    await db.reconciliations.create_index([("inspectionId", 1), ("factor", 1)], unique=True)
