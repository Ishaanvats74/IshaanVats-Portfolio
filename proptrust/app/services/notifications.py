from app.db import now


async def notify_assignment(db, assignment):
    await db.notifications.update_one({"_id": f"assign-{assignment['_id']}-{assignment['assignedInspectorId']}"},
        {"$setOnInsert": {"userId": assignment["assignedInspectorId"], "type": "inspection_assigned",
            "propertyId": assignment["propertyId"], "inspectionId": None, "message": "A property inspection has been assigned to you.",
            "read": False, "createdAt": now(), "isSample": assignment["isSample"]}}, upsert=True)


async def notify_publish(db, inspection):
    async for follow in db.follows.find({"propertyId": inspection["propertyId"]}):
        await db.notifications.update_one({"_id": f"publish-{inspection['_id']}-{follow['userId']}"},
            {"$setOnInsert": {"userId": follow["userId"], "type": "inspection_published", "propertyId": inspection["propertyId"],
                "inspectionId": inspection["_id"], "message": "A new inspection report is available.", "read": False,
                "createdAt": now(), "isSample": inspection["isSample"]}}, upsert=True)
