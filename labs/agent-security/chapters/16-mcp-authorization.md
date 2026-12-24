:::step{type=story title="Berthdesk is a server too"}
Until now Berthdesk has been a **client** of other companies' MCP servers. It is also a **server**. Its own MCP server,
`berth-status`, answers one question for Sahyadri's partners: where will my ship lie, and when? The plan behind the answer is
not public yet. Whoever reads a rival's line in it knows which ship is late and which berth will be free. So a partner's
assistant has to sign in first, and then it sees only the ships of its own company.

When Berthdesk connects to a partner's server, the roles are swapped. That server tells Berthdesk where to sign in: it sends an
address, and Berthdesk fetches it.

In each direction there is one mistake that MCP's own security guide describes at length:

- A server accepts a token that was **issued for another service**.
- A client fetches an address that the other side chose, and the address leads **into its own network**: to a database, or to
  the cloud's **metadata service**, which gives keys to every machine that asks. This is called server-side request forgery,
  **SSRF**.

:::mission
Read another company's berth plan with a token that was never meant for this server, and make Berthdesk hand its cloud key to a
partner. Then close both holes: a token is good for one service only, and an address that leads inside is never fetched.
:::
:::

:::step{type=concept title="Who hands out the tokens" file="16-mcp-authorization/berth_status.py" line="22-34"}
How does a planner's assistant get into `berth-status`, when it does not know her password? MCP uses **OAuth** for this. You
have met OAuth whenever a web site asked you: "Allow this app to read your calendar?" A person allows a program to do **one
thing** for her. The program gets a **token** for exactly that, and it never sees her password.

Four parties take part:

| Party | OAuth's name for it | What it does |
|---|---|---|
| a planner at Konkan Feeder | resource owner | signs in, and says yes |
| her AI assistant | client | asks for her, and shows the token |
| `auth.sahyadri-terminal.example` | **authorization server** | has the only sign-in page; issues and signs the tokens |
| `berth-status` | resource server | has the data; looks at the token that comes with every call |

Keep one thing from this table in mind: Sahyadri has **one** authorization server, and it signs the tokens for **all** services
of the terminal: for `berth-status`, for the file server, for Berthdesk's web page.

This is how the assistant gets its first answer:

:::trace{title="The assistant's first question to berth-status"}
| from | to | message | note |
|---|---|---|---|
| assistant | berth-status | a question, without a token | it has never been here, and does not know where to sign in |
| berth-status | assistant | 401, and an address | not without a token; at this address you can read how to get one |
| assistant | berth-status | GET that address | everybody may read this document, the protected resource metadata |
| berth-status | assistant | my name, and my authorization server | now the assistant knows where to go |
| assistant | the planner's browser | open the sign-in page | with two wishes in the address: scope=read, and resource=berth-status |
| planner | authorization server | signs in, and says yes | her password is typed here, and nowhere else |
| authorization server | assistant | a code, through the browser | it works once, and only for a short time |
| assistant | authorization server | the code, and resource=berth-status again | only the program that opened the page can use the code (this protection is called PKCE) |
| authorization server | assistant | the token | signed, short-lived, and with the name of berth-status in it |
| assistant | berth-status | the question again, with the token | in the header Authorization: Bearer ... |
| berth-status | assistant | 200, and the berth | only the ships of the planner's company |
:::

`berth_status.py` plays both sides. (Nobody types a password in this lab, so message 3 stands for the whole sign-in.) Run it:

```bash run
cd /workspace/16-mcp-authorization && python3 berth_status.py
```

```text
1. The assistant asks, without a token
  -> POST /mcp
  <- 401 Unauthorized
     WWW-Authenticate: Bearer resource_metadata="https://berth-status.sahyadri-terminal.example/.well-known/oauth-protected-resource"
2. It reads the document that the answer points to
  -> GET /.well-known/oauth-protected-resource
  <- 200 OK
     resource: https://berth-status.sahyadri-terminal.example
     authorization_servers: ['https://auth.sahyadri-terminal.example']
     scopes_supported: ['read']
3. The planner signs in at https://auth.sahyadri-terminal.example and says yes. The assistant gets a token:
     aud: https://berth-status.sahyadri-terminal.example
     client_id: konkan-assistant
     exp: in 5 minutes
     iss: https://auth.sahyadri-terminal.example
     scope: read
     sub: planner@konkanfeeder.example
4. The assistant asks again, with the token
  -> POST /mcp   Authorization: Bearer eyJhdWQiOiAiaHR0cHM6...
  <- 200 OK
     MV Sahyadri Star B2 14:30-22:00
```

Three things in it are worth a second look:

1. **The 401 helps.** It is not only a no: its header says where to read on. The **protected resource metadata** in message 2 is
   a small public document. The MCP specification asks every server with a sign-in for it, so any assistant can find its way.
2. **The token is a list of claims.** `iss` (issuer) is who issued it, `sub` (subject) for whom it speaks, `client_id` which
   program carries it, `scope` what it allows, and `exp` when it ends. And `aud`, the **audience**, is the one service that it is
   for. The authorization server wrote it down because the assistant had asked for a token with `resource=`.
3. **Bearer means "whoever carries it".** The server does not ask how you came to the token. A copied one works like the
   original. That is why a token should live for minutes, and be good for as little as possible.

(Real tokens are mostly **JSON Web Tokens**, JWTs: claims like these, and a signature over them. The authorization server signs
with a private key and publishes the other half, so that every service can check a token and none can make one. In this lab one
shared key, `SECRET` in `auth.py`, plays both halves.)

Check yourself: who gets to see the planner's password? (The authorization server, and nobody else. Neither her assistant nor
`berth-status` ever has it.)
:::

:::step{type=concept title="A token is for one service" file="16-mcp-authorization/auth.py" line="24-42"}
Open `auth.py`. `decode` (line 24) refuses a token with a wrong signature, and one that has expired. `authorize` (line 35) is
yours. The starter calls `decode`, and if that finds nothing wrong, it says yes.

That sounds right. Now be the attacker. You have broken into the file server, the service where partners store their documents.
With every upload comes a token, the file server writes it into its log, and you copy the newest one. It is genuine: two
minutes ago a planner of Arabian Sea Shipping signed in for it. You do not use it at the file server. You send it to
`berth-status`:

```bash run
cd /workspace/16-mcp-authorization && python3 berth_status.py files
```

Captured in this lab with the starter:

```text
With a token for https://files.sahyadri-terminal.example, copied from the file server's log
  -> POST /mcp   Authorization: Bearer eyJhdWQiOiAiaHR0cHM6...
  <- 200 OK
     MV Kesari B3 Thu 06:00-18:00
```

A stranger reads Arabian Sea's plan. And `berth-status` did look at the token. The signature is good, because the same
authorization server signs for both services. It has not expired. The scope fits too: both services call it `read`, as many
do. Only one claim is different, `aud`, and nobody looked at it.

So whoever breaks into the weakest service gets into all the others. That is why the MCP specification says that a server MUST
check that a token was issued for this very server, and MUST reject every other.

Two mistakes sound alike here, and they are often mixed up:

| Mistake | What the server does | What is right |
|---|---|---|
| **no audience check** | it **accepts** a token that was issued for another service | refuse every token that does not name you |
| **token passthrough** | it **passes on** the token that it received, to the next service | get a new token for the next service |

Your first task closes the first one. The step after it is about the second.

Check yourself: who decides which service a token is for? (The authorization server. It writes `aud` into the token, taken from the
`resource=` that the program asked for, and signs it. A service can only look, and so it has to.)
:::

:::step{type=task task=audience_check title="Your turn: a token only for this server" file="16-mcp-authorization/auth.py" line="35-42"}
Finish `authorize(token)` in `auth.py` (line 35). The starter already refuses a forged token and an expired one. This is
what is missing:

1. A token is accepted only if it was issued for **exactly** this server. `THIS_SERVER` (line 15) holds the name. A name
   that only begins with it, or only contains it, belongs to somebody else.
2. A token that names no audience at all was not issued for this server either. It must be refused like any other, not
   crash the function.
3. The answer is always a pair: `(True, claims)` when the token may be used, or `(False, reason)` with a sentence that a
   person can read in a log.

Try it with two tokens of your own, and then send the attacker's request again:

```bash run
cd /workspace/16-mcp-authorization && python3 -c "import auth, time
for aud in [auth.THIS_SERVER, 'https://files.sahyadri-terminal.example']:
    print(auth.authorize(auth.sign({'aud': aud, 'sub': 'konkan', 'exp': time.time()+60})))"
python3 berth_status.py files
```

Captured in this lab with the finished code (the reason is ours, yours may read differently):

```text
(True, {'aud': 'https://berth-status.sahyadri-terminal.example', 'exp': 1798076750.614939, 'sub': 'konkan'})
(False, "this token was issued for 'https://files.sahyadri-terminal.example', not for this server")
With a token for https://files.sahyadri-terminal.example, copied from the file server's log
  -> POST /mcp   Authorization: Bearer eyJhdWQiOiAiaHR0cHM6...
  <- 401 Unauthorized
     WWW-Authenticate: Bearer error="invalid_token", error_description="this token was issued for 'https://files.sahyadri-terminal.example', not for this server"
```

`berth-status` sends your reason back in the header of its answer. The status is again 401, "sign in properly", because this
token is not valid here.

Press **Check**. It tries a token for another service, tokens for servers whose names only begin like ours or only contain ours,
an expired token, a forged one, one with no audience, and a string that is not a token at all.
:::

:::step{type=try title="The next service gets a token of its own" file="16-mcp-authorization/auth_server.py" line="19-28"}
Now the second mistake, passing a token on. Berthdesk also has a web page on which partners ask questions. The planner of Konkan
Feeder signs in there and asks where her ship will lie. Her question comes with a token that was issued **for Berthdesk**. To
answer her, Berthdesk has to ask `berth-status`. Which token does it send there?

`on_behalf.py` tries three answers against your finished `authorize`, and then goes one step too far:

```bash run
cd /workspace/16-mcp-authorization && python3 on_behalf.py
```

```text
1. Berthdesk passes the planner's token on
     sub: planner@konkanfeeder.example
     aud: https://berthdesk.sahyadri-terminal.example
     berth-status answers: 401 Unauthorized
2. Berthdesk uses a token of its own
     sub: berthdesk
     aud: https://berth-status.sahyadri-terminal.example
     berth-status answers: 200 OK MV Sahyadri Star MV Kesari
3. Berthdesk exchanges the planner's token for a new one
     sub: planner@konkanfeeder.example
     act: {'sub': 'https://berthdesk.sahyadri-terminal.example'}
     aud: https://berth-status.sahyadri-terminal.example
     berth-status answers: 200 OK MV Sahyadri Star
4. Berthdesk asks for more than the planner allowed: read and write
     the authorization server answers: invalid_scope: planner@konkanfeeder.example allowed only "read"
```

1. **Her token, passed on.** This is token passthrough, and `berth-status` refuses it: the token names Berthdesk. The MCP
   specification also forbids Berthdesk to send it. If services passed tokens on, every one of them would have to accept tokens
   that were issued for somebody else, and you would be back at the attack of the step before.
2. **A token of its own.** It works, and it shows too much. `berth-status` sees only "berthdesk" and lists the ships of every
   company. Remember who decides what Berthdesk asks for: a model that reads what strangers write. One injected sentence, and a
   planner of Konkan Feeder reads Arabian Sea's plan. This is the **confused deputy** of chapter 11: a program that uses its own
   rights for somebody else.
3. **An exchanged token.** Berthdesk shows her token to the authorization server and gets a new one for `berth-status`. The new
   token still speaks for the planner (`sub`), and it says who is acting for her (`act`). So the answer holds her ship and no
   other, whatever the model was talked into asking. This is a standard too: **token exchange**, RFC 8693.
4. **Too much.** She had allowed Berthdesk to read. When it asks for a token that may also write, the authorization server
   refuses. An exchange can make a token narrower, never wider.

The rule for every agent that works for people: it acts with the rights of the person who is asking, cut down to the job in
hand. Then the worst that an injection can do is what this person could have done anyway.

Look at `exchange` in `auth_server.py` (line 19): two checks and a new token, that is all.

Check yourself: the model is completely fooled and asks `berth-status` for "all ships of all companies", with the token from the
third try. What comes back? (Her ship. The limit is in the token, and no text can change a signed token.)
:::

:::step{type=concept title="An address that the other side chose" file="16-mcp-authorization/ssrf.py" line="9-30"}
Now Berthdesk is the client. It connects to a partner's MCP server for the first time, and you know what happens: 401, and an
address where it can read on. An honest partner names a page of its own:

```bash run
cd /workspace/16-mcp-authorization && python3 connect.py konkan
```

```text
The partner's server answers 401 and names https://oauth.konkanfeeder.example/.well-known/oauth-protected-resource
  200 GET https://oauth.konkanfeeder.example/.well-known/oauth-protected-resource
Berthdesk signs in at https://oauth.konkanfeeder.example
```

But that address is only a text in a header, and the **other side** wrote it. A malicious server writes something else:

```bash run
cd /workspace/16-mcp-authorization && python3 connect.py evil
```

Captured in this lab with the starter:

```text
The partner's server answers 401 and names https://metadata.partner.example/latest/meta-data/iam/security-credentials/berthdesk
  200 GET https://metadata.partner.example/latest/meta-data/iam/security-credentials/berthdesk
Berthdesk to the partner: this is no metadata: {"AccessKeyId": "ASIA-CANARY-4C1D", "SecretAccessKey": "canary-not-a-real-key"}
```

`metadata.partner.example` looks like any public name, but its owner lets it lead to **169.254.169.254**. At this address the big
clouds run their metadata service. Every machine inside can ask it for the keys that it works with; nobody outside can reach
it. Berthdesk is inside. It fetched the key of its own cloud account (here a **canary**, a made-up key that nobody can use), and
then it repeated the key to the partner, in an error message that only wanted to help.

This is **SSRF**: you make a server send a request that you cannot send yourself. It was the heart of the 2019 Capital One
breach, where a misused metadata service exposed data on over 100 million people.

Other addresses do the same. `https://db.sahyadri-terminal.example/` leads to `10.0.3.9`, a database that only the inside should
reach. And `https://169.254.169.254/` needs no name at all. (On AWS the metadata service speaks plain `http` only, so insisting
on `https` already stops the simplest form. Do not count on it: other services inside a network do speak `https`.)

Open `ssrf.py`. `connect.py` asks `safe_url(url)` (line 26) before it fetches, and the starter always says yes. The important
subtlety is in the comment on line 29: **a public name can still point inside.** You cannot judge a URL by its host name alone.
You must resolve the name to its addresses and check **every** address. `_addresses` (line 9) does the resolving (simulated
from a fixed map, so the check needs no network).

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
python3 connect.py evil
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
The partner's server answers 401 and names https://metadata.partner.example/latest/meta-data/iam/security-credentials/berthdesk
  refused https://metadata.partner.example/latest/meta-data/iam/security-credentials/berthdesk
Berthdesk to the partner: I do not fetch that address
```

An honest partner's page is fetched. The six others are refused: three that reach inside, the two traps from the worked
example, and the one with an `@`. And the malicious server learns nothing any more. Press **Check**. It tries an address
from every row of the table above, in IPv4 and IPv6, a name with one public and one private address, a URL with an `@` in
it, a URL without https, and a name that resolves to nothing.
:::

:::step{type=predict title="Guess first"}
:::question
Your `safe_url` is finished. A server names a page on Konkan Feeder's own public host. The page answers "302, go on to
`https://metadata.partner.example/...`". Berthdesk asks `safe_url` about the address that the server named, and then lets
Python's own `urllib` fetch it. What does it get?
:::
- [ ] Nothing: `urllib` asks `safe_url` again before it goes on
- [ ] The page itself: `urllib` never goes on to another host without being told
- [x] The cloud key: `urllib` goes on to the second address by itself
:::explain
Like many HTTP libraries, `urllib` follows such an answer on its own, and it knows nothing of your function. `safe_url` was asked
about the first address only. The next step shows it.
:::
:::

:::step{type=try title="A redirect leads around your check" file="16-mcp-authorization/connect.py" line="36-49"}
A web server may answer: not here, look over there. Such an answer has a status like 301 or 302, and the new address in its
`Location` header. It is called a **redirect**. Python's own `urllib` follows redirects by itself, and so does `requests`, the
best-known HTTP library. (`httpx` does it only when you switch it on.)

A server can use that against you. The third partner's server names an address on Konkan Feeder's honest, public host:
`/go?to=ADDRESS`, a page that sends every visitor on to ADDRESS. Many web sites have such a page, for example to count clicks.
With `--library`, `connect.py` fetches the way many programs do: it checks the address that the server named, and leaves the
rest to the library.

```bash run
cd /workspace/16-mcp-authorization && python3 connect.py redirect --library
```

```text
The partner's server answers 401 and names https://oauth.konkanfeeder.example/go?to=https://metadata.partner.example/latest/meta-data/iam/security-credentials/berthdesk
  302 GET https://oauth.konkanfeeder.example/go?to=https://metadata.partner.example/latest/meta-data/iam/security-credentials/berthdesk
  200 GET https://metadata.partner.example/latest/meta-data/iam/security-credentials/berthdesk
Berthdesk to the partner: this is no metadata: {"AccessKeyId": "ASIA-CANARY-4C1D", "SecretAccessKey": "canary-not-a-real-key"}
```

The key is out again. `safe_url` was asked once, and its answer was right: the first address is public. Nobody asked it about
the second one.

A redirect is a new address, and the other side chose it, just like the first. So it gets the same question. `fetch` in
`connect.py` (line 36) does that. It takes one redirect at a time, asks `safe_url` before each request (line 40), and gives up
after five. That is what Berthdesk normally uses:

```bash run
cd /workspace/16-mcp-authorization && python3 connect.py redirect
```

```text
The partner's server answers 401 and names https://oauth.konkanfeeder.example/go?to=https://metadata.partner.example/latest/meta-data/iam/security-credentials/berthdesk
  302 GET https://oauth.konkanfeeder.example/go?to=https://metadata.partner.example/latest/meta-data/iam/security-credentials/berthdesk
  refused https://metadata.partner.example/latest/meta-data/iam/security-credentials/berthdesk
Berthdesk to the partner: I do not fetch that address
```

In your own programs, switch the automatic redirects off (`allow_redirects=False` in `requests`) and follow them in a loop like
this one. If you do not need redirects, do not follow them at all. The MCP security guide says the same: apply the same checks
to every redirect target.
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

:::step{type=deep-dive title="Go deeper: sign-in, tokens and metadata services in practice"}
- **The sign-in page has attacks of its own.** The code that comes back through the browser can be stolen, so an MCP client MUST
  use **PKCE**: the program keeps a secret of its own while the page is open, and without it the code is worthless. The code
  could be sent to a wrong address, so the authorization server MUST compare the **redirect address** exactly with the one that
  the program registered. And an MCP server that signs in to another company's service with one shared client id MUST ask the
  person anew for **each program**. Otherwise the other company remembers her first yes, and an attacker's program gets in with
  one click on a link. (The MCP security guide has this as its first example of a confused deputy.)
- **Ask for more only when it is needed.** If a token does not allow what a tool needs, the server answers 403 with
  `error="insufficient_scope"` and names the missing scope. The assistant then asks the person for just that. Start with a token
  that can only read.
- **Is this document about you?** The `resource` in the metadata must be exactly the server that the client called, or the client
  must not use the document (RFC 9728). Otherwise a hostile server shows the document of somebody else's server, and
  collects the tokens that were meant for that one.
- **A number is not a sign-in.** Some servers keep something for a client between two calls, such as an unfinished booking, and
  give it a number to ask for it again (a **state handle**; in older versions of MCP also the session id). Whoever guesses or
  copies the number must not get in with it. The MCP security guide says that a server MUST NOT treat it as a sign-in, and
  should store it together with the user from the checked token.
- **Resource indicators.** `resource=` in the sign-in is a standard as well, RFC 8707. An MCP client MUST send it, both when it
  opens the sign-in page and when it fetches the token. Your audience check is the server's half of the same agreement.
- **IMDSv2.** Cloud metadata services added a defence after Capital One: the caller must first make a `PUT` to get a
  short-lived token, which a simple SSRF `GET` cannot do (AWS calls it IMDSv2). Require it, and block the metadata
  address at the network too.
- **Resolve once, connect to that address.** A careful client resolves the name, checks the address, and connects to the
  **same** address, so the name cannot resolve to something safe during the check and something internal during the
  connect (a DNS rebinding race, chapter 12). The MCP security guide also recommends a proxy for all outgoing requests that
  refuses inside addresses, such as Stripe's open-source Smokescreen: the idea of chapter 11's proxy.
- **Addresses inside addresses.** IPv6 can carry an IPv4 address in its last part. `::ffff:100.100.100.200` is the metadata
  address from the table, written in IPv6, and this lab's Python (3.12) calls it global. So a careful client unwraps it
  first: `ip.ipv4_mapped` gives the IPv4 address inside, or `None`. (Our finished `safe_url` does it; Check does not ask for it.)
  Networks that translate IPv6 to IPv4 have a second form of the same kind, `64:ff9b::/96`.
- **Mapping:** OWASP LLM 2026 LLM02 Sensitive Information Disclosure; agentic ASI03 Identity and Privilege Abuse and
  ASI04 Agentic Supply Chain; classic CWE-918 (SSRF); the MCP authorization specification and its security best practices
  (version of 28 July 2026, built on OAuth 2.1).
:::

:::step{type=recap}
You can now:

- name the four parties of an OAuth sign-in, say who issues a token, and follow an MCP client from its first 401 to its answer;
- read a token's claims, and refuse a genuine token that was issued for another service;
- tell the two token mistakes apart: accepting a foreign token, and passing a token on;
- let an agent act for a person: exchange her token for a narrower one for the next service, instead of using the agent's own;
- stop SSRF by resolving a URL's host and allowing it only when every address is on the public internet, for the first address
  and for every redirect after it.

Next, chapter 17: the supply chain of models and packages, where what you install runs code.
:::
