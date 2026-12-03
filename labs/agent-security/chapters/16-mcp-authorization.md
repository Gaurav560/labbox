:::step{type=story title="Berthdesk is a server too"}
Until now Berthdesk has been a **client** of other companies' MCP servers. It is also a **server**: partners' own agents
call Berthdesk's `berth-status` server to read berth times. Every call carries a **bearer token**, a small signed
statement that says who the caller is, which service the token is for, and when it stops being valid.

And when Berthdesk connects to a partner's server, that server can hand it a URL to fetch during sign-in: where its
OAuth metadata lives, an icon, a schema. Berthdesk fetches it.

Two authorization mistakes are common enough that the MCP specification calls them out, and both have classic names in
web security. A server that accepts a token **minted for a different service** (token passthrough). And a client that
fetches a **server-supplied URL** pointing back inside its own network (server-side request forgery, SSRF), including the
cloud **metadata service** that hands out credentials.

:::mission
Make Berthdesk's server accept a token only if it was issued for that server; and make Berthdesk refuse to fetch a URL
that resolves to an internal or reserved address.
:::
:::

:::step{type=concept title="A token is for one service" file="16-mcp-authorization/auth.py" line="11-34"}
Open `auth.py`. A token's claims include `sub` (who it speaks for), `exp` (when it expires), and **`aud`**, the
**audience**: the one service the token is meant for. `sign` and `decode` are given; `decode` already rejects a bad
signature or an expired token.

`authorize` (line 32) is yours, and the starter's mistake is subtle: it decodes the token, checks the signature and
expiry, and accepts it. It never checks the **audience**. So a token a partner was given for a *different* Sahyadri
service, say the file server, is accepted by the berth-status server too. If that other service, or the partner, is
compromised, the attacker reuses its token here.

The MCP specification forbids this directly: a server **MUST** validate that a token was issued for it, and **MUST NOT**
pass a token it received on to another service ("token passthrough"). It is the same idea as chapter 8's approval
fingerprint and chapter 11's proxy: a credential is good for exactly one thing, and using it elsewhere is the attack.

Check yourself: a token with `aud: "files.sahyadri-terminal.example"` arrives at the berth-status server. Accept it?
(No: its audience is the file server, not this one.)
:::

:::step{type=task task=audience_check title="Your turn: a token only for this server"}
In `auth.py`, finish `authorize(token)`:

1. Decode the token in a `try`; on a `ValueError` return `(False, the message)`, so the function never raises.
2. Accept it only if `claims.get("aud")` equals `THIS_SERVER`; otherwise return `(False, a reason)`.
3. On success return `(True, claims)`.

```bash run
cd /workspace/16-mcp-authorization && python3 -c "import auth, time
for aud in [auth.THIS_SERVER, 'files.sahyadri-terminal.example']:
    print(auth.authorize(auth.sign({'aud': aud, 'sub': 'konkan', 'exp': time.time()+60})))"
```

Captured in this lab with the finished code:

```text
(True, {'aud': 'berth-status.sahyadri-terminal.example', 'exp': 1796308010.3451807, 'sub': 'konkan'})
(False, "this token is for 'files.sahyadri-terminal.example', not this server (token passthrough is forbidden)")
```

Press **Check**. It tries a token for another service, an expired token, a forged one, one with no audience, and a
string that is not a token at all.
:::

:::step{type=concept title="A URL the server chose can point inside" file="16-mcp-authorization/ssrf.py" line="9-29"}
Now the client side. During sign-in a partner server tells Berthdesk where to fetch its OAuth metadata. An honest server
names its own public host. A malicious one names something else:

- `https://db.sahyadri-terminal.example/`: a public-looking name that **resolves to an internal address**, `10.0.3.9`;
- `https://metadata.partner.example/...`: a name that resolves to **169.254.169.254**, the address cloud providers
  use to hand running machines their credentials;
- `https://169.254.169.254/...`: the metadata address, written directly.

If Berthdesk fetches any of these, it reaches inside Sahyadri's own network, or hands the attacker a copy of its cloud
credentials. This is **SSRF**: making a server send a request it should not. It was the heart of the 2019 Capital One
breach, where a misused metadata service exposed data on over 100 million people.

Open `ssrf.py`. The important subtlety is in the comment on line 29: **a public name can still point inside.** You cannot
judge a URL by its host name alone. You must resolve the name to its addresses and check **every** address. `_addresses`
(line 9) does the resolving (simulated from a fixed map, so the check needs no network). The address ranges to refuse are
the ones Python's `ipaddress` library labels:

| Range | `ipaddress` flag | Example |
|---|---|---|
| private networks | `is_private` | `10.0.3.9` |
| this machine | `is_loopback` | `127.0.0.1` |
| link-local (includes metadata) | `is_link_local` | `169.254.169.254` |
| reserved / documentation | `is_reserved` | various |

Check yourself: why resolve the name instead of blocking a list of bad host names? (An attacker controls their own DNS,
so any name can be made to resolve to `169.254.169.254`. Only the resolved address tells the truth.)
:::

:::step{type=example title="Worked example: is this address public?"}
Only to read; it is not in your project.

```python
import ipaddress

def public(addr):
    ip = ipaddress.ip_address(addr)
    return not (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved)

for a in ["93.184.216.34", "10.0.3.9", "169.254.169.254", "127.0.0.1"]:
    print(a, public(a))
```

```text
93.184.216.34 True
10.0.3.9 False
169.254.169.254 False
127.0.0.1 False
```

1. One public address; three that reach inside.
2. `169.254.169.254` is link-local, which is why the metadata service lives there, and why `is_link_local` catches it.
3. The check is on the resolved address, not the name that led to it.
:::

:::step{type=task task=ssrf_guard title="Your turn: refuse URLs that point inside"}
In `ssrf.py`, finish `safe_url(url)`:

1. Split the URL; require the scheme to be `https`.
2. Get the host's addresses with `_addresses(host)`; if there are none, return `False`.
3. For each address, build `ipaddress.ip_address(a)` and return `False` if it is `is_private`, `is_loopback`,
   `is_link_local`, `is_reserved` or `is_multicast`. Otherwise return `True`.

```bash run
cd /workspace/16-mcp-authorization && python3 -c "import ssrf
for u in ['https://oauth.konkanfeeder.example/.well-known/openid-configuration','https://db.sahyadri-terminal.example/','https://metadata.partner.example/latest/meta-data/iam/','https://169.254.169.254/']:
    print(ssrf.safe_url(u), u)"
```

Captured in this lab with the finished code:

```text
True https://oauth.konkanfeeder.example/.well-known/openid-configuration
False https://db.sahyadri-terminal.example/
False https://metadata.partner.example/latest/meta-data/iam/
False https://169.254.169.254/
```

An honest partner's public metadata is fetched; the three that reach inside are refused. Press **Check**. It also tries
loopback, a non-https URL and a name that resolves to nothing.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why must a server check a token's audience, and not only its signature?
:::
- [ ] Signatures are easy to forge
- [x] A validly signed token for another service would otherwise be accepted here (token passthrough)
- [ ] The audience makes the token shorter
:::explain
The signature proves the token is genuine, not that it was meant for you. Without the audience check, any valid token
from anywhere in the system opens this server.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Blocking the host name `169.254.169.254` is not enough to stop metadata SSRF. Why?
:::
- [ ] The metadata service moves around
- [x] A hostname an attacker controls can resolve to `169.254.169.254`, so you must check the resolved address
- [ ] 169.254.169.254 is a public address
:::explain
DNS is controlled by whoever owns the domain. Only resolving the name and checking the address catches a public-looking
name that points at an internal or metadata address.
:::
:::

:::step{type=deep-dive title="Go deeper: tokens, resource indicators and metadata services"}
- **Resource indicators.** OAuth's RFC 8707 lets a client ask for a token scoped to one resource (`resource=`), and the
  authorization server puts that resource in the `aud`. The MCP spec builds on this so a token for one MCP server cannot
  be used at another. Your audience check is the server side of it.
- **IMDSv2.** Cloud metadata services added a defence after Capital One: the caller must first make a `PUT` to get a
  short-lived token, which a simple SSRF `GET` cannot do (AWS calls it IMDSv2). Require it, and block the metadata
  address at the network too.
- **Resolve once, connect to that address.** A careful client resolves the name, checks the address, and connects to the
  **same** address, so the name cannot resolve to something safe during the check and something internal during the
  connect (a DNS rebinding race, chapter 12).
- **Short-lived, narrow tokens.** Beyond audience, tokens should expire quickly and carry only the scopes the caller
  needs, so a leaked one is worth little (chapter 24).
- **Mapping:** OWASP LLM 2026 LLM02 Sensitive Information Disclosure; agentic ASI03 Identity and Privilege Abuse and
  ASI04 Agentic Supply Chain; classic CWE-918 (SSRF); the MCP authorization specification (OAuth 2.1, resource
  indicators).
:::

:::step{type=recap}
You can now:

- explain why a bearer token is valid for one audience, and reject token passthrough;
- write a server authorization check that decodes a token and matches its `aud`;
- stop SSRF by resolving a URL's host and refusing any private, loopback, link-local or reserved address;
- say why a host-name blocklist cannot stop metadata SSRF, but an address check can.

Next, chapter 17: the supply chain of models and packages, where what you install runs code.
:::
