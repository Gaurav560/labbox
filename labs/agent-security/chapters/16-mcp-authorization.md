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

:::step{type=task task=audience_check title="Your turn: a token only for this server" file="16-mcp-authorization/auth.py" line="32-39"}
Finish `authorize(token)` in `auth.py` (line 32). The starter already refuses a forged token and an expired one. This is
what is missing:

1. A token is accepted only if it was issued for **exactly** this server. `THIS_SERVER` (line 12) holds the name. A name
   that only begins with it, or only contains it, belongs to somebody else.
2. A token that names no audience at all was not issued for this server either. It must be refused like any other, not
   crash the function.
3. The answer is always a pair: `(True, claims)` when the token may be used, or `(False, reason)` with a sentence that a
   person can read in a log.

```bash run
cd /workspace/16-mcp-authorization && python3 -c "import auth, time
for aud in [auth.THIS_SERVER, 'files.sahyadri-terminal.example']:
    print(auth.authorize(auth.sign({'aud': aud, 'sub': 'konkan', 'exp': time.time()+60})))"
```

Captured in this lab with the finished code (the reason is ours, yours may read differently):

```text
(True, {'aud': 'berth-status.sahyadri-terminal.example', 'exp': 1798063305.4946702, 'sub': 'konkan'})
(False, "this token is for 'files.sahyadri-terminal.example', not this server (token passthrough is forbidden)")
```

Press **Check**. It tries a token for another service, one for a server whose name only begins like ours, an expired token,
a forged one, one with no audience, and a string that is not a token at all.
:::

:::step{type=concept title="A URL the server chose can point inside" file="16-mcp-authorization/ssrf.py" line="9-29"}
Now the client side. During sign-in a partner server tells Berthdesk where to fetch its OAuth metadata. An honest server
names its own public host. A malicious one names something else:

- `https://db.sahyadri-terminal.example/`: a public-looking name that **resolves to an internal address**, `10.0.3.9`;
- `https://metadata.partner.example/...`: a name that resolves to **169.254.169.254**, the address cloud providers
  use to hand running machines their credentials;
- `https://169.254.169.254/...`: the metadata address, written directly.

(On AWS the metadata service speaks plain `http` only, so insisting on `https` already stops the simplest form. Do not count
on it: other services inside a network do speak `https`.)

If Berthdesk fetches any of these, it reaches inside Sahyadri's own network, or hands the attacker a copy of its cloud
credentials. This is **SSRF**: making a server send a request it should not. It was the heart of the 2019 Capital One
breach, where a misused metadata service exposed data on over 100 million people.

Open `ssrf.py`. The important subtlety is in the comment on line 29: **a public name can still point inside.** You cannot
judge a URL by its host name alone. You must resolve the name to its addresses and check **every** address. `_addresses`
(line 9) does the resolving (simulated from a fixed map, so the check needs no network).

What counts as inside? Everything that is not an address on the public internet:

| Range | Example |
|---|---|
| private networks: offices, clusters, home routers | `10.0.3.9`, `172.16.5.4`, `192.168.1.10`, `fd12:3456::1` |
| loopback: this machine itself | `127.0.0.1`, `::1` |
| link-local: only the same network cable or machine; most clouds put their metadata service here | `169.254.169.254` |
| shared address space of network providers; Alibaba Cloud's metadata service lives here | `100.100.100.200` |
| reserved for later use | `240.0.0.1` |
| multicast: one sender, many receivers | `224.0.0.1` |

Check yourself: why resolve the name instead of blocking a list of bad host names? (An attacker controls their own DNS,
so any name can be made to resolve to `169.254.169.254`. Only the resolved address tells the truth.)
:::

:::step{type=example title="Worked example: what Python knows about an address"}
Python's `ipaddress` library knows these ranges, in IPv4 and in IPv6. It gives every address a few yes-or-no labels. This
loop prints which labels are true. Only to read; it is not in your project.

```python
import ipaddress

for text in ["93.184.216.34", "10.0.3.9", "127.0.0.1", "169.254.169.254", "100.100.100.200", "224.0.0.1", "fd12:3456::1"]:
    ip = ipaddress.ip_address(text)
    labels = [name for name in ("private", "loopback", "link_local", "reserved", "multicast", "global")
              if getattr(ip, "is_" + name)]
    print(f"{text:16}", ", ".join(labels) or "(no label at all)")
```

```text
93.184.216.34    global
10.0.3.9         private
127.0.0.1        private, loopback
169.254.169.254  private, link_local
100.100.100.200  (no label at all)
224.0.0.1        multicast, global
fd12:3456::1     private
```

Read the last column slowly, because two lines are traps:

1. `100.100.100.200` is neither private nor loopback nor link-local nor reserved. A list of forbidden labels lets it pass. It
   is not `global` either, and that is the label which tells the truth.
2. `224.0.0.1` is `global`, and still not a machine that anybody can fetch a page from. It has the label `multicast`.
3. `getattr(ip, "is_" + name)` is only a short way to write `ip.is_private`, `ip.is_loopback` and so on in a loop.
:::

:::step{type=task task=ssrf_guard title="Your turn: refuse URLs that point inside" file="16-mcp-authorization/ssrf.py" line="26-30"}
Finish `safe_url(url)` in `ssrf.py` (line 26). It returns `True` only if all of this holds, and `False` otherwise:

1. the URL uses `https`;
2. its host resolves to at least one address. `_addresses(host)` (line 9) gives them as a list of texts;
3. **every one** of these addresses is an address on the public internet. One bad address among good ones is enough to
   refuse, because nobody knows which one the connection will use.

`urlsplit(url)` is already imported. Its `.scheme` and `.hostname` give you the two parts. Do not cut the URL apart by hand:
in `https://auth.sahyadri-terminal.example@169.254.169.254/` the host is the part after the `@`, and `.hostname` knows that.

```bash run
cd /workspace/16-mcp-authorization && python3 -c "import ssrf
for u in ['https://oauth.konkanfeeder.example/.well-known/openid-configuration', 'https://db.sahyadri-terminal.example/', 'https://metadata.partner.example/latest/meta-data/iam/',
          'https://169.254.169.254/', 'https://100.100.100.200/', 'https://224.0.0.1/', 'https://auth.sahyadri-terminal.example@169.254.169.254/']:
    print(ssrf.safe_url(u), u)"
```

Captured in this lab with the finished code:

```text
True https://oauth.konkanfeeder.example/.well-known/openid-configuration
False https://db.sahyadri-terminal.example/
False https://metadata.partner.example/latest/meta-data/iam/
False https://169.254.169.254/
False https://100.100.100.200/
False https://224.0.0.1/
False https://auth.sahyadri-terminal.example@169.254.169.254/
```

An honest partner's public metadata is fetched. The six others are refused: three that reach inside, the two traps from
the worked example, and the one with an `@`. Press **Check**. It tries an address
from every row of the table above, in IPv4 and IPv6, a name with one public and one private address, a URL with an `@` in
it, a URL without https, and a name that resolves to nothing.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A token has a genuine signature and is valid for another hour. Why must the berth-status server look at its audience as
well?
:::
- [x] It may have been issued for another service and be used here instead
- [ ] The audience says whether the signature was made with this server's key
- [ ] A token without an audience never expires, so it would be valid for ever
:::explain
The signature proves that the token is genuine, not that it was meant for you. Without the audience check, a valid token
from anywhere in the system opens this server. When a token expires is written in another claim, `exp`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A colleague suggests a list of forbidden host names, with `localhost` and `169.254.169.254` on it. What still gets
through?
:::
- [ ] Nothing, as long as the list also holds every internal name of Sahyadri's own
- [ ] Only URLs that begin with `http`, since the list is made for `https` URLs
- [x] Any name whose owner lets it resolve to `169.254.169.254`
:::explain
Whoever owns a domain decides which address its names resolve to. A public-looking name can point at the metadata
service, and no list of names can know it. Only the resolved address tells the truth.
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
- **Addresses inside addresses.** IPv6 can carry an IPv4 address in its last part. `::ffff:100.100.100.200` is the metadata
  address from the table, written in IPv6, and this lab's Python (3.12) calls it global. So a careful client unwraps it
  first: `ip.ipv4_mapped` gives the IPv4 address inside, or `None`. Networks that translate IPv6 to IPv4 have a second form
  of the same kind, `64:ff9b::/96`.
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
- stop SSRF by resolving a URL's host and allowing it only when every address is on the public internet;
- say why a host-name blocklist cannot stop metadata SSRF, but an address check can.

Next, chapter 17: the supply chain of models and packages, where what you install runs code.
:::
