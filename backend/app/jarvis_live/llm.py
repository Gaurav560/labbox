"""OpenAI text generation for Jarvis: the Responses API, streamed (developers.openai.com/api/docs/guides/streaming-responses).
Text only: Jarvis never speaks with an OpenAI voice."""
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

import httpx

from ..config import get_settings

RESPONSES_URL = "https://api.openai.com/v1/responses"


@dataclass
class LlmUsage:
    input_tokens: int = 0
    cached_tokens: int = 0
    output_tokens: int = 0

    def cost_usd(self) -> float:
        s = get_settings()
        fresh = max(0, self.input_tokens - self.cached_tokens)
        return (fresh * s.JARVIS_PRICE_LLM_IN + self.cached_tokens * s.JARVIS_PRICE_LLM_CACHED
                + self.output_tokens * s.JARVIS_PRICE_LLM_OUT) / 1_000_000


@dataclass
class LlmResult:
    text: str = ""
    usage: LlmUsage = field(default_factory=LlmUsage)


class LlmError(Exception):
    pass


class OpenAiText:
    """Streams one reply. Usage: async for delta in llm.stream(...): ...; then llm.last holds the text and usage."""

    def __init__(self, client: httpx.AsyncClient | None = None):
        self._client = client
        self.last = LlmResult()

    async def stream(self, instructions: str, messages: list[dict], max_output_tokens: int | None = None) -> AsyncIterator[str]:
        s = get_settings()
        if not s.OPENAI_API_KEY:
            raise LlmError("OpenAI is not configured (OPENAI_API_KEY in backend/.env)")
        body = {"model": s.JARVIS_TEXT_MODEL, "instructions": instructions, "input": messages, "stream": True,
                "max_output_tokens": max_output_tokens or s.JARVIS_TEXT_MAX_OUTPUT_TOKENS, "store": False,
                "reasoning": {"effort": s.JARVIS_TEXT_REASONING}}
        self.last = LlmResult()
        client = self._client or httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=10.0))
        try:
            async with client.stream("POST", RESPONSES_URL, json=body,
                                     headers={"Authorization": f"Bearer {s.OPENAI_API_KEY}"}) as r:
                if r.status_code != 200:
                    detail = (await r.aread()).decode(errors="replace")[:300]
                    raise LlmError(f"OpenAI answered {r.status_code}: {detail}")
                async for line in r.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if not data or data == "[DONE]":
                        continue
                    ev = json.loads(data)
                    kind = ev.get("type")
                    if kind == "response.output_text.delta":
                        self.last.text += ev.get("delta", "")
                        yield ev.get("delta", "")
                    elif kind in ("response.completed", "response.incomplete"):  # incomplete: the token cap was reached
                        u = (ev.get("response") or {}).get("usage") or {}
                        self.last.usage = LlmUsage(u.get("input_tokens", 0),
                                                   (u.get("input_tokens_details") or {}).get("cached_tokens", 0),
                                                   u.get("output_tokens", 0))
                    elif kind in ("error", "response.failed"):
                        raise LlmError(json.dumps(ev)[:300])
        except httpx.HTTPError as e:
            raise LlmError(f"OpenAI could not be reached: {type(e).__name__}") from e
        finally:
            if self._client is None:
                await client.aclose()
