import asyncio
import json
import logging
import re
from typing import Protocol

import httpx
import jsonschema

from app.config import get_settings
from app.db import now, public

logger = logging.getLogger(__name__)


class MemoryStore(Protocol):
    async def search(self, query, scope): ...
    async def add(self, item, scope): ...
    async def promote(self, id): ...
    async def getAll(self, scope): ...
    async def update(self, id, patch): ...
    async def trackTokenUsage(self, runId, tokens): ...


class LocalMemoryStore:
    def __init__(self, db):
        self.db = db

    async def search(self, query, scope):
        return [public(item) async for item in self.db.agent_memory.find({"scope": scope, "item.status": "verified", "promoted": True,
            "$or": [{"item.factor": query}, {"item.claim": {"$regex": re.escape(query), "$options": "i"}}]}).limit(30)]

    async def add(self, item, scope):
        # Only evidence is accepted. Inspector scores and notes never enter shared memory.
        from app.research.models import EvidenceItem
        item = EvidenceItem.model_validate(item).model_dump(mode="json")
        if item["propertyId"] != scope:
            raise ValueError("Memory property scope mismatch")
        await self.db.agent_memory.update_one({"_id": item["id"]}, {"$set": {"scope": scope, "item": item, "promoted": False,
            "updatedAt": now(), "isSample": item["isSample"]}}, upsert=True)
        return item["id"]

    async def promote(self, id):
        evidence = await self.db.evidence_items.find_one({"_id": id, "status": "verified", "agent": "Researcher"})
        if not evidence:
            raise ValueError("Only Critic-verified evidence can be promoted")
        await self.db.agent_memory.update_one({"_id": id}, {"$set": {"promoted": True, "item.status": "verified", "item.criticNote": evidence["criticNote"]}})

    async def getAll(self, scope):
        return [public(item) async for item in self.db.agent_memory.find({"scope": scope, "promoted": True, "item.status": "verified"}).sort("_id", 1)]

    async def update(self, id, patch):
        allowed = {key: value for key, value in patch.items() if key in ("status", "criticNote", "confidence", "publishedAt")}
        await self.db.agent_memory.update_one({"_id": id}, {"$set": {f"item.{key}": value for key, value in allowed.items()}})

    async def trackTokenUsage(self, runId, tokens):
        await self.db.research_runs.update_one({"_id": runId}, {"$inc": {"tokensUsed": tokens}})


class MekoMemoryStore(LocalMemoryStore):
    """Real MCP transport; all writes mirrored and all reads property-filtered locally."""
    async def call(self, name, arguments):
        from mcp import ClientSession
        from mcp.client.streamable_http import streamable_http_client
        settings = get_settings()
        if not settings.meko_api_key.get_secret_value() or not settings.meko_datapack_id:
            raise RuntimeError("Meko credentials are missing")
        async with asyncio.timeout(settings.meko_timeout_seconds):
            async with httpx.AsyncClient(headers={"Authorization": "Bearer " + settings.meko_api_key.get_secret_value()},
                                         timeout=settings.meko_timeout_seconds) as http:
                async with streamable_http_client(settings.meko_url, http_client=http) as (read, write, _):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        catalog = await session.list_tools()
                        tool = next((tool for tool in catalog.tools if tool.name == name), None)
                        if not tool:
                            raise RuntimeError("Meko tool unavailable")
                        payload = {**arguments, "datapack_id": settings.meko_datapack_id}
                        fields = tool.inputSchema.get("properties", {})
                        payload = {key: value for key, value in payload.items() if key in fields and value is not None}
                        jsonschema.validate(payload, tool.inputSchema)
                        result = await session.call_tool(name, payload)
                        if result.isError:
                            raise RuntimeError("Meko tool failed")
                        data = result.structuredContent
                        if data is None:
                            data = json.loads("".join(block.text for block in result.content if hasattr(block, "text")))
                        if isinstance(data, dict) and (data.get("error") or isinstance(data.get("detail"), dict)):
                            raise RuntimeError("Meko returned an error")
                        return data

    async def conversation(self, scope):
        record = await self.db.memory_scopes.find_one({"_id": scope})
        if record and record.get("conversationId"):
            return record["conversationId"]
        data = await self.call("conversation_create", {"title": f"PropTrust property {scope}", "agent_id": "proptrust-research", "metadata": {"propertyId": scope}})
        conversation_id = data.get("conversation_id") or data.get("id") or (data.get("conversation") or {}).get("id")
        if not conversation_id:
            raise RuntimeError("Meko returned no conversation ID")
        await self.db.memory_scopes.update_one({"_id": scope}, {"$set": {"conversationId": conversation_id}}, upsert=True)
        return conversation_id

    async def search(self, query, scope):
        await self.call("memory_search", {"query": f"PropTrust propertyId={scope}: {query}", "agent_id": "proptrust-research",
                                          "conversation_id": await self.conversation(scope), "limit": 10})
        # Meko is a recall index, not a trust boundary. Return only mirrored, verified same-property items.
        return await super().search(query, scope)

    async def add(self, item, scope):
        local_id = await super().add(item, scope)
        data = await self.call("memory_add", {"text": json.dumps(item, default=str), "agent_id": "proptrust-research",
            "conversation_id": await self.conversation(scope), "run_id": item["runId"], "metadata": {"propertyId": scope, "evidenceId": item["id"]}})
        remote_id = data.get("memory_id") or data.get("id")
        if not remote_id and data.get("results"):
            remote_id = data["results"][0].get("id")
        if not remote_id:
            raise RuntimeError("Meko did not return a memory ID")
        await self.db.agent_memory.update_one({"_id": local_id}, {"$set": {"remoteId": remote_id}})
        return local_id

    async def promote(self, id):
        evidence = await self.db.evidence_items.find_one({"_id": id, "status": "verified"})
        if not evidence:
            raise ValueError("Only Critic-verified evidence can be promoted")
        memory = await self.db.agent_memory.find_one({"_id": id})
        if not memory or not memory.get("remoteId"):
            raise RuntimeError("Meko memory mirror missing")
        await self.call("memory_promote", {"memory_ids": [memory["remoteId"]], "agent_id": "proptrust-research",
                                           "conversation_id": await self.conversation(evidence["propertyId"])})
        await super().promote(id)

    async def getAll(self, scope):
        await self.call("memory_get_all", {"agent_id": "proptrust-research", "promoted": True, "conversation_id": await self.conversation(scope)})
        return await super().getAll(scope)

    async def update(self, id, patch):
        await super().update(id, patch)
        memory = await self.db.agent_memory.find_one({"_id": id})
        if memory and memory.get("remoteId"):
            await self.call("memory_update", {"memory_id": memory["remoteId"], "text": json.dumps(memory["item"], default=str),
                "agent_id": "proptrust-research", "conversation_id": await self.conversation(memory["scope"])})

    async def trackTokenUsage(self, runId, tokens):
        # The failover facade records usage locally exactly once.
        run = await self.db.research_runs.find_one({"_id": runId})
        await self.call("track_token_usage", {"conversation_id": await self.conversation(run["propertyId"]), "name": "proptrust-research",
            "input_tokens": tokens, "output_tokens": 0, "total_tokens": tokens, "model": get_settings().gemini_model})


class ResilientMemoryStore:
    def __init__(self, db):
        self.db = db
        self.local = LocalMemoryStore(db)
        self.remote = MekoMemoryStore(db)
        self.degraded = False

    async def invoke(self, method, *args):
        if method == "trackTokenUsage":
            await self.local.trackTokenUsage(*args)
        if get_settings().memory_backend == "meko" and not self.degraded:
            try:
                result = await getattr(self.remote, method)(*args)
                await self.db.system_state.update_one({"_id": "memory"}, {"$set": {"memoryBackend": "meko", "mekoHealthy": True, "updatedAt": now()}}, upsert=True)
                return result
            except Exception as exc:
                self.degraded = True
                logger.warning("meko_fallback operation=%s error_type=%s", method, type(exc).__name__)
                await self.db.system_state.update_one({"_id": "memory"}, {"$set": {"memoryBackend": "local", "mekoHealthy": False, "updatedAt": now()}}, upsert=True)
        if method != "trackTokenUsage":
            return await getattr(self.local, method)(*args)

    async def search(self, query, scope): return await self.invoke("search", query, scope)
    async def add(self, item, scope): return await self.invoke("add", item, scope)
    async def promote(self, id): return await self.invoke("promote", id)
    async def getAll(self, scope): return await self.invoke("getAll", scope)
    async def update(self, id, patch): return await self.invoke("update", id, patch)
    async def trackTokenUsage(self, runId, tokens): return await self.invoke("trackTokenUsage", runId, tokens)
