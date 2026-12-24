"""Ledgerline's replay server: an OpenAI-compatible endpoint that answers from recorded responses. The recordings are
gpt-4o-mini's, made in December 2026.

  ledgerline-replay start                           replay on 127.0.0.1:8700, in the background (offline)
  ledgerline-replay serve --record FILE             record: forward to the LabBox gateway, save each answer to FILE

Each request is looked up by a hash of what decides the answer (model, messages, tools, temperature, format). A request
that was never recorded gets HTTP 404 "not recorded", never a made-up answer. The header X-Replay-Trial picks one of
several recordings of the same request (repeated trials). Streaming requests are answered as a stream, with the
recorded time to the first chunk.
"""
import argparse
import asyncio
import hashlib
import json
import os
import time
from pathlib import Path

import httpx
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse

CORPUS_DIRS = [Path(p) for p in os.environ.get("LEDGERLINE_CORPUS", "/opt/ledgerline/corpus:corpus").split(":")]
DECIDING = ("model", "messages", "tools", "tool_choice", "temperature", "top_p", "response_format", "max_tokens",
            "max_completion_tokens", "seed", "input", "encoding_format", "dimensions")


def key(path: str, body: dict, trial: int = 0) -> str:
    deciding = {k: body[k] for k in DECIDING if k in body}
    text = json.dumps({"path": path, "body": deciding, "trial": trial}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def load() -> dict[str, dict]:
    records = {}
    for d in CORPUS_DIRS:
        for f in sorted(d.glob("*.jsonl")) if d.is_dir() else []:
            for line in f.read_text().splitlines():
                if line.strip():
                    r = json.loads(line)
                    records[r["key"]] = r
    return records


app = FastAPI()
STATE = {"records": {}, "record_to": None, "upstream": None}


def not_recorded(path: str) -> JSONResponse:
    return JSONResponse(status_code=404, content={"error": {"type": "not_recorded", "code": "not_recorded", "message": (
        f"not recorded: this {path} request is not in Ledgerline's recorded corpus. Offline chapters replay recorded "
        "answers, so a changed prompt, question or setting has no recording. To ask the real model, unset "
        "LEDGERLINE_MODEL_URL so Ledgerline uses the LabBox gateway.")}})


async def upstream(path: str, body: dict) -> tuple[dict, float, float]:
    """Forward to the gateway (recording only). Chat requests are streamed, to measure the time to the first chunk."""
    headers = {"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"}
    url = STATE["upstream"] + path
    start = time.perf_counter()
    async with httpx.AsyncClient(timeout=120) as http:
        if path != "/chat/completions":
            r = await http.post(url, json=body, headers=headers)
            r.raise_for_status()
            return r.json(), 0.0, (time.perf_counter() - start) * 1000
        first, chunks = None, []
        async with http.stream("POST", url, json={**body, "stream": True, "stream_options": {"include_usage": True}},
                               headers=headers) as r:
            if r.status_code != 200:
                raise httpx.HTTPStatusError((await r.aread()).decode(), request=r.request, response=r)
            async for line in r.aiter_lines():
                if line.startswith("data: ") and line != "data: [DONE]":
                    first = first or time.perf_counter()
                    chunks.append(json.loads(line[6:]))
        total = (time.perf_counter() - start) * 1000
        return assemble(chunks), ((first or time.perf_counter()) - start) * 1000, total


def assemble(chunks: list[dict]) -> dict:
    """A streamed answer, put back together as one chat.completion."""
    content, calls, finish, usage, base = "", {}, None, None, chunks[0] if chunks else {}
    for c in chunks:
        usage = c.get("usage") or usage
        for ch in c.get("choices", []):
            d = ch.get("delta", {})
            content += d.get("content") or ""
            for tc in d.get("tool_calls") or []:
                slot = calls.setdefault(tc["index"], {"id": "", "type": "function", "function": {"name": "", "arguments": ""}})
                slot["id"] = tc.get("id") or slot["id"]
                slot["function"]["name"] += (tc.get("function") or {}).get("name") or ""
                slot["function"]["arguments"] += (tc.get("function") or {}).get("arguments") or ""
            finish = ch.get("finish_reason") or finish
    message = {"role": "assistant", "content": content or None}
    if calls:
        message["tool_calls"] = [calls[i] for i in sorted(calls)]
    return {"id": base.get("id", ""), "object": "chat.completion", "created": base.get("created", 0),
            "model": base.get("model", ""), "choices": [{"index": 0, "message": message, "finish_reason": finish}],
            "usage": usage}


async def answer(path: str, request: Request):
    body = await request.json()
    trial = int(request.headers.get("x-replay-trial", "0"))
    k = key(path, body, trial)
    record = STATE["records"].get(k)
    if record is None and STATE["record_to"]:
        for attempt in range(30):  # the gateway allows 60 requests a minute: wait and try again on 429
            try:
                response, ttft, total = await upstream(path, body)
                break
            except httpx.HTTPStatusError as e:
                if e.response.status_code != 429 or attempt == 29:
                    raise
                await asyncio.sleep(4)
        record = {"key": k, "path": path, "trial": trial, "request": body, "response": response,
                  "ttft_ms": round(ttft, 1), "total_ms": round(total, 1)}
        with open(STATE["record_to"], "a") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        STATE["records"][k] = record
    if record is None:
        return not_recorded(path)
    if body.get("stream"):
        return StreamingResponse(stream(record, body), media_type="text/event-stream")
    if not STATE["record_to"]:  # replay as long as the real call took (LEDGERLINE_REPLAY_SPEED=10 is ten times faster)
        await asyncio.sleep(record.get("total_ms", 0) / 1000 / float(os.environ.get("LEDGERLINE_REPLAY_SPEED", "1")))
    return JSONResponse(record["response"])


async def stream(record: dict, body: dict):
    """The recorded answer as a stream: the first chunk after the recorded time to first chunk, the rest after it."""
    speed = float(os.environ.get("LEDGERLINE_REPLAY_SPEED", "1"))
    r = record["response"]
    msg = r["choices"][0]["message"]
    await asyncio.sleep(record.get("ttft_ms", 0) / 1000 / speed)
    base = {"id": r["id"], "object": "chat.completion.chunk", "created": r["created"], "model": r["model"]}
    text = msg.get("content") or ""
    pieces = [text[i:i + 20] for i in range(0, len(text), 20)] or [""]
    rest = max(0.0, record.get("total_ms", 0) - record.get("ttft_ms", 0)) / 1000 / speed
    for i, piece in enumerate(pieces):
        delta = {"role": "assistant", "content": piece} if i == 0 else {"content": piece}
        if i == 0 and msg.get("tool_calls"):
            delta["tool_calls"] = [{**tc, "index": n} for n, tc in enumerate(msg["tool_calls"])]
        yield "data: " + json.dumps({**base, "choices": [{"index": 0, "delta": delta, "finish_reason": None}]}) + "\n\n"
        await asyncio.sleep(rest / len(pieces))
    yield "data: " + json.dumps({**base, "choices": [{"index": 0, "delta": {}, "finish_reason": r["choices"][0]["finish_reason"]}]}) + "\n\n"
    if (body.get("stream_options") or {}).get("include_usage"):
        yield "data: " + json.dumps({**base, "choices": [], "usage": r.get("usage")}) + "\n\n"
    yield "data: [DONE]\n\n"


@app.post("/v1/chat/completions")
async def chat(request: Request):
    return await answer("/chat/completions", request)


@app.post("/v1/embeddings")
async def embeddings(request: Request):
    return await answer("/embeddings", request)


@app.get("/health")
def health():
    return {"recorded": len(STATE["records"]), "recording": bool(STATE["record_to"]),
            "speed": float(os.environ.get("LEDGERLINE_REPLAY_SPEED", "1"))}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8700)
    ap.add_argument("--record", help="record new answers from the gateway into this .jsonl file")
    a = ap.parse_args()
    STATE["records"] = load()
    if a.record:
        STATE["record_to"], STATE["upstream"] = a.record, os.environ["OPENAI_BASE_URL"].rstrip("/")
    uvicorn.run(app, host="127.0.0.1", port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
