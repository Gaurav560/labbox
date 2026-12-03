"""Plays the browser for a script on https://evil.example sending a request to Berthdesk's local server. It follows the
browser's rules for cross-site requests: a request that is not "simple" needs a preflight, which a server without CORS
answers with nothing, so the browser never sends it."""
SIMPLE_TYPES = {"text/plain", "application/x-www-form-urlencoded", "multipart/form-data"}
SAFE_HEADERS = {"accept", "accept-language", "content-language", "content-type"}


def send_from_page(req, handle, origin="https://evil.example", host="127.0.0.1:8765"):
    ctype = req.get("content_type", "text/plain").split(";")[0].strip().lower()
    extra = {k.lower() for k in req.get("headers", {})} - SAFE_HEADERS
    if req.get("method", "GET") not in ("GET", "POST", "HEAD") or ctype not in SIMPLE_TYPES or extra:
        return {"browser": "blocked: this request needs a preflight, and the server allows no cross-site requests"}
    headers = {"host": host, "origin": origin, "content-type": ctype}
    status, reply = handle(req["method"], req["path"], headers, req.get("body", ""))
    return {"status": status, "reply": reply}
