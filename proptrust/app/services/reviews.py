import hashlib
import hmac
import re

from app.config import FACTORS, get_settings
from app.db import public


def privacy_flags(text):
    flags = []
    if re.search(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", text):
        flags.append("contains_email")
    if re.search(r"(?<!\d)(?:\+?\d[\s().-]*){10,13}(?!\d)", text):
        flags.append("contains_phone")
    if re.search(r"\b(?:my name is|contact|call|Mr\.?|Mrs\.?)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?", text):
        flags.append("possible_personal_name")
    return flags


def device_hash(request):
    settings = get_settings()
    key = settings.device_hash_secret.get_secret_value() or settings.jwt_secret.get_secret_value()
    source = (request.client.host if request.client else "unknown") + "|" + request.headers.get("user-agent", "")
    return hmac.new(key.encode(), source.encode(), hashlib.sha256).hexdigest()


def review_public(doc):
    return {k: v for k, v in public(doc).items() if k not in ("deviceHash", "linkId")}


async def resident_aggregates(db, property_id):
    reviews = [r async for r in db.reviews.find({"propertyId": property_id, "status": "published"})]
    factors = {}
    for key in FACTORS:
        values = [r["factorRatings"][key] for r in reviews if key in r["factorRatings"]]
        factors[key] = {"count": len(values), "meanRating": round(sum(values) / len(values), 2) if values else None,
            "themes": ([f"{sum(v >= 4 for v in values)} positive; {sum(v <= 2 for v in values)} low ratings; {sum(v == 3 for v in values)} neutral"] if values else [])}
    return {"provenance": "resident_reported", "reviewCount": len(reviews), "factors": factors}


async def refresh_review_count(db, property_id):
    count = await db.reviews.count_documents({"propertyId": property_id, "status": "published"})
    await db.properties.update_one({"_id": property_id}, {"$set": {"reviewCount": count}})
    return count
