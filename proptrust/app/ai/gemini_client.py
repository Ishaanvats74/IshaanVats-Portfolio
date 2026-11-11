import asyncio
import logging
import time

from pydantic import ValidationError

from app.ai import mock
from app.ai.prompts import repair_prompt
from app.ai.schemas import InspectionDraft
from app.ai.usage import usage_callback
from app.config import get_settings
from app.errors import fail

logger = logging.getLogger(__name__)


async def generate_structured(prompt, schema, *, context, image_inputs=None):
    settings = get_settings()
    if settings.gemini_mock:
        callback = usage_callback.get()
        if callback:
            await callback(0)
        return schema.model_validate(mock.structured(schema, context).model_dump())
    if not settings.gemini_api_key.get_secret_value():
        fail("ai_unavailable", "Gemini is not configured. Continue with manual entry.", 503)
    from google import genai
    from google.genai import types

    started = time.monotonic()
    client = genai.Client(api_key=settings.gemini_api_key.get_secret_value(),
                         http_options=types.HttpOptions(timeout=int(settings.gemini_timeout_seconds * 1000),
                                                        retry_options=types.HttpRetryOptions(attempts=1)))
    try:
        repaired = False
        for attempt in range(3):
            try:
                response = await asyncio.wait_for(client.aio.models.generate_content(
                    model=settings.gemini_model, contents=([repair_prompt(prompt) if repaired else prompt] +
                        [types.Part.from_bytes(data=data, mime_type=mime) for data, mime in image_inputs]) if image_inputs else (repair_prompt(prompt) if repaired else prompt),
                    config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=schema)),
                    timeout=settings.gemini_timeout_seconds)
                callback = usage_callback.get()
                if callback and getattr(response, "usage_metadata", None):
                    await callback(response.usage_metadata.total_token_count or 0)
                try:
                    return schema.model_validate_json(response.text or "")
                except ValidationError:
                    if repaired:
                        fail("ai_invalid_output", "AI returned invalid structured data twice. Continue with manual entry.", 502)
                    repaired = True
            except (asyncio.TimeoutError, OSError):
                if attempt == 2:
                    fail("ai_timeout", "Gemini is unavailable. Continue with manual entry.", 503)
            except Exception as exc:
                from fastapi import HTTPException
                if isinstance(exc, HTTPException):
                    raise
                # SDK exceptions may contain prompts/credentials: do not log their text.
                if attempt == 2:
                    fail("ai_unavailable", "Gemini request failed. Continue with manual entry.", 503)
            await asyncio.sleep(0.25 * 2**attempt)
        fail("ai_invalid_output", "AI output could not be validated. Continue with manual entry.", 502)
    finally:
        await client.aio.aclose()
        client.close()
        logger.info("gemini latency_ms=%d schema=%s", (time.monotonic() - started) * 1000, schema.__name__)
