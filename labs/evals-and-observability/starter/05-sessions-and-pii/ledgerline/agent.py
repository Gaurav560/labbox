"""Ledgerline's agent: a model, the handbook and the tools, in a loop of at most six steps."""
import json
import os

from openai import OpenAI
from opentelemetry import baggage, context
from opentelemetry.trace import SpanKind

from . import store, tools
from .telemetry import TRACER

MODEL = "lab-chat"
SYSTEM = """You are Ledgerline, the GST and bookkeeping assistant of the Tapi Cloth Market in Surat.
You help traders with GST questions, invoices, e-way bills and payment reminders.
Use search_handbook for rules and lookup_rate for rates. Never guess a rate.
Answer in the language the trader writes in. Keep answers short and practical.
The trader you are helping: {trader}."""


def client() -> OpenAI:
    """The model endpoint: LEDGERLINE_MODEL_URL (the replay server) if set, else the LabBox gateway."""
    base = os.environ.get("LEDGERLINE_MODEL_URL") or os.environ.get("OPENAI_BASE_URL")
    return OpenAI(base_url=base, api_key=os.environ.get("OPENAI_API_KEY", "replay"))


class Ledgerline:
    def __init__(self, model_client: OpenAI | None = None):
        self.client = model_client or client()
        self.conversations: dict[str, list[dict]] = {}

    def answer(self, conversation_id: str, trader_id: str, message: str) -> str:
        """One trader message in, one reply out, with the conversation and trader ids on every span of the turn."""
        # TODO (task conversation_ids): put "gen_ai.conversation.id" (conversation_id) and "ledgerline.trader_id"
        # TODO (task conversation_ids): (trader_id) into the baggage (baggage.set_baggage(key, value, ctx) returns a new
        # TODO (task conversation_ids): context), context.attach it, call self._answer, and context.detach in a finally.
        return self._answer(conversation_id, trader_id, message)

    def _answer(self, conversation_id: str, trader_id: str, message: str) -> str:
        """One trader message in, one reply out. The conversation's history is kept for the next turn."""
        trader = store.TRADERS[trader_id]
        history = self.conversations.setdefault(conversation_id, [
            {"role": "system", "content": SYSTEM.format(trader=f"{trader['name']} ({trader['gstin']}), {trader['city']}")}])
        history.append({"role": "user", "content": message})
        with TRACER.start_as_current_span("invoke_agent ledgerline", kind=SpanKind.INTERNAL, attributes={
                "gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": "ledgerline"}):
            for _ in range(6):
                with TRACER.start_as_current_span(f"chat {MODEL}", kind=SpanKind.CLIENT, attributes={
                        "gen_ai.operation.name": "chat", "gen_ai.provider.name": "openai",
                        "gen_ai.request.model": MODEL}) as span:
                    reply = self.client.chat.completions.create(model=MODEL, messages=history, tools=tools.TOOLS,
                                                                temperature=0.2)
                    span.set_attribute("gen_ai.response.model", reply.model)
                    span.set_attribute("gen_ai.response.finish_reasons", [c.finish_reason for c in reply.choices])
                    span.set_attribute("gen_ai.usage.input_tokens", reply.usage.prompt_tokens)
                    span.set_attribute("gen_ai.usage.output_tokens", reply.usage.completion_tokens)
                    if os.environ.get("LEDGERLINE_CAPTURE_CONTENT") == "1":  # off by default: messages hold traders' details
                        span.set_attribute("gen_ai.input.messages", json.dumps(
                            [{"role": m["role"], "content": m.get("content") or ""} for m in history], ensure_ascii=False))
                        span.set_attribute("gen_ai.output.messages", json.dumps(
                            [{"role": "assistant", "content": reply.choices[0].message.content or ""}], ensure_ascii=False))
                msg = reply.choices[0].message
                if not msg.tool_calls:
                    history.append({"role": "assistant", "content": msg.content})
                    return msg.content
                history.append({"role": "assistant", "content": msg.content,
                                "tool_calls": [c.model_dump() for c in msg.tool_calls]})
                for call in msg.tool_calls:
                    with TRACER.start_as_current_span(f"execute_tool {call.function.name}", kind=SpanKind.INTERNAL, attributes={
                            "gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": call.function.name,
                            "gen_ai.tool.call.id": call.id}):
                        result = tools.run(call.function.name, json.loads(call.function.arguments or "{}"), trader_id,
                                           self.client)
                    history.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result, ensure_ascii=False)})
            history.append({"role": "assistant", "content": "Sorry, I could not finish that. Please ask again more simply."})
            return history[-1]["content"]
