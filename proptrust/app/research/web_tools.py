import asyncio
import hashlib
import ipaddress
import socket
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup

from app.config import get_settings

USER_AGENT = "PropTrustResearch/1.0"


async def public_url(url):
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.port not in (None, 443):
        raise ValueError("Only public HTTPS URLs are accepted")
    addresses = await asyncio.get_running_loop().getaddrinfo(parsed.hostname, 443, type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(address[4][0]).is_global for address in addresses):
        raise ValueError("Private network URLs are not allowed")
    return url


async def web_fetch(url):
    settings = get_settings()
    await public_url(url)
    async with httpx.AsyncClient(timeout=settings.external_timeout_seconds, headers={"User-Agent": USER_AGENT}, follow_redirects=False) as client:
        robots_url = urljoin(url, "/robots.txt")
        robots = await client.get(robots_url)
        if robots.status_code not in (200, 404):
            return {"url": url, "missing": True, "reason": "Robots policy could not be verified"}
        if robots.status_code == 200:
            parser = RobotFileParser()
            parser.parse(robots.text.splitlines())
            if not parser.can_fetch(USER_AGENT, url):
                return {"url": url, "missing": True, "reason": "Robots policy disallows fetching"}
        async with client.stream("GET", url) as response:
            if response.is_redirect:
                return {"url": url, "missing": True, "reason": "Redirect requires a separate validated fetch"}
            response.raise_for_status()
            if "text/" not in response.headers.get("content-type", "") and "json" not in response.headers.get("content-type", ""):
                return {"url": url, "missing": True, "reason": "Unsupported source format"}
            body = bytearray()
            async for chunk in response.aiter_bytes():
                body.extend(chunk)
                if len(body) > settings.research_max_source_bytes:
                    return {"url": url, "missing": True, "reason": "Source exceeded size limit"}
        soup = BeautifulSoup(body.decode("utf-8", errors="replace"), "html.parser")
        published = None
        metadata = soup.find("meta", attrs={"property": "article:published_time"}) or soup.find("meta", attrs={"name": "date"})
        if metadata and metadata.get("content"):
            try:
                parsed = datetime.fromisoformat(str(metadata["content"]).replace("Z", "+00:00"))
                parsed = parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed
                if parsed <= datetime.now(timezone.utc):
                    published = parsed
            except ValueError:
                pass
        for tag in soup(["script", "style", "nav", "header", "footer"]):
            tag.decompose()
        text = " ".join(soup.get_text(" ", strip=True).split())[:30000]
        return {"url": url, "text": text, "publishedAt": published, "contentHash": hashlib.sha256(text.encode()).hexdigest()}


async def web_search(query):
    settings = get_settings()
    if not settings.web_search_api_key.get_secret_value():
        return {"results": [], "missing": True, "reason": "WEB_SEARCH_API_KEY is not configured"}
    async with httpx.AsyncClient(timeout=settings.external_timeout_seconds) as client:
        response = await client.get("https://api.search.brave.com/res/v1/web/search", params={"q": query, "count": 4},
            headers={"Accept": "application/json", "X-Subscription-Token": settings.web_search_api_key.get_secret_value()})
        response.raise_for_status()
        return {"results": [{"url": r["url"], "title": r.get("title", ""), "description": r.get("description", "")} for r in response.json().get("web", {}).get("results", [])]}


async def entity_candidates(prop):
    async with httpx.AsyncClient(timeout=get_settings().external_timeout_seconds, headers={"User-Agent": USER_AGENT}) as client:
        response = await client.get("https://nominatim.openstreetmap.org/search", params={"q": f"{prop['title']} {prop['address']} {prop['city']}", "format": "jsonv2", "limit": 4})
        response.raise_for_status()
        return [{"id": f"osm-{r['osm_type']}-{r['osm_id']}", "name": r.get("name", prop["title"]), "address": r["display_name"],
            "sourceUrl": f"https://www.openstreetmap.org/{r['osm_type']}/{r['osm_id']}", "lat": float(r["lat"]), "lng": float(r["lon"])} for r in response.json()]


async def open_data(prop, kind="air_quality"):
    if kind != "air_quality" or prop.get("lat") is None:
        return {"missing": True, "reason": "No property-specific flood dataset is configured or coordinates are missing"}
    url = "https://air-quality-api.open-meteo.com/v1/air-quality"
    async with httpx.AsyncClient(timeout=get_settings().external_timeout_seconds) as client:
        response = await client.get(url, params={"latitude": prop["lat"], "longitude": prop["lng"], "current": "pm2_5,pm10,us_aqi"})
        response.raise_for_status()
        return {"url": str(response.url), "data": response.json(), "factor": "other", "limitation": "Regional modeled outdoor air data, not an indoor or building observation"}
