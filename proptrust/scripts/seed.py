"""Idempotent sample-only seed. Never deletes non-sample records."""
import asyncio
import io
from datetime import timedelta

from PIL import Image, ImageDraw

from app.config import FACTORS, get_settings
from app.db import connect, create_indexes, now
from app.services.inspections import derived
from app.services.questions import seller_questions
from app.services.storage import store_image

USERS = [("sample-admin", "Aster Demo", "admin"), ("sample-inspector-1", "Cedar Demo", "inspector"),
         ("sample-inspector-2", "Maple Demo", "inspector"), ("sample-buyer-1", "River Demo", "buyer"),
         ("sample-buyer-2", "Sky Demo", "buyer")]


async def seed(db):
    await create_indexes(db)
    for collection in ("users", "properties", "inspection_requests", "inspections", "media", "notifications", "resident_links", "reviews", "review_summaries", "qc_flags", "follows",
                       "research_runs", "run_trace", "evidence_items", "reconciliations", "agent_memory"):
        await db[collection].delete_many({"isSample": True})
    timestamp = now()
    for user_id, name, role in USERS:
        await db.users.insert_one({"_id": user_id, "name": name, "role": role, "isSample": True})
    for index in range(1, 7):
        pid = f"sample-property-{index}"
        prop = {"_id": pid, "title": f"Fable Court {index}", "address": f"{index} Imaginary Lane, Example City (fictional)",
            "locality": "Cloud Orchard" if index <= 3 else "Moon Meadow", "city": "Example City", "type": "apartment",
            "lat": 20.0 + index * 0.001, "lng": 75.0 + index * 0.001, "status": "verified", "createdBy": "sample-buyer-1",
            "isSample": True, "nearby": {"fetchedAt": timestamp, "isSample": True, "provenance": "observed",
                "items": [{"name": "Imaginary School", "category": "school", "distanceMeters": 350, "isSample": True}]},
            "latestInspectionId": None, "overallScore": None, "bestForTags": [], "reviewCount": 0,
            "createdAt": timestamp, "provenance": "observed"}
        for visit in range(1, (index % 3) + 2):
            iid = f"sample-inspection-{index}-{visit}"
            rid = f"sample-request-{index}-{visit}"
            visited = timestamp - timedelta(days=(4 - visit) * 45)
            scores = {k: {"value": 4 if k == "water_supply" else "Sample observation", "unit": "hours/day" if k == "water_supply" else "",
                "source": "observed", "residentCount": 0, "note": "Fictional sample evidence, not a real property.",
                "score": (5 if index == 1 and k == "water_supply" else 2 + (index + visit) % 4), "mediaIds": []} for k in FACTORS}
            image = Image.new("RGB", (480, 240), (20 + index * 20, 60, 90))
            ImageDraw.Draw(image).text((20, 90), f"SAMPLE - fictional property {index}, visit {visit}", fill="white")
            buffer = io.BytesIO()
            image.save(buffer, format="PNG")
            mid = f"sample-media-{index}-{visit}"
            filename, sha, content_type = await store_image(mid, buffer.getvalue())
            await db.media.insert_one({"_id": mid, "inspectionId": iid, "factorKey": "water_supply", "path": filename,
                "sha256": sha, "takenAt": visited, "contentType": content_type, "geotag": None, "isSample": True, "provenance": "observed"})
            scores["water_supply"]["mediaIds"] = [mid]
            inspection = {"_id": iid, "propertyId": pid, "requestId": rid, "inspectorId": "sample-inspector-1",
                "visitedAt": visited, "timeOfDay": ("morning", "evening", "night")[visit - 1],
                "season": ("winter", "summer", "monsoon")[visit - 1], "factors": scores, **derived(scores),
                "questionsForSeller": seller_questions(scores), "aiDraft": None, "aiDraftReviewed": False,
                "confirmedObservationIds": [], "inspectorApproved": True, "finalSummary": "Fictional sample inspection reviewed by a demo inspector.",
                "status": "published", "publishedAt": visited + timedelta(hours=1), "version": 1, "revisions": [],
                "lastEditedAt": visited, "isSample": True, "provenance": "observed"}
            await db.inspections.insert_one(inspection)
            await db.inspection_requests.insert_one({"_id": rid, "propertyId": pid, "requestedBy": "sample-buyer-1",
                "status": "completed", "assignedInspectorId": "sample-inspector-1", "targetDate": visited,
                "createdAt": visited - timedelta(days=1), "isSample": True})
            prop.update({"latestInspectionId": iid, "overallScore": inspection["overallScore"], "bestForTags": inspection["bestForTags"]})
        await db.properties.insert_one(prop)
    for status in ("pending", "assigned"):
        await db.inspection_requests.insert_one({"_id": f"sample-{status}-request", "propertyId": "sample-property-1",
            "requestedBy": "sample-buyer-1", "status": status,
            "assignedInspectorId": "sample-inspector-2" if status == "assigned" else None,
            "targetDate": timestamp + timedelta(days=1), "createdAt": timestamp, "isSample": True})
    await db.inspections.insert_one({"_id": "sample-draft", "propertyId": "sample-property-1", "requestId": "sample-assigned-request",
        "inspectorId": "sample-inspector-2", "visitedAt": None, "timeOfDay": None, "season": None, "factors": {},
        **derived({}), "questionsForSeller": None, "aiDraft": None, "aiDraftReviewed": False,
        "confirmedObservationIds": [], "inspectorApproved": False, "finalSummary": "", "status": "draft",
        "publishedAt": None, "version": 1, "revisions": [], "lastEditedAt": timestamp, "isSample": True, "provenance": "observed"})
    from app.services.summaries import ground_summary
    from app.services.qc_rules import rule_flags
    for index, count in enumerate((6, 5, 4, 4, 2, 3), 1):
        pid = f"sample-property-{index}"
        prop = await db.properties.find_one({"_id": pid})
        link_id = f"sample-resident-link-{index}"
        await db.resident_links.insert_one({"_id": link_id, "propertyId": pid, "inspectionId": prop["latestInspectionId"],
            "token": f"sample-only-resident-token-{index}", "expiresAt": timestamp+timedelta(days=30), "maxResponses": 100,
            "responseCount": count, "status": "open", "isSample": True})
        seeded = []
        for number in range(count):
            ratings = {key: (1 if index == 1 and key == "water_supply" else 2 + (number+index)%4) for key in FACTORS}
            review = {"_id": f"sample-review-{index}-{number}", "propertyId": pid, "linkId": link_id,
                "factorRatings": ratings, "text": "Fictional resident experience. Water supply varies; common areas are maintained.",
                "language": "en", "yearsLivingHere": 2, "status": "published", "flags": [], "deviceHash": f"sample-device-{index}-{number}",
                "createdAt": timestamp-timedelta(days=number), "isSample": True, "provenance": "resident_reported"}
            await db.reviews.insert_one(review)
            seeded.append(review)
        await db.properties.update_one({"_id": pid}, {"$set": {"reviewCount": count}})
        content = ground_summary({"mostAgree": [{"theme": "Sample residents describe water supply variability.", "factorKey": "water_supply", "reviewIds": [r["_id"] for r in seeded]}],
                                 "mixed": [], "overallTone": "Mixed sample experiences"}, seeded) if count >= 3 else None
        await db.review_summaries.insert_one({"_id": pid, "propertyId": pid, "basedOnReviewIds": [r["_id"] for r in seeded],
            "insufficientData": count < 3, "content": content, "model": "sample-cache", "generatedAt": timestamp,
            "isSample": True, "provenance": "ai_generated"})
        inspection = await db.inspections.find_one({"_id": prop["latestInspectionId"]})
        for number, flag in enumerate(rule_flags(inspection, seeded)):
            await db.qc_flags.insert_one({"_id": f"sample-qc-{index}-{number}", **flag, "inspectionId": inspection["_id"],
                "propertyId": pid, "source": "rule", "status": "open", "resolutionNote": "", "createdAt": timestamp,
                "isSample": True, "provenance": "observed"})
    await db.reviews.insert_one({"_id": "sample-pending-review", "propertyId": "sample-property-1", "linkId": "sample-resident-link-1",
        "factorRatings": {"water_supply": 1}, "text": "Sample placeholder phone: 0000000000", "language": "en", "yearsLivingHere": 1,
        "status": "pending", "flags": ["contains_phone"], "deviceHash": "sample-private-device", "createdAt": timestamp,
        "isSample": True, "provenance": "resident_reported"})
    from app.research.seed import seed_research
    await seed_research(db)


async def main():
    settings = get_settings()
    client = connect(settings)
    try:
        await seed(client[settings.mongodb_db])
        print("Seeded 5 sample users, 6 fictional properties, 12 published inspections, 2 active requests and 1 draft.")
    finally:
        client.close()


if __name__ == "__main__":
    asyncio.run(main())
