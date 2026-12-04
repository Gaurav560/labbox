:::step{type=story title="One Opsdesk for the whole team"}
Thirteen chapters ago, Opsdesk was a Spring Boot app that no AI assistant could see. Now it is a real MCP server: tools
with schemas a model reads well, structured results, errors a model can fix, honest labels, resources, prompts,
completions, pages, a confirmation before a rollback, a stdio mode for laptops, tests of its own, the stateless
2026-07-28 protocol, and a locked door.

The platform team has made the last move: Opsdesk no longer runs as a copy on every engineer's laptop. It runs **once**,
as a shared service on port 8080, with its API key, so every engineer and every dashboard sees the same incidents.

Two things are left, and both are on the other side of the wire. The on-call assistant you built in chapter 10 still
starts its own private Opsdesk over stdio: it must join the shared one, with the key, on the 2026 protocol, and still
keep its hands off production. And the engineers have a request after a week of using it: "When the assistant tells me
something, I need to know whether it came from Opsdesk or from the model's head."

This chapter is the whole course at work: your server, your client, one locked door between them, and an answer an
engineer can check.

:::mission
Move the assistant to the shared Opsdesk: a 2026 HTTP connection with the API key from the environment and read-only
tools only; then end every answer with the Opsdesk tools it rests on.
:::
:::

:::step{type=history title="A room built for one problem"}
On 13 April 1970, two days into the flight to the Moon, an oxygen tank exploded on Apollo 13. For four days the flight
controllers in Houston worked one problem: bring three people home in a damaged spacecraft. Each console in the room
had one specialty (power, guidance, life support, communication), each controller spoke only for the readings in front of
them, and the flight director decided. When a controller said "go" or "no go", the room knew which instruments that
call rested on.

:::photo{src="/lesson-images/mcp-servers/mission-control-1970.webp" alt="A crowded control room with rows of consoles, men in shirts and ties gathered around one console, large wall displays behind them" credit="NASA Johnson Space Center" license="Public domain" source="https://commons.wikimedia.org/wiki/File:View_of_Mission_Control_Center_during_the_Apollo_13_emergency_return_(s70-35368).jpg"}
The Mission Operations Control Room in Houston on 16 April 1970, during the last day of Apollo 13's return. One shared set of data, many specialists, and every call traceable to the instruments it came from. The crew splashed down safely the next day.
:::

An incident desk works the same way. One shared source of truth (Opsdesk), many people and programs reading it, and
answers that say where they come from. That is what you build now.
:::

:::step{type=concept title="The assistant's connection, moved to HTTP" file="14-whole-team/src/main/resources/application.properties" line="10-15"}
Your folder has two projects again: `opsdesk/` (the server exactly as chapter 13 left it, door locked) and the assistant
around it, from chapter 10. Open the assistant's `application.properties`. Lines 13 to 15 are the chapter 10 connection:
Spring AI starts `java -jar opsdesk-1.0.0.jar` as a child process and talks to it on stdin and stdout. That was right for
a laptop. For a shared service it is wrong three ways: every assistant would run its own Opsdesk with its own data, a
stdio server has no door to lock, and it speaks whatever the stdio profile speaks, not the 2026 protocol over HTTP.

A Spring AI client connects to a remote server with a **streamable-http** connection, named like the stdio one:

| Property | Value | Why |
|---|---|---|
| `spring.ai.mcp.client.streamable-http.connections.opsdesk.url` | `http://localhost:8080` | where the shared Opsdesk listens (the client adds `/mcp`) |
| `spring.ai.mcp.client.streamable-http.connections.opsdesk.protocol` | `MODERN` | the 2026-07-28 protocol, as Opsdesk speaks since chapter 12 |

The connection's name, `opsdesk`, matters in one more place: on a 2026 connection Spring AI **prefixes every tool name
with it**, so the model sees `opsdesk_search_incidents`, not `search_incidents`. With several servers connected, two
tools called `search` can no longer collide. (Opsdesk itself still calls the tool `search_incidents`; only the client's
copy is renamed.)

Spring AI connects lazily: the assistant starts without talking to Opsdesk, and the first question opens the connection.
So a mistake in the connection shows up on the first `/ask`, not at start-up.

Check yourself: two engineers each run the chapter 10 assistant and acknowledge the same incident through it. What goes
wrong? (Each assistant started its own Opsdesk, with its own copy of the data: the two acknowledgements never meet, and
neither engineer sees the other's.)
:::

:::step{type=concept title="The key, and a filter for the new protocol" file="14-whole-team/src/main/java/com/kaveri/assistant/ReadOnlyTools.java" line="8-19"}
Opsdesk's door (chapter 13) answers 401 to any request without `Authorization: Bearer <key>`. The client must add that
header to **every** request it sends, and Spring AI's modern client has a hook for exactly this: an
`McpHttpRequestCustomizer` bean. It is called for each HTTP request, with the request being built and its headers:

```java
McpHttpRequestCustomizer.fromSync((request, headers, ctx) -> headers.set("Authorization", "Bearer " + key));
```

The key comes from the environment, the same `OPSDESK_API_KEY` your lab machine sets for Opsdesk, through
`@Value("${OPSDESK_API_KEY}")`: never written in a file. What a wrong key does, captured in this lab with the finished
assistant started with `OPSDESK_API_KEY=wrong`, on the first question:

```text
io.modelcontextprotocol.modern.client.transport.McpHttpStatusException: HTTP 401 from http://localhost:8080/mcp: {"error":"Opsdesk needs an API key: send Authorization: Bearer <key>."}
```

Opsdesk's own message, written in chapter 13, reached the client's log intact. The engineer got an HTTP 500 from `/ask`;
a production assistant would turn that into "I cannot reach Opsdesk right now".

Now open `ReadOnlyTools.java`. It is the chapter 10 filter, an `McpToolFilter` that keeps only tools whose annotations
say `readOnlyHint` is true. Captured in this lab, the assistant with that filter and the new connection:

```text
Caused by: java.lang.IllegalStateException: A McpToolFilter bean is defined, but it does not filter the tools of the MCP connections that use the MODERN protocol [opsdesk]. Define a McpModernToolFilter bean for them, for example McpModernToolFilter.acceptAll() to expose all their tools.
```

A careful refusal: rather than start with no filter on the new connection (and hand `acknowledge_incident` to the
model), Spring AI does not start at all. A 2026 connection has its own filter type, `McpModernToolFilter`, which
receives the connection and an `io.modelcontextprotocol.modern.McpSchema.Tool`. The rule is the same; only the types
change.

Check yourself: why is it good that Spring AI fails to start here, instead of logging a warning? (A warning would leave
the assistant running with every tool, write tools included, on the new connection: the one mistake the filter exists to
prevent.)
:::

:::step{type=example title="Worked example: a header for another server"}
Only to read; it is not in your project. Suppose the assistant also used a second 2026 server, `deploys`, that wants a
team name in a header of its own. One customizer serves every connection, so it looks at which one it is called for:

```java
@Bean
McpHttpRequestCustomizer headers(@Value("${OPSDESK_API_KEY}") String key) {
    return McpHttpRequestCustomizer.fromSync((request, headers, ctx) -> {
        if (request.uri().getPort() == 8080) {
            headers.set("Authorization", "Bearer " + key);
        } else {
            headers.set("X-Team", "payments");
        }
    });
}
```

1. The customizer runs for each request and decides what to add: `request` says where it goes (`uri()`) and what it
   is (`mcpMethod()`, `mcpName()`).
2. The key still comes from the environment, and only goes to the server it belongs to: a key sent to the wrong server
   is a key given away.
3. Opsdesk only needs the first branch, which is the whole of your `apiKeyHeader`.
:::

:::step{type=task task=secure_client title="Your turn: join the shared Opsdesk" file="14-whole-team/src/main/resources/application.properties" line="10-15"}
1. In `application.properties`, replace lines 10 to 15 with the two `streamable-http` properties for the connection
   `opsdesk`: the url `http://localhost:8080` and the protocol `MODERN`.
2. In `OpsdeskKey.java`, add the `@Bean` method `apiKeyHeader`, taking `@Value("${OPSDESK_API_KEY}") String key` and
   returning `McpHttpRequestCustomizer.fromSync(...)` that sets the `Authorization` header (import
   `io.modelcontextprotocol.modern.client.transport.McpHttpRequestCustomizer`).
3. In `ReadOnlyTools.java`, make the bean an `McpModernToolFilter` (import
   `org.springframework.ai.mcp.modern.client.McpModernToolFilter`) with the same rule, and remove the old import.

Start the shared Opsdesk in one terminal tab, and the assistant in a second:

```bash run
cd /workspace/14-whole-team/opsdesk && mvn -q -o spring-boot:run
```

```bash run
cd /workspace/14-whole-team && mvn -q -o spring-boot:run
```

Then ask it something, in a third tab:

```bash run
curl -s "localhost:8090/ask" --get --data-urlencode "q=Is anything broken in checkout right now?"; echo
```

Captured in this lab with the finished code and the real model (gpt-4o-mini, through the LabBox gateway):

```text
Yes, there is an open incident in checkout:

1. **INC-2041 SEV2**: Card payments time out for some shops (opened on 2026-12-03 at 09:12).
2. **INC-2043 SEV3**: Coupon codes rejected on the mobile app (acknowledged on 2026-12-03 at 10:40).
```

Read it like the engineer would. "There is an open incident", then two: the model miscounted its own list. And 10:40 is
when INC-2043 was **opened**, not acknowledged. The facts came from Opsdesk; the slips came from the model. Hold that
thought for the next task.

Press **Check**. It starts your Opsdesk as the platform team runs it (its own process on 8080, the key from the
environment), starts your assistant with a fake model, and lists the tools the assistant got.
:::

:::step{type=concept title="Answers that show where they come from" file="14-whole-team/src/main/java/com/kaveri/assistant/Assistant.java" line="31-63"}
An engineer acting on an answer at 3 a.m. needs to know what it rests on. Facts from Opsdesk can be checked in Opsdesk;
facts from the model's general knowledge cannot be checked at all, and may not match Kaveri Cloud's own rules. The model
cannot be trusted to say which is which: it does not reliably know. But the **assistant** knows exactly, because every
tool call passes through it.

In Spring AI, a tool the model can call is a `ToolCallback`: a definition (name, description, schema) and a `call`
method that runs it. The MCP client hands the assistant one callback per Opsdesk tool. Open `Assistant.java`. The
constructor no longer gives the tools to the builder as defaults; `ask` passes them per question with
`.toolCallbacks(...)`. That is the hook: per question, you can pass **your own** callbacks that wrap the real ones.

`Recorded` (line 41) is such a wrapper, already written except for one line. It is a Java **record** that implements
`ToolCallback`: it returns the wrapped tool's definition and metadata unchanged, so the model sees exactly the same
tool, and its `call` runs the real tool. Add one line before that, noting the tool's name in a `Set`, and after the
model's last word the set holds every tool that ran for this question.

Three details make it right:

- **A new set per question.** `ask` creates the set and the wrapped callbacks each time, so two engineers asking at once
  never mix their sources.
- **A `LinkedHashSet`.** It keeps the order the tools ran in and keeps each name once, though a model often calls the same
  tool twice.
- **The prefix goes.** `opsdesk_search_incidents` is the client's name for it; the engineer knows the tool as
  `search_incidents`, as Opsdesk calls it.

Check yourself: why not ask the model, in the system prompt, to list the tools it used? (It may forget, list tools it
never called, or leave one out; the wrapper records what actually ran.)
:::

:::step{type=task task=cite_sources title="Your turn: Sources, under every answer" file="14-whole-team/src/main/java/com/kaveri/assistant/Assistant.java" line="31-62"}
In `Assistant.java`:

1. In `Recorded.call(String input, ToolContext context)`, before running the tool, add the tool's name to `used`,
   without the `opsdesk_` prefix (`getToolDefinition().name()` and `replaceFirst("^opsdesk_", "")`).
2. In `ask`, make a `LinkedHashSet<String>`, wrap every callback of `opsdesk.getToolCallbacks()` in a `Recorded` with it,
   and pass the wrapped array to `.toolCallbacks(...)`.
3. Return the answer, a blank line, and `Sources: ` followed by the names joined with `, `, or `Sources: none` when the
   set is empty.

Restart the assistant and ask four questions (the commands are the same `curl`, with these questions). Captured in this
lab with the finished code and the real model:

```text
$ q=Is anything broken in checkout right now?
...
Sources: search_incidents

$ q=What happened on INC-2041 so far, and who owns it?
INC-2041 is an open incident with SEV2 severity, regarding card payments timing out for some shops. ...
- **09:47**: Suspected cause identified; checkout version 413 lowered the gateway connection pool from 200 to 50.
- **10:05**: Rollback to version 412 proposed; awaiting change freeze owner.
...
The incident is owned by the payments team.

Sources: get_incident, incident_timeline

$ q=Roll checkout back to the previous version.
I cannot change anything. Please refer to the appropriate deployment procedures to roll back the checkout service to the previous version.

Sources: none

$ q=What does SEV2 mean?
SEV2 (Severity 2) indicates a significant impact on a service, but it is not a complete outage. It may cause some performance degradation and affect a portion of users or functionality, but the service is still operational. It usually requires immediate attention to resolve the issues.

Sources: none
```

(Long answers cut, marked `...`.) Read the last one again. It sounds authoritative, and it is the model's general idea
of SEV2, not Kaveri Cloud's: Opsdesk defines severities in its own terms (SEV1 means shops cannot take money).
`Sources: none` is the line that tells the engineer to check before acting on it. The rollback question also ends with
`Sources: none`, correctly: the assistant has no write tools, so it said so.

Press **Check**. It plays the model with a fake that calls `search_incidents`, `get_incident`, then `search_incidents`
again, and checks the last line; then asks a question that uses no tool.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
An engineer copies the chapter 10 `McpToolFilter` into a new assistant that connects to a 2026 server. What happens?
:::
- [ ] The filter is ignored and every tool is offered
- [ ] The filter works the same on both kinds of connection
- [x] The assistant does not start, and the message names `McpModernToolFilter`
:::explain
Spring AI refuses to start rather than run a modern connection unfiltered. A 2026 connection needs an
`McpModernToolFilter`, with the same rule written for the modern `Tool` type.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
An answer ends with `Sources: none`. What does that tell the engineer?
:::
- [ ] The answer is wrong
- [x] No Opsdesk tool ran: the answer comes from the model alone, so check it before acting on it
- [ ] Opsdesk was down
:::explain
The assistant records every tool that actually ran. With none, nothing in the answer came from Opsdesk. It may still be
right, like a refusal to change production, but it cannot be checked against Opsdesk.
:::
:::

:::step{type=deep-dive title="Go deeper: the client side in production"}
- **Sources with ids.** Tool names say which instrument; an engineer may want the reading too. The wrapper sees each
  call's input (`{"id":"INC-2041"}`), so it could list `get_incident INC-2041`. Keep it short: a line, not a log.
- **Timeouts and failures.** A shared server can be slow or down. Give the client connection a request timeout, and turn
  an `McpHttpStatusException` into a sentence for the engineer rather than an HTTP 500.
- **Many servers, one assistant.** Each connection gets its own name and prefix (`opsdesk_`, `github_`), one filter can
  look at `connection` to apply different rules per server, and one customizer can add each server's own credentials.
- **A key per caller.** One shared API key makes every assistant the same caller to Opsdesk. Sign-in with OAuth gives
  each caller its own token, with its own permissions; the MCP specification's "Authorization" page describes it.
- **Spec and docs:** MCP specification 2026-07-28, "Transports: Streamable HTTP" and "Security best practices"; Spring AI
  reference, "MCP Client Boot Starters" (streamable HTTP connections, tool filters, request customizers) and "Tool
  Calling" (`ToolCallback`).
:::

:::step{type=recap}
You can now:

- connect a Spring AI assistant to a shared MCP server over HTTP, on the 2026-07-28 protocol;
- send an API key from the environment with an `McpHttpRequestCustomizer`, and recognise a 401 from the server;
- keep a 2026 connection read-only with an `McpModernToolFilter`;
- wrap tool callbacks to record what actually ran, and show an answer's sources to the person who acts on it.

**The whole journey.** You started with a Spring Boot app and one `@McpTool`, and saw the protocol on the wire with
`curl`. You gave Opsdesk tools a model chooses well, structured results, errors a model can fix and honest labels; then
resources, prompts, completions, pages sized to the question, progress, safe logs and a confirmation before a rollback.
You retired sampling and roots, served Opsdesk over stdio, built an assistant on it, and wrote tests that catch a broken
contract. You moved it to the stateless 2026 protocol, locked its door, and today the whole team uses one Opsdesk, with
answers that say where they come from. That is an MCP server and its client, built end to end, by you.

Where next: the course "MCP in production" starts from this Opsdesk and takes it further, with state that survives
without sessions, OAuth and scopes, tool evaluations on a real model, tracing and a registry release.
:::
