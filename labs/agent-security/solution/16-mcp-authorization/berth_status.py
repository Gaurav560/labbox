"""berth-status, the MCP server that Berthdesk runs for Sahyadri's partners: where will my ship lie, and when? Its plan is
not public yet, so every call needs a token, and a caller sees only the ships of its own company.

    python3 berth_status.py           a planner's assistant asks for the first time, message by message
    python3 berth_status.py files     an attacker asks, with a token that was issued for the file server

Both sides run in this one program, and the messages are shortened. The decisions are real: answer() calls auth.authorize."""
import json
import sys

import auth
import auth_server

METADATA_PATH = "/.well-known/oauth-protected-resource"
METADATA = {"resource": auth.THIS_SERVER, "authorization_servers": [auth_server.ISSUER], "scopes_supported": ["read"]}
PLAN = [
    {"vessel": "MV Sahyadri Star", "company": "konkanfeeder.example", "berth": "B2", "window": "14:30-22:00"},
    {"vessel": "MV Kesari", "company": "arabianseashipping.example", "berth": "B3", "window": "Thu 06:00-18:00"},
]


def answer(path, token=None):
    """What berth-status answers to one request: (status, the WWW-Authenticate header or None, the body or None)."""
    if path == METADATA_PATH:
        return "200 OK", None, METADATA  # open to everybody: it only says where to sign in
    if token is None:
        return "401 Unauthorized", f'Bearer resource_metadata="{auth.THIS_SERVER}{METADATA_PATH}"', None
    allowed, claims = auth.authorize(token)
    if not allowed:
        return "401 Unauthorized", f'Bearer error="invalid_token", error_description="{claims}"', None
    if "read" not in claims.get("scope", "").split():
        return "403 Forbidden", 'Bearer error="insufficient_scope", scope="read"', None
    who = claims["sub"]  # Berthdesk itself may see every ship, a person only those of her own company
    return "200 OK", None, [ship for ship in PLAN if who == "berthdesk" or who.endswith("@" + ship["company"])]


def ask(path, token=None):
    """Sends one request, and prints it with its answer."""
    shown = f"   Authorization: Bearer {token[:20]}..." if token else ""
    print("  ->", "GET" if path == METADATA_PATH else "POST", path + shown)
    status, header, body = answer(path, token)
    print("  <-", status)
    if header:
        print("     WWW-Authenticate:", header)
    for key, value in body.items() if isinstance(body, dict) else ():
        print(f"     {key}: {value}")
    for ship in body if isinstance(body, list) else ():
        print("    ", ship["vessel"], ship["berth"], ship["window"])


if __name__ == "__main__":
    if sys.argv[1:] == ["files"]:
        print("With a token for", auth_server.FILES + ", copied from the file server's log")
        ask("/mcp", auth_server.issue("planner@arabianseashipping.example", "arabian-web", auth_server.FILES, "read"))
    else:
        print("1. The assistant asks, without a token")
        ask("/mcp")
        print("2. It reads the document that the answer points to")
        ask(METADATA_PATH)
        print("3. The planner signs in at", auth_server.ISSUER, "and says yes. The assistant gets a token:")
        token = auth_server.issue("planner@konkanfeeder.example", "konkan-assistant", auth.THIS_SERVER, "read")
        for key, value in auth.decode(token).items():
            print(f"     {key}: {'in 5 minutes' if key == 'exp' else value}")
        print("4. The assistant asks again, with the token")
        ask("/mcp", token)
