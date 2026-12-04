"""Ledgerline's agent: a model, the handbook and the tools, in a loop of at most six steps."""
import json
import os

from openai import OpenAI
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
        """One trader message in, one reply out. The conversation's history is kept for the next turn."""
        trader = store.TRADERS[trader_id]
        history = self.conversations.setdefault(conversation_id, [
            {"role": "system", "content": SYSTEM.format(trader=f"{trader['name']} ({trader['gstin']}), {trader['city']}")}])
        history.append({"role": "user", "content": message})
        # TODO (task tool_spans): wrap this whole turn in an INTERNAL span "invoke_agent ledgerline" with
        # TODO (task tool_spans): gen_ai.operation.name "invoke_agent" and gen_ai.agent.name "ledgerline".
        for _ in range(6):
            # TODO (task chat_span): wrap the model call in a CLIENT span named "chat " + MODEL, with gen_ai.operation.name
            # TODO (task chat_span): "chat", gen_ai.provider.name "openai" and gen_ai.request.model MODEL before the call;
            # TODO (task chat_span): after it, gen_ai.response.model, gen_ai.response.finish_reasons (a list) and
            # TODO (task chat_span): gen_ai.usage.input_tokens and gen_ai.usage.output_tokens from reply.usage.
            reply = self.client.chat.completions.create(model=MODEL, messages=history, tools=tools.TOOLS, temperature=0.2)
            msg = reply.choices[0].message
            if not msg.tool_calls:
                history.append({"role": "assistant", "content": msg.content})
                return msg.content
            history.append({"role": "assistant", "content": msg.content,
                            "tool_calls": [c.model_dump() for c in msg.tool_calls]})
            for call in msg.tool_calls:
                # TODO (task tool_spans): an INTERNAL span "execute_tool " + the tool's name around each call, with
                # TODO (task tool_spans): gen_ai.operation.name "execute_tool", gen_ai.tool.name and gen_ai.tool.call.id.
                result = tools.run(call.function.name, json.loads(call.function.arguments or "{}"), trader_id, self.client)
                history.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result, ensure_ascii=False)})
        history.append({"role": "assistant", "content": "Sorry, I could not finish that. Please ask again more simply."})
        return history[-1]["content"]
