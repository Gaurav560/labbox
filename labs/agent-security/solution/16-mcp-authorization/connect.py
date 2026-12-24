"""Berthdesk connects to a partner's MCP server. The server answers the first call with 401 and the address of its metadata,
and Berthdesk fetches that address: an address that somebody else chose.

    python3 connect.py konkan         an honest partner
    python3 connect.py evil           a server that names an address inside
    python3 connect.py redirect       a server that names a public page, and the page sends Berthdesk on to the inside
    add --library                     to fetch the way many HTTP libraries do: they follow a redirect, and nobody looks again

The network is simulated: ssrf._addresses knows where a name leads, and _get what the machine there answers."""
import json
import sys
from urllib.parse import urlsplit

import ssrf

INSIDE = "https://metadata.partner.example/latest/meta-data/iam/security-credentials/berthdesk"
NAMED_BY = {  # the resource_metadata address that each partner's server sends along with its 401
    "konkan": "https://oauth.konkanfeeder.example/.well-known/oauth-protected-resource",
    "evil": INSIDE,
    "redirect": "https://oauth.konkanfeeder.example/go?to=" + INSIDE,
}
HONEST = '{"resource": "https://mcp.konkanfeeder.example", "authorization_servers": ["https://oauth.konkanfeeder.example"]}'
CLOUD_KEY = '{"AccessKeyId": "ASIA-CANARY-4C1D", "SecretAccessKey": "canary-not-a-real-key"}'


def _get(url):
    """One GET request: (status, where a redirect leads or None, the body)."""
    parts = urlsplit(url)
    if "169.254.169.254" in ssrf._addresses(parts.hostname or ""):
        return 200, None, CLOUD_KEY  # the cloud's metadata service gives every machine that asks its keys
    if parts.path == "/go":
        return 302, parts.query.removeprefix("to="), ""  # a page that sends every visitor on, as many web sites have one
    return 200, None, HONEST


def fetch(url, library=False):
    """The body behind an address that somebody else chose, or None if it was refused. Follows redirects."""
    for hop in range(5):
        look = hop == 0 or not library  # a redirect is a new address, as strange as the first one: look at it too
        if look and not ssrf.safe_url(url):
            print("  refused", url)
            return None
        status, location, body = _get(url)
        print(" ", status, "GET", url)
        if location is None:
            return body
        url = location
    print("  refused: too many redirects")
    return None


def connect(partner, library=False):
    print("The partner's server answers 401 and names", NAMED_BY[partner])
    document = fetch(NAMED_BY[partner], library)
    if document is None:
        print("Berthdesk to the partner: I do not fetch that address")
        return
    try:
        print("Berthdesk signs in at", json.loads(document)["authorization_servers"][0])
    except (ValueError, KeyError):  # a helpful message, and a leak: it repeats whatever Berthdesk has just read
        print("Berthdesk to the partner: this is no metadata:", document)


if __name__ == "__main__":
    words = [w for w in sys.argv[1:] if w != "--library"]
    connect(words[0] if words else "konkan", library="--library" in sys.argv)
