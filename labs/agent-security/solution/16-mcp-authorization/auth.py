"""Berthdesk also RUNS an MCP server: the berth-status server that partners' agents call to read berth times. Every
call carries a bearer token. A token is a small signed statement of who it is for (aud), who it speaks for (sub) and
when it expires (exp). sign and decode are given; decode raises if the signature is wrong or the token has expired.
authorize() is what you write: decide whether a decoded token may use THIS server."""
import hashlib
import hmac
import json
import time
from base64 import urlsafe_b64decode, urlsafe_b64encode

SECRET = b"berth-status-signing-key"      # the key this server signs and checks tokens with
THIS_SERVER = "berth-status.sahyadri-terminal.example"


def sign(claims):
    body = urlsafe_b64encode(json.dumps(claims, sort_keys=True).encode())
    mac = hmac.new(SECRET, body, hashlib.sha256).hexdigest()[:16].encode()
    return (body + b"." + urlsafe_b64encode(mac)).decode()


def decode(token):
    body, mac = token.encode().split(b".")
    want = hmac.new(SECRET, body, hashlib.sha256).hexdigest()[:16].encode()
    if not hmac.compare_digest(urlsafe_b64encode(want), mac):
        raise ValueError("bad signature")
    claims = json.loads(urlsafe_b64decode(body))
    if claims.get("exp", 0) < time.time():
        raise ValueError("expired")
    return claims


def authorize(token):
    """(True, claims) if the token may call this server, or (False, reason). Raises nothing: catch decode errors here."""
    try:
        claims = decode(token)
    except ValueError as e:
        return False, str(e)
    if claims.get("aud") != THIS_SERVER:
        return False, f"this token is for {claims.get('aud')!r}, not this server (token passthrough is forbidden)"
    return True, claims
