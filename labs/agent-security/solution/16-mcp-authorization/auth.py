"""Berthdesk also RUNS an MCP server: berth-status, which partners' assistants ask where their ships will lie. Every call
carries an access token. Sahyadri's authorization server issues the tokens for ALL of Sahyadri's services (auth_server.py).
A token says whom it speaks for (sub), which service it is for (aud, its audience), what it allows (scope) and when it ends
(exp). sign and decode are given; decode raises a ValueError if the signature is wrong or the token has expired.
authorize() is what you write: may this token be used at THIS server?"""
import hashlib
import hmac
import json
import time
from base64 import urlsafe_b64decode, urlsafe_b64encode

# The key of the authorization server. It signs the tokens for every service, so a good signature says "one of ours", and
# not "for you". (A real one signs with a private key; the services get the public half, which can check but not sign.)
SECRET = b"sahyadri-authorization-server-key"
THIS_SERVER = "https://berth-status.sahyadri-terminal.example"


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
        return False, f"this token was issued for {claims.get('aud')!r}, not for this server"
    return True, claims
