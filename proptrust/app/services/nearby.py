import math
import httpx
from app.config import get_settings
from app.db import now


def distance_meters(lat1, lng1, lat2, lng2):
    a, b = math.radians(lat1), math.radians(lat2)
    dlat, dlng = math.radians(lat2-lat1), math.radians(lng2-lng1)
    value = math.sin(dlat/2)**2 + math.cos(a)*math.cos(b)*math.sin(dlng/2)**2
    return round(6371000 * 2 * math.asin(min(1, math.sqrt(value))))


async def fetch_nearby(db, prop):
    cached = prop.get("nearby", {"fetchedAt": None, "items": []})
    if prop.get("lat") is None or prop.get("lng") is None or prop.get("isSample"):
        return {**cached, "cached": True, "message": "Sample/cached data" if prop.get("isSample") else "Coordinates missing"}
    settings = get_settings()
    lat, lng, radius = prop["lat"], prop["lng"], settings.nearby_radius_meters
    query = f'[out:json][timeout:6];(nwr(around:{radius},{lat},{lng})[amenity~"hospital|school|marketplace|bus_station"];nwr(around:{radius},{lat},{lng})[public_transport=platform];);out center 80;'
    try:
        async with httpx.AsyncClient(timeout=settings.external_timeout_seconds, headers={"User-Agent": "PropTrust-Demo/1.0 (property research)"}) as client:
            response = await client.post(settings.overpass_url, data={"data": query})
            response.raise_for_status()
            items = []
            for element in response.json().get("elements", [])[:80]:
                point = element.get("center", element)
                if "lat" not in point or "lon" not in point:
                    continue
                tags = element.get("tags", {})
                items.append({"name": tags.get("name", "Unnamed place"), "category": tags.get("amenity", "transit"),
                    "distanceMeters": distance_meters(lat, lng, point["lat"], point["lon"]),
                    "sourceUrl": f"https://www.openstreetmap.org/{element['type']}/{element['id']}", "provenance": "web_researched"})
            nearby = {"fetchedAt": now(), "items": sorted(items, key=lambda x: x["distanceMeters"]), "provenance": "web_researched"}
            await db.properties.update_one({"_id": prop["_id"]}, {"$set": {"nearby": nearby}})
            return nearby
    except (httpx.HTTPError, ValueError, KeyError):
        return {**cached, "cached": True, "message": "Provider unavailable; cached data returned"}
