:::step{type=story title="Three replicas and a lost session"}
Opsdesk is popular. The platform team now runs **three copies** of it behind a load balancer, a program that spreads the
requests over the copies, so one crash or one deploy does not take the incident desk down. The next morning, engineers
report odd failures: "Session not found", now and then, for no visible reason.

You know the reason from chapter 1. The protocol that Opsdesk has spoken so far (revision 2025-11-25) starts with
`initialize`, and the server answers with an `Mcp-Session-Id`; every later request carries that id. The session lives in the
memory of **one** copy. When the load balancer sends the next request to another copy, that copy has never heard of it.

Make it happen, with two copies. Stop what still runs in the first tab (**Ctrl+C**), and start this chapter's Opsdesk there:

```bash run
cd /workspace/12-stateless && mvn -q -o spring-boot:run
```

(If an old Opsdesk keeps running, the new one ends with `Port 8080 was already in use`.) In the second tab, start a second
copy, on port 8081:

```bash run
cd /workspace/12-stateless && mvn -q -o spring-boot:run -Dspring-boot.run.arguments=--server.port=8081
```

In a third tab (**+**), play the load balancer. `sessions.sh` in your folder opens a session on the first copy, then asks both
copies for their tools with that session id:

```bash run
cd /workspace/12-stateless && bash sessions.sh
```

```text
8080  initialize  200  53de9cf7-e50f-4775-858c-7cf2e1f10f49
8080  tools/list  200  12 tools
8081  tools/list  404  Session not found: 53de9cf7-e50f-4775-858c-7cf2e1f10f49
```

There it is. Stop the second copy with **Ctrl+C** in the second tab; from here on you type your commands there. Teams work
around this with "sticky" load balancing, which ties each client to one copy, until that copy stops and every session on it
is lost.

The **2026-07-28** revision of MCP removes the problem at the root: **no sessions**. Every request carries everything a
server needs to answer it. Any copy can answer any request. Spring AI 2.1 implements it as the `MODERN` protocol.

:::mission
Switch Opsdesk to the 2026-07-28 protocol and add caching hints, so clients and gateways can reuse its answers safely. The switch
quietly drops two tools. Bring both back: first the export, and at the end the rollback, which has to learn to ask without a session.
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

:::step{type=concept title="What changes on the wire" file="12-stateless/modern.sh" line="10-19"}
Here is that morning once more, request by request, with two of the copies. The first five rows are the protocol with
sessions, the last two the 2026-07-28 revision. We sent each of these requests in this lab:

:::trace{title="One client, a load balancer, two copies"}
| request | lands on | copy A remembers | copy B remembers | answer | note |
|---|---|---|---|---|---|
| initialize | A | session 1 | nothing | 200, session 1 | the load balancer happened to pick A |
| tools/list, session 1 | A | session 1 | nothing | 200 | A again: all is well |
| tools/call, session 1 | B | session 1 | nothing | 404, Session not found | B has never heard of session 1 |
| initialize | B | session 1 | session 2 | 200, session 2 | the client has to start again, and now B knows it |
| tools/call, session 2 | A | session 1 | session 2 | 404, Session not found | the next pick can break it again |
| 2026: tools/call | A | nothing | nothing | 200 | the request itself says everything |
| 2026: tools/call | B | nothing | nothing | 200 | so any copy can answer |
:::

What changes in the messages:

| 2025-11-25 (chapters 1 to 11) | 2026-07-28 |
|---|---|
| `initialize`, then `notifications/initialized` | nothing: just send the request |
| `Mcp-Session-Id` on every request | no session at all |
| capabilities exchanged once | every request carries `_meta` with `io.modelcontextprotocol/protocolVersion`, `.../clientInfo` and `.../clientCapabilities` |
| `MCP-Protocol-Version` header after `initialize` | `MCP-Protocol-Version` and `Mcp-Method` on every request, plus `Mcp-Name` for `tools/call`, `prompts/get` and `resources/read` |
| the client learns about the server from `initialize` | the client may ask `server/discover` for versions, capabilities and instructions, or leave it |
| a result is a result | every result says its `resultType`: `complete`, or `input_required` when the server needs an answer first |

Why headers that repeat the body? So load balancers, gateways and firewalls can route and filter requests without
reading the JSON: "write every `tools/call` for `export_logs` into the audit log". The server checks that the headers agree with
the body. Captured in this lab from a MODERN Opsdesk, a `tools/call` for `search_incidents` sent with the header
`Mcp-Name: get_incident`:

```text
{"jsonrpc":"2.0","id":1,"error":{"code":-32020,"message":"Mcp-Name header does not match request name/uri"}}
HTTP 400
```

**Two protocols that do not mix.** `modern.sh` in your folder sends one correct 2026 request with `curl` and `jq`. Open it: it
is a whole client in a few lines. Your Opsdesk still speaks the protocol with sessions, so it refuses:

```bash run
cd /workspace/12-stateless && bash modern.sh server/discover
```

```text
{"jsonRpcError":{"code":-32601,"message":"Session ID missing"}}
HTTP 400
```

The other way round fails, too. Spring AI's server speaks one of the two protocols, the one in `spring.ai.mcp.server.protocol`.
("Go deeper" says how a company gets along with old and new clients.)

Check yourself: a gateway should let only the monitoring program call `export_logs`. What does it have to read? (Two headers,
`Mcp-Method` and `Mcp-Name`. It never has to open the JSON, and Opsdesk refuses a request whose headers say something else than
its body.)
:::

:::step{type=concept title="What changes in the Java code" file="12-stateless/src/main/java/com/opsdesk/ExportTools.java" line="27-37"}
Most of Opsdesk's tools take only their own parameters, and they work on both protocols as they are. A tool that talks to the
client while it runs is different. So far it took an `McpSyncRequestContext`, which stands for a session. The modern protocol
has two types for that work, and Spring AI fills in both (a client never sees them in the tool's schema):

- `McpModernSyncRequestContext` (package `org.springframework.ai.mcp.annotation.context`) is what this one request said:
  `progressToken()`, `clientInfo()`, `clientCapabilities()`.
- `McpSyncNotifier` (package `io.modelcontextprotocol.modern.server`) sends messages to the client while the call is running:
  `progress(done, total, message)`.

This tool of another server rebuilds a search index. We ran it in this lab:

```java
@McpTool(name = "reindex_search", description = "Rebuilds the search index, one shop after the other.")
public CallToolResult reindexSearch(McpModernSyncRequestContext ctx, McpSyncNotifier notifier) {
    for (int done = 1; done <= shops.size(); done++) {
        index.add(shops.get(done - 1));
        if (ctx.progressToken() != null) { // only a client that asked for progress gets it
            notifier.progress(done, (double) shops.size(), shops.get(done - 1) + " is in the index");
        }
    }
    return Results.ok(shops.size() + " shops are in the index.");
}
```

```text
{"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"r1","progress":1.0,"total":3.0,"message":"Saree House is in the index"}}
```

The total is a `Double` object, because it may be null when nobody knows it. Java does not turn an `int` into one by itself;
that is what `(double)` is for. (The notifier would send nothing anyway to a client without a progress token, we tried it.
Asking first saves the work of writing messages that nobody gets.)
:::

:::step{type=task task=modern_on title="Your turn: switch to 2026-07-28" file="12-stateless/src/main/java/com/opsdesk/ExportTools.java" line="29-36"}
**First, the switch.** In `application.properties`, the setting `spring.ai.mcp.server.protocol` gets the value `MODERN`. Stop
Opsdesk with **Ctrl+C** in the first tab, start it again, and read what it says while it starts:

```bash run
cd /workspace/12-stateless && mvn -q -o spring-boot:run
```

Three lines are marked `WARN`. The one from `HmacRequestStateCodec` matters only to tools that ask a question in the new way, and
you will write one at the end of this chapter. The other two begin with `Skipping method`. Captured in this lab, the end of the first one:

```text
Skipping method on the 2026-07-28 (modern) server: Modern (2026-07-28) methods must not declare parameter of type org.springframework.ai.mcp.annotation.context.McpSyncRequestContext; use McpModernRequestContext instead. Method: exportLogs in com.opsdesk.ExportTools
```

A warning, not an error: Opsdesk starts, and `export_logs` is simply not offered any more. A client that needs it would find out
on its own. (The message names `McpModernRequestContext`. The type from the step before, `McpModernSyncRequestContext`, is built
on it, and both work here.)

The second line names `rollbackDeploy`. **Leave that one alone.** The rollback asks the engineer in the middle of the call
(chapter 7), and a 2026 server cannot do that: it has to end the call with the question, and the client calls again with the
answer. That is another way to write the tool, and the last task of this chapter. Until then, no rollback on this server is the safe
choice; engineers still have the deploy console. (The setting `spring.ai.mcp.server.request-timeout` in the same file has no work
left now. It limited the wait in the middle of a call.)

**Then, bring `export_logs` back.** In `ExportTools.java`, use the two modern types. For the client nothing may change:

| A client | What it gets |
|---|---|
| asks for the list of tools | `export_logs` is on it |
| calls `export_logs` for 3 hours, with a progress token | three progress messages (1 of 3, 2 of 3, 3 of 3), then the result |
| calls it without a progress token | only the result |

Restart Opsdesk in the first tab as before (the `Skipping` line for `exportLogs` is gone), and ask it in the second tab:

```bash run
cd /workspace/12-stateless && bash modern.sh server/discover
bash modern.sh tools/call '{"name":"export_logs","arguments":{"service":"CHECKOUT","hours":3},"_meta":{"progressToken":"e1"}}' export_logs
```

Captured in this lab with this task finished (the last line is cut):

```text
{"jsonrpc":"2.0","id":1,"result":{"supportedVersions":["2026-07-28"],"capabilities":{"completions":{},"prompts":{"listChanged":true},"resources":{"subscribe":false,"listChanged":true},"tools":{"listChanged":true}},"instructions":"Opsdesk is Kaveri Cloud's incident desk. Use it to find open incidents for a service (checkout, payments-api, notifications, search, storefront) before you answer questions about outages.","ttlMs":0,"cacheScope":"private","resultType":"complete","_meta":{"io.modelcontextprotocol/serverInfo":{"name":"opsdesk","version":"1.0.0"}}}}
{"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"e1","progress":1.0,"total":3.0,"message":"Read hour 1 of 3"}}
{"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"e1","progress":2.0,"total":3.0,"message":"Read hour 2 of 3"}}
{"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"e1","progress":3.0,"total":3.0,"message":"Read hour 3 of 3"}}
{"jsonrpc":"2.0","id":1,"result":{"content":[{"type":"text","text":"Exported 225 lines of checkout logs (the last 3 hours of 3 December); 45 card numbers masked. The last five: ...
```

No handshake came first; each request was enough by itself. If you see `Session ID missing` instead, the Opsdesk that answers is
still the old one.

**And the three copies?** Play the load balancer again. Start the second copy in the third tab:

```bash run
cd /workspace/12-stateless && mvn -q -o spring-boot:run -Dspring-boot.run.arguments=--server.port=8081
```

Then send both copies the same question from the second tab:

```bash run
cd /workspace/12-stateless
for PORT in 8080 8081; do MCP_URL=http://localhost:$PORT/mcp bash modern.sh tools/call '{"name":"search_incidents","arguments":{"service":"SEARCH"}}' search_incidents | jq -r '.result.content[0].text'; done
```

```text
INC-2044 SEV4 open: Search shows yesterday's prices for some products (team growth, since 2026-12-03T11:05)
INC-2044 SEV4 open: Search shows yesterday's prices for some products (team growth, since 2026-12-03T11:05)
```

Both answer, and neither has to know the client. Stop the second copy with **Ctrl+C**.

Press **Check**. It discovers Opsdesk, lists its tools, and runs a 3-hour export with and without a progress token, all without
a session.
:::

:::step{type=concept title="Caching hints: how long, and for whom" file="12-stateless/src/main/resources/application.properties" line="26-28"}
Without sessions, a client cannot rely on "I asked once at `initialize`". So the 2026 revision gives every
`server/discover`, list and `resources/read` result two hints, modelled on HTTP's `Cache-Control`:

| Field | Meaning |
|---|---|
| `ttlMs` | how many milliseconds the client may treat the result as fresh (0: ask again every time) |
| `cacheScope` | `public`: the same for every caller, so any cache (a shared gateway too) may keep it and give it to others; `private`: only the caller who got it may use it again |

Spring AI's defaults are the safest possible, `ttlMs` 0 and `private` everywhere. You saw them in the answer of
`server/discover`: `"ttlMs":0,"cacheScope":"private"`. Safe, but every client asks for everything on every turn. The right
values come from the data:

| Opsdesk result | Changes | Same for everyone? | May everyone see it? | Hint |
|---|---|---|---|---|
| `server/discover` | with a release | yes | yes | 1 hour, public |
| tool, prompt, resource lists | possibly at run time | yes, for now | yes | 5 minutes, public |
| the on-call policy, runbooks | rarely, by people | yes | yes, every engineer | 1 hour, public |
| incident timelines | every few minutes during an incident | yes | yes, every engineer | 0: ask again every time |
| incident screenshots | never | yes | **no**, they can show a customer's order | 0, private |

`public` needs a yes to both questions. A shared cache hands a public result to the next caller without asking Opsdesk, so
nobody checks who that caller is. The specification warns about it: a public result may reach other callers even if the server
itself asks for a key. Today Opsdesk has no door, and this costs nothing. Chapter 13 builds the door, and looks at these hints
again.

The hints for discovery and for the lists are four settings, all beginning with `spring.ai.mcp.server.modern`: `discover-ttl`,
`discover-cache-scope`, `list-ttl` and `list-cache-scope`. A time is written like `30s`, `5m` or `1h`, a scope is `PUBLIC` or
`PRIVATE`. For example, a server whose tools depend on who asks could say:

```properties
spring.ai.mcp.server.modern.list-ttl=30s
spring.ai.mcp.server.modern.list-cache-scope=PRIVATE
```

A document carries its hints itself: `@McpResource` has the attributes `ttlMs` and `cacheScope`, which only a MODERN server
uses. The time is a number of milliseconds, the scope a value of `io.modelcontextprotocol.modern.McpSchema.CacheScope`. Kaveri
Cloud's list of public holidays, kept for a day:

```java
@McpResource(uri = "opsdesk://holidays", name = "holidays", mimeType = "text/markdown",
        ttlMs = 86_400_000, cacheScope = CacheScope.PUBLIC, // a day: 24 * 60 * 60 * 1000
        description = "The days on which Kaveri Cloud's offices are closed.")
```

Check yourself: suppose Opsdesk one day shows each team only its own incidents. Can the tool list stay `public` then? (Only if
every team sees the same tools. If the list depends on who asks, it becomes `private`.)
:::

:::step{type=task task=discovery_cache title="Your turn: the hints" file="12-stateless/src/main/java/com/opsdesk/OpsdeskResources.java" line="27-37"}
Give Opsdesk the hints of the table above:

- discovery and the lists in `application.properties`, with the four settings;
- the on-call policy and the runbooks in `OpsdeskResources.java`, on their two `@McpResource` annotations.

The timelines and the screenshots stay as they are.

Stop Opsdesk with **Ctrl+C** in the first tab, and start it again:

```bash run
cd /workspace/12-stateless && mvn -q -o spring-boot:run
```

In the second tab, ask for the hints of four results: discovery, the tool list, the checkout runbook and a screenshot.

```bash run
cd /workspace/12-stateless && bash modern.sh server/discover | jq -c '.result | {ttlMs, cacheScope}'
bash modern.sh tools/list | jq -c '.result | {ttlMs, cacheScope}'
bash modern.sh resources/read '{"uri":"opsdesk://runbooks/checkout"}' opsdesk://runbooks/checkout | jq -c '.result | {ttlMs, cacheScope}'
bash modern.sh resources/read '{"uri":"opsdesk://incidents/INC-2041/screenshot"}' opsdesk://incidents/INC-2041/screenshot | jq -c '.result | {ttlMs, cacheScope}'
```

Captured in this lab with the finished code:

```text
{"ttlMs":3600000,"cacheScope":"public"}
{"ttlMs":300000,"cacheScope":"public"}
{"ttlMs":3600000,"cacheScope":"public"}
{"ttlMs":0,"cacheScope":"private"}
```

Press **Check**. It reads the hints on discovery, the tool list, both documents, a timeline and a screenshot.
:::

:::step{type=example title="Worked example: a question without a session"}
A 2026 server has no session through which it could send the client a question and wait. It asks in **two calls**. The first one ends
with a question in the place of a result. The client shows it to the person, and calls again: the same tool, the same arguments, and
the answer with them. Between the two calls the server remembers nothing.

Only to read; it is not in your project. We put this tool into a copy of Opsdesk and ran it. It tells the shops that a service is
slow, and an engineer has to sign the notice first:

```java
static final Map<String, Object> SIGNATURE = Map.of("type", "object",
        "properties", Map.of("name", Map.of("type", "string", "description", "Your name, as the shops will read it")),
        "required", List.of("name"));

@McpTool(name = "tell_shops", description = "Sends the shops a short notice about one service, once an engineer has signed it.",
        requiredCapabilities = McpClientCapability.ELICITATION_FORM)                                           // 1
public McpSchema.CallToolOutcome tellShops(McpModernSyncRequestContext ctx, Service service) {                 // 2
    var signed = ctx.inputResponse("signature", McpSchema.ElicitResult.class);                                 // 3
    if (signed == null || ctx.requestState() == null) {
        String notice = service.id() + " is slow since " + clock() + ". We are working on it.";
        var form = McpSchema.ElicitFormRequest.builder("Sign it to send it: " + notice, SIGNATURE).build();
        return McpSchema.InputRequiredResult.builder().elicit("signature", form).requestState(notice).build(); // 4
    }
    if (signed.action() != McpSchema.ElicitResult.Action.ACCEPT) {
        return ModernResults.ok("No notice was sent.");
    }
    return ModernResults.ok("Sent to 412 shops: " + ctx.requestState() + " " + signed.content().get("name"));   // 5
}
```

1. The tool needs a client that can show a form. Any other client gets an error before the code runs. (`McpClientCapability` is in the
   package of `McpTool`, `org.springframework.ai.mcp.annotation`.)
2. A `CallToolOutcome` is one of two things: a finished result, or a question. Both are in `io.modelcontextprotocol.modern.McpSchema`,
   the types of the 2026 protocol. (`ModernResults` in your folder makes the finished ones.)
3. The answer to the question that is called `signature`, or `null` when this call brings none.
4. The first call ends here. What Opsdesk still has to know when the answer comes goes along as the **state**: the words that the
   engineer reads, with the time in them.
5. The second call brings the state back. So the shops get exactly the words that Meera signed. If the tool wrote the notice anew,
   there would be another time in it.

Captured, the end of the question and the end of the second call:

```text
"requestState":"eyJ2IjoxLCJzIjoic2VhcmNoIGlzIHNsb3cgc2luY2UgMTA6NDM6MDIuIFdlIGFyZSB3b3JraW5nIG9uIGl0LiIs...","resultType":"input_required"
"text":"Sent to 412 shops: search is slow since 10:43:02. We are working on it. Meera"}],"isError":false,"resultType":"complete"
```

The state travels through the client. So Spring AI seals it with a key. We changed one letter, and the second call ended with
`Invalid or expired requestState`, before the code ran. (All copies of Opsdesk need the same key: that is what the third `WARN` line at
start-up is about.) Sealed is not secret, anybody can read it. And a client may send an answer although nobody asked it anything. Then
there is no state, and this tool asks.

Check yourself: why not keep the notice in a field of the class until the answer comes? (The second call may land on another copy of
Opsdesk, and that one has never seen the notice.)
:::

:::step{type=task task=modern_rollback title="Your turn: the rollback comes back" file="12-stateless/src/main/java/com/opsdesk/ModernRollback.java" line="5-18"}
Storefront has been slow since its last release, and the engineer on call wants to take the release back. Last week she asked her
assistant, and confirmed (chapter 7). Since the switch, `rollback_deploy` is not on the list any more. Bring it back, in
`ModernRollback.java`.

Its name, its two arguments and its four labels stay what they were, and the form still has one checkbox, `confirm`. For a client that
can show a form, this must be true:

| A call | What Opsdesk answers | What happens in production |
|---|---|---|
| for storefront, with a reason | the question. It says the service, the version that runs, the version it would go back to, and the reason | nothing |
| the same call again, with a yes and the tick | from which version to which it went | storefront goes back one version, and the reason is in the deploy log |
| the same call again, with a no, a closed form, or a yes without the tick | a normal result: which version still runs | nothing |
| with a yes to something else: Opsdesk never asked, or asked about another service, or another version runs by now | an error that names the version that runs now | nothing |
| for a service in the change freeze, without an approval for exactly this change | an error with the address of the approval page | nothing |
| the same call again, once the change is approved | as for storefront, and after the yes also which approval it was | as for storefront. The approval is used up then, and not before |

Three calls end with an error, and nobody is asked: one without a reason, one for a service with a single version (chapter 4), and one from
a client that cannot show a form.

And Opsdesk runs as three copies. The question may come from one of them, and the answer may reach another.

This time you choose the way. When you have it, restart Opsdesk in the first tab. `confirm.sh` in your folder is a client that can show
a form: it prints the question, and sends the answer that you give it.

```bash run
cd /workspace/12-stateless
bash confirm.sh no STOREFRONT "INC-2036 slow shop pages"
bash confirm.sh yes STOREFRONT "INC-2036 slow shop pages"
bash confirm.sh yes CHECKOUT "INC-2041 card timeouts"
curl -s -X POST localhost:8080/approvals/CHG-5012/approve; echo
bash confirm.sh yes CHECKOUT "INC-2041 card timeouts"
```

(The fourth command is the change manager.) Captured in this lab with the finished code:

```text
Opsdesk asks: Roll storefront back from v302 to v301 in production? Reason: INC-2036 slow shop pages  [ ] confirm
You: no
Opsdesk: Not rolled back: the engineer did not say yes. storefront still runs v302.
Opsdesk asks: Roll storefront back from v302 to v301 in production? Reason: INC-2036 slow shop pages  [ ] confirm
You: yes
Opsdesk: storefront rolled back from v302 to v301.
Opsdesk: Nothing was changed: checkout is in the festival sale change freeze, so the change manager must approve this rollback first. Approval request CHG-5012 is open at http://localhost:8080/approvals/CHG-5012. Once it is approved, call rollback_deploy again.
<!doctype html><p>CHG-5012 approved. You can close this page.</p>
Opsdesk asks: Roll checkout back from v413 to v412 in production? Reason: INC-2041 card timeouts  [ ] confirm
You: yes
Opsdesk: checkout rolled back from v413 to v412. Change approval: CHG-5012.
```

Press **Check**. It plays the engineer and the change manager, and also a client that says yes to things that nobody asked. Once somebody
deploys another version while the question is open, and once the answer reaches a second copy of Opsdesk. (Both copies get the same key for
the state from Check.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Opsdesk runs as three copies behind a load balancer, on the 2026-07-28 protocol. A client's next request lands on a
different copy. What happens?
:::
- [ ] The request fails, because the client's session is in the memory of the first copy
- [ ] The client has to call `server/discover` on the new copy before it may go on
- [x] The new copy answers, because the request itself says everything that it needs to know
:::explain
That is the point of the revision. Copies need to share only what the application itself shares (like Opsdesk's data,
which in a real company lives in a database); the protocol needs nothing shared.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A shared gateway caches `resources/read` results marked `public`. Which Opsdesk resource must never be marked public?
:::
- [ ] The on-call policy, which every engineer reads
- [x] The screenshot of an incident
- [ ] The checkout runbook, which the payments team edits now and then
:::explain
A public result may be served to any user by a shared cache. A screenshot can show a customer's order and city; it must
be `private` (or not cached at all).
:::
:::

:::step{type=deep-dive title="Go deeper: a client that hangs up, and more about the revision"}
**The client hangs up.** A client may lose patience, or the person in front of it presses Escape. How does the server hear about it? With sessions, the
client sent a message of its own for that, `notifications/cancelled`. Over HTTP, the 2026 revision needs no message: the client
**closes the connection**, and the specification says that a server must take this as "cancelled".

Be that client. `timeout 0.7` stops `modern.sh` after 0.7 seconds, in the middle of an export that needs a whole one:

```bash run
cd /workspace/12-stateless && timeout 0.7 bash modern.sh tools/call '{"name":"export_logs","arguments":{"service":"CHECKOUT","hours":24},"_meta":{"progressToken":"e2"}}' export_logs
```

The progress messages stop halfway, and no result comes. Captured, the last two lines:

```text
{"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"e2","progress":14.0,"total":24.0,"message":"Read hour 14 of 24"}}
{"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"e2","progress":15.0,"total":24.0,"message":"Read hour 15 of 24"}}
```

Now look into the first tab, at Opsdesk's log. The last lines there:

```text
2026-12-24T02:51:31.057Z  WARN 115 --- [opsdesk] [nio-8080-exec-5] i.m.modern.server.DefaultAsyncNotifier   : Failed to emit notification notifications/progress for request 1: FAIL_CANCELLED
2026-12-24T02:51:31.058Z  INFO 115 --- [opsdesk] [nio-8080-exec-5] com.opsdesk.ExportTools                  : export_logs service=checkout hours=24 lines=1719 warnings=135 cardNumbersMasked=279
```

The library noticed that the client was gone: each later progress message failed with `FAIL_CANCELLED`. But nobody told your
tool. It read all 24 hours, and finished its work for nobody. (We looked for a method on `ctx` or `notifier` that says "the
client is gone". Spring AI 2.1.1 has none.)

For an export, that wastes less than a second. For a tool that changes something it means more: **the change is made, and the
client never hears of it.** Three rules follow from that:

- **Keep a tool short.** What is over after a second hardly ever has to be cancelled.
- **Make a second call safe.** After a broken connection, a client looks first how things stand, or simply calls again.
  `acknowledge_incident` is made for that: the second time it answers "already acknowledged by meera. Nothing changed."
- **Give long work a number.** One tool starts the job and returns at once with its number, a second one tells how far it is, and
  a third one cancels it. "MCP in production" builds these three in its chapter 5.

Check yourself: the connection breaks while `acknowledge_incident` runs. The client calls it once more with the same engineer.
Is anything wrong now? (No. The incident has one owner, and the second answer names her. That is the promise of `idempotentHint`
true, chapter 4.)

**Old and new clients side by side.** This is what an old client gets, the `initialize` of a 2025-11-25 client, sent to a MODERN server:

```text
{"jsonrpc":"2.0","id":1,"error":{"code":-32020,"message":"Missing required header: Mcp-Method"}}
HTTP 400
```

A program may learn both; the specification calls that "dual-era". Such a client tries the new protocol first and falls back to
the old one, and such a server answers both kinds of request. (The MCP Inspector of chapter 9 is a client that knows both. It
speaks the older one unless you add `--protocol-era modern`, or `--protocol-era auto`.) Spring AI's server speaks one of the
two, the one in `spring.ai.mcp.server.protocol`. So as long as a company has clients that know only the old one, it may have to
run a second Opsdesk for them. That is why this course taught the protocol with sessions first: you will meet it for some time.

**More about the 2026-07-28 revision:**

- **Origin checks.** A request with an `Origin` header, which browsers send, gets a `403` from Opsdesk now (we tried it). Spring
  AI's modern HTTP server refuses web pages unless you allow them. Chapter 13 is about exactly this kind of door.
- **Questions in two calls.** The specification calls them "multi round-trip requests". A tool can ask several things at once, each
  under its own name, and it can ask again after an answer. "MCP in production" goes on from your rollback in its chapters 2 and 3: a
  draft that two people can talk about, an expiry, and copies that share their data.
- **List changes.** Instead of a session's stream, clients call `subscriptions/listen`, a stream they open on purpose.
- **The key for the state.** Without the setting, each copy makes a random key when it starts: "State sealed by this instance cannot be
  opened by another instance". It is a secret, so it comes from the environment (`${OPSDESK_STATE_SECRET}` is there in your lab machine)
  and never from a file. A state is good for 10 minutes, and only for the tool that gave it out.
- **Paging lists.** `spring.ai.mcp.server.modern.page-size` makes Spring AI page `tools/list` and the other lists with
  cursors (chapter 6).
- **Spec and docs:** MCP specification 2026-07-28, "Key Changes", "Versioning and Compatibility", "Streamable HTTP",
  "Discovery", "Cancellation" and "Caching"; Spring AI reference, *MCP 2026-07-28 ("Modern") Servers*.
:::

:::step{type=recap}
You can now:

- explain why sessions break behind a load balancer, and how 2026-07-28 removes them;
- read a 2026 request: `_meta` with version, client and capabilities; `Mcp-Method`, `MCP-Protocol-Version` and `Mcp-Name`;
- switch a Spring AI server to `MODERN`, and find the tools it skips at start-up;
- move a tool from `McpSyncRequestContext` to `McpModernSyncRequestContext` and `McpSyncNotifier`;
- ask a person without a session: a question, a second call, and a sealed state for what you still have to know;
- accept a yes only for the change that the person was asked about, as things are now;
- choose `ttlMs` and `cacheScope` from what the data is and who may see it, and keep private data private.

Next, chapter 13: locking the door. Who may reach Opsdesk at all, and who may come in.
:::
