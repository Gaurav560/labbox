"""A very small private image registry for chapter 16. It keeps its images in memory, and lets nobody in without a login.

A real registry (GitHub's, a cloud's, one of your company) speaks the same language, only with much more behind it. An
image consists of pieces, the blobs, and of a list of these pieces, the manifest. Each blob is asked for by its digest."""
import base64
import hashlib
import re
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

USER, PASSWORD = "depot", "signal-box-3"
LOGIN = "Basic " + base64.b64encode(f"{USER}:{PASSWORD}".encode()).decode()

blobs = {}      # digest -> bytes
manifests = {}  # "depot/clock:1.0" or "depot/clock@sha256:..." -> (media type, bytes)
uploads = {}    # blobs that are on their way


def digest_of(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


class Registry(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def answer(self, status: int, body: bytes = b"", kind: str = "application/json", **headers: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        for name, value in headers.items():
            self.send_header(name.replace("_", "-"), value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def body(self) -> bytes:
        if self.headers.get("Transfer-Encoding", "").lower() != "chunked":
            return self.rfile.read(int(self.headers.get("Content-Length") or 0))
        data = b""
        while size := int(self.rfile.readline().split(b";")[0], 16):
            data += self.rfile.read(size)
            self.rfile.readline()
        self.rfile.readline()
        return data

    def handle_request(self) -> None:
        data = self.body() if self.command in ("POST", "PATCH", "PUT") else b""
        path, _, query = self.path.partition("?")
        if self.headers.get("Authorization") != LOGIN:      # the door: a user and a password, or 401
            self.answer(401, b'{"errors": [{"code": "UNAUTHORIZED"}]}', WWW_Authenticate='Basic realm="depot"')
        elif path == "/v2/":
            self.answer(200, b"{}")
        elif m := re.fullmatch(r"/v2/(.+)/manifests/(.+)", path):
            self.manifest(m[1], m[2], data)
        elif m := re.fullmatch(r"/v2/(.+)/blobs/uploads/(.*)", path):
            self.upload(m[1], m[2], query, data)
        elif (m := re.fullmatch(r"/v2/.+/blobs/(.+)", path)) and m[1] in blobs:
            self.answer(200, blobs[m[1]], "application/octet-stream", Docker_Content_Digest=m[1])
        else:
            self.answer(404, b'{"errors": [{"code": "NOT_FOUND"}]}')

    do_GET = do_HEAD = do_POST = do_PATCH = do_PUT = handle_request

    def manifest(self, name: str, ref: str, data: bytes) -> None:
        key = f"{name}@{ref}" if ref.startswith("sha256:") else f"{name}:{ref}"
        if self.command == "PUT":
            stored = (self.headers.get("Content-Type", ""), data)
            manifests[key] = manifests[f"{name}@{digest_of(data)}"] = stored
            self.answer(201, Docker_Content_Digest=digest_of(data), Location=self.path)
        elif key in manifests:
            kind, data = manifests[key]
            self.answer(200, data, kind, Docker_Content_Digest=digest_of(data))
        else:
            self.answer(404, b'{"errors": [{"code": "MANIFEST_UNKNOWN"}]}')

    def upload(self, name: str, ticket: str, query: str, data: bytes) -> None:
        """POST opens an upload, PATCH brings pieces, PUT closes it and names the digest."""
        ticket = ticket or uuid.uuid4().hex
        uploads[ticket] = uploads.get(ticket, b"") + data
        if self.command == "PUT":
            done = uploads.pop(ticket)
            blobs[digest_of(done)] = done
            self.answer(201, Docker_Content_Digest=digest_of(done), Location=f"/v2/{name}/blobs/{digest_of(done)}")
        else:
            self.answer(202, Location=f"/v2/{name}/blobs/uploads/{ticket}", Range=f"0-{max(len(uploads[ticket]) - 1, 0)}")


if __name__ == "__main__":
    print("The depot's registry listens on port 5000.")
    ThreadingHTTPServer(("0.0.0.0", 5000), Registry).serve_forever()
