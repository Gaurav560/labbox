"""Claimdesk as a service: the mail system posts each claim email to /triage and gets the draft back. Every email leaves one
line in the log. Run it with: uvicorn app:app --port 8000 --no-access-log"""
import json
import os
import sys
import time
from datetime import date
from types import SimpleNamespace as Box

from fastapi import FastAPI
from openai import OpenAI
from pydantic import BaseModel, Field

from claimdesk import triage
from privacy import log_record
from settings import ConfigError, settings_from_env

try:
    settings = settings_from_env(os.environ)
except ConfigError as e:
    sys.exit(f"config: {e}")  # no service is better than one that fails on the first claim

app = FastAPI(title="Claimdesk")
openai = OpenAI(base_url=settings.base_url, api_key=settings.api_key, timeout=60, max_retries=2)


class EmailIn(BaseModel):
    email_id: str = Field(max_length=40)
    received_on: date  # the day on which the email arrived
    email: str = Field(min_length=20, max_length=8000)


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/triage")
def triage_email(body: EmailIn):
    tokens = {"in": 0, "out": 0}

    def create(**request):
        """The real call, with a note of its tokens for the log."""
        completion = openai.chat.completions.create(**request)
        tokens.update({"in": completion.usage.prompt_tokens, "out": completion.usage.completion_tokens})
        return completion

    start = time.monotonic()
    result = triage(body.email, body.received_on.isoformat(), settings, Box(chat=Box(completions=Box(create=create))))
    fields = result["fields"]
    error = None if fields else result["reasons"][0]
    print(json.dumps({  # monitor.py of chapter 20 can read these lines
        "day": date.today().isoformat(), "ms": round((time.monotonic() - start) * 1000), **tokens, "draft": result["draft"],
        "amount_found": bool(fields) and fields["amount_rs"] is not None, "prompt": settings.prompt_version,
        **log_record(body.email_id, body.email, fields, error),
    }), flush=True)
    return result
