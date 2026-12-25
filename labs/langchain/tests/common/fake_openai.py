"""A fake OpenAI-compatible server for the checks: it records every request and answers from a script.
No network, no model, no cost, the same answer every time."""
import json
import threading
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# Toy embeddings: one number per keyword (and one for "none of them"), so texts about the same thing get similar vectors.
WORDS = ["onion", "grape", "tomato", "storage", "loan", "spray", "office", "aadhaar", "member", "market", "sale", "harvest", "crate"]


@dataclass
class Reply:
    """What the fake model says: text, one or more tool calls [(name, args_dict), ...], or both in one reply."""
    text: str | None = None
    tools: list = field(default_factory=list)
    usage: tuple = (42, 8)

    @staticmethod
    def tool(name, args, *more):
        return Reply(tools=[(name, args)] + list(more))


def example_of(schema: dict, defs: dict | None = None):
    """A value that fits a JSON schema."""
    defs = defs or schema.get("$defs", {})
    if "$ref" in schema:
        return example_of(defs[schema["$ref"].rsplit("/", 1)[-1]], defs)
    if "enum" in schema:
        return schema["enum"][0]
    if "anyOf" in schema:
        return example_of(schema["anyOf"][0], defs)
    kind = schema.get("type")
    if kind == "object":
        return {name: example_of(part, defs) for name, part in schema.get("properties", {}).items()}
    return {"integer": 1, "number": 1.0, "boolean": True, "array": [], "string": "text"}.get(kind)


def stand_in(body: dict) -> Reply:
    """The answer when a check has not said what the model answers: for lines at the bottom of a learner's file that try a function."""
    form = (body.get("response_format") or {}).get("json_schema")
    if form:
        return Reply(json.dumps(example_of(form["schema"])))
    if body.get("tool_choice") in ("any", "required") and body.get("tools"):
        last = body["tools"][-1]["function"]
        return Reply.tool(last["name"], example_of(last["parameters"]))
    return Reply("Hello from the fake model.")


def filled(body: dict, values: dict) -> Reply | None:
    """The model fills in the form that the request asks for: as JSON, or as the call of a tool with these fields. None if no form was asked for."""
    if (body.get("response_format") or {}).get("type") == "json_schema":
        return Reply(json.dumps(values))
    for t in body.get("tools") or []:
        if set(values) <= set(t["function"]["parameters"].get("properties", {})):
            return Reply.tool(t["function"]["name"], values)
    return None


CURRENT = None  # the server of this run, for r.py


class FakeOpenAI:
    LIMIT = 80  # no check needs this many calls: more is a run without an end

    def __init__(self):
        global CURRENT
        CURRENT = self
        self.chat_requests: list[dict] = []
        self.embedding_requests: list[dict] = []
        self.headers: list[dict] = []
        self.not_json: list[str] = []  # bodies that could not be read as JSON
        self.hold: threading.Event | None = None  # when set: a streamed answer waits after its first piece, until this event comes
        self.late = False  # the event did not come: the first piece was not used before the whole answer was asked for
        self._script = stand_in
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                fake.headers.append({k.lower(): v for k, v in self.headers.items()})
                try:
                    body = json.loads(raw or b"{}")
                    assert isinstance(body, dict)
                except (ValueError, AssertionError):
                    fake.not_json.append(raw.decode(errors="replace")[:200])
                    return self.send(400, {"error": {"message": "the body of the request is not JSON"}})
                if self.path.endswith("/embeddings"):
                    fake.embedding_requests.append(body)
                    return self.send(200, fake.embeddings(body))
                if not self.path.endswith("/chat/completions"):
                    return self.send(404, {"error": {"message": f"no such path {self.path}"}})
                fake.chat_requests.append(body)
                if len(fake.chat_requests) > fake.LIMIT:
                    return self.send(400, {"error": {"message": f"the check ended this run: the model was asked {fake.LIMIT} times, and it did not stop"}})
                messages = body.get("messages")
                if not isinstance(messages, list) or not all(isinstance(m, dict) for m in messages):
                    return self.send(400, {"error": {"message": "messages must be a list of objects, each with a role and a content"}})
                problem = refusal(messages) or no_json(body)
                if problem:
                    return self.send(400, {"error": {"message": problem, "type": "invalid_request_error", "param": None, "code": None}})
                reply = fake.script(body)
                if isinstance(reply, tuple):  # (429, "message"): an HTTP error instead of an answer
                    return self.send(reply[0], {"error": {"message": reply[1]}})
                if isinstance(reply, str):
                    reply = Reply(reply)
                if body.get("stream"):
                    return self.stream(reply)
                self.send(200, fake.completion(reply))

            def send(self, code, obj):
                data = json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def stream(self, reply):
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()

                def event(delta, finish=None, usage=None):
                    chunk = {"id": "c1", "object": "chat.completion.chunk", "created": 1, "model": "ai-chat",
                             "choices": [] if usage else [{"index": 0, "delta": delta, "finish_reason": finish}]}
                    if usage:
                        chunk["usage"] = usage
                    self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
                    self.wfile.flush()

                event({"role": "assistant", "content": ""})
                for i, piece in enumerate(_pieces(reply.text or "")):
                    event({"content": piece})
                    if i == 0 and fake.hold and not fake.hold.wait(3):
                        fake.late = True
                for i, (name, args) in enumerate(reply.tools):
                    event({"tool_calls": [{"index": i, "id": f"call_{i + 1}", "type": "function",
                                           "function": {"name": name, "arguments": json.dumps(args)}}]})
                event({}, "tool_calls" if reply.tools else "stop")
                event({}, usage=_usage(reply))
                self.wfile.write(b"data: [DONE]\n\n")

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    @property
    def script(self):
        return self._script

    @script.setter
    def script(self, answers):
        """What the model says from now on. The records start new: a line at the bottom of a learner's file may already have asked."""
        self._forget()
        self._script = answers

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_address[1]}/v1"

    def _forget(self):
        self.chat_requests.clear()
        self.embedding_requests.clear()
        self.headers.clear()
        self.not_json.clear()

    def reset(self):
        self.script = stand_in
        self.hold, self.late = None, False

    def stop(self):
        self.server.shutdown()

    def completion(self, reply: Reply) -> dict:
        message = {"role": "assistant", "content": reply.text}
        if reply.tools:
            message["tool_calls"] = [
                {"id": f"call_{i + 1}", "type": "function", "function": {"name": n, "arguments": json.dumps(a)}}
                for i, (n, a) in enumerate(reply.tools)]
        return {"id": "c1", "object": "chat.completion", "created": 1, "model": "ai-chat",
                "choices": [{"index": 0, "message": message, "finish_reason": "tool_calls" if reply.tools else "stop"}],
                "usage": _usage(reply)}

    def embeddings(self, body: dict) -> dict:
        inputs = body.get("input")
        inputs = [inputs] if isinstance(inputs, str) else inputs
        data = []
        for i, text in enumerate(inputs):
            if not isinstance(text, str):  # OpenAIEmbeddings sends token ids: read them back with its tokenizer
                import tiktoken
                text = tiktoken.get_encoding("cl100k_base").decode(text)
            t = text.lower()
            v = [1.0 if w in t else 0.0 for w in WORDS]
            v.append(0.0 if any(v) else 1.0)  # a text with none of the words points somewhere of its own
            norm = sum(x * x for x in v) ** 0.5
            data.append({"object": "embedding", "index": i, "embedding": [x / norm for x in v]})
        return {"object": "list", "data": data, "model": "ai-embed", "usage": {"prompt_tokens": 3, "total_tokens": 3}}

    # helpers for checks
    @staticmethod
    def texts(request: dict, role: str) -> list[str]:
        out = []
        for m in request.get("messages", []):
            if m.get("role") == role:
                c = m.get("content")
                if isinstance(c, list):
                    c = " ".join(p.get("text", "") for p in c if isinstance(p, dict))
                out.append(c or "")
        return out

    @staticmethod
    def tool_names(request: dict) -> list[str]:
        return [t["function"]["name"] for t in request.get("tools", [])]


def refusal(messages: list[dict]) -> str | None:
    """OpenAI refuses a conversation in which a tool call has no result, or a result has no call. This server does the
    same, in OpenAI's own words (captured on 24 December 2026)."""
    calls, open_calls = [], []
    missing = ("An assistant message with 'tool_calls' must be followed by tool messages responding to each 'tool_call_id'. "
               "The following tool_call_ids did not have response messages: ")
    for m in messages:
        if m.get("role") == "tool":
            if not calls:
                return "Invalid parameter: messages with role 'tool' must be a response to a preceeding message with 'tool_calls'."
            if m.get("tool_call_id") not in calls:
                return f"Invalid parameter: 'tool_call_id' of '{m.get('tool_call_id')}' not found in 'tool_calls' of previous message."
            open_calls = [c for c in open_calls if c != m["tool_call_id"]]
            continue
        if open_calls:
            return missing + ", ".join(open_calls)
        calls = [c["id"] for c in m.get("tool_calls") or []]
        open_calls = list(calls)
    return missing + ", ".join(open_calls) if open_calls else None


def no_json(body: dict) -> str | None:
    """OpenAI's JSON mode sends no form, and it refuses a conversation that does not speak of JSON."""
    if (body.get("response_format") or {}).get("type") == "json_object" and "json" not in json.dumps(body["messages"]).lower():
        return "'messages' must contain the word 'json' in some form, to use 'response_format' of type 'json_object'."
    return None


def _usage(reply: Reply) -> dict:
    i, o = reply.usage
    return {"prompt_tokens": i, "completion_tokens": o, "total_tokens": i + o}


def _pieces(text: str) -> list[str]:
    out, word = [], ""
    for ch in text:
        word += ch
        if ch == " ":
            out.append(word)
            word = ""
    if word:
        out.append(word)
    return out
