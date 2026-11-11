import asyncio
import json

from pydantic import BaseModel, Field

from app.ai.gemini_client import generate_structured
from app.ai.prompts import GROUNDING, grounded_prompt
from app.ai.usage import usage_callback
from app.config import get_settings


class QueryArgs(BaseModel):
    query: str = Field(max_length=500)


class FetchArgs(BaseModel):
    url: str = Field(max_length=2000)


class NoArgs(BaseModel):
    pass


TOOL_ARGS = {"memory_search": QueryArgs, "web_search": QueryArgs, "web_fetch": FetchArgs,
             "osm_nearby": NoArgs, "open_data": NoArgs}


async def agent_call(name, instruction, schema, data, *, run_id, memory, trace, tools=None):
    """Native Gemini tool loop, followed by a Pydantic-validated structured decision."""
    settings = get_settings()
    token = usage_callback.set(lambda count: memory.trackTokenUsage(run_id, count))
    results = []
    try:
        if tools:
            from google import genai
            from google.genai import types
            client = genai.Client(api_key=settings.gemini_api_key.get_secret_value(), http_options=types.HttpOptions(timeout=int(settings.gemini_timeout_seconds*1000)))
            declarations = [types.FunctionDeclaration(name=key, description=f"Research read tool: {key}", parameters_json_schema=TOOL_ARGS[key].model_json_schema()) for key in tools]
            contents = [types.Content(role="user", parts=[types.Part.from_text(text=grounded_prompt(instruction, data))])]
            calls_used = 0
            try:
                for _ in range(5):
                    response = await asyncio.wait_for(client.aio.models.generate_content(model=settings.gemini_model, contents=contents,
                        config=types.GenerateContentConfig(system_instruction=GROUNDING + "Always memory_search first. Never request or infer inspector scores. Public sources only.",
                            tools=[types.Tool(function_declarations=declarations)], automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True))), settings.gemini_timeout_seconds)
                    if response.usage_metadata:
                        await memory.trackTokenUsage(run_id, response.usage_metadata.total_token_count or 0)
                    if not response.function_calls:
                        break
                    contents.append(response.candidates[0].content)
                    parts = []
                    for call in response.function_calls[:4]:
                        if calls_used >= settings.research_max_tool_calls:
                            break
                        calls_used += 1
                        try:
                            if call.name not in tools:
                                raise ValueError("Unknown tool")
                            args = TOOL_ARGS[call.name].model_validate(call.args or {}).model_dump()
                            output = await tools[call.name](**args)
                        except Exception as exc:
                            output = {"missing": True, "reason": type(exc).__name__}
                        results.append({"tool": call.name, "result": output})
                        await trace(name, "tool_call", {"tool": call.name, "inputSummary": dict(call.args or {}),
                            "resultSummary": str(output)[:500], "memoryHits": len(output) if call.name == "memory_search" and isinstance(output, list) else 0})
                        parts.append(types.Part.from_function_response(name=call.name, response={"result": json.loads(json.dumps(output, default=str))}))
                    if not parts:
                        break
                    contents.append(types.Content(role="tool", parts=parts))
            finally:
                await client.aio.aclose()
                client.close()
        output = await generate_structured(grounded_prompt(instruction, {"data": data, "toolResults": results}), schema, context=data)
        await trace(name, "decision", {"tool": "gemini", "resultSummary": output.model_dump(mode="json"), "memoryHits": 0})
        return output, results
    finally:
        usage_callback.reset(token)
