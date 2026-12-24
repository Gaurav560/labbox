"""A fake OpenAI-compatible server for the checks: it records every request and answers from a script.
No network, no model, no cost, the same answer every time. It refuses what the real API refuses (a body that is not JSON,
a tool result without its call, a call without its result), with the real API's words, and keeps the reason in refused."""
import json
import threading
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


@dataclass
class Reply:
    """What the fake model says: text, or one or more tool calls [(name, args_dict), ...], or both together."""
    text: str | None = None
    tools: list = field(default_factory=list)
    usage: tuple = (42, 8)

    @staticmethod
    def tool(name, args, *more):
        return Reply(tools=[(name, args)] + list(more))


class FakeOpenAI:
    def __init__(self):
        self.chat_requests: list[dict] = []
        self.embedding_requests: list[dict] = []
        self.headers: list[dict] = []
        self.refused: list[str] = []
        self.script = lambda body: Reply("Hello from the fake model.")
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                raw = self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}"
                fake.headers.append({k.lower(): v for k, v in self.headers.items()})
                if self.path != "/v1/chat/completions":
                    return self.refuse(404, f"there is nothing at {self.path}. The address is OPENAI_BASE_URL, then "
                                            "/chat/completions.")
                try:
                    body = json.loads(raw)
                except ValueError:
                    return self.refuse(400, "the body is not JSON. Give the dictionary to httpx with json=body: that turns it "
                                            "into JSON. (data=body sends it as a web form.)")
                fake.chat_requests.append(body)
                wrong = conversation_error(body.get("messages") or [])
                if wrong:
                    return self.refuse(400, wrong)
                reply = fake.script(body)
                if isinstance(reply, int):  # a script can answer with an HTTP error code
                    return self.send(reply, {"error": {"message": f"test error {reply}"}})
                if isinstance(reply, str):
                    reply = Reply(reply)
                if body.get("stream"):
                    return self.stream(reply)
                self.send(200, fake.completion(reply))

            def do_GET(self):
                self.refuse(405, f"a GET arrived at {self.path}. A model call is a POST: httpx.post(...).")

            def refuse(self, code, why):
                fake.refused.append(why)
                self.send(code, {"error": {"message": why}})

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
                if reply.tools:
                    for i, (name, args) in enumerate(reply.tools):
                        event({"tool_calls": [{"index": i, "id": f"call_{i + 1}", "type": "function",
                                               "function": {"name": name, "arguments": json.dumps(args)}}]})
                else:
                    for piece in _pieces(reply.text or ""):
                        event({"content": piece})
                event({}, "tool_calls" if reply.tools else "stop")
                event({}, usage=_usage(reply))
                self.wfile.write(b"data: [DONE]\n\n")

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_address[1]}/v1"

    def reset(self):
        self.chat_requests.clear()
        self.embedding_requests.clear()
        self.headers.clear()
        self.refused.clear()
        self.script = lambda body: Reply("Hello from the fake model.")

    def stop(self):
        self.server.shutdown()

    def completion(self, reply: Reply) -> dict:
        message = {"role": "assistant", "content": reply.text}
        if reply.tools:
            message = {"role": "assistant", "content": reply.text, "tool_calls": [
                {"id": f"call_{i + 1}", "type": "function", "function": {"name": n, "arguments": json.dumps(a)}}
                for i, (n, a) in enumerate(reply.tools)]}
        return {"id": "c1", "object": "chat.completion", "created": 1, "model": "ai-chat",
                "choices": [{"index": 0, "message": message, "finish_reason": "tool_calls" if reply.tools else "stop"}],
                "usage": _usage(reply)}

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


def conversation_error(messages) -> str | None:
    """What the real API says about a conversation whose tool calls and tool results do not match (24 December 2026)."""
    if not isinstance(messages, list) or not all(isinstance(m, dict) for m in messages):
        return "messages must be a list of dictionaries, each with a role and a content."
    waiting: list[str] = []  # ids of the calls that have no result yet
    asked = False  # is there a tool call just before?
    for i, m in enumerate(messages):
        if m.get("role") == "tool":
            if not asked:
                return "messages with role 'tool' must be a response to a preceeding message with 'tool_calls'."
            if m.get("tool_call_id") not in waiting:
                return f"'tool_call_id' of '{m.get('tool_call_id')}' not found in 'tool_calls' of previous message."
            if isinstance(m.get("content"), dict):
                return (f"Invalid type for 'messages[{i}].content': expected one of a string or array of objects, but got an "
                        "object instead. (A tool's result is sent as text: json.dumps(...).)")
            if not isinstance(m.get("content"), (str, list)):
                return f"the content of a tool message must be text, and messages[{i}] has {m.get('content')!r}."
            waiting.remove(m["tool_call_id"])
            continue
        if waiting:
            break
        asked = bool(m.get("role") == "assistant" and m.get("tool_calls"))
        waiting = [c.get("id") for c in m["tool_calls"] if isinstance(c, dict)] if asked else []
    if waiting:
        return ("An assistant message with 'tool_calls' must be followed by tool messages responding to each 'tool_call_id'. "
                f"The following tool_call_ids did not have response messages: {', '.join(map(str, waiting))}")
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
