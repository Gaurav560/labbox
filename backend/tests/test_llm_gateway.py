"""The LLM gateway (Phase E) with the fake provider: aliases, lab tokens, budgets, logging, the
OpenAI and Anthropic shapes, streaming, and `lab requests`. No Docker, no real models."""
import asyncio
import json
import uuid

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app import llm_gateway, shared
from app.auth import create_scoped_token, create_token
from app.config import get_settings
from app.db import engine, init_db
from app.llm_gateway import create_lab_token, gateway_app
from app.models import LlmRequest, User


@pytest.fixture
def user() -> User:
    init_db()
    with Session(engine) as s:
        u = User(username=f"llm{uuid.uuid4().hex[:8]}", password_hash="x")
        s.add(u)
        s.commit()
        s.refresh(u)
    shared.forget_hits()
    return u


@pytest.fixture
def gw() -> TestClient:
    return TestClient(gateway_app)


def auth(u: User, lab: str = "ai-lab") -> dict[str, str]:
    return {"Authorization": f"Bearer {create_lab_token(u.id, lab)}"}


def rows(u: User) -> list[LlmRequest]:
    with Session(engine) as s:
        return list(s.exec(select(LlmRequest).where(LlmRequest.user_id == u.id).order_by(LlmRequest.id)).all())


def test_chat_with_an_alias_is_logged(gw: TestClient, user: User):
    r = gw.post("/llm/v1/chat/completions", headers=auth(user), json={"model": "lab-chat", "messages": [{"role": "user", "content": "hello there"}]})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["model"] == "lab-chat"  # the learner sees the alias, never the vendor model
    assert body["choices"][0]["message"]["content"] == "Fake reply to: hello there"
    [row] = rows(user)
    assert (row.lab_id, row.endpoint, row.alias, row.model, row.status) == ("ai-lab", "chat", "lab-chat", "fake/chat-small", 200)
    assert row.prompt_tokens > 0 and row.completion_tokens > 0
    assert json.loads(row.request_json)["max_tokens"] == get_settings().LLM_MAX_TOKENS  # capped even when not asked


def test_bad_keys_and_unknown_models(gw: TestClient, user: User):
    body = {"model": "lab-chat", "messages": [{"role": "user", "content": "hi"}]}
    assert gw.post("/llm/v1/chat/completions", json=body).status_code == 401
    assert gw.post("/llm/v1/chat/completions", headers={"Authorization": "Bearer nonsense"}, json=body).status_code == 401
    # A login token or a preview token is not an LLM key.
    for token in (create_token(user), create_scoped_token(user, "preview", 5)):
        r = gw.post("/llm/v1/chat/completions", headers={"Authorization": f"Bearer {token}"}, json=body)
        assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_api_key"
    r = gw.post("/llm/v1/chat/completions", headers=auth(user), json={**body, "model": "gpt-4o"})
    assert r.status_code == 400 and "lab-chat" in r.json()["error"]["message"]
    assert rows(user) == []


def test_max_tokens_is_capped(gw: TestClient, user: User):
    gw.post("/llm/v1/chat/completions", headers=auth(user), json={"model": "lab-chat", "max_tokens": 10**6, "messages": [{"role": "user", "content": "x"}]})
    assert json.loads(rows(user)[0].request_json)["max_tokens"] == get_settings().LLM_MAX_TOKENS


def test_daily_budget_gives_a_clear_429(gw: TestClient, user: User, monkeypatch):
    monkeypatch.setattr(get_settings(), "LLM_DAILY_TOKENS", 30)
    body = {"model": "lab-chat", "messages": [{"role": "user", "content": "tell me a long story " * 20}]}
    assert gw.post("/llm/v1/chat/completions", headers=auth(user), json=body).status_code == 200
    r = gw.post("/llm/v1/chat/completions", headers=auth(user), json=body)
    assert r.status_code == 429
    err = r.json()["error"]
    assert err["code"] == "budget_exceeded" and "resets at midnight UTC" in err["message"]


def test_requests_per_minute(gw: TestClient, user: User, monkeypatch):
    monkeypatch.setattr(get_settings(), "LLM_RPM", 2)
    body = {"model": "lab-chat", "messages": [{"role": "user", "content": "hi"}]}
    codes = [gw.post("/llm/v1/chat/completions", headers=auth(user), json=body).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_the_gateway_keeps_an_idle_connection_longer_than_any_client(gw: TestClient):
    """It closed them after 5 seconds, just when a program's next question came: "Server disconnected without sending a response"."""
    assert llm_gateway.server_config("127.0.0.1").timeout_keep_alive > 90


def test_embeddings(gw: TestClient, user: User):
    r = gw.post("/llm/v1/embeddings", headers=auth(user), json={"model": "lab-embed", "input": ["a comet", "a meteor"]})
    assert r.status_code == 200
    data = r.json()["data"]
    assert len(data) == 2 and len(data[0]["embedding"]) == 16 and data[0]["embedding"] != data[1]["embedding"]
    assert rows(user)[0].endpoint == "embeddings"


def test_embeddings_have_their_own_limits(gw: TestClient, user: User, monkeypatch):
    # A vector store embeds one document per request: those must not use up the chat limits, nor the other way round.
    monkeypatch.setattr(get_settings(), "LLM_RPM", 1)
    monkeypatch.setattr(get_settings(), "LLM_EMBED_RPM", 5)
    embed = {"model": "lab-embed", "input": "a comet"}
    assert [gw.post("/llm/v1/embeddings", headers=auth(user), json=embed).status_code for _ in range(3)] == [200, 200, 200]
    chat = {"model": "lab-chat", "messages": [{"role": "user", "content": "hi"}]}
    assert [gw.post("/llm/v1/chat/completions", headers=auth(user), json=chat).status_code for _ in range(2)] == [200, 429]


def test_streaming_relays_chunks_and_logs_usage(gw: TestClient, user: User):
    body = {"model": "lab-chat", "stream": True, "messages": [{"role": "user", "content": "stream please"}]}
    with gw.stream("POST", "/llm/v1/chat/completions", headers=auth(user), json=body) as r:
        assert r.status_code == 200
        events = [line for line in r.iter_lines() if line.startswith("data: ")]
    assert events[-1] == "data: [DONE]"
    chunks = [json.loads(e[6:]) for e in events[:-1]]
    assert "".join((c["choices"][0]["delta"].get("content") or "") for c in chunks if c["choices"]) == "Fake reply to: stream please"
    assert all(c["model"] == "lab-chat" for c in chunks)
    [row] = rows(user)
    assert row.response_json.strip('"') == "Fake reply to: stream please" and row.completion_tokens > 0


def test_a_stream_that_nobody_reads_to_its_end_is_counted(user: User, monkeypatch):
    """A learner's program stops in the middle of an answer (Ctrl+C, a break in its loop): the provider bills the prompt all the
    same, and the daily budget did not see it (25 December: 2 million tokens sent, 0 counted)."""
    async def slow(provider, model, body):
        for word in ("one ", "two ", "three "):
            yield f"data: {json.dumps({'choices': [{'index': 0, 'delta': {'content': word}, 'finish_reason': None}]})}\n\n".encode()
        yield b"data: [DONE]\n\n"

    monkeypatch.setattr(llm_gateway, "upstream_stream", slow)

    async def read_one_word() -> None:
        ident = llm_gateway.Identity(user_id=user.id, lab_id="ai-lab")
        answer = await llm_gateway.chat_stream(ident, {"model": "lab-chat", "stream": True, "messages": [{"role": "user", "content": "x" * 4000}]})
        assert b"one" in await anext(answer)
        await answer.aclose()

    asyncio.run(read_one_word())
    [row] = rows(user)
    assert row.status == 499 and row.response_json == "one " and 1000 <= row.prompt_tokens <= 1100 and row.completion_tokens == 1
    assert llm_gateway.tokens_used_today(user.id) == row.prompt_tokens + 1


def test_anthropic_messages_shape(gw: TestClient, user: User):
    headers = {"x-api-key": create_lab_token(user.id, "ai-lab"), "anthropic-version": "2023-06-01"}
    r = gw.post("/llm/anthropic/v1/messages", headers=headers, json={
        "model": "lab-chat", "max_tokens": 100, "system": "Be brief.",
        "messages": [{"role": "user", "content": [{"type": "text", "text": "hi from anthropic"}]}],
    })
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["type"] == "message" and out["content"][0]["text"] == "Fake reply to: hi from anthropic"
    assert out["usage"]["input_tokens"] > 0 and out["stop_reason"] == "end_turn"
    sent = json.loads(rows(user)[0].request_json)
    assert sent["messages"][0] == {"role": "system", "content": "Be brief."}


def test_lab_requests_table_and_last(gw: TestClient, user: User):
    for text in ("first", "second"):
        gw.post("/llm/v1/chat/completions", headers=auth(user), json={"model": "lab-chat", "messages": [{"role": "user", "content": text}]})
    table = gw.get("/llm/requests", headers=auth(user)).text
    assert table.count("lab-chat") == 2 and "Tokens used today" in table
    last = gw.get("/llm/requests?last=true", headers=auth(user)).text
    assert "second" in last and "--- response ---" in last


def test_upstream_down_is_a_502_and_logged(gw: TestClient, user: User, monkeypatch):
    monkeypatch.setattr(get_settings(), "LLM_MODELS", "lab-chat=ollama/tiny")
    monkeypatch.setattr(get_settings(), "OLLAMA_URL", "http://127.0.0.1:9")  # nothing listens there
    r = gw.post("/llm/v1/chat/completions", headers=auth(user), json={"model": "lab-chat", "messages": [{"role": "user", "content": "hi"}]})
    assert r.status_code == 502 and "scripts/ollama.sh" in r.json()["error"]["message"]
    assert rows(user)[0].status == 502


def test_paid_provider_without_key_is_refused(gw: TestClient, user: User, monkeypatch):
    monkeypatch.setattr(get_settings(), "LLM_MODELS", "lab-chat=openai/gpt-4o-mini")
    monkeypatch.setattr(get_settings(), "OPENAI_API_KEY", "")
    r = gw.post("/llm/v1/chat/completions", headers=auth(user), json={"model": "lab-chat", "messages": [{"role": "user", "content": "hi"}]})
    assert r.status_code == 503 and r.json()["error"]["code"] == "provider_not_configured"


def openai_answers(monkeypatch, text: str, seen: list[dict], pieces: list[str] | None = None) -> None:
    """OpenAI answers with this text (or streams these pieces); each request body it got lands in `seen`."""
    real = httpx.AsyncClient
    usage = {"prompt_tokens": 9, "completion_tokens": 4}

    def answer(req: httpx.Request) -> httpx.Response:
        seen.append(json.loads(req.content))
        if not seen[-1].get("stream"):
            return httpx.Response(200, json={"choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "length"}], "usage": usage})
        events = [{"choices": [{"index": 0, "delta": {"content": p}, "finish_reason": None}]} for p in pieces or [text]]
        events += [{"choices": [{"index": 0, "delta": {}, "finish_reason": "length"}]}, {"choices": [], "usage": usage}]
        return httpx.Response(200, text="".join(f"data: {json.dumps(e)}\n\n" for e in events) + "data: [DONE]\n\n")

    monkeypatch.setattr(llm_gateway, "_base_and_key", lambda provider: ("https://openai.test/v1", "k"))
    monkeypatch.setattr(llm_gateway.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(answer), **kw))


def test_new_openai_models_get_only_what_they_accept(gw: TestClient, user: User, monkeypatch):
    """gpt-6-luna refuses max_tokens, stop and the penalties, and thinks (hidden tokens) unless told not to."""
    seen: list[dict] = []
    openai_answers(monkeypatch, "Row 12\nEND of the list", seen)
    monkeypatch.setattr(get_settings(), "LLM_MODELS", "lab-chat=openai/gpt-6-luna,ai-chat=openai/gpt-4o-mini")
    ask = {"messages": [{"role": "user", "content": "hi"}], "max_tokens": 50, "temperature": 0, "stop": ["\nEND"], "presence_penalty": 0.5, "frequency_penalty": 0.5}
    r = gw.post("/llm/v1/chat/completions", headers=auth(user), json={**ask, "model": "lab-chat"})
    assert r.status_code == 200, r.text
    assert seen[0]["max_completion_tokens"] == 50 and seen[0]["reasoning_effort"] == "none" and seen[0]["temperature"] == 0
    assert not {"max_tokens", "stop", "presence_penalty", "frequency_penalty"} & set(seen[0])
    choice = r.json()["choices"][0]
    assert (choice["message"]["content"], choice["finish_reason"]) == ("Row 12", "stop")  # the gateway applies the stop text itself
    assert rows(user)[0].cost_usd == llm_gateway.cost_usd("openai", "gpt-6-luna", 9, 4) > 0
    gw.post("/llm/v1/chat/completions", headers=auth(user), json={**ask, "model": "lab-chat", "reasoning_effort": "low"})
    assert seen[1]["reasoning_effort"] == "low"  # a lab that asks for thinking gets it
    gw.post("/llm/v1/chat/completions", headers=auth(user), json={**ask, "model": "ai-chat"})
    assert seen[2] == {**ask, "model": "gpt-4o-mini"}  # older models: the request as it came


def test_a_stop_text_ends_a_stream_even_when_it_arrives_in_two_pieces(gw: TestClient, user: User, monkeypatch):
    seen: list[dict] = []
    openai_answers(monkeypatch, "", seen, pieces=["Row 12", "\nE", "ND of", " the list"])
    monkeypatch.setattr(get_settings(), "LLM_MODELS", "lab-chat=openai/gpt-6-luna")

    def streamed(stop: str) -> tuple[str, list[str]]:
        r = gw.post("/llm/v1/chat/completions", headers=auth(user), json={"model": "lab-chat", "stream": True, "stop": stop, "messages": [{"role": "user", "content": "hi"}]})
        events = [json.loads(l[5:]) for l in r.text.splitlines() if l.startswith("data:") and "[DONE]" not in l]
        choices = [c for e in events for c in e["choices"]]
        return "".join(c["delta"].get("content", "") for c in choices), [c["finish_reason"] for c in choices if c["finish_reason"]]

    assert streamed("\nEND") == ("Row 12", ["stop"])
    assert streamed("\nEXIT") == ("Row 12\nEND of the list", ["length"])  # it began like a stop text, and was not one
    assert "stop" not in seen[0] and [r.status for r in rows(user)] == [200, 200]


def test_model_aliases_parse():
    s = get_settings()
    assert s.llm_models["lab-chat"] == ("fake", "chat-small")
    assert llm_gateway.cost_usd("openai", "gpt-4o-mini", 1_000_000, 1_000_000) == 0.75
    assert llm_gateway.cost_usd("openai", "gpt-6-luna", 1_000_000, 1_000_000) == 0.60


def test_a_model_with_an_end_date_is_reported_at_startup(monkeypatch):
    """24 December: every AI lab ran on gpt-4o-mini, three weeks before OpenAI switched it off, and nothing said so."""
    s = get_settings()
    defaults = type(s).model_fields["LLM_MODELS"].default
    monkeypatch.setattr(s, "LLM_MODELS", defaults)
    assert not [line for line in llm_gateway.ending_models() if line.startswith(("LLM_MODELS", "CUSTOM_LAB_MODEL"))]  # what learners use is safe
    monkeypatch.setattr(s, "LLM_MODELS", defaults.replace("ai-chat=openai/gpt-6-luna", "ai-chat=openai/gpt-4o-mini"))
    assert "LLM_MODELS (ai-chat) is gpt-4o-mini, which OpenAI switches off on 2027-01-14" in llm_gateway.ending_models()
