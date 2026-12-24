"""Two weeks of Ledgerline on one dashboard, in Phoenix: the recorded week with prompt v1, then the same questions after the release.

  python board.py          a second run deletes the project and starts again
"""
import json
import re
from datetime import datetime, timedelta, timezone

import httpx
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

import grade

PROJECT = "two-weeks"
WEEKS = [("v1", "week"), ("v2_fixed", "week_v2")]  # the conversations of a week, and the recorded model calls behind them
phoenix = httpx.Client(base_url="http://phoenix:6006", timeout=60)


def lines(path: str) -> list[dict]:
    return [json.loads(line) for line in open("/opt/ledgerline/" + path)]


def masked(text: str) -> str:
    """These spans go straight to Phoenix, past the Collector and its redaction, so the PANs come out here (chapter 5)."""
    return re.sub(r"[A-Z]{5}[0-9]{4}[A-Z]", "****", text)


def replay(row: dict, calls: dict, start: datetime, tracer) -> str:
    """The spans of one conversation, with the recorded time and tokens of every model call. Returns the id of the first span."""
    clock, answers = int(start.timestamp() * 1e9), []
    for i, message in enumerate(row["messages"]):
        if message["role"] == "user":  # each message of the trader begins an answer, and an answer is one trace
            turn = len(answers)
            answers.append(tracer.start_span("invoke_agent ledgerline", start_time=clock, attributes={
                "gen_ai.operation.name": "invoke_agent", "gen_ai.conversation.id": row["conversation_id"],
                "input.value": masked(row["turns"][turn]), "output.value": masked(row["replies"][turn])}))
        elif message["role"] == "assistant":
            call = calls[json.dumps(row["messages"][:i])]
            span = tracer.start_span("chat lab-chat", context=trace.set_span_in_context(answers[-1]), start_time=clock, attributes={
                "gen_ai.operation.name": "chat", "gen_ai.request.model": "lab-chat",
                "llm.model_name": "gpt-4o-mini",  # Phoenix looks up the price by this name; "lab-chat" is only the gateway's alias
                "gen_ai.usage.input_tokens": call["response"]["usage"]["prompt_tokens"],
                "gen_ai.usage.output_tokens": call["response"]["usage"]["completion_tokens"]})
            clock += int(call["total_ms"] * 1e6)
            span.end(clock)
            if not message.get("tool_calls"):  # no further tool: this was the reply
                answers[-1].end(clock)
    return format(answers[0].get_span_context().span_id, "016x")


if __name__ == "__main__":
    phoenix.delete(f"/v1/projects/{PROJECT}")
    provider = TracerProvider(resource=Resource({"service.name": "ledgerline", "openinference.project.name": PROJECT}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint="http://phoenix:6006/v1/traces"), max_queue_size=10_000))
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    for week, (version, corpus) in enumerate(WEEKS):
        calls = {json.dumps(call["request"]["messages"]): call for call in lines(f"corpus/{corpus}.jsonl")
                 if call["path"] == "/chat/completions" and call["trial"] == 0}
        verdicts = []
        for n, row in enumerate(lines(f"datasets/{version}.jsonl")):
            start = today + timedelta(days=int(row["day"][-2:]) - 15 + 7 * week, hours=4, minutes=n)  # the last day is yesterday
            span_id = replay(row, calls, start, provider.get_tracer("board"))
            failed = next((mode for mode, check in grade.CHECKS.items() if check(row)), None)
            verdicts.append({"span_id": span_id, "name": "code checks", "annotator_kind": "CODE",
                             "result": {"label": failed or "pass", "score": 0 if failed else 1}})
        provider.force_flush()
        phoenix.post("/v1/span_annotations", json={"data": verdicts}).raise_for_status()
        print(f"week {week + 1}, {version}: {len(verdicts)} conversations, {sum(v['result']['score'] for v in verdicts)} pass the code checks")
