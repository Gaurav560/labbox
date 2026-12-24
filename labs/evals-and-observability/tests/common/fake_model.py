"""A small server that plays the LabBox gateway: the checks run the learner's code against it, so that no check ever calls a
real model, and so that a check can plant an answer that a real model gives only now and then.

    with gateway(answer) as (env, requests):
        subprocess.run([...], env=env)

answer(request) gets the body of a chat completions request and returns the text of the reply. The replies name the model that
was asked for, or `model` when it is given."""
import json
import os
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


@contextmanager
def gateway(answer, model: str | None = None):
    requests: list[dict] = []

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            requests.append(body)
            try:
                text, status = answer(body), 200
            except Exception as e:  # noqa: BLE001
                text, status = str(e), 400
            reply = {"id": f"chatcmpl-check-{len(requests)}", "object": "chat.completion", "created": 1798000000, "model": model or body.get("model", ""),
                     "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": text}}],
                     "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120}} if status == 200 else {"error": {"message": text}}
            data = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/v1"
    try:
        yield {**os.environ, "OPENAI_BASE_URL": url, "OPENAI_API_KEY": "check"}, requests
    finally:
        server.shutdown()
        server.server_close()
