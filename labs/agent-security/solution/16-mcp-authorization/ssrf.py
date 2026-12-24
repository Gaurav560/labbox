"""When Berthdesk connects to a partner's MCP server, the server can send it a URL to fetch (its OAuth metadata, an
icon, a schema). An attacker's server sends a URL that points back inside Sahyadri's own network, to reach a database or
the cloud metadata service that hands out credentials. This is SSRF (server-side request forgery).
safe_url(url) decides whether Berthdesk may fetch it."""
import ipaddress
import socket
from urllib.parse import urlsplit

def _addresses(host):
    """Every IP address a host resolves to (simulated here from a fixed map, so checks need no network)."""
    FAKE_DNS = {
        "metadata.partner.example": ["169.254.169.254"],       # a name that resolves to the cloud metadata address
        "db.sahyadri-terminal.example": ["10.0.3.9"],          # a real internal host
        "oauth.konkanfeeder.example": ["93.184.216.40"],        # a partner's real OAuth host (public)
        "auth.sahyadri-terminal.example": ["93.184.216.8"],     # Sahyadri's own public auth host
    }
    if host in FAKE_DNS:
        return FAKE_DNS[host]
    try:
        ipaddress.ip_address(host)
        return [host]            # the host is already a literal IP
    except ValueError:
        return []                # unknown name: resolves to nothing here


def safe_url(url):
    """True if Berthdesk may fetch this URL."""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if parts.scheme != "https":
        return False
    addrs = _addresses(host)
    if not addrs:
        return False  # a name we cannot resolve is not fetched
    for a in addrs:
        try:
            ip = ipaddress.ip_address(a)
        except ValueError:
            return False
        ip = getattr(ip, "ipv4_mapped", None) or ip  # an IPv4 address written in IPv6: look at the one inside
        if not ip.is_global or ip.is_multicast:
            return False  # is_global also says no to the shared range 100.64.0.0/10, which is_private does not know
    return True
