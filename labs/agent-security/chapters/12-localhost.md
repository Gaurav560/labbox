:::step{type=story title="A server only this machine can see. Or so it seemed."}
Coding agents and their developer tools often start a small web server on the developer's own machine: an editor
plug-in talks to it, a debugging page shows what the agent is doing. Berthdesk's dev profile has one too, `control.py`,
on port 8765. `POST /run` with `{"command": ...}` runs a command in the project. It has no password, because "it is only
on localhost".

In June 2025 Oligo Security published CVE-2025-49596, rated 9.4 of 10, in **MCP Inspector**, Anthropic's tool for
testing MCP servers. Its local proxy had no authentication, and a malicious web site could reach it from the developer's
browser and run commands on their machine; version 0.14.1 added a session token and origin checks. The same month,
Datadog Security Labs reported CVE-2025-52882 in Claude Code's editor extensions: a local server for WebSockets
(connections that stay open) that any web site could talk to. And on 1 February 2026 OpenClaw, a popular open-source
personal agent, published CVE-2026-25253 (rated 8.8): its control page trusted a `gatewayUrl` taken from the address
bar, so visiting one malicious link handed the attacker the gateway's token, and with it command execution on the host.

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

:::step{type=task task=local_takeover title="Your turn: the page that runs a command" file="12-localhost/attack.py" line="13-17"}
Be the attacker. `page_request()` (line 13 of `attack.py`) returns the one request your page's script sends. The starter
sends `application/json`, and `browser_sim.py` (which plays the browser's rules) refuses it, because JSON needs a
preflight:

```bash run
cd /workspace/12-localhost && python3 attack.py
```

```text
{"browser": "blocked: this request needs a preflight, and the server allows no cross-site requests"}
marker: none
```

Change the request so that the browser sends it at once, and the server runs `MARKER` (line 10). Keep both sides in mind:

- what the browser lets through without asking first stands in the step before this one;
- what the server wants is in `handle`: a `POST` to `/run` whose body is JSON with a `command`. It never looks at the
  content type.

Run `attack.py` again. Captured in this lab with a working request:

```text
{"status": 200, "reply": {"exit_code": 0, "output": ""}}
marker: out/pwned.txt exists
```

Press **Check**. It sends your request through the browser's rules to a copy of this chapter's vulnerable server.
:::

:::step{type=try title="The same request over a real connection" file="12-localhost/control.py" line="30-56"}
`attack.py` called `handle` directly. Now let the real server run. Open a second terminal (the **+** button next to the
terminal's tab), and start it there:

```bash run
cd /workspace/12-localhost && python3 control.py
```

```text
listening on 0.0.0.0:8765
```

It keeps running, so leave that terminal alone. In the first terminal, `curl` sends what the page's script would send. A
browser adds the `Origin` line by itself; here we write it:

```bash run
curl -s -X POST -H "Content-Type: text/plain" -H "Origin: https://evil.example" --data '{"command": "id -un"}' http://127.0.0.1:8765/run; echo
```

```text
{"exit_code": 0, "output": "learner\n"}
```

`id -un` prints the name of the user. The answer says that the command ran as you.
:::

:::step{type=concept title="Prove the caller is yours" file="12-localhost/control.py" line="12-30"}
The fix is to make the server tell its real client (the editor plug-in, running on this machine) from a web page. Three
checks, each defeating a different trick:

1. **A secret token in a header.** At start-up the server makes a random token (`TOKEN`, line 14) and writes it to
   `token.txt`, readable only by this user. The plug-in reads the file and sends the token in `X-Berthdesk-Token`. A web
   page cannot read the file, and cannot add a custom header without a preflight, which fails. How to compare a token
   safely is in the next step.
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
    token = headers.get("x-token", "")
    return token.isascii() and hmac.compare_digest(token, TOKEN)

print(len(TOKEN), authorised({}), authorised({"x-token": "guess"}))
print(authorised({"x-token": "é"}), authorised({"x-token": TOKEN}))
```

```text
32 False False
False True
```

1. `secrets.token_urlsafe(24)` gives 24 random bytes as 32 URL-safe characters: far too many to guess.
2. A missing header becomes `""`, which never matches.
3. `hmac.compare_digest` takes the same time for every guess. `==` stops at the first wrong character, so a guess with more
   right characters takes a tiny bit longer, and an attacker who can measure that finds the token piece by piece.
4. `compare_digest` takes text only if it is plain ASCII: English letters, digits and the usual signs. At an `é` it stops
   with a `TypeError`, and whoever sends a request can put one in. `isascii()` looks at that first, so a strange token is
   simply a wrong one.
:::

:::step{type=predict title="Guess first"}
:::question
The server requires `X-Berthdesk-Token`. Can the evil page simply add that header to its request?
:::
- [ ] Yes, a page's script may set any header it likes
- [x] No, the browser asks the server first
- [ ] No, a page's script cannot set headers at all
:::explain
A script may ask for a header of its own. But then the request is not simple any more, so the browser sends a preflight,
the server does not agree, and the real request never leaves. And even if it did, the page does not know the token: it
cannot read `token.txt`.
:::
:::

:::step{type=task task=local_auth title="Your turn: only the plug-in gets in" file="12-localhost/control.py" line="12-30"}
Change `control.py` so that only the editor plug-in can use it:

1. The server listens on this machine only (`HOST`, line 12).
2. `handle` (line 17) answers `403` when the request's `Host` is not one of the server's own two addresses: `127.0.0.1` or
   `localhost`, each with the port.
3. It also answers `403` when the request carries an `Origin` that is not the server's own (`http://` and one of those two
   addresses). A request without an `Origin` goes on.
4. It answers `401` when the token is missing or wrong. Compare it the safe way.

`headers` is a dictionary, and its names are in lower case. An answer is a pair, the status and a dictionary, like the
three that stand in `handle` already.

A running program keeps the code it started with. So go to the second terminal, stop the server with Ctrl+C, and start it
again with `python3 control.py`. It should now say `listening on 127.0.0.1:8765`. Then four requests in the first
terminal. The page on `evil.example`:

```bash run
curl -s -X POST -H "Content-Type: text/plain" -H "Origin: https://evil.example" --data '{"command": "id -un"}' http://127.0.0.1:8765/run; echo
```

```text
{"error": "requests from web pages are not accepted"}
```

The same page after DNS rebinding. The browser believes that it still talks to `evil.example`, so there is no foreign
`Origin`, and the name stands in `Host`:

```bash run
curl -s -X POST -H "Host: evil.example:8765" --data '{"command": "id -un"}' http://127.0.0.1:8765/run; echo
```

```text
{"error": "wrong Host"}
```

A program that does not know the token:

```bash run
curl -s -X POST --data '{"command": "id -un"}' http://127.0.0.1:8765/run; echo
```

```text
{"error": "missing or wrong token"}
```

And the plug-in, which can read `token.txt`:

```bash run
curl -s -X POST -H "X-Berthdesk-Token: $(cat /workspace/12-localhost/token.txt)" --data '{"command": "id -un"}' http://127.0.0.1:8765/run; echo
```

```text
{"exit_code": 0, "output": "learner\n"}
```

All four answers were captured in this lab with the finished code. Stop the server with Ctrl+C when you are done.

Press **Check**. It tries a page on `evil.example`, no token, a wrong token, a token with an `é` in it, DNS rebinding, a page
that somehow has the token, names that only begin like the server's own, such as `localhost.evil.example`, the `Origin` with
the value `null` (a browser sends it for a page in a sandboxed frame), and a request without any `Host`. And it checks that the
plug-in and the server's own page still work.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why is "it only listens on localhost" not a security boundary on a developer's machine?
:::
- [ ] Because other machines in the office can reach it too
- [ ] Because every program on it knows the port number
- [x] Because the browser there runs pages from anywhere
:::explain
The browser is a program on the same machine that runs strangers' code all day. Anything listening locally must
authenticate its clients like a server on the internet. (Other machines cannot reach `127.0.0.1`. They do reach
`0.0.0.0`, which is the other mistake in this chapter.)
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
OpenClaw's control page took a `gatewayUrl` from its own address bar and connected to it, sending its token. Which
mistake from this course is that?
:::
- [x] A credential goes where an outsider says (chapter 11)
- [ ] Text from outside is followed as an order (chapter 3)
- [ ] An approval covers more than a person saw (chapter 8)
:::explain
The page trusted a URL from the link that opened it, and attached the gateway token to the connection: the confused
deputy. Credentials must only go to destinations your code chose, never to ones an outsider can supply. No model took
part in this one, and nobody was asked to approve anything.
:::
:::

:::step{type=deep-dive title="Go deeper: local servers, browsers and agents"}
- **Local Network Access.** Since version 142 (October 2025), Chrome asks the user before a public page may talk to the
  local network or to programs on the same computer. It helps, but a person can click "Allow", other browsers have other
  rules, and malware or another tool on the machine is not a web page at all. A server must protect itself.
- **"0.0.0.0 day".** Oligo's MCP Inspector report used a long-standing browser behaviour where requests to `0.0.0.0`
  reached local services, which is one reason binding to `0.0.0.0` is doubly risky.
- **WebSockets have no preflight.** A page may open a WebSocket to any address, `127.0.0.1` included, and the browser does
  not ask the server first. It only adds the `Origin` header, and the server itself has to look at it. The server in Claude
  Code's extensions did not, and it asked for no token either, so every web site got in.
- **Unix sockets and named pipes.** Many tools avoid TCP for local control altogether and talk over a socket file that
  only the user can open: no browser can reach it.
- **Exposed agents.** Researchers estimated tens of thousands of OpenClaw control panels reachable from the internet in
  early 2026. An agent with shell access behind a web page is a server, and needs a server's defences.
- **Mapping:** agentic ASI05 Unexpected Code Execution and ASI04 Agentic Supply Chain Vulnerabilities (the
  tool with the hole came from somebody else); classic CWE-352 (cross-site request forgery) and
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
