:::step{type=story title="Anyone can knock"}
Opsdesk can read incidents, export logs with customer orders in them, and roll back production. So far it has trusted
everyone who can reach port 8080. On an engineer's laptop that was nearly acceptable; on Kaveri Cloud's network it is
not. The security team's review lists three findings:

1. **Any web page can try.** A page the engineer opens in a browser can send requests to `localhost:8080` or to
   Opsdesk's internal address. Spring AI refuses requests that carry an `Origin` header, which stops that, and also
   stops the operations dashboard (`https://ops.kaveri.cloud`) that should be allowed.
2. **Any host name is accepted.** A trick called DNS rebinding makes a browser send requests to Opsdesk under an
   attacker's host name, which slips past origin checks that compare names.
3. **Nobody has to say who they are.** No key, no sign-in: whoever reaches the port is in.

The specification's security guidance says the same for HTTP servers: validate `Origin`, bind local servers to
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

Programs like `curl` or the Java client send no `Origin`; browsers always do on cross-site requests. So the rule is:
no `Origin` is fine, an `Origin` must be on the list, and the `Host` must always be on the list.

The MCP Java SDK has this check ready: `DefaultServerTransportSecurityValidator.builder()` with `allowedOrigins(...)` and
`allowedHosts(...)`, returned as a `ServerHttpHeaderValidator` bean, which Spring AI then uses instead of its default.
We tried it in this lab: hosts are compared **with the port**, so the list is `localhost:8080,127.0.0.1:8080`, not
`localhost`; a wrong `Origin` gets 403 and a wrong `Host` gets **421** (Misdirected Request).

`DoorConfig.java` reads both lists from `application.properties` (`opsdesk.allowed-origins`, `opsdesk.allowed-hosts`).

Check yourself: a local stdio server (chapter 9) has no `Origin` or `Host` to check. Why is it safe from web pages?
(It listens on no port at all: only the host that started it can talk to it.)
:::

:::step{type=task task=origin_check title="Your turn: the right pages and names" file="13-lock-the-door/src/main/java/com/opsdesk/DoorConfig.java" line="20-25"}
In `DoorConfig`, add:

```java
@Bean
ServerHttpHeaderValidator headerValidator() {
    return DefaultServerTransportSecurityValidator.builder()
            .allowedOrigins(allowedOrigins)
            .allowedHosts(allowedHosts)
            .build();
}
```

(Both types are in `io.modelcontextprotocol.server.transport`.) Restart Opsdesk. Captured in this lab with the finished
code, `server/discover` with the dashboard's origin, with a stranger's, and addressed to another host name:

```text
== dashboard origin
 200
== evil origin
Invalid Origin header 403
== evil host
Invalid Host header 421
```

Press **Check**. It runs Opsdesk on a known port and sends all three, plus a plain request.
:::

:::step{type=concept title="An API key, done properly" file="13-lock-the-door/src/main/java/com/opsdesk/ApiKeyFilter.java" line="1-42"}
An API key is a shared secret: the caller sends it, the server compares. It is the simplest authentication, and easy to
get subtly wrong. Five rules:

1. **Send it in `Authorization: Bearer <key>`.** The standard header; proxies and logs know to treat it as secret, and
   the OAuth access tokens that usually replace keys use the same header.
2. **Keep it out of files.** `opsdesk.api-key=${OPSDESK_API_KEY}`: a setting filled from the environment.
   Your lab machine has `OPSDESK_API_KEY` set, and `modern.sh` now sends it.
3. **Compare in constant time.** `String.equals` stops at the first different character, so a wrong guess that starts
   right takes a tiny bit longer. Measured over many tries, that difference leaks the key one character at a time.
   `java.security.MessageDigest.isEqual(a, b)` takes the same time however much matches.
4. **Answer 401 with `WWW-Authenticate`.** It tells the client what kind of credentials to send (`Bearer`; with OAuth,
   also where to get them).
5. **Check before MCP runs.** A servlet filter (`OncePerRequestFilter`) runs before Spring AI's endpoint, so a refused
   request never reaches a tool. `ApiKeyFilter` covers **every** path except one (line 31): the change manager's
   approval pages, which a person opens in a browser. Deny by default: a page someone adds next year is locked from its
   first day, instead of open until someone remembers it.

Check yourself: why is one key for everyone not enough for long? (Everyone who has it is the same person to Opsdesk: you
cannot tell who rolled back checkout, or take the key away from one engineer who leaves. Sign-in with OAuth, one token per
caller, fixes that.)
:::

:::step{type=task task=api_key title="Your turn: the key" file="13-lock-the-door/src/main/java/com/opsdesk/ApiKeyFilter.java" line="32-42"}
1. In `application.properties`: `opsdesk.api-key=${OPSDESK_API_KEY}`.
2. In `ApiKeyFilter.doFilterInternal`: read `Authorization`; take the part after `Bearer `; compare its bytes with the key
   using `MessageDigest.isEqual`. If they differ: status 401, header `WWW-Authenticate: Bearer realm="opsdesk"`, a short
   JSON body saying what to send, and **return** without calling the chain. Otherwise `chain.doFilter(request, response)`.

Restart Opsdesk. Captured in this lab with the finished code:

```text
== no key
HTTP/1.1 401
WWW-Authenticate: Bearer realm="opsdesk"
{"error":"Opsdesk needs an API key: send Authorization: Bearer <key>."}
== wrong key
401
== the key
200
== another page, no key
{"error":"Opsdesk needs an API key: send Authorization: Bearer <key>."} 401
== approval page, no key
200
```

Press **Check**. It reads your setting, then sends no key, a wrong key and the right one to `/mcp`, and asks for
another page and an approval page without one.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A request arrives with no `Origin` header at all. What should Opsdesk do?
:::
- [ ] Refuse it: every request must say where it came from
- [x] Allow it (if its Host and key are right): programs like `curl` and the Java client send no Origin
- [ ] Ask the client for its origin
:::explain
Browsers add `Origin` to cross-site requests; non-browser clients usually do not. The Origin check protects against web
pages, the key against everyone else.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does Opsdesk answer a missing key with 401 and `WWW-Authenticate`, rather than a JSON-RPC error?
:::
- [ ] JSON-RPC has no error codes
- [x] Authentication happens at the HTTP level, before MCP; the header tells any HTTP client how to authenticate
- [ ] The specification forbids JSON-RPC errors over HTTP
:::explain
The request never reached the MCP endpoint, so there is no JSON-RPC exchange to answer. With OAuth, that header also says
where a client can find out how to sign in.
:::
:::

:::step{type=deep-dive title="Go deeper: doors in practice"}
- **Bind locally when you can.** A server meant only for the same machine should listen on `127.0.0.1`
  (`server.address=127.0.0.1`), not on every network interface.
- **TLS.** A key sent over plain HTTP can be read on the network. Anything beyond localhost needs HTTPS, usually ended at
  a load balancer or gateway in front of Opsdesk.
- **Rotate keys.** Accept two keys during a change (the old and the new), then drop the old. Never log the key, even
  partly; log which key id was used.
- **Spring Security.** For more than one check, Spring Security's filter chain is the usual tool, OAuth
  included. The community project `mcp-server-security` adds MCP-aware pieces (API keys among them).
- **Spec and docs:** MCP specification, "Security best practices" (Origin validation, DNS rebinding, local servers) and
  "Transports: Streamable HTTP" (security warning); MCP Java SDK, `DefaultServerTransportSecurityValidator`.
:::

:::step{type=recap}
You can now:

- explain what `Origin` and `Host` protect against, including DNS rebinding;
- allow the right web pages and host names with a `ServerHttpHeaderValidator`, and know the port is part of the host;
- require an API key in `Authorization: Bearer`, from the environment, compared in constant time;
- answer a missing key with 401 and `WWW-Authenticate`, before MCP runs, and lock every path by default.

Next, chapter 14, the last: the whole team. The assistant from chapter 10 moves to the shared, locked Opsdesk, and every
answer shows where its facts came from.
:::
