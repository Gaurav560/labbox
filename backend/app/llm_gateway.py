"""The LLM gateway (v2 spec 6.1): one safe door from lab code to language models.

Labs call model aliases (lab-chat, lab-chat-smart, lab-embed) with an OpenAI- or Anthropic-style
request and a per-user lab token. The gateway maps the alias to a real provider and model, enforces
the user's budget, logs every call, and keeps the real provider keys on the server.

It is its own small FastAPI app, served on a separate port (LLM_GATEWAY_PORT) so lab containers can
reach it through a relay without reaching the main API.
"""
import asyncio
import hashlib
import json
import logging
import math
import re
import socket
import time
from collections.abc import AsyncIterator
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse
import jwt
from jwt import PyJWTError as JWTError
from sqlalchemy import func
from sqlmodel import Session, col, select

from . import ai_resting, shared
from .config import get_settings
from .db import engine
from .models import LlmRequest, User, utcnow

log = logging.getLogger(__name__)

ALGORITHM = "HS256"
TOKEN_SCOPE = "llm"
TOKEN_DAYS = 30
LOG_CAP = 20_000  # characters of request and response kept per call
# USD per million tokens (input, output). Local and fake models are free; unknown models count as 0.
PRICES: dict[str, tuple[float, float]] = {
    "openai/gpt-6-luna": (0.10, 0.50),
    "openai/gpt-4o-mini": (0.15, 0.60),  # OpenAI switches it off on 14 January 2027
    "openai/gpt-4.1-mini": (0.40, 1.60),
    "openai/text-embedding-3-small": (0.02, 0.0),
    "gemini/gemini-2.0-flash": (0.10, 0.40),
}
UPSTREAMS = {  # OpenAI-compatible base URLs and the setting holding each key
    "openai": ("https://api.openai.com/v1", "OPENAI_API_KEY"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY"),
}


class GatewayError(Exception):
    """Becomes an OpenAI-shaped error response: {"error": {"message", "type", "code"}}."""

    def __init__(self, status: int, message: str, code: str, kind: str = "invalid_request_error"):
        super().__init__(message)
        self.status, self.message, self.code, self.kind = status, message, code, kind


# ---------- lab tokens ----------


def create_lab_token(user_id: int, lab_id: str) -> str:
    """The OPENAI_API_KEY a lab container gets: only valid at the gateway, for one user and lab."""
    exp = datetime.now(timezone.utc) + timedelta(days=TOKEN_DAYS)
    return jwt.encode({"sub": str(user_id), "scope": TOKEN_SCOPE, "lab": lab_id, "exp": exp}, get_settings().JWT_SECRET, algorithm=ALGORITHM)


class Identity:
    def __init__(self, user_id: int, lab_id: str):
        self.user_id, self.lab_id = user_id, lab_id


def identity_from_token(token: str) -> Identity | None:
    try:
        p = jwt.decode(token, get_settings().JWT_SECRET, algorithms=[ALGORITHM])
        if p.get("scope") != TOKEN_SCOPE:
            return None  # a login or preview token is never an LLM key, and the other way round
        return Identity(int(p["sub"]), str(p["lab"]))
    except (JWTError, KeyError, ValueError, TypeError):
        return None


def _token_from_request(request: Request) -> str:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return request.headers.get("x-api-key", "").strip()  # the Anthropic SDK sends its key here


def require_identity(request: Request) -> Identity:
    ident = identity_from_token(_token_from_request(request))
    if ident is None:
        raise GatewayError(401, "Invalid lab key. Use the OPENAI_API_KEY (or ANTHROPIC_API_KEY) your lab machine was given.", "invalid_api_key", "authentication_error")
    with Session(engine) as s:
        if s.get(User, ident.user_id) is None:
            raise GatewayError(401, "This lab key belongs to a user that no longer exists.", "invalid_api_key", "authentication_error")
    return ident


# ---------- budgets ----------

COMPLETION = "completion"  # editor completions have their own bucket, so typing never eats the tutor's budget
EMBEDDINGS = "embeddings"  # so do embeddings: a vector store embeds every document, and embeddings cost a fraction of chat


def tokens_used_today(user_id: int, bucket: str = "") -> int:
    """Tokens used since midnight UTC: editor completions (bucket "completion"), embeddings (bucket "embeddings"),
    or everything else."""
    start = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    in_bucket = LlmRequest.endpoint == bucket if bucket else col(LlmRequest.endpoint).not_in([COMPLETION, EMBEDDINGS])
    with Session(engine) as s:
        q = select(func.coalesce(func.sum(LlmRequest.prompt_tokens + LlmRequest.completion_tokens), 0)).where(
            LlmRequest.user_id == user_id, col(LlmRequest.created_at) >= start, in_bucket
        )
        return int(s.exec(q).one())


def check_budget(user_id: int, bucket: str = "") -> None:
    settings = get_settings()
    rpm, daily = {
        COMPLETION: (settings.LLM_COMPLETION_RPM, settings.LLM_COMPLETION_DAILY_TOKENS),
        EMBEDDINGS: (settings.LLM_EMBED_RPM, settings.LLM_EMBED_DAILY_TOKENS),
    }.get(bucket, (settings.LLM_RPM, settings.LLM_DAILY_TOKENS))
    key = f"ai:{user_id}:{bucket or 'chat'}"  # requests in the last minute, counted across every worker
    if shared.recent(key) >= rpm:
        raise GatewayError(429, f"Too many requests: the limit is {rpm} a minute. Wait a few seconds and try again.", "rate_limited", "rate_limit_error")
    used = tokens_used_today(user_id, bucket)
    if used >= daily:
        what = {COMPLETION: "code completion", EMBEDDINGS: "embedding"}.get(bucket, "AI budget")
        raise GatewayError(
            429,
            f"Your {what} for today is used up ({used:,} of {daily:,} tokens). It resets at midnight UTC.",
            "budget_exceeded",
            "rate_limit_error",
        )
    shared.hit(key)


def cap_max_tokens(body: dict[str, Any]) -> None:
    cap = get_settings().LLM_MAX_TOKENS
    for key in ("max_tokens", "max_completion_tokens"):
        if isinstance(body.get(key), int):
            body[key] = max(1, min(body[key], cap))
    if not any(k in body for k in ("max_tokens", "max_completion_tokens")):
        body["max_tokens"] = cap


# ---------- providers ----------


def resolve(alias: Any) -> tuple[str, str]:
    models = get_settings().llm_models
    if alias not in models:
        names = ", ".join(sorted(models)) or "none configured"
        raise GatewayError(400, f"Unknown model {alias!r}. Labs use model aliases: {names}.", "model_not_found")
    return models[alias]


def _base_and_key(provider: str) -> tuple[str, str]:
    settings = get_settings()
    if provider == "ollama":
        return settings.OLLAMA_URL.rstrip("/") + "/v1", "ollama"
    if provider in UPSTREAMS:
        base, key_name = UPSTREAMS[provider]
        key = getattr(settings, key_name, "")
        if not key:
            raise GatewayError(503, f"The {provider} provider has no key on the server.", "provider_not_configured", "server_error")
        return base, key
    raise GatewayError(503, f"Unknown provider {provider!r} in LLM_MODELS.", "provider_not_configured", "server_error")


# OpenAI's models from gpt-5 on refuse `max_tokens`, `stop` and the two penalties, and think before they answer unless
# told not to: hidden tokens the learner pays for, and while they think they refuse temperature and tools too. Labs send
# what every OpenAI-style client sends, so the gateway translates it (measured with gpt-6-luna, 24 December).
NEW_OPENAI = re.compile(r"gpt-([5-9]|\d\d)")


def stop_texts(provider: str, model: str, body: dict[str, Any]) -> list[str]:
    """The stop texts the gateway must apply itself, because the model refuses them."""
    if provider != "openai" or not NEW_OPENAI.match(model):
        return []
    stop = body.get("stop") or []
    return [stop] if isinstance(stop, str) else [s for s in stop if isinstance(s, str) and s]


def fit_model(provider: str, model: str, body: dict[str, Any]) -> dict[str, Any]:
    """The chat request as this model accepts it."""
    body = {**body, "model": model}
    if provider != "openai" or not NEW_OPENAI.match(model):
        return body
    if "max_tokens" in body:
        body.setdefault("max_completion_tokens", body["max_tokens"])
    body.setdefault("reasoning_effort", "none")
    return {k: v for k, v in body.items() if k not in ("max_tokens", "stop", "presence_penalty", "frequency_penalty")}


class StopCutter:
    """Ends one answer at the first stop text. A piece that may be the start of one waits for the next piece."""

    def __init__(self, stops: list[str]):
        self.stops, self.held, self.done = stops, "", False

    def feed(self, piece: str, last: bool = False) -> str:
        if self.done:
            return ""
        text = self.held + piece
        found = [i for i in (text.find(s) for s in self.stops) if i >= 0]
        if found:
            self.done, self.held = True, ""
            return text[: min(found)]
        keep = 0 if last else max((n for s in self.stops for n in range(1, len(s)) if text.endswith(s[:n])), default=0)
        self.held = text[len(text) - keep:]
        return text[: len(text) - keep]


def _fake_tokens(text: str) -> int:
    return max(1, math.ceil(len(text) / 4))


def fake_chat_reply(messages: list[dict[str, Any]]) -> str:
    """The fake provider's answer (tests replace this to script a model)."""
    last = next((m for m in reversed(messages) if m.get("role") == "user"), {"content": ""})
    content = last.get("content")
    text = content if isinstance(content, str) else " ".join(p.get("text", "") for p in content or [] if isinstance(p, dict))
    return f"Fake reply to: {text[:80]}"


def _fake_chat(model: str, body: dict[str, Any]) -> dict[str, Any]:
    messages = body.get("messages") or []
    reply = fake_chat_reply(messages)
    prompt = _fake_tokens(json.dumps(messages))
    completion = min(_fake_tokens(reply), body.get("max_tokens") or 10**6)
    return {
        "id": "chatcmpl-fake",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [{"index": 0, "message": {"role": "assistant", "content": reply}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": prompt, "completion_tokens": completion, "total_tokens": prompt + completion},
    }


def fake_code_completion(prompt: str, suffix: str) -> str:
    """The fake provider's code completion (tests replace this)."""
    return "pass"


def _fake_completion(model: str, body: dict[str, Any]) -> dict[str, Any]:
    text = fake_code_completion(str(body.get("prompt") or ""), str(body.get("suffix") or ""))
    prompt = _fake_tokens(str(body.get("prompt") or "") + str(body.get("suffix") or ""))
    return {
        "id": "cmpl-fake", "object": "text_completion", "created": int(time.time()), "model": model,
        "choices": [{"index": 0, "text": text, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": prompt, "completion_tokens": _fake_tokens(text), "total_tokens": prompt + _fake_tokens(text)},
    }


def _fake_embed(inputs: list[str]) -> dict[str, Any]:
    data = []
    for i, text in enumerate(inputs):
        digest = hashlib.sha256(text.encode()).digest()
        vec = [b / 255 - 0.5 for b in digest[:16]]
        norm = math.sqrt(sum(v * v for v in vec)) or 1
        data.append({"object": "embedding", "index": i, "embedding": [v / norm for v in vec]})
    tokens = sum(_fake_tokens(t) for t in inputs)
    return {"object": "list", "data": data, "model": "fake", "usage": {"prompt_tokens": tokens, "total_tokens": tokens}}


async def upstream_post(provider: str, model: str, path: str, body: dict[str, Any]) -> dict[str, Any]:
    if provider == "fake":
        if path == "/chat/completions":
            return _fake_chat(model, body)
        if path == "/completions":
            return _fake_completion(model, body)
        inputs = body.get("input")
        return _fake_embed([inputs] if isinstance(inputs, str) else list(inputs or []))
    base, key = _base_and_key(provider)
    chatting = path == "/chat/completions"
    payload = fit_model(provider, model, body) if chatting else {**body, "model": model}
    try:
        async with httpx.AsyncClient(timeout=get_settings().LLM_TIMEOUT_SECONDS) as client:
            r = await client.post(base + path, json=payload, headers={"Authorization": f"Bearer {key}"})
    except httpx.HTTPError as e:
        hint = " Is Ollama running? Start it with scripts/ollama.sh." if provider == "ollama" else ""
        raise GatewayError(502, f"Could not reach the model provider ({type(e).__name__}).{hint}", "upstream_unreachable", "server_error")
    if r.status_code >= 400:
        _resting_or_busy(provider, r.status_code, r.text)
        try:
            msg = r.json().get("error", {})
            msg = msg.get("message") if isinstance(msg, dict) else msg
        except ValueError:
            msg = r.text[:300]
        raise GatewayError(502 if r.status_code >= 500 else 400, f"The model provider said: {msg}", "upstream_error", "api_error")
    out = r.json()
    if chatting and (stops := stop_texts(provider, model, body)):
        for choice in out.get("choices") or []:
            cut = StopCutter(stops)
            choice["message"]["content"] = cut.feed(choice["message"].get("content") or "", last=True)
            choice["finish_reason"] = "stop" if cut.done else choice.get("finish_reason")
    return out


def _resting_or_busy(provider: str, status: int, text: str) -> None:
    """OpenAI out of credit (or its key gone), or rate limiting us: one calm message for the learner (ai_resting.py)."""
    if provider != "openai":
        return
    kind = ai_resting.kind_of(status, text)
    if kind == "resting":
        ai_resting.mark()
        raise GatewayError(503, ai_resting.MESSAGE, "ai_resting", "server_error")
    if kind == "busy":
        raise GatewayError(503, ai_resting.BUSY, "upstream_busy", "server_error")


async def upstream_stream(provider: str, model: str, body: dict[str, Any]) -> AsyncIterator[bytes]:
    """Yields the provider's SSE bytes as they arrive (fake: one chunk, then the usage, then [DONE])."""
    if provider == "fake":
        full = _fake_chat(model, body)
        text = full["choices"][0]["message"]["content"]
        base = {"id": "chatcmpl-fake", "object": "chat.completion.chunk", "created": full["created"], "model": model}
        yield f"data: {json.dumps({**base, 'choices': [{'index': 0, 'delta': {'role': 'assistant', 'content': text}, 'finish_reason': None}]})}\n\n".encode()
        yield f"data: {json.dumps({**base, 'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'stop'}]})}\n\n".encode()
        yield f"data: {json.dumps({**base, 'choices': [], 'usage': full['usage']})}\n\n".encode()
        yield b"data: [DONE]\n\n"
        return
    base_url, key = _base_and_key(provider)
    payload = {**fit_model(provider, model, body), "stream": True, "stream_options": {"include_usage": True}}
    async with httpx.AsyncClient(timeout=get_settings().LLM_TIMEOUT_SECONDS) as client:
        async with client.stream("POST", base_url + "/chat/completions", json=payload, headers={"Authorization": f"Bearer {key}"}) as r:
            if r.status_code >= 400:
                text = (await r.aread()).decode(errors="replace")
                _resting_or_busy(provider, r.status_code, text)
                raise GatewayError(502, f"The model provider said: {text[:300]}", "upstream_error", "api_error")
            async for chunk in r.aiter_bytes():
                yield chunk


# ---------- logging ----------


def cost_usd(provider: str, model: str, prompt: int, completion: int) -> float:
    pin, pout = PRICES.get(f"{provider}/{model}", (0.0, 0.0))
    return round((prompt * pin + completion * pout) / 1_000_000, 6)


def record(ident: Identity, endpoint: str, alias: str, target: tuple[str, str], started: float, request: Any,
           response: Any = None, usage: dict[str, Any] | None = None, status: int = 200, error: str | None = None) -> None:
    usage = usage or {}
    prompt = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
    completion = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
    from . import metrics

    metrics.count("labbox_ai_requests_total", alias=str(alias), status=str(status))
    row = LlmRequest(
        user_id=ident.user_id,
        lab_id=ident.lab_id,
        endpoint=endpoint,
        alias=str(alias),
        model=f"{target[0]}/{target[1]}",
        prompt_tokens=prompt,
        completion_tokens=completion,
        cost_usd=cost_usd(target[0], target[1], prompt, completion),
        latency_ms=int((time.monotonic() - started) * 1000),
        status=status,
        error=error,
        request_json=json.dumps(request, default=str)[:LOG_CAP],
        response_json=(response if isinstance(response, str) else json.dumps(response, default=str))[:LOG_CAP] if response is not None else "",
    )
    with Session(engine) as s:
        s.add(row)
        s.commit()


# ---------- the core calls (also used by the tutor) ----------


async def chat(ident: Identity, body: dict[str, Any], endpoint: str = "chat") -> dict[str, Any]:
    """A non-streaming chat completion with budget checks and logging. Raises GatewayError."""
    alias = body.get("model")
    target = resolve(alias)
    check_budget(ident.user_id, COMPLETION if endpoint == COMPLETION else "")  # editor completions: their own bucket
    cap_max_tokens(body)
    started = time.monotonic()
    try:
        out = await upstream_post(*target, "/chat/completions", body)
    except GatewayError as e:
        record(ident, endpoint, alias, target, started, body, status=e.status, error=e.message)
        raise
    record(ident, endpoint, alias, target, started, body, out, out.get("usage"))
    return {**out, "model": alias}


async def completions(ident: Identity, body: dict[str, Any], endpoint: str = "completion") -> dict[str, Any]:
    """Legacy text completion with an optional suffix (fill in the middle), for code completion."""
    alias = body.get("model")
    target = resolve(alias)
    check_budget(ident.user_id, COMPLETION if endpoint == COMPLETION else "")
    cap_max_tokens(body)
    started = time.monotonic()
    try:
        out = await upstream_post(*target, "/completions", body)
    except GatewayError as e:
        record(ident, endpoint, alias, target, started, body, status=e.status, error=e.message)
        raise
    record(ident, endpoint, alias, target, started, body, out, out.get("usage"))
    return {**out, "model": alias}


async def embeddings(ident: Identity, body: dict[str, Any]) -> dict[str, Any]:
    alias = body.get("model")
    target = resolve(alias)
    check_budget(ident.user_id, EMBEDDINGS)
    started = time.monotonic()
    try:
        out = await upstream_post(*target, "/embeddings", body)
    except GatewayError as e:
        record(ident, "embeddings", alias, target, started, body, status=e.status, error=e.message)
        raise
    summary = {"data": f"{len(out.get('data', []))} vector(s)", "usage": out.get("usage")}
    record(ident, "embeddings", alias, target, started, body, summary, out.get("usage"))
    return {**out, "model": alias}


async def chat_stream(ident: Identity, body: dict[str, Any]) -> AsyncIterator[bytes]:
    alias = body.get("model")
    target = resolve(alias)
    check_budget(ident.user_id)
    cap_max_tokens(body)
    started = time.monotonic()
    text, usage, buffer = [], None, b""
    stops, cutters = stop_texts(*target, body), {}

    async def gen() -> AsyncIterator[bytes]:
        nonlocal usage, buffer
        noted = False
        try:
            async for chunk in upstream_stream(*target, body):
                buffer += chunk
                while b"\n\n" in buffer:  # parse whole SSE events to collect the text and the usage
                    event, buffer = buffer.split(b"\n\n", 1)
                    line = event.decode(errors="replace").strip()
                    if line.startswith("data:") and line != "data: [DONE]":
                        try:
                            data = json.loads(line[5:])
                        except ValueError:
                            continue
                        usage = data.get("usage") or usage
                        for ch in data.get("choices") or []:
                            delta = ch.get("delta") or {}
                            if stops:
                                cut = cutters.setdefault(ch.get("index", 0), StopCutter(stops))
                                piece = cut.feed(delta.get("content") or "", last=bool(ch.get("finish_reason")))
                                if piece or delta.get("content"):
                                    ch["delta"] = delta = {**delta, "content": piece}
                                if cut.done and ch.get("finish_reason"):
                                    ch["finish_reason"] = "stop"
                            text.append(delta.get("content") or "")
                        data["model"] = alias
                        yield f"data: {json.dumps(data)}\n\n".encode()
                    elif line:
                        yield (line + "\n\n").encode()
            noted = True
            record(ident, "chat", alias, target, started, body, "".join(text), usage)
        except GatewayError as e:
            noted = True
            record(ident, "chat", alias, target, started, body, status=e.status, error=e.message)
            yield f"data: {json.dumps({'error': {'message': e.message, 'type': e.kind, 'code': e.code}})}\n\n".encode()
        finally:
            # The program stopped reading (Ctrl+C, a break in its loop), or the provider broke off: the provider still bills what
            # it read and wrote, and its own count comes only with the last piece. So this is counted by its length.
            if not noted:
                said = "".join(text)
                about = usage or {"prompt_tokens": _fake_tokens(json.dumps(body.get("messages") or [])), "completion_tokens": _fake_tokens(said) if said else 0}
                record(ident, "chat", alias, target, started, body, said, about, status=499, error="The answer was not read to its end")

    return gen()


# ---------- Anthropic Messages, translated to and from chat completions ----------


def _anthropic_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    return "".join(b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text")


async def messages(ident: Identity, body: dict[str, Any]) -> dict[str, Any]:
    if body.get("stream"):
        raise GatewayError(400, "Streaming is not supported on the Anthropic endpoint yet; use stream=False.", "stream_not_supported")
    chat_messages = []
    if body.get("system"):
        chat_messages.append({"role": "system", "content": _anthropic_text(body["system"])})
    for m in body.get("messages") or []:
        chat_messages.append({"role": m.get("role", "user"), "content": _anthropic_text(m.get("content"))})
    req = {"model": body.get("model"), "messages": chat_messages, "max_tokens": body.get("max_tokens") or get_settings().LLM_MAX_TOKENS}
    for key in ("temperature", "top_p"):
        if key in body:
            req[key] = body[key]
    if body.get("stop_sequences"):
        req["stop"] = body["stop_sequences"]
    out = await chat(ident, req, endpoint="messages")
    choice = (out.get("choices") or [{}])[0]
    usage = out.get("usage") or {}
    return {
        "id": "msg_" + str(out.get("id", "lab"))[-24:],
        "type": "message",
        "role": "assistant",
        "model": body.get("model"),
        "content": [{"type": "text", "text": (choice.get("message") or {}).get("content") or ""}],
        "stop_reason": "max_tokens" if choice.get("finish_reason") == "length" else "end_turn",
        "stop_sequence": None,
        "usage": {"input_tokens": usage.get("prompt_tokens", 0), "output_tokens": usage.get("completion_tokens", 0)},
    }


# ---------- request history (`lab requests`) ----------


def recent(ident: Identity, limit: int = 10) -> list[LlmRequest]:
    with Session(engine) as s:
        q = select(LlmRequest).where(LlmRequest.user_id == ident.user_id).order_by(col(LlmRequest.id).desc()).limit(limit)
        return list(s.exec(q).all())


def requests_table(rows: list[LlmRequest], used: int) -> str:
    settings = get_settings()
    lines = [f"{'time (UTC)':19}  {'model':15} {'kind':10} {'in':>6} {'out':>6} {'ms':>6}  {'cost $':>9}  status"]
    for r in reversed(rows):
        status = "ok" if r.status == 200 else f"{r.status} {(r.error or '')[:40]}"
        lines.append(f"{r.created_at:%Y-%m-%d %H:%M:%S}  {r.alias[:15]:15} {r.endpoint[:10]:10} {r.prompt_tokens:>6} {r.completion_tokens:>6} {r.latency_ms:>6}  {r.cost_usd:>9.6f}  {status}")
    if not rows:
        lines.append("(no requests yet)")
    lines.append(f"\nTokens used today: {used:,} of {settings.LLM_DAILY_TOKENS:,}. `lab requests --last` shows the full last request.")
    return "\n".join(lines) + "\n"


# ---------- the app ----------

gateway_app = FastAPI(title="LabBox LLM gateway", docs_url=None, redoc_url=None, openapi_url=None)


@gateway_app.exception_handler(GatewayError)
async def _gateway_error(_: Request, e: GatewayError) -> JSONResponse:
    return JSONResponse({"error": {"message": e.message, "type": e.kind, "code": e.code}}, status_code=e.status)


async def _json_body(request: Request) -> dict[str, Any]:
    try:
        body = await request.json()
    except ValueError:
        raise GatewayError(400, "The request body must be JSON.", "invalid_json")
    if not isinstance(body, dict):
        raise GatewayError(400, "The request body must be a JSON object.", "invalid_json")
    return body


@gateway_app.get("/llm/health")
async def health() -> dict[str, Any]:
    return {"ok": True, "models": sorted(get_settings().llm_models)}


@gateway_app.get("/llm/v1/models")
async def list_models(ident: Identity = Depends(require_identity)) -> dict[str, Any]:
    return {"object": "list", "data": [{"id": a, "object": "model", "owned_by": "labbox"} for a in sorted(get_settings().llm_models)]}


@gateway_app.post("/llm/v1/chat/completions")
async def chat_completions(request: Request, ident: Identity = Depends(require_identity)):
    body = await _json_body(request)
    if body.get("stream"):
        body.pop("stream", None)
        body.pop("stream_options", None)
        return StreamingResponse(await chat_stream(ident, body), media_type="text/event-stream")
    return await chat(ident, body)


@gateway_app.post("/llm/v1/completions")
async def text_completions(request: Request, ident: Identity = Depends(require_identity)):
    body = await _json_body(request)
    if body.get("stream"):
        raise GatewayError(400, "Streaming is not supported on /completions; use stream=False.", "stream_not_supported")
    return await completions(ident, body)


@gateway_app.post("/llm/v1/embeddings")
async def create_embeddings(request: Request, ident: Identity = Depends(require_identity)):
    return await embeddings(ident, await _json_body(request))


@gateway_app.post("/llm/anthropic/v1/messages")
async def anthropic_messages(request: Request, ident: Identity = Depends(require_identity)):
    return await messages(ident, await _json_body(request))


@gateway_app.get("/llm/requests")
async def my_requests(format: str = "text", last: bool = False, ident: Identity = Depends(require_identity)):
    rows = await asyncio.to_thread(recent, ident, 1 if last else 10)
    if last:
        if not rows:
            return PlainTextResponse("(no requests yet)\n")
        r = rows[0]
        return PlainTextResponse(f"{r.created_at:%Y-%m-%d %H:%M:%S} UTC  {r.alias} -> {r.model}  {r.prompt_tokens} in, {r.completion_tokens} out\n\n"
                                 f"--- request ---\n{r.request_json}\n\n--- response ---\n{r.response_json or r.error or ''}\n")
    if format == "json":
        return [r.model_dump(exclude={"user_id", "request_json", "response_json"}, mode="json") for r in rows]
    used = await asyncio.to_thread(tokens_used_today, ident.user_id)
    return PlainTextResponse(requests_table(rows, used))


# ---------- serving it next to the main API ----------


def bind_host() -> str:
    """Where the gateway listens: LLM_GATEWAY_HOST, else the Docker bridge address (reachable by the lab
    relays, not by the outside world), else localhost."""
    host = get_settings().LLM_GATEWAY_HOST
    if host:
        return host
    try:
        from . import containers

        cfg = containers.client().networks.get("bridge").attrs["IPAM"]["Config"]
        return next(c["Gateway"] for c in cfg if c.get("Gateway"))
    except Exception:
        return "127.0.0.1"


# The day OpenAI switches a model off (developers.openai.com/api/docs/deprecations, read on 24 December 2026).
MODEL_ENDS = {"gpt-4o-mini": "2027-01-14", "gpt-4o": "2027-01-14", "gpt-4.1": "2027-01-14", "gpt-4.1-mini": "2027-01-14",
              "gpt-4o-mini-tts": "2027-01-06", "gpt-image-2": "2027-02-10", "gpt-4o-mini-transcribe": "2027-02-26"}


def ending_models() -> list[str]:
    """Settings that name a model with an end date: on that day every AI lab behind it would stop. Logged at start-up,
    since a server's .env can still name a model that the code left long ago."""
    s = get_settings()
    named = {f"LLM_MODELS ({alias})": model for alias, (provider, model) in s.llm_models.items() if provider == "openai"}
    named |= {k: getattr(s, k) for k in ("CUSTOM_LAB_MODEL", "OPENAI_IMAGE_MODEL", "JARVIS_CAPTION_MODEL", "JARVIS_STT_MODEL",
                                         "JARVIS_TRANSCRIBE_MODEL", "JARVIS_MODEL") if hasattr(s, k)}
    return [f"{where} is {model}, which OpenAI switches off on {MODEL_ENDS[model]}" for where, model in named.items() if model in MODEL_ENDS]


# How long an idle connection stays open. A server that closes one in the very moment a program sends its next question on it
# leaves that program with "Server disconnected without sending a response". uvicorn's 5 seconds are also httpx's own: of 20
# questions that came 5.05 seconds after the one before (somebody read the answer and typed "y"), 8 ended that way (measured,
# 25 December). Longer than any client waits by itself: httpx 5 s, Java 30 s, Go 90 s.
KEEP_OPEN_SECONDS = 120


def server_config(host: str) -> Any:  # a uvicorn.Config
    import uvicorn

    return uvicorn.Config(gateway_app, host=host, port=get_settings().LLM_GATEWAY_PORT, log_level="warning", lifespan="off",
                          timeout_keep_alive=KEEP_OPEN_SECONDS)


async def serve() -> None:
    import uvicorn

    settings = get_settings()
    host = await asyncio.to_thread(bind_host)
    config = server_config(host)
    log.info("LLM gateway on http://%s:%d (models: %s)", host, settings.LLM_GATEWAY_PORT, ", ".join(sorted(settings.llm_models)))
    for line in ending_models():
        log.warning("%s. Set another model.", line)
    try:
        # SO_REUSEPORT: with several uvicorn workers, each one serves the gateway on the same port and the
        # kernel spreads lab requests over them (budgets are shared through app/shared.py).
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        sock.bind((host, settings.LLM_GATEWAY_PORT))
        sock.listen(2048)
        sock.setblocking(False)
        await uvicorn.Server(config).serve(sockets=[sock])
    except (OSError, SystemExit) as e:  # port taken: the main API keeps running without the gateway
        log.error("LLM gateway could not start on %s:%d: %s", host, settings.LLM_GATEWAY_PORT, e)
