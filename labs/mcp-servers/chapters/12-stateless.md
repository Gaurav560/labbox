:::step{type=story title="Three replicas and a lost session"}
Opsdesk is popular. The platform team now runs **three copies** of it behind a load balancer, so one crash or one deploy
does not take the incident desk down. The next morning, engineers report odd failures: "Session not found", now and
then, for no visible reason.

You know why from chapter 1. Today's protocol starts with `initialize`, and the server answers with an
`Mcp-Session-Id`; every later request carries that id. The session lives in the memory of **one** copy. When the load
balancer sends the next request to another copy, that copy has never heard of the session. Teams work around it with
"sticky" load balancing, which pins each client to one copy until that copy dies, and then every session on it dies too.

The **2026-07-28** revision of MCP removes the problem at the root: **no sessions**. Every request carries everything a
server needs to answer it. Any copy can answer any request. Spring AI 2.1 implements it as the `MODERN` protocol.

:::mission
Switch Opsdesk to the 2026-07-28 protocol and bring back the tool it quietly drops; then add caching hints, so clients
and gateways can reuse discovery, lists and documents safely.
:::
:::

:::step{type=history title="A ticket that says everything"}
Early railway booking clerks wrote each ticket by hand and entered every passenger in a book; to check a journey, a
guard needed that book. In the late 1830s Thomas Edmondson, a station master on the Newcastle and Carlisle Railway,
introduced small pre-printed card tickets, each with its route, class, price and its own serial number, and a press to
stamp the date. A guard anywhere on the line could read a ticket and know everything, with no book to consult.

:::photo{src="/lesson-images/mcp-servers/edmondson-tickets.webp" alt="A dozen small printed card railway tickets in orange, white and yellow, each with a route, a price and a serial number printed at both ends" credit="Roberto Fiadone" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:Boletos_Edmondson_Tren_Mitre.jpg"}
Edmondson-type card tickets from the Mitre railway in Argentina. The same design, a card that carries its own route, price and number, was used around the world for more than a century.
:::

A 2026 MCP request is an Edmondson ticket: protocol version, client details and capabilities travel in every request,
so any copy of the server can read it.
:::

:::step{type=concept title="What changes on the wire" file="12-stateless/modern.sh" line="1-17"}
The differences you will see (the 2026-07-28 specification, "Base protocol" and "Transports"):

| Today (2025-11-25) | 2026-07-28 |
|---|---|
| `initialize`, then `notifications/initialized` | nothing: just send the request |
| `Mcp-Session-Id` on every request | no session at all |
| capabilities exchanged once | every request carries `_meta` with `io.modelcontextprotocol/protocolVersion`, `.../clientInfo` and `.../clientCapabilities` |
| `MCP-Protocol-Version` header after `initialize` | `MCP-Protocol-Version` and `Mcp-Method` on every request, plus `Mcp-Name` for `tools/call`, `prompts/get` and `resources/read` |
| learn the server from `initialize` | `server/discover` (optional) returns versions, capabilities, identity |
| results | results also say `resultType` (`complete`, or `input_required` when the server needs an answer first) |

Why headers that repeat the body? So load balancers, gateways and firewalls can route and filter requests without
parsing JSON: "send every `tools/call` for `rollback_deploy` to the audited pool". The server checks that they agree with
the body. Captured in this lab, a `tools/call` for `search_incidents` sent with `Mcp-Name: get_incident`:

```text
{"jsonrpc":"2.0","id":1,"error":{"code":-32020,"message":"Mcp-Name header does not match request name/uri"}}
```

`modern.sh` in your folder sends one correct 2026 request with `curl` and `jq`. Read it: it is the whole client.

What does an old client see? Captured, a 2025-11-25 `initialize` sent to a MODERN server:

```text
HTTP/1.1 400
{"jsonrpc":"2.0","id":1,"error":{"code":-32020,"message":"Missing required header: Mcp-Method"}}
```

A MODERN-only server does not speak to old clients. The specification describes "dual-era" clients that try the new
protocol and fall back; until most hosts speak 2026-07-28, a team may run both kinds of server. This course taught the
current protocol first for that reason.
:::

:::step{type=task task=modern_on title="Your turn: switch to 2026-07-28" file="12-stateless/src/main/java/com/opsdesk/ExportTools.java" line="29-36"}
1. In `application.properties`, set `spring.ai.mcp.server.protocol=MODERN`.
2. Restart Opsdesk and read its start-up log. Captured in this lab:

   ```text
   Skipping method on the 2026-07-28 (modern) server: Modern (2026-07-28) methods must not declare parameter of type org.springframework.ai.mcp.annotation.context.McpSyncRequestContext; use McpModernRequestContext instead. Method: exportLogs in com.opsdesk.ExportTools
   ```

   A warning, not an error: Opsdesk starts, and `export_logs` is simply gone. `McpSyncRequestContext` belongs to a session,
   and there is none. (A second warning names `rollback_deploy`. Leave it: a 2026 server cannot ask the person in the
   middle of a call, so the rollback is not offered on this protocol. That is the safe way to lose a tool: an engineer
   rolls back from the deploy console, and the assistant says so.)
3. In `ExportTools`, replace the parameter with two: `McpModernSyncRequestContext ctx` (package
   `org.springframework.ai.mcp.annotation.context`) and `McpSyncNotifier notifier` (package
   `io.modelcontextprotocol.modern.server`). Check `ctx.progressToken() != null`, and report with
   `notifier.progress(done, (double) hours, "Read hour " + done + " of " + hours)`.

Restart, then:

```bash run
cd /workspace/12-stateless && bash modern.sh server/discover
```

Captured in this lab with the finished code (the instructions left out):

```text
{"supportedVersions":["2026-07-28"],"capabilities":{"completions":{},"prompts":{"listChanged":true},"resources":{"subscribe":false,"listChanged":true},"tools":{"listChanged":true}},"ttlMs":3600000,"cacheScope":"public","resultType":"complete","_meta":{"io.modelcontextprotocol/serverInfo":{"name":"opsdesk","version":"1.0.0"}}}
```

No handshake came first; this one request was enough. Press **Check**. It discovers Opsdesk, lists its tools, and runs a
3-hour export with and without a progress token, all without a session.
:::

:::step{type=concept title="Caching hints: how long, and for whom" file="12-stateless/src/main/resources/application.properties" line="22-25"}
Without sessions, a client cannot rely on "I asked once at `initialize`". So the 2026 revision gives every
`server/discover`, list and `resources/read` result two hints, modelled on HTTP's `Cache-Control`:

| Field | Meaning |
|---|---|
| `ttlMs` | how many milliseconds the client may treat the result as fresh (0: ask again every time) |
| `cacheScope` | `public`: the same for every caller, any cache (a shared gateway too) may keep it; `private`: only for this caller's authorisation |

Spring AI's defaults are the safest possible: `ttlMs` 0 and `private` everywhere. Captured in this lab, before this task:

```text
{"ttl":0,"scope":"private"}
```

Safe, but every client asks for everything on every turn. The right values come from the data:

| Opsdesk result | Changes | Same for everyone? | Hint |
|---|---|---|---|
| `server/discover` | with a release | yes | 1 hour, public |
| tool, prompt, resource lists | possibly at run time | yes, for now | 5 minutes, public |
| the on-call policy, runbooks | rarely, by people | yes | 1 hour, public |
| incident screenshots | can show customers | **no** | 0, private |

Server-wide values are properties: `spring.ai.mcp.server.modern.discover-ttl`, `discover-cache-scope`, `list-ttl` and
`list-cache-scope` (durations like `1h`, scopes `PUBLIC` or `PRIVATE`). Per resource, `@McpResource` has `ttlMs` and
`cacheScope` (used only by MODERN servers); the scope type is the modern schema's
`io.modelcontextprotocol.modern.McpSchema.CacheScope`.

Check yourself: suppose Opsdesk one day shows each team only its own incidents. Can the tool list stay `public` then? (Only if
every team sees the same tools. If the list depends on who asks, it becomes `private`.)
:::

:::step{type=task task=discovery_cache title="Your turn: the hints" file="12-stateless/src/main/java/com/opsdesk/OpsdeskResources.java" line="27-37"}
1. In `application.properties`: discovery for `1h` and lists for `5m`, both `PUBLIC`.
2. In `OpsdeskResources`, add `ttlMs = 3600000` and `cacheScope = io.modelcontextprotocol.modern.McpSchema.CacheScope.PUBLIC`
   to the on-call policy's and the runbook template's `@McpResource`. Leave the screenshot template alone.

Restart, and compare:

```bash run
cd /workspace/12-stateless && bash modern.sh resources/read '{"uri":"opsdesk://runbooks/checkout"}' opsdesk://runbooks/checkout | jq -c '{ttlMs: .result.ttlMs, cacheScope: .result.cacheScope}'
```

Captured in this lab with the finished code, the runbook, then a screenshot:

```text
{"ttlMs":3600000,"cacheScope":"public"}
{"ttlMs":0,"cacheScope":"private"}
```

Press **Check**. It reads the hints on discovery, the tool list, both documents, and a screenshot.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Opsdesk runs as three copies behind a load balancer, on the 2026-07-28 protocol. A client's next request lands on a
different copy. What happens?
:::
- [ ] The request fails: the session is on the first copy
- [x] It works: every request carries what the server needs, so any copy can answer
- [ ] The client must call `server/discover` again first
:::explain
That is the point of the revision. Copies need to share only what the application itself shares (like Opsdesk's data,
which in a real company lives in a database); the protocol needs nothing shared.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A shared gateway caches `resources/read` results marked `public`. Which Opsdesk resource must never be marked public?
:::
- [ ] The on-call policy
- [ ] The checkout runbook
- [x] An incident screenshot
:::explain
A public result may be served to any user by a shared cache. A screenshot can show a customer's order and city; it must
be `private` (or not cached at all).
:::
:::

:::step{type=deep-dive title="Go deeper: the 2026-07-28 revision"}
- **Origin checks.** The capture machine showed it: a request with an `Origin` header got `403`. Spring AI's modern
  HTTP transports refuse browser origins unless you allow them (a `ServerHttpHeaderValidator` bean). Chapter 13 is about
  exactly this kind of door.
- **What replaced the server's own requests.** Without a session, a server cannot send the client a request in the
  middle of a call (elicitation, chapter 12). The 2026 revision returns `input_required` and the client retries with the
  answer, which is how a rollback confirmation would have to be rebuilt.
- **List changes.** Instead of a session's stream, clients call `subscriptions/listen`, a stream they open on purpose.
- **Request state.** At start-up Spring AI warned that it generated a random key for sealing request state, so "state
  sealed by this instance cannot be opened by another". With three copies that matters: every copy needs the same key, from the environment.
- **Paging lists.** `spring.ai.mcp.server.modern.page-size` makes Spring AI page `tools/list` and the other lists with
  cursors (chapter 6).
- **Spec and docs:** MCP specification 2026-07-28, "Overview", "Transports: Streamable HTTP", "Discovery", "Caching";
  Spring AI reference, "MCP 2026-07-28 (Modern) Servers".
:::

:::step{type=recap}
You can now:

- explain why sessions break behind a load balancer, and how 2026-07-28 removes them;
- read a 2026 request: `_meta` with version, client and capabilities; `Mcp-Method`, `MCP-Protocol-Version` and `Mcp-Name`;
- switch a Spring AI server to `MODERN`, and find the tools it skips at start-up;
- move a tool from `McpSyncRequestContext` to `McpModernSyncRequestContext` and `McpSyncNotifier`;
- choose `ttlMs` and `cacheScope` from what the data is, and keep private data private.

Next, chapter 13: locking the door. Who may reach Opsdesk at all, and who may come in.
:::
