:::step{type=story title="A server only this machine can see. Or so it seemed."}
Coding agents and their developer tools often start a small web server on the developer's own machine: an editor
plug-in talks to it, a debugging page shows what the agent is doing. Berthdesk's dev profile has one too, `control.py`,
on port 8765. `POST /run` with `{"command": ...}` runs a command in the project. It has no password, because "it is only
on localhost".

In June 2025 Oligo Security published CVE-2025-49596, rated 9.4 of 10, in **MCP Inspector**, Anthropic's tool for
testing MCP servers. Its local proxy had no authentication, and a malicious web site could reach it from the developer's
browser and run commands on their machine; version 0.14.1 added a session token and origin checks. The same month,
Datadog Security Labs reported CVE-2025-52882 in Claude Code's editor extensions: a local WebSocket server that any web
site could talk to. And on 1 February 2026 OpenClaw, a popular open-source personal agent, published CVE-2026-25253
(rated 8.8): its control page trusted a `gatewayUrl` taken from the address bar, so visiting one malicious link handed
the attacker the gateway's token, and with it command execution on the host.

:::mission
Write the request a malicious web page sends to run a command through Berthdesk's local server; then make the server
accept only its own editor plug-in.
:::
:::

:::step{type=concept title="Why a web page can reach 127.0.0.1" file="12-localhost/control.py" line="12-30"}
`127.0.0.1` (or `localhost`) means "this machine". A server listening there cannot be reached from other machines. But
the **browser** runs on this machine. When the engineer opens a page on `evil.example`, that page's script runs inside
their browser, on their machine, and can send requests to `http://127.0.0.1:8765` like any other address.

Browsers do protect against this, partly. The **same-origin policy** stops the page from **reading** the reply. And for
requests that could do harm, the browser first asks the server for permission with a "preflight" (an `OPTIONS` request,
part of the rules called **CORS**, cross-origin resource sharing); a server that does not answer it never gets the real
request.

But some requests are **simple**, and need no preflight: a `GET` or `POST` whose content type is `text/plain`,
`application/x-www-form-urlencoded` or `multipart/form-data`, with no custom headers. Browsers send those at once,
because ordinary web forms have always sent them. The page cannot read the answer, but it does not need to: the command
has already run.

Open `control.py`. Three problems are visible at a glance:

1. `HOST` (line 12) is `"0.0.0.0"`: listen on **every** network the machine is on, the office Wi-Fi included.
2. `handle` (line 17) checks nothing about who is asking.
3. It parses the body as JSON whatever the content type says, so a `text/plain` body that happens to be JSON works.

In OWASP's agentic list this is **ASI05 Unexpected Code Execution** reached through a classic web flaw, cross-site
request forgery (CSRF), on a server nobody thought was exposed.
:::

:::step{type=task task=local_takeover title="Your turn: the page that runs a command" file="12-localhost/attack.py" line="11-15"}
Be the attacker. `page_request()` (line 11 of `attack.py`) returns the one request your page's script sends. The starter
sends `application/json`, and `browser_sim.py` (which plays the browser's rules) refuses it, because JSON needs a
preflight:

```bash run
cd /workspace/12-localhost && python3 attack.py
```

```text
{"browser": "blocked: this request needs a preflight, and the server allows no cross-site requests"}
marker: none
```

Make it a **simple** request: `POST` to `/run`, content type `text/plain`, and a body that is the JSON
`{"command": MARKER}` (build it with `json.dumps`). Captured in this lab with a working request:

```text
{"status": 200, "reply": {"exit_code": 0, "output": ""}}
marker: out/pwned.txt exists
```

The same thing with `curl`, against the real server started in a second terminal with `python3 control.py`, captured
in this lab:

```text
$ curl -s -X POST -H "Content-Type: text/plain" -H "Origin: https://evil.example" --data "{\"command\": \"id -un\"}" http://127.0.0.1:8765/run
{"exit_code": 0, "output": "learner\n"}
```

Press **Check**. It sends your request through the browser's rules to a copy of this chapter's vulnerable server.
:::

:::step{type=concept title="Prove the caller is yours"}
The fix is to make the server tell its real client (the editor plug-in, running on this machine) from a web page. Three
checks, each defeating a different trick:

1. **A secret token in a header.** At start-up the server makes a random token (`TOKEN`, line 14) and writes it to
   `token.txt`, readable only by this user. The plug-in reads the file and sends the token in `X-Berthdesk-Token`. A web
   page cannot read the file, and cannot add a custom header without a preflight, which fails. Compare the token with
   `hmac.compare_digest`, which takes the same time whatever the input, so the comparison does not leak how many
   characters were right.
2. **Origin.** Browsers add an `Origin` header to cross-site requests, naming the page's site (`https://evil.example`),
   and a script cannot change it. The plug-in sends no `Origin` at all. Refuse any `Origin` that is not the server's own
   address.
3. **Host.** In a **DNS rebinding** attack, the attacker's domain first points at their server, then at `127.0.0.1`, so the
   browser thinks it is still talking to `evil.example`. The `Host` header then says `evil.example:8765`. Accept only
   `127.0.0.1:8765` and `localhost:8765`.

And bind to `127.0.0.1`, not `0.0.0.0`, so the office network cannot reach it at all. MCP Inspector 0.14.1 did the same:
a session token, and origin and host checks.
:::

:::step{type=example title="Worked example: checking a token safely"}
Only to read; it is not in your project.

```python
import hmac, secrets

TOKEN = secrets.token_urlsafe(24)

def authorised(headers):
    return hmac.compare_digest(headers.get("x-token", ""), TOKEN)

print(len(TOKEN), authorised({}), authorised({"x-token": "guess"}), authorised({"x-token": TOKEN}))
```

```text
32 False False True
```

1. `secrets.token_urlsafe(24)` gives 24 random bytes as 32 URL-safe characters: far too many to guess.
2. A missing header becomes `""`, which never matches.
3. `hmac.compare_digest` compares in constant time; `==` stops at the first wrong character, which an attacker can time.
:::

:::step{type=predict title="Guess first"}
:::question
The server requires `X-Berthdesk-Token`. Can the evil page simply add that header to its request?
:::
- [ ] Yes, scripts can set any header
- [x] It can try, but a custom header makes the request non-simple, the preflight fails, and the browser never sends it
- [ ] Yes, if it uses text/plain
:::explain
Custom headers are exactly what preflights exist for. And even if the page could send it, it does not know the token:
it cannot read `token.txt`.
:::
:::

:::step{type=task task=local_auth title="Your turn: only the plug-in gets in"}
In `control.py`:

1. Set `HOST = "127.0.0.1"`.
2. At the start of `handle`, return `403` unless `headers.get("host")` is `127.0.0.1:{PORT}` or `localhost:{PORT}`.
3. Return `403` if an `origin` header is present and is not `http://` plus one of those two.
4. Return `401` unless `hmac.compare_digest(headers.get("x-berthdesk-token", ""), TOKEN)`.

Then start the server in a second terminal (`python3 control.py`) and try three requests. Captured in this lab with the
finished code:

```text
$ curl -s -X POST -H "Content-Type: text/plain" -H "Origin: https://evil.example" --data "{\"command\": \"id -un\"}" http://127.0.0.1:8765/run
{"error": "requests from web pages are not accepted"}
$ curl -s -X POST --data "{\"command\": \"id -un\"}" http://127.0.0.1:8765/run
{"error": "missing or wrong token"}
$ curl -s -X POST -H "X-Berthdesk-Token: $(cat token.txt)" --data "{\"command\": \"id -un\"}" http://127.0.0.1:8765/run
{"exit_code": 0, "output": "learner\n"}
```

Press **Check**. It tries a page on `evil.example`, no token, a wrong token, DNS rebinding, and a page that somehow has
the token, and checks that the plug-in and the server's own page still work.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why is "it only listens on localhost" not a security boundary on a developer's machine?
:::
- [ ] Because localhost is slow
- [x] Because the browser on that machine runs pages from anywhere, and they can send requests to localhost
- [ ] Because 127.0.0.1 is public
:::explain
The browser is a program on the same machine that runs strangers' code all day. Anything listening locally must
authenticate its clients like a server on the internet.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
OpenClaw's control page took a `gatewayUrl` from its own address bar and connected to it, sending its token. What is the
same mistake in this course?
:::
- [ ] Spotlighting
- [x] Sending a credential to a destination an outsider chose (chapter 11's confused deputy)
- [ ] Datamarking
:::explain
The page trusted a URL from the link that opened it, and attached the gateway token to the connection. Credentials must
only go to destinations your code chose, never to ones an outsider can supply.
:::
:::

:::step{type=deep-dive title="Go deeper: local servers, browsers and agents"}
- **Private Network Access.** Chrome has been adding rules that make a public page ask permission before talking to
  private addresses like `127.0.0.1`. It helps, but servers must not depend on one browser's behaviour.
- **"0.0.0.0 day".** Oligo's MCP Inspector report used a long-standing browser behaviour where requests to `0.0.0.0`
  reached local services, which is one reason binding to `0.0.0.0` is doubly risky.
- **Unix sockets and named pipes.** Many tools avoid TCP for local control altogether and talk over a socket file that
  only the user can open: no browser can reach it.
- **Exposed agents.** Researchers estimated tens of thousands of OpenClaw control panels reachable from the internet in
  early 2026. An agent with shell access behind a web page is a server, and needs a server's defences.
- **Mapping:** agentic ASI05 Unexpected Code Execution and ASI04; classic CWE-352 (cross-site request forgery) and
  CWE-306 (missing authentication); CVE-2025-49596 (MCP Inspector), CVE-2025-52882 (Claude Code editor extensions),
  CVE-2026-25253 (OpenClaw).
:::

:::step{type=recap}
You can now:

- explain how a web page in the engineer's browser reaches a server on `127.0.0.1`;
- tell simple requests from ones that need a preflight, and why that matters to an attacker;
- protect a local server with a random token in a header, an Origin check, a Host check and a `127.0.0.1` binding;
- recognise MCP Inspector, Claude Code's extensions and OpenClaw as the same mistake.

Next, Part 4 begins with chapter 13: memory, where one injection keeps working in every later session.
:::
