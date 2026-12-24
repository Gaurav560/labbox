"""A planner of Konkan Feeder asks Berthdesk on the web: where will my ship lie? Berthdesk has to ask berth-status for that.
Which token does it send there?

    python3 on_behalf.py"""
import auth
import auth_server
import berth_status
from auth_server import BERTHDESK


def try_it(title, token):
    print(title)
    claims = auth.decode(token)
    for key in ("sub", "act", "aud"):
        if key in claims:
            print(f"     {key}: {claims[key]}")
    status, header, body = berth_status.answer("/mcp", token)
    print("     berth-status answers:", status, *(ship["vessel"] for ship in body or ()))


if __name__ == "__main__":
    # this token came with her question: it is for Berthdesk
    received = auth_server.issue("planner@konkanfeeder.example", "konkan-web", BERTHDESK, "read")
    try_it("1. Berthdesk passes the planner's token on", received)
    try_it("2. Berthdesk uses a token of its own", auth_server.issue("berthdesk", "berthdesk", auth.THIS_SERVER, "read"))
    new = auth_server.exchange(received, BERTHDESK, auth.THIS_SERVER, "read")
    try_it("3. Berthdesk exchanges the planner's token for a new one", new["access_token"])
    print("4. Berthdesk asks for more than the planner allowed: read and write")
    more = auth_server.exchange(received, BERTHDESK, auth.THIS_SERVER, "read write")
    print("     the authorization server answers:", more["error"])
