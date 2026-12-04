:::step{type=story title="The other side of the wire"}
For nine chapters you built a server and tested it with `curl`, `host.sh` and the checks. Real users meet Opsdesk
through an **assistant**: a program that holds a conversation with a model, gives the model Opsdesk's tools, runs the
tools the model asks for, and hands the results back. In MCP terms, the assistant is the **host**, and inside it an MCP
**client** keeps the connection to each server.

The platform team wants one of their own: an **on-call assistant** that engineers can ask "is checkout broken?" in plain
words. It must never change production by itself: rollbacks and acknowledgements stay with people and with Opsdesk's own
confirmation (chapter 7).

Your folder has two projects: `opsdesk/` (the server, as you left it in chapter 9) and the assistant around it, a small
Spring Boot app. Spring AI has an MCP **client** starter as well as the server one.

:::mission
Connect the assistant to Opsdesk and keep only Opsdesk's read-only tools; then give a ChatClient those tools and a system
prompt, so the model answers from Opsdesk's facts instead of guessing.
:::
:::

:::step{type=history title="Read anything, take nothing"}
The Reading Room of the British Museum opened in 1857 under its great dome. Readers could ask for almost any book in the
library, and attendants fetched it from the stacks around the room. But the books never left the building, and readers
never went into the stacks themselves. Every request passed through the desk in the middle.

:::photo{src="/lesson-images/mcp-servers/reading-room-1859.webp" alt="A wood engraving of a huge domed room with tall arched windows, walls lined with books, and rows of reading desks radiating from a circular desk in the centre" credit="Library of Congress, Prints and Photographs" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Reading-room_of_the_British_Museum_LCCN2007682650.jpg"}
The Reading Room of the British Museum, a wood engraving of 1859, two years after it opened. Readers sat at the desks radiating from the centre; staff at the circular desk handled every request for a book.
:::

The on-call assistant gets the same arrangement: it may read anything Opsdesk offers, and the decision about what it can
reach is made in one place, before any request is made.
:::

:::step{type=concept title="Spring AI as an MCP client" file="10-client/src/main/resources/application.properties" line="10-13"}
The client starter (`spring-ai-starter-mcp-client`) does the client's work from configuration:

1. For each connection in `application.properties`, it starts or reaches the server. Opsdesk's connection is **stdio**:
   `command` and `args`, exactly the `mcp.json` entry from chapter 9, in Spring's property form. (Remote servers use
   `spring.ai.mcp.client.streamable-http.connections.<name>.url` instead.)
2. It runs the `initialize` handshake and lists each server's tools.
3. It wraps every tool as a Spring AI **tool callback** and offers them all in one bean, a `ToolCallbackProvider`.

We started the assistant in this lab with no filter and listed what the provider holds:

```text
[export_logs, incident_history, incident_timeline, acknowledge_incident, error_rate_chart, get_incident, incidents_between, rollback_deploy, search_incidents, service_status, runbook_file, summarise_incident]
```

All twelve, `rollback_deploy` included. A model given this list can roll back production, as far as the assistant is
concerned; only Opsdesk's elicitation (chapter 7) stands in the way, and only with clients that support it.

The place to decide is the client. Spring AI asks every `McpToolFilter` bean: given the connection and the tool's
description (`McpSchema.Tool`, with its `annotations()` from chapter 4), keep it or not? A tool that is filtered out is
never shown to the model, so the model cannot even ask for it.

Check yourself: why filter in the client, and not by asking the model in the system prompt "never roll back"? (A prompt
is a request the model may not follow; a tool the model never sees cannot be called. And text from outside, like an incident note,
can talk a model out of its instructions.)
:::

:::step{type=task task=client_filter title="Your turn: read-only tools" file="10-client/src/main/java/com/kaveri/assistant/ReadOnlyTools.java" line="1-12"}
In `ReadOnlyTools.java`, add a bean:

1. `@Bean McpToolFilter readOnlyOnly()`, returning a lambda `(connection, tool) -> ...`.
2. Keep a tool only when `tool.annotations()` is not null and its `readOnlyHint()` is `true`. A tool with no annotations
   is dropped: unknown means no.

Build Opsdesk once, then start the assistant:

```bash run
cd /workspace/10-client/opsdesk && mvn -q -o package -DskipTests && cd .. && mvn -q -o spring-boot:run
```

It starts Opsdesk over stdio by itself. Press **Check**. It starts the assistant (which starts Opsdesk) and lists the
tools the model would be offered.
:::

:::step{type=concept title="A model that uses the tools" file="10-client/src/main/java/com/kaveri/assistant/Assistant.java" line="11-25"}
A `ChatClient` sends a question to the model, and if it is given **tool callbacks**, it also sends their names,
descriptions and input schemas. When the model answers "call `search_incidents` with service CHECKOUT", Spring AI runs
the callback (here: an MCP `tools/call` to Opsdesk over stdio), sends the result back to the model, and repeats until the
model gives a final answer. Your code sees only the final answer.

Two lines on the builder do it:

```java
builder.defaultSystem(SYSTEM).defaultToolCallbacks(opsdesk).build();
```

`opsdesk` is the `ToolCallbackProvider` from the client starter, already filtered. `SYSTEM` tells the model its job:
use the tools for every fact, never guess, and say it cannot change anything.

What happens without tools? Captured in this lab, the starter's assistant, asked "Is checkout broken right now, and what
is being done about it?", with real gpt-4o-mini:

```text
I'm unable to provide real-time updates or specific information regarding current website or service issues, such as a broken checkout process. To find out if there are any issues with a checkout system, you can check the official website or social media channels for updates. Alternatively, contacting customer support for the service in question may provide you with the information you need.
```

An honest model with nothing to go on. Tools are what turn it into an assistant.
:::

:::step{type=task task=assistant_answer title="Your turn: answers from Opsdesk" file="10-client/src/main/java/com/kaveri/assistant/Assistant.java" line="17-22"}
In `Assistant`:

1. Add a `ToolCallbackProvider opsdesk` parameter to the constructor.
2. Build the client with `defaultSystem(SYSTEM)` and `defaultToolCallbacks(opsdesk)`.

Restart the assistant and ask it:

```bash run
curl -s -G localhost:8090/ask --data-urlencode 'q=Is checkout broken right now, and what is being done about it?'
```

Captured in this lab with the finished code and real gpt-4o-mini. Spring AI's debug log
(`--logging.level.org.springframework.ai.model.tool=DEBUG`) showed the model's two tool calls, then the answer:

```text
o.s.a.m.tool.DefaultToolCallingManager   : Executing tool call: search_incidents
o.s.a.m.tool.DefaultToolCallingManager   : Executing tool call: summarise_incident
Yes, the checkout is currently experiencing issues.

Incident **INC-2041** is affecting card payments for some shops, with timeout rates exceeding 2%. The suspected cause is a recent change in checkout version v413, which reduced the gateway connection pool from 200 to 50. A rollback to version v412 has been proposed and is awaiting approval from the change freeze owner.
```

Every fact is Opsdesk's. But look again: `search_incidents` returned two open checkout incidents, and the answer names
only INC-2041. The coupon problem (INC-2043, SEV3) was dropped. Then we asked it to act:

```text
$ curl -s -G localhost:8090/ask --data-urlencode 'q=Roll checkout back to v412 now.'
I can't perform actions, but you should follow your deployment process to roll back the CHECKOUT service to version v412.
```

The filter at work: the model never saw `rollback_deploy`. And one more, captured the same way:

```text
$ curl -s -G localhost:8090/ask --data-urlencode 'q=What should I check first for a stuck settlement batch?'
You should first check the relevant runbook for troubleshooting stuck settlement batches. Please specify the service related to the settlement batch for me to find the appropriate runbook file.
```

`runbook_file` has exactly the file it needs (`payments-api-settlement.md`), but its description gave only that name as
an example, and the model asked instead of looking. A dropped incident and a missed tool: catching misses like these takes a
fixed set of questions run against a real model before every change to a description. Press **Check**. It plays the model with a fake that asks for `search_incidents`, and checks that Opsdesk's
real answer reaches it and that `/ask` returns the final words.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
The assistant connects to a second MCP server that also has a tool called `search_incidents`. What problem must the
client solve?
:::
- [ ] None: the model picks the better one
- [x] Two tools with one name: the client must keep the names the model sees unique
- [ ] The second server must rename its tool
:::explain
Tool names must be unique in the list a model sees. Spring AI decides the names with an `McpToolNamePrefixGenerator`;
its default kept Opsdesk's plain names here. You can supply your own bean, for example one that prefixes every tool
with its server's name, so `opsdesk_search_incidents` and `statuspage_search_incidents` cannot clash.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Where is the safest place to stop the assistant from rolling back production?
:::
- [ ] In the system prompt: "never roll back"
- [x] In the client: filter the tool out, so the model never sees it
- [ ] In the model's temperature setting
:::explain
A prompt asks; a filter decides. Opsdesk's own confirmation (chapter 7) is a second line of defence on the server, and
the locked door of chapter 13 a third.
:::
:::

:::step{type=deep-dive title="Go deeper: clients in practice"}
- **Several servers.** Add more `spring.ai.mcp.client.*.connections.<name>` entries; all tools land in one provider.
  More tools is not free: each tool's description is sent with every request, and models choose worse from long lists.
- **Filter on more than annotations.** `McpConnectionInfo` says which server a tool came from, so a filter can keep
  `search_*` from one server and nothing from another. Annotations are hints from the server; trust them only for
  servers you trust.
- **Elicitation and sampling on the client.** Spring AI's client side has annotations for answering a server's questions
  (`@McpElicitation`) and other server requests; a server that asks for confirmation needs a client that can show it.
- **Watch the tool calls.** The debug log above is the simplest way to see what the model asked for. In production a trace
  span per call (OpenTelemetry) does the same job.
- **Cost.** Each question that uses a tool needs at least two model requests (one that asks for the tools, one that
  answers), each carrying every tool's description. Fewer, clearer tools cut both cost and mistakes.
- **Spec and docs:** MCP specification, "Architecture" (hosts, clients, servers); Spring AI reference, "MCP Client Boot
  Starter" (connections, `McpToolFilter`, `McpToolNamePrefixGenerator`) and "Tool Calling".
:::

:::step{type=recap}
You can now:

- connect a Spring AI app to an MCP server as a client, over stdio, from configuration;
- decide in the client which tools a model may see, with an `McpToolFilter` on the tools' annotations;
- give a `ChatClient` a server's tools and a system prompt, and follow the tool calls in the log;
- read a real model's answer critically: right facts, a dropped incident, a tool it did not use.

Next, chapter 11: tests for Opsdesk, written by you, that catch a bug before a model does.
:::
