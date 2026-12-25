:::step{type=story title="Anyone can knock"}
Opsdesk can read incidents, export logs with customer orders in them, and roll back production. So far it has trusted
everyone who can reach port 8080. On an engineer's laptop that was nearly acceptable; on Kaveri Cloud's network it is
not. The security team's review lists three findings:

1. **Any web page can try.** A page that an engineer opens in a browser can send requests to `localhost:8080` or to
   Opsdesk's internal address. Spring AI refuses every request that carries an `Origin` header, which stops those pages. It
   also stops the operations dashboard (`https://ops.kaveri.cloud`), a web page that should be allowed.
2. **Any host name is accepted.** An attacker can let a name of their own, like `evil.example`, point to Opsdesk's address.
   This trick is called **DNS rebinding** (DNS is the system that turns names into addresses). The browser then believes that
   Opsdesk is a part of the attacker's site, and lets the attacker's page talk to it.
3. **Nobody has to say who they are.** No key, no sign-in: whoever reaches the port is in.

The specification asks the same of HTTP servers: check `Origin` on every request, let a local server listen only on
localhost, and require authentication. This chapter shuts the first two doors and puts a key on the third.

:::mission
Allow exactly the right web pages and host names to reach `/mcp`; then require Opsdesk's API key on every path,
from the environment, compared in constant time, with a proper 401 for everyone else.
:::
:::

:::step{type=history title="A lock with a challenge in the window"}
In 1790 Joseph Bramah put one of his locks in the window of his London shop, with a promise painted on a board: 200
guineas to the first person who could pick or open it. For sixty-one years nobody did. In 1851 the American locksmith
Alfred Hobbs, in London for the Great Exhibition, took up the challenge and opened it after about fifty hours of work
over sixteen days.

:::photo{src="/lesson-images/mcp-servers/bramah-challenge-lock.webp" alt="A black painted wooden board with a padlock at the top and gold lettering: The artist who can make an instrument that will pick or open this lock shall receive 200 guineas the moment it is produced" credit="Geni" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Bramah_challenge_lock.JPG"}
Bramah's challenge lock and its board, now in the Science Museum, London. It stood unpicked from 1790 until Alfred Hobbs opened it in 1851.
:::

Two lessons for servers: a lock is only as good as the attempts it has been tested against, and a key should be
checked in a way that gives a picker no hints. The constant-time comparison in this chapter is that second lesson.
:::

:::step{type=concept title="Origin and Host" file="13-lock-the-door/src/main/java/com/opsdesk/DoorConfig.java" line="1-25"}
Two request headers tell a server where a request came from and where it was sent:

| Header | Set by | Says | A bad value means |
|---|---|---|---|
| `Origin` | browsers, on requests from a web page | which page sent it (`https://ops.kaveri.cloud`) | a page you did not choose |
| `Host` | every HTTP client | which server name the request was addressed to | DNS rebinding: an attacker's name that now points at you |

Programs like `curl` or the Java client send no `Origin`. A browser adds it to every POST that a page sends, and an MCP
request is a POST. So the rule is: no `Origin` is fine, an `Origin` must be on the list, and the `Host` must always be on the
list.

See how the door stands today. Stop the Opsdesk of chapter 12 with **Ctrl+C** in the first tab, and start this chapter's
there:

```bash run
cd /workspace/13-lock-the-door && mvn -q -o spring-boot:run
```

(If the old one keeps running, the new one ends with `Port 8080 was already in use`.) `door.sh` in your folder knocks: it
sends one correct `server/discover` with an extra header, and prints the status. In the second tab, knock as the dashboard,
then as a page of `evil.example`:

```bash run
cd /workspace/13-lock-the-door && bash door.sh "Origin: https://ops.kaveri.cloud"
bash door.sh "Host: evil.example:8080"
```

```text
HTTP 403
Invalid Origin header
HTTP 200
```

The friend stays outside, and the stranger gets in.

The MCP Java SDK has the right check ready, the class `DefaultServerTransportSecurityValidator`. You tell its builder who may
come in, and give it to Spring AI as a bean of the type `ServerHttpHeaderValidator`; Spring AI then uses it instead of its own
rule. (Both types are in the package `io.modelcontextprotocol.server.transport`.) This is the door of another server, which
only one web page may use, under one name:

```java
@Bean
ServerHttpHeaderValidator deployConsoleDoor() {
    return DefaultServerTransportSecurityValidator.builder()
            .allowedOrigin("https://deploys.kaveri.cloud")
            .allowedHost("deploys.kaveri.cloud:443")
            .build();
}
```

`allowedOrigins(...)` and `allowedHosts(...)`, with an s, take a whole list. Two things we saw when we tried it in this lab:

- Hosts are compared **with their port**. With `localhost:8080` on the list, the host `localhost` alone is refused.
- A wrong `Origin` gets the status 403 (Forbidden), a wrong `Host` gets **421** (Misdirected Request: this server does not
  answer for that name).

`DoorConfig.java` already reads two lists from `application.properties`: `opsdesk.allowed-origins` and
`opsdesk.allowed-hosts`. So the platform team can add a web page without touching the code.

Check yourself: a local stdio server (chapter 9) has no `Origin` or `Host` to check. Why is it safe from web pages?
(It listens on no port at all: only the host that started it can talk to it.)
:::

:::step{type=task task=origin_check title="Your turn: the right pages and names" file="13-lock-the-door/src/main/java/com/opsdesk/DoorConfig.java" line="21-24"}
In `DoorConfig.java`, give Opsdesk its own header validator. It knows the two lists that the class has read; write no address
into the code. Then the door must do this:

| A request comes | Opsdesk answers |
|---|---|
| with no `Origin`, for the host `localhost:8080` | 200 |
| with `Origin: https://ops.kaveri.cloud` | 200 |
| with `Origin: http://evil.example` | 403 |
| for the host `evil.example:8080` | 421 |

Stop Opsdesk with **Ctrl+C** in the first tab, and start it again:

```bash run
cd /workspace/13-lock-the-door && mvn -q -o spring-boot:run
```

In the second tab, knock four times, in the order of the table:

```bash run
cd /workspace/13-lock-the-door && bash door.sh
bash door.sh "Origin: https://ops.kaveri.cloud"
bash door.sh "Origin: http://evil.example"
bash door.sh "Host: evil.example:8080"
```

Captured in this lab with the finished code:

```text
HTTP 200
HTTP 200
HTTP 403
Invalid Origin header
HTTP 421
Invalid Host header
```

Press **Check**. It starts Opsdesk on another port and changes both lists: the new port into the hosts, and a second page,
`https://status.kaveri.cloud`, into the origins. Then it sends all four and two more: that second page, and
`https://ops.kaveri.cloud.evil.example`, a stranger with a familiar beginning.
:::

:::step{type=concept title="An API key, done properly" file="13-lock-the-door/src/main/java/com/opsdesk/ApiKeyFilter.java" line="1-42"}
An API key is a shared secret: the caller sends it, the server compares. It is the simplest authentication, and easy to
get subtly wrong. Five rules:

1. **Send it in the header `Authorization: Bearer <key>`.** This is the standard place; many proxies and logging tools know
   that it is secret, and the OAuth access tokens that usually replace keys use the same header.
2. **Keep it out of files.** A setting can take its value from the environment: `spring.ai.openai.api-key=${OPENAI_API_KEY:not-set}`,
   as you know it from chapter 8. What stands after the colon is the default, for a machine without that variable. A key for a
   door gets **no** colon and no default: if the variable is missing, Opsdesk then stops at the start with `Could not resolve
   placeholder`, and does not run with a door that is open to everybody. Your lab machine has the variable `OPSDESK_API_KEY`,
   and `modern.sh` and `door.sh` send it. (Spring also tries a setting's own name in capitals with underscores, so it would
   find this variable even without a line in the file. Write the line all the same: it tells the next reader where the key
   comes from.)
3. **Compare in constant time.** `String.equals` stops at the first different character, so a wrong guess that starts
   right takes a tiny bit longer. Measured over many tries, that difference gives the key away, one character at a time.
   `MessageDigest.isEqual(a, b)` from `java.security` takes the same time however much matches. It compares two byte arrays;
   `text.getBytes(StandardCharsets.UTF_8)` makes one from a text.
4. **Answer 401 with `WWW-Authenticate`.** That header tells the client what kind of credentials to send: `Bearer`, and a
   name for what is locked, like `Bearer realm="opsdesk"`. With OAuth it also says where to get them.
5. **Check before MCP runs.** A servlet filter is code that every request passes before it reaches its endpoint, so a refused
   request never reaches a tool. `ApiKeyFilter` covers **every** path except one (line 31): the change manager's
   approval pages, which a person opens in a browser. Deny by default: a page someone adds next year is locked from its
   first day, instead of open until someone remembers it.

Here is another filter. During an update of Opsdesk, it answers every request with 503 (Service Unavailable) and a time to come
back:

```java
@Override
protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
        throws ServletException, IOException {
    if (updating) {
        response.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
        response.setHeader("Retry-After", "600"); // seconds
        response.setContentType("application/json");
        response.getWriter().write("{\"error\":\"Opsdesk is being updated. Try again in ten minutes.\"}");
        return; // the request stops here
    }
    chain.doFilter(request, response); // all is well: on to the endpoint
}
```

`request.getHeader(name)` reads a header, and gives `null` when the request has none. The `return` matters as much as the
status: without it, the method goes on to `chain.doFilter`, and the refused request reaches Opsdesk after all. If you write
it the other way round, the good case with `chain.doFilter` first, then the `return` belongs behind that line. Otherwise the
method goes on and tries to write a second answer. We tried it: with every good request the log got an exception,
`getOutputStream() has already been called for this response`, and the server closed the connection. `curl` quietly opened a
new one; a Java client that used the old one again got an error.

**The key does not guard the caches.** In chapter 12 you marked the on-call policy and the runbooks `public`, for an hour. From
now on Opsdesk gives them to nobody without a key. But a shared cache on the way may hand its copy to anyone who asks, and it
never looks at the key. So ask the second question of chapter 12 again, more strictly: may somebody **without a key** see this?
For the policy and the runbooks, Kaveri Cloud says yes: they name no customer and no secret, and the only shared caches on the
way are the company's own. They stay `public`. A document that is not for everyone is `private`. Then a cache keeps it only for
the key that asked for it.

Check yourself: why is one key for everyone not enough for long? (Everyone who has it is the same person to Opsdesk: you
cannot tell who rolled back checkout, or take the key away from one engineer who leaves. Sign-in with OAuth, one token per
caller, fixes that.)
:::

:::step{type=task task=api_key title="Your turn: the key" file="13-lock-the-door/src/main/java/com/opsdesk/ApiKeyFilter.java" line="35-43"}
Two files:

- `application.properties`: `opsdesk.api-key` takes its value from the variable `OPSDESK_API_KEY`, with no default. (The
  constructor of `ApiKeyFilter` reads it and keeps its bytes in the field `key`.)
- `ApiKeyFilter.java`, in `doFilterInternal`: only a request with the right key goes on.

| The header `Authorization` | What happens |
|---|---|
| `Bearer`, one space, the right key | the request goes on to Opsdesk |
| missing | 401, with `WWW-Authenticate: Bearer realm="opsdesk"` and a short JSON text that says what to send |
| `Bearer` and a wrong key | the same 401 |
| something else, like `Basic b3BzOm9wcw==` or three letters | the same 401, and no exception |

Stop Opsdesk with **Ctrl+C** in the first tab, and start it again:

```bash run
cd /workspace/13-lock-the-door && mvn -q -o spring-boot:run
```

In the second tab, knock with no key, with a wrong one, and with the right one. (A setting in front of a command counts for
that command only.) The last two ask for pages without a key: one that does not even exist, and an approval page.

```bash run
cd /workspace/13-lock-the-door && OPSDESK_API_KEY= bash door.sh
OPSDESK_API_KEY=wrong bash door.sh
bash door.sh
curl -s -w ' HTTP %{http_code}\n' localhost:8080/status
curl -s -w ' HTTP %{http_code}\n' localhost:8080/approvals/APR-0
```

Captured in this lab with the finished code:

```text
HTTP 401
WWW-Authenticate: Bearer realm="opsdesk"
{"error":"Opsdesk needs an API key: send Authorization: Bearer <key>."}
HTTP 401
WWW-Authenticate: Bearer realm="opsdesk"
{"error":"Opsdesk needs an API key: send Authorization: Bearer <key>."}
HTTP 200
{"error":"Opsdesk needs an API key: send Authorization: Bearer <key>."} HTTP 401
<!doctype html><p>No approval request APR-0.</p> HTTP 200
```

Press **Check**. It reads your setting, sends no key, seven wrong ones and the right one to `/mcp`, looks whether a refused
request could still change something, and asks for another page and an approval page without a key.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A request arrives with no `Origin` header at all. What should Opsdesk do?
:::
- [x] Allow it if Host and key are right, because programs like `curl` do not send one
- [ ] Refuse it, because every request has to say which page or program sent it
- [ ] Answer 401, so that the client sends its origin with the next request
:::explain
Browsers add `Origin` to the requests of web pages; programs like `curl` and the Java client usually send none. The Origin
check protects against web pages, the key against everyone else.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does Opsdesk answer a missing key with 401 and `WWW-Authenticate`, rather than a JSON-RPC error?
:::
- [ ] JSON-RPC has no error codes that a server could use for a missing key
- [ ] The specification does not allow JSON-RPC errors in an HTTP answer
- [x] The door belongs to HTTP: it is checked before MCP reads the request
:::explain
The request never reached the MCP endpoint, so there is no JSON-RPC exchange to answer. The status and the header are
understood by every HTTP client. With OAuth, that header also says where a client can find out how to sign in.
:::
:::

:::step{type=deep-dive title="Go deeper: doors in practice"}
- **Bind locally when you can.** A server meant only for the same machine should listen on `127.0.0.1`
  (`server.address=127.0.0.1`), not on every network interface.
- **TLS.** A key sent over plain HTTP can be read on the network. Anything beyond localhost needs HTTPS, usually ended at
  a load balancer or gateway in front of Opsdesk.
- **Rotate keys.** Accept two keys during a change (the old and the new), then drop the old. Never log the key, even
  partly; log which key id was used.
- **A real assistant at this door.** Most hosts can send a header with every request. We connected Claude Code (2.1.357) to the
  finished Opsdesk of this chapter: `claude mcp add --transport http opsdesk http://localhost:8080/mcp --header "Authorization:
  Bearer <key>"`. Then `claude mcp list` said `✔ Connected`. Without the header it failed, and showed Opsdesk's own sentence
  about the key. In a settings file that a team shares, write `Bearer ${OPSDESK_API_KEY}` instead of the key. The MCP Inspector
  has the same `--header`.
- **Spring Security.** For more than one check, Spring Security's filter chain is the usual tool, OAuth
  included. The community project MCP Security (`mcp-server-security`) has ready pieces for MCP servers, API keys among them.
- **Spec and docs:** MCP specification 2026-07-28, "Streamable HTTP" (its security warning is about Origin, localhost and
  authentication); MCP documentation, "Security Best Practices"; MCP Java SDK, `DefaultServerTransportSecurityValidator`.
:::

:::step{type=recap}
You can now:

- explain what `Origin` and `Host` protect against, including DNS rebinding;
- allow the right web pages and host names with a `ServerHttpHeaderValidator`, and know the port is part of the host;
- require an API key in `Authorization: Bearer`, from the environment, compared in constant time;
- answer a missing key with 401 and `WWW-Authenticate`, before MCP runs, and lock every path by default;
- say why a result marked `public` can reach somebody who has no key.

Next, chapter 14, the last: the whole team. The assistant from chapter 10 moves to the shared, locked Opsdesk, and every
answer shows where its facts came from.
:::
