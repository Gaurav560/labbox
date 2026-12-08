"""OpenAI out of credit (owner, 9 December): learners get one calm message, the admin page learns when it happened."""
import asyncio

import httpx
import pytest
from sqlmodel import Session

from app import ai_resting, ai_usage, llm_gateway
from app.db import engine
from app.jarvis_live.session import _brain_error
from app.models import SiteSetting


@pytest.fixture
def kept() -> None:
    """The refusal time is a site setting: put back what was there."""
    with Session(engine) as s:
        row = s.get(SiteSetting, ai_resting.KEY)
        before = row.value if row else None
    yield
    with Session(engine) as s:
        row = s.get(SiteSetting, ai_resting.KEY)
        if before is None and row is not None:
            s.delete(row)
        elif before is not None:
            row = row or SiteSetting(key=ai_resting.KEY)
            row.value = before
            s.add(row)
        s.commit()


def test_kinds():
    assert ai_resting.kind_of(429, '{"error": {"code": "insufficient_quota"}}') == "resting"
    assert ai_resting.kind_of(401, "Incorrect API key provided") == "resting"
    assert ai_resting.kind_of(429, '{"error": {"code": "rate_limit_exceeded"}}') == "busy"
    assert ai_resting.kind_of(400, "bad request") is None


def upstream(status: int, body: str, monkeypatch) -> None:
    """OpenAI answers with this status and body."""
    real = httpx.AsyncClient
    monkeypatch.setattr(llm_gateway, "_base_and_key", lambda provider: ("https://openai.test/v1", "k"))
    monkeypatch.setattr(llm_gateway.httpx, "AsyncClient",
                        lambda **kw: real(transport=httpx.MockTransport(lambda req: httpx.Response(status, text=body)), **kw))


def test_out_of_credit_is_a_calm_503_and_is_remembered(monkeypatch, kept):
    upstream(429, '{"error": {"message": "You exceeded your current quota", "code": "insufficient_quota"}}', monkeypatch)
    with pytest.raises(llm_gateway.GatewayError) as e:
        asyncio.run(llm_gateway.upstream_post("openai", "gpt-4o-mini", "/chat/completions", {"messages": []}))
    assert e.value.status == 503 and e.value.code == "ai_resting" and "resting" in e.value.message
    with Session(engine) as s:
        assert ai_resting.last(s) is not None
        assert ai_usage.report(s).credit.out_of_credit_at is not None


def test_provider_rate_limit_says_busy(monkeypatch):
    upstream(429, '{"error": {"code": "rate_limit_exceeded"}}', monkeypatch)
    with pytest.raises(llm_gateway.GatewayError) as e:
        asyncio.run(llm_gateway.upstream_post("openai", "gpt-4o-mini", "/chat/completions", {"messages": []}))
    assert e.value.status == 503 and e.value.code == "upstream_busy"


def test_other_errors_keep_the_provider_text(monkeypatch):
    upstream(400, '{"error": {"message": "max_tokens is too large"}}', monkeypatch)
    with pytest.raises(llm_gateway.GatewayError) as e:
        asyncio.run(llm_gateway.upstream_post("openai", "gpt-4o-mini", "/chat/completions", {"messages": []}))
    assert e.value.status == 400 and "max_tokens is too large" in e.value.message


def test_jarvis_says_he_is_resting(kept):
    ev = _brain_error(RuntimeError('OpenAI answered 429: {"code": "insufficient_quota"}'))
    assert ev["code"] == "ai_resting" and ev["retry"] is False
    assert _brain_error(RuntimeError("socket closed"))["code"] == "thinking_unavailable"
