:::step{type=story title="An incident desk that AI assistants can use"}
Kaveri Cloud is a Bengaluru company that runs online checkout for small shops: about four thousand of them, from a
saree shop in Mysuru to a phone repair counter in Guwahati. Five services do the work: `storefront` shows the shop,
`search` finds products, `checkout` takes the order, `payments-api` talks to the banks, and `notifications` sends the
SMS. When one of them breaks, an **incident** is opened, and the engineer on call works it until it is resolved.

The incidents live in **Opsdesk**, Kaveri Cloud's incident desk. Today an engineer who wants to know "is anything broken
in checkout?" opens Opsdesk in a browser, filters, scrolls and reads. And more and more, they ask their AI assistant
first: the one in their editor, their terminal, their chat window. The assistant cannot see Opsdesk. It guesses, or
says it does not know.

In this course you turn Opsdesk into an **MCP server**: a program that any AI assistant can connect to, ask what it
offers, and use. By the end it will search incidents, read runbooks, draft postmortems, ask the engineer before a
risky rollback, check who is calling and what they may do, and run safely in production. This chapter puts it on the
wire with one tool.

:::mission
Switch on Opsdesk's MCP server with the right transport, a name and instructions; then give it its first tool,
`search_incidents`, and call it from a real MCP client.
:::
:::

:::step{type=history title="Why a protocol for tools"}
In 2023 language models learned to call **tools**: the model writes "call `get_weather` with `city=Pune`", your code
runs the function, and the result goes back to the model. Every product built its own wiring. A tool written for one
assistant had to be written again for the next, and a company that wanted every assistant to reach its system had to
build one integration per assistant. With M assistants and N systems, that is M times N integrations.

On 25 November 2024 Anthropic published the **Model Context Protocol**, MCP: one open standard for the conversation
between an AI application and a system that offers tools. Build the system once as an MCP **server**, and every
assistant that speaks MCP can use it: M plus N, not M times N. The idea is older than software: a telephone exchange
connects any caller to any line, because every telephone follows the same standard.

:::photo{src="/lesson-images/mcp-servers/switchboard-1907.webp" alt="A long row of telephone operators in white blouses seated at a switchboard that runs the length of a large hall" credit="Unknown photographer" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Telephone_switchboard_6_Oct_1907_Salt_Lake_City.jpg"}
Telephone operators at a newly installed switchboard in Salt Lake City, 6 October 1907. Any caller could reach any line because every telephone spoke the same standard. MCP does that for AI assistants and the systems they use.
:::

It spread fast. Within a year most AI assistants and coding tools could connect to MCP servers, and companies such as
GitHub, Stripe, Atlassian and Cloudflare published their own. An official registry of servers opened in preview on 8
September 2025. On 9 December 2025 MCP moved to a neutral home, the Linux Foundation's Agentic AI Foundation. And on
28 July 2026 a new revision of the specification made the protocol stateless, which chapters 17 to 21 of this course are about.

You will build in Java, with **Spring AI 2.1** and the **MCP Java SDK 2.2**, on Spring Boot 4.2.
:::

:::step{type=concept title="Hosts, clients and servers" file="01-on-the-wire/src/main/resources/application.properties" line="1-5"}
Three words come up in every MCP page, so here they are once, plainly:

| Word | What it is | At Kaveri Cloud |
|---|---|---|
| **host** | the AI application a person uses | the assistant in an engineer's editor or chat |
| **client** | the part of the host that speaks MCP to one server | the assistant's connection to Opsdesk |
| **server** | the program that offers tools (and more) over MCP | Opsdesk, which you build |

A host can hold many clients at once, one per server: Opsdesk, GitHub, a database. Your job in this course is the
server side.

Open `application.properties`. Opsdesk is already a Spring Boot application, and its `pom.xml` already has Spring AI's
MCP server starter, `spring-ai-starter-mcp-server-webmvc`. A **starter** is a dependency that switches a feature on
by itself, configured with properties. Three of them matter now:

| Property | What it sets |
|---|---|
| `spring.ai.mcp.server.protocol` | the **transport**: how MCP messages travel |
| `spring.ai.mcp.server.name` and `.version` | how the server introduces itself to every client |
| `spring.ai.mcp.server.instructions` | a short text the client may give its model: what this server is for |

The transport needs a warning. MCP has had three ways of travelling over HTTP. The current one is **Streamable HTTP**:
the client sends each message as an HTTP `POST` to one address, `/mcp`. The old one, HTTP with server-sent events
(SSE, from the first 2024 specification), is deprecated. In Spring AI 2.1, if you do not set `protocol`, the server still
starts the **old** SSE transport. Captured in this lab with the starter, which sets no protocol:

```text
POST /mcp: 404
GET /sse: 200
```

The server is running, on the old transport, and a modern client knocking on `/mcp` finds nothing. Spring AI users
reported exactly this in 2026 (GitHub issue 7207). Set `protocol=STREAMABLE` and `/mcp` answers.

Check yourself: Opsdesk's starter is in the `pom.xml` and the app starts without errors. Why can a modern MCP client
still not connect? (No protocol is set, so the server speaks the old SSE transport, and `/mcp` does not exist.)
:::

:::step{type=task task=server_on title="Your turn: switch on the server" file="01-on-the-wire/src/main/resources/application.properties" line="2-4"}
In `application.properties`, replace the TODO lines with four properties:

1. `spring.ai.mcp.server.protocol=STREAMABLE`
2. `spring.ai.mcp.server.name=opsdesk`
3. `spring.ai.mcp.server.version=1.0.0`
4. `spring.ai.mcp.server.instructions=`, then one or two sentences that tell an AI assistant what Opsdesk is for (they
   should mention incidents). A long value can continue on the next line after a `\`.

Then start Opsdesk in the terminal:

```bash run
cd /workspace/01-on-the-wire && mvn -q spring-boot:run
```

It keeps running. Leave it, open a second terminal tab (the **+** above the terminal), and send the first MCP message,
`initialize`, with `curl`:

```bash run
curl -s -i localhost:8080/mcp -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"curl","version":"1"}}}' | tr -d "\r"
```

Captured in this lab with the finished code (the JSON on one line, as it comes):

```text
HTTP/1.1 200
Mcp-Session-Id: 583154f8-aa8e-4d81-9bcf-76e718854523
Content-Type: application/json

{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-11-25","capabilities":{"completions":{},"logging":{},"prompts":{"listChanged":true},"resources":{"subscribe":false,"listChanged":true},"tools":{"listChanged":true}},"serverInfo":{"name":"opsdesk","version":"1.0.0"},"instructions":"Opsdesk is Kaveri Cloud's incident desk. Use it to find open incidents for a service (checkout, payments-api, notifications, search, storefront) before you answer questions about outages."}}
```

Opsdesk introduced itself: its name and version, the protocol version it speaks (`2025-11-25`), what it can do
(`capabilities`), and your instructions. The `Mcp-Session-Id` header starts a **session**; chapter 2 takes this
conversation apart line by line. Stop the app with **Ctrl+C** before you change code, and start it again after.

Press **Check**. It connects with a real MCP client from the MCP Java SDK.
:::

:::step{type=concept title="A tool is a method with a description" file="01-on-the-wire/src/main/java/com/opsdesk/IncidentTools.java" line="1-18"}
Open `IncidentTools.java`. It is a Spring `@Component` that already has Kaveri Cloud's incidents (`IncidentStore`,
a list in memory; a real company would use a database). `store.open(service)` returns the open incidents of one
service, worst first.

An MCP **tool** has three parts a client sees: a **name** the model uses to call it, a **description** the model reads
to decide whether to call it, and an **input schema**: the arguments it takes, as JSON Schema. In Spring AI you write a
plain method and put `@McpTool` on it. Spring AI turns the method's parameters into the input schema, registers the
tool with the MCP server, and calls your method when a client asks.

The description matters more than it looks. The model never sees your code. It sees the name, the description and the
schema of every tool from every connected server, and picks one. A vague description ("searches stuff") makes the
model guess; a precise one ("Open incidents of one Kaveri Cloud service, worst first.") tells it exactly when this is
the right tool. Chapter 3 is all about this.

What the method returns becomes the tool's result. Return a `String`, and the client gets it as text. Write the result
for a reader who knows nothing: one incident per line, with its id, severity, status, title, team and when it started.
:::

:::step{type=example title="Worked example: a second tool, start to finish"}
Only to read; it is not in your project. A tool that says which team leads the on-call shift:

```java
@Component
public class ShiftTools {

    @McpTool(name = "shift_lead", description = "The team leading the on-call shift right now.")
    public String shiftLead() {
        return "The platform team leads tonight's on-call shift.";
    }
}
```

We added it to a copy of Opsdesk, restarted, and asked for the tool list and a call. Captured in this lab:

```text
{"name":"search_incidents","description":"Open incidents of one Kaveri Cloud service, worst first."}
{"name":"shift_lead","description":"The team leading the on-call shift right now."}
The platform team leads tonight's on-call shift.
```

1. One annotation made it a tool: no registration code, no JSON written by hand.
2. Any `@Component` can hold tools; Spring AI finds every `@McpTool` method at start-up.
3. A method with no parameters has an empty input schema. Yours has one parameter, `service`, and Spring AI puts it in
   the schema with its type.
:::

:::step{type=task task=first_tool title="Your turn: the first tool" file="01-on-the-wire/src/main/java/com/opsdesk/IncidentTools.java" line="15-17"}
In `IncidentTools`, replace the TODO with a method:

1. Annotate it `@McpTool(name = "search_incidents", description = "...")` (import
   `org.springframework.ai.mcp.annotation.McpTool`), with a description that says what it returns.
2. Take one parameter, `String service`.
3. Return one line per incident from `store.open(service)`: its id, severity, status, title, team and when it was
   opened. If there are none, return a sentence that says so: an empty answer leaves the model guessing.

Restart the app (Ctrl+C, then `mvn -q spring-boot:run`), and in the second tab run the whole conversation:
`initialize`, the `notifications/initialized` message that completes the handshake, `tools/list` and `tools/call`:

```bash run
H=(-H "Content-Type: application/json" -H "Accept: application/json, text/event-stream")
SID=$(curl -s -D - -o /dev/null localhost:8080/mcp "${H[@]}" -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"curl","version":"1"}}}' | tr -d '\r' | sed -n 's/^Mcp-Session-Id: //p')
curl -s localhost:8080/mcp "${H[@]}" -H "Mcp-Session-Id: $SID" -d '{"jsonrpc":"2.0","method":"notifications/initialized"}'
curl -s localhost:8080/mcp "${H[@]}" -H "Mcp-Session-Id: $SID" -d '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' | sed -n 's/^data: //p' | jq -c '.result.tools[] | {name, description}'
curl -s localhost:8080/mcp "${H[@]}" -H "Mcp-Session-Id: $SID" -d '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"search_incidents","arguments":{"service":"checkout"}}}' | sed -n 's/^data: //p' | jq -r '.result.content[0].text'
```

Captured in this lab with the finished code:

```text
{"name":"search_incidents","description":"Open incidents of one Kaveri Cloud service, worst first."}
INC-2041 SEV2 open: Card payments time out for some shops (team payments, since 2026-12-03T09:12)
INC-2043 SEV3 acknowledged: Coupon codes rejected on the mobile app (team growth, since 2026-12-03T10:40)
```

That is exactly what an AI assistant receives when it asks Opsdesk about checkout. Press **Check**. It lists your tools
with a real MCP client, calls `search_incidents` for checkout, and for notifications, whose only incident is resolved.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
An engineer's assistant is connected to Opsdesk and to two other servers. How does its model know that
`search_incidents` is the tool to use for "is checkout broken?"
:::
- [ ] It reads Opsdesk's Java code
- [x] It reads every tool's name, description and input schema, and chooses
- [ ] Opsdesk tells the model which tool to call
:::explain
The model only ever sees what the server advertises in `tools/list`. Clear names and precise descriptions are how a
server gets chosen for the right questions, and not for the wrong ones.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You remove `spring.ai.mcp.server.protocol=STREAMABLE` from the properties and restart. What happens?
:::
- [ ] The app fails to start
- [x] The app starts on the old SSE transport, and `POST /mcp` answers 404
- [ ] Nothing changes; STREAMABLE is the default
:::explain
In Spring AI 2.1 an unset protocol still means the deprecated SSE transport. Always set the protocol; chapter 2 shows
what each status code tells you when a client cannot connect.
:::
:::

:::step{type=deep-dive title="Go deeper: what else a server can offer"}
- **More than tools.** An MCP server can also offer **resources** (data a client can read, such as runbooks), **prompts**
  (ready-made instructions a person picks from a menu) and **completions** (suggestions while typing an argument).
  Chapters 7 and 8 build all three.
- **Capabilities.** The `capabilities` in the `initialize` answer list what this server supports. Spring AI fills them
  from what you register; a client uses them to decide what to ask for.
- **Instructions are a hint, not a rule.** A client may show them to its model, or not. Do not put anything there that
  the server relies on for safety.
- **Other transports.** A server can also talk over **stdio**, the standard input and output of a process the host
  starts on the same machine (chapter 14). Remote servers, like Opsdesk, use Streamable HTTP.
- **Spec and docs:** MCP specification, "Architecture", "Lifecycle" and "Tools" (2025-11-25); Spring AI reference,
  "MCP Server Boot Starters" and "MCP Annotations".
:::

:::step{type=recap}
You can now:

- say what MCP is for, and what a host, a client and a server are;
- switch on a Spring AI MCP server with the Streamable HTTP transport, a name, a version and instructions;
- turn a Java method into an MCP tool with `@McpTool`, and write a result a model can read;
- talk to your own server with `curl`: initialize, list tools, call a tool.

Next, chapter 2: the same conversation, one message at a time, and what every header and status code means.
:::
