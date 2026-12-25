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
offers, and use. By the end it will search incidents, draft postmortems, page through long answers, ask the
engineer before a risky rollback, speak the stateless 2026 protocol, keep strangers out with a key, and serve an AI
assistant you build yourself. This chapter puts it on the wire with one tool.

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
28 July 2026 the current version of the specification came out.

**Which version you will see.** MCP versions are named by their date. The messages in chapters 1 to 11 are version
`2025-11-25`; the current version is `2026-07-28`. Tools, prompts and documents are written the same way in both. What
changed is the conversation around them. In the older version a client first says hello and then works inside a
**session**, which the server remembers. In the new one there is no hello and no session: every request says by itself
which version it speaks and who is asking. Spring AI 2.1 speaks both, and one property chooses. This course starts with
the older version, because you can follow its conversation step by step, and because clients still speak it: the one you
build in chapter 10 does. Chapter 12 moves Opsdesk to the current version and shows what changes.

You will build in Java 25, with **Spring AI 2.1** and the **MCP Java SDK 2.2**, on Spring Boot 4.2.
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

The transport needs a warning. MCP has had two ways of travelling over HTTP. The first one, HTTP with server-sent events
(SSE), kept one long answer open at `/sse` and wrote every message into it. It came with the first specification in 2024
and has been deprecated since March 2025: it still works, but nobody should build on it. The one to use is **Streamable
HTTP**: the client sends each message as an HTTP `POST` to one address, `/mcp`. In Spring AI 2.1, if you do not set
`protocol`, the server still starts the **old** SSE transport.

See it yourself, before you change anything. Start Opsdesk as it is, in the terminal:

```bash run
cd /workspace/01-on-the-wire && mvn -q -o spring-boot:run
```

`mvn spring-boot:run` compiles the project and starts it. `-q` (quiet) hides Maven's own messages. `-o` (offline) tells
Maven to use the libraries that are already in this machine, which has no internet. Wait for the line that ends with
`Started OpsdeskApplication in ... seconds`. The program keeps running, so this terminal tab now belongs to Opsdesk. Open
a second tab with the **+** above the terminal, and knock on both addresses there:

```bash run
curl -s -o /dev/null -w "POST /mcp: %{http_code}\n" -X POST localhost:8080/mcp
curl -s -o /dev/null -w "GET /sse: %{http_code}\n" --max-time 2 localhost:8080/sse
```

(`-w` prints the HTTP status code of the answer. `--max-time 2` hangs up after two seconds, because an SSE answer never
ends by itself.)

```text
POST /mcp: 404
GET /sse: 200
```

The server is running, but on the old transport: a modern client that knocks on `/mcp` finds nothing (404). Spring AI
users reported exactly this in October 2026 (GitHub issue 7207, still open in December). Now stop Opsdesk: go back to the
first tab and press **Ctrl+C**.

Check yourself: Opsdesk's starter is in the `pom.xml` and the app starts without errors. Why can a modern MCP client
still not connect? (No protocol is set, so the server speaks the old SSE transport, and `/mcp` does not exist.)
:::

:::step{type=task task=server_on title="Your turn: switch on the server" file="01-on-the-wire/src/main/resources/application.properties" line="2-4"}
In `application.properties`, replace the TODO lines with four properties. Their names are in the table above. Opsdesk
must:

1. use the **Streamable HTTP** transport (the value is one word in capitals, `STREAMABLE`);
2. introduce itself as `opsdesk`;
3. say that it is version `1.0.0`;
4. give instructions: one or two sentences that tell an AI assistant what Opsdesk is for. They should mention incidents.

A property is one line, `name=value`. This is how another server, for the weather, would introduce itself. Its last value
is long, so it continues on the next line after a `\`:

```properties
spring.ai.mcp.server.name=weather-desk
spring.ai.mcp.server.version=2.3.0
spring.ai.mcp.server.instructions=Weather Desk knows the rain forecast of every district. \
  Use it before you answer a question about tomorrow's weather.
```

Then start Opsdesk again, in the first tab:

```bash run
cd /workspace/01-on-the-wire && mvn -q -o spring-boot:run
```

When it has started, send the first MCP message, `initialize`, with `curl` in the second tab:

```bash run
curl -s -i localhost:8080/mcp -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"curl","version":"1"}}}' | tr -d "\r"
```

Captured in this lab with the finished code (the JSON on one line, as it comes; your session id and date will differ):

```text
HTTP/1.1 200
Mcp-Session-Id: e84e90f2-15d4-4db4-816e-c32c3a2cf5fd
Content-Type: application/json
Content-Length: 479
Date: Wed, 23 Dec 2026 20:42:04 GMT

{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-11-25","capabilities":{"completions":{},"logging":{},"prompts":{"listChanged":true},"resources":{"subscribe":false,"listChanged":true},"tools":{"listChanged":true}},"serverInfo":{"name":"opsdesk","version":"1.0.0"},"instructions":"Opsdesk is Kaveri Cloud's incident desk. Use it to find open incidents for a service (checkout, payments-api, notifications, search, storefront) before you answer questions about outages."}}
```

Opsdesk introduced itself: its name and version, the protocol version it speaks (`2025-11-25`), what it can do
(`capabilities`), and your instructions. The `Mcp-Session-Id` header starts a **session**; later in this chapter you
take this conversation apart line by line.

A running program does not notice that its files changed. So whenever you change code or properties in this course: press
**Ctrl+C** in the first tab, and start Opsdesk again (the arrow-up key brings back the last command).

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
the right tool. Chapter 2 comes back to this.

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

1. Its tool name is `search_incidents`, with a description that says what it returns (import
   `org.springframework.ai.mcp.annotation.McpTool`).
2. It takes one parameter, `String service`: a service's id, like `checkout`.
3. It returns one text, a `String`, with one line per incident from `store.open(service)`: its id, severity, status, title,
   team and when it was opened. If there are none, it returns a sentence that says so: an empty answer leaves the model guessing.

Stop Opsdesk with **Ctrl+C** in the first tab and start it again with your tool:

```bash run
cd /workspace/01-on-the-wire && mvn -q -o spring-boot:run
```

Then run the whole conversation in the second tab: `initialize`, the `notifications/initialized` message that completes
the handshake, `tools/list` and `tools/call`. The lines that start with `#` are comments and say what each command does:

```bash run
# H holds the two headers every request needs, so they are typed only once
H=(-H "Content-Type: application/json" -H "Accept: application/json, text/event-stream")
# initialize: say hello, and keep the session id from the answer's headers in SID
SID=$(curl -s -D - -o /dev/null localhost:8080/mcp "${H[@]}" -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"curl","version":"1"}}}' | tr -d '\r' | sed -n 's/^Mcp-Session-Id: //p')
# initialized: the hello is complete (this message gets no answer)
curl -s localhost:8080/mcp "${H[@]}" -H "Mcp-Session-Id: $SID" -d '{"jsonrpc":"2.0","method":"notifications/initialized"}'
# tools/list: sed takes the JSON out of the answer, and jq prints each tool's name and description
curl -s localhost:8080/mcp "${H[@]}" -H "Mcp-Session-Id: $SID" -d '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' | sed -n 's/^data: //p' | jq -c '.result.tools[] | {name, description}'
# tools/call: run the tool for checkout and print the text of its result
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

:::step{type=concept title="JSON-RPC: three kinds of message" file="01-on-the-wire/wire.sh" line="12-24"}
Every MCP message is a **JSON-RPC 2.0** message. JSON-RPC is a small, old standard for "call a function on another
machine, with JSON": its 2.0 specification is dated 2010 and was last revised on 4 January 2013. It fits on one page,
which is why it is used everywhere.

MCP's designers took the idea from somewhere you may have used without knowing: the **Language Server Protocol**,
which Microsoft published in 2016 so that one language server (for Java, say) could serve every editor. Before it,
each editor needed its own plug-in for each language. The MCP specification says so itself: MCP "takes some inspiration
from the Language Server Protocol". Same problem, one layer up: then it was editors and languages, now it is AI
applications and systems.

:::photo{src="/lesson-images/mcp-servers/telegraph-1904.webp" alt="A man in a suit seated at a desk with a telegraph sounder and typewriter, in an office with tall wooden doors" credit="Unknown photographer, Library of Congress" license="Public domain" source="https://commons.wikimedia.org/wiki/File:D.C._Wash._-_White_House_Offices-_Telegraph_operator_at_work_LCCN2007678174.jpg"}
The telegraph operator in the White House offices, Washington, 9 November 1904. Every message on the wire followed a format both ends agreed on, down to the last signal. JSON-RPC is that agreement for MCP.
:::

JSON-RPC has exactly three kinds of message, and you can tell them apart by two fields:

| Kind | Has `id`? | Has `method`? | Example |
|---|---|---|---|
| **request** | yes | yes | `{"jsonrpc":"2.0","id":2,"method":"tools/list"}` |
| **response** | yes, the request's | no: `result` or `error` instead | `{"jsonrpc":"2.0","id":2,"result":{...}}` |
| **notification** | no | yes | `{"jsonrpc":"2.0","method":"notifications/initialized"}` |

The `id` is how a response finds its request: the client picks it, and the server copies it. A notification has no
`id` because nobody answers it. An error response carries `error` with a number and a message:

| Code | Means | For example |
|---|---|---|
| -32601 | method not found | a client asks for `incidents/list`, which MCP does not have |
| -32602 | invalid params | a client calls a tool the server does not have |
| -32603 | internal error | the server failed (Opsdesk also sends it when it does not know your session) |

Your project has a small tool for watching this: `wire.sh`, an MCP client written in 77 lines of `curl` and `jq`,
comments included, with nothing hidden. It is finished; you only read and run it. `post` (line 14) sends one message and prints the
answer with the HTTP status on a last line. `json_of` (line 22) pulls the JSON out of the answer, which needs a word of
explanation: **Streamable HTTP** lets the server answer a `POST` in two forms. Plain JSON (`Content-Type:
application/json`), or a short **event stream** (`text/event-stream`), where the JSON sits on a `data:` line. The stream
form exists so a server can send progress and other messages before the final answer. Opsdesk answered `initialize` as
plain JSON and everything after it as a stream; `json_of` handles both. That is also why every request says
`Accept: application/json, text/event-stream`: the client must accept both.
:::

:::step{type=concept title="The lifecycle and the headers"}
In version 2025-11-25 a client works inside a session, and a session has a fixed order, called the **lifecycle**. (The
current version, 2026-07-28, has no sessions; chapter 12 shows what replaces these four steps.)

1. The client sends `initialize`, with the protocol version it wants, its **capabilities** (what it can do for the
   server) and its name. The server answers with its own version, capabilities and name, and, on Streamable HTTP, a
   session id in the `Mcp-Session-Id` header.
2. The client sends the notification `notifications/initialized`: "I read your answer, let us start".
3. Normal operation: `tools/list`, `tools/call` and the rest, each carrying two headers: `Mcp-Session-Id` and
   `MCP-Protocol-Version` (the version agreed in step 1).
4. The end: the client sends HTTP `DELETE` with its session id, or simply stops.

We tried every way to get this wrong against Opsdesk. Captured in this lab:

| What the client did | Status | Meaning |
|---|---|---|
| a notification | **202** | accepted; no answer body |
| called a tool that does not exist | **200** | the HTTP worked; the JSON-RPC answer is an error (-32602) |
| a session id the server does not know | **404** | "I do not know this session": start a new one |
| no session header after initialize | **400** | bad request |
| no `Accept` header with both types | **400** | bad request |
| a body that is not JSON | **400** | bad request |
| `DELETE` with the session id | **200** | session ended; the same id now gets 404 |

Two things in that table matter to every client, `wire.sh` included. A **200 does not mean success**: the JSON inside can be an error, so
you must read it. And **404 has a special meaning**: the specification says that when a client gets 404 for its
session, it must start a new session with a fresh `initialize`. A server forgets sessions when it restarts, so a real
client meets this all the time.

Check yourself: a client gets HTTP 200 for a `tools/call`. Is the call guaranteed to have worked? (No. The JSON-RPC
answer inside can still be an error, like -32602 for an unknown tool.)
:::

:::step{type=try title="Watch the wire with wire.sh" file="01-on-the-wire/wire.sh" line="62-77"}
`wire.sh` does the whole lifecycle for you: on its first run it sends `initialize` and `notifications/initialized` and
keeps the session id in a file, `.session`; every run after that reuses it; if Opsdesk answers 404 (it restarted and
forgot the session), it starts a new one, once. With Opsdesk running, in the second tab:

```bash run
cd /workspace/01-on-the-wire
bash wire.sh search_incidents '{"service":"checkout"}'
bash wire.sh search_incidents '{"service":"notifications"}'
bash wire.sh find_everything '{}'; echo "exit $?"
bash wire.sh --end
```

Captured in this lab with the finished code:

```text
INC-2041 SEV2 open: Card payments time out for some shops (team payments, since 2026-12-03T09:12)
INC-2043 SEV3 acknowledged: Coupon codes rejected on the mobile app (team growth, since 2026-12-03T10:40)
No open incidents for notifications.
error -32602: Unknown tool: invalid_tool_name
exit 1
session ended
```

1. The second call made no handshake: it reused the session saved in `.session`.
2. The unknown tool came back as HTTP 200 with a JSON-RPC error inside; `show` (line 42) reads the JSON and turns it
   into an error and a failing exit code. Note that the SDK writes `invalid_tool_name`, not the name you sent. Remember
   this line: in later chapters it usually means that the Opsdesk of another chapter is still running.
3. `--end` sends `DELETE` with the session id, so Opsdesk can forget it at once instead of waiting.

You will use `wire.sh` whenever you want to see exactly what Opsdesk says. Restart Opsdesk and run the first command
again: the saved session is gone from the server, the 404 comes back, and `wire.sh` quietly starts a new one.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
An engineer's assistant is connected to Opsdesk and to two other servers. How does its model know that
`search_incidents` is the tool to use for "is checkout broken?"
:::
- [x] From the name, the description and the input schema of every tool
- [ ] From the Java code behind the tools, which it reads first
- [ ] From Opsdesk, which tells the model which tool to call
:::explain
The model only ever sees what the server advertises in `tools/list`. Clear names and precise descriptions are how a
server gets chosen for the right questions, and not for the wrong ones.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You remove `spring.ai.mcp.server.protocol=STREAMABLE` from the properties and restart. What happens?
:::
- [ ] The app refuses to start, and names the missing property
- [ ] Nothing changes, because `STREAMABLE` is the default value
- [x] The app starts, but `POST /mcp` answers 404
:::explain
In Spring AI 2.1 an unset protocol still means the deprecated SSE transport, which has no `/mcp`. Always set the
protocol. The lifecycle table in this chapter shows what each status code tells you when a client cannot connect.
:::
:::

:::step{type=deep-dive title="Go deeper: what else a server can offer"}
- **More than tools.** An MCP server can also offer **resources** (data a client can read, such as runbooks), **prompts**
  (ready-made instructions a person picks from a menu) and **completions** (suggestions while typing an argument).
  Chapter 5 builds all three.
- **Capabilities.** The `capabilities` in the `initialize` answer list what this server supports. Spring AI fills them
  from what you register; a client uses them to decide what to ask for.
- **Instructions are a hint, not a rule.** A client may show them to its model, or not. Do not put anything there that
  the server relies on for safety.
- **Other transports.** A server can also talk over **stdio**, the standard input and output of a process the host
  starts on the same machine (chapter 9). Remote servers, like Opsdesk, use Streamable HTTP.
- **Protocol versions.** MCP versions are dates: `2024-11-05`, `2025-03-26`, `2025-06-18`, `2025-11-25` and the current
  one, `2026-07-28`. Up to 2025-11-25 the client asks for a version in `initialize`, and the server answers with the one
  it will speak: we asked this Opsdesk for `2026-07-28`, and it answered `2025-11-25`. In 2026-07-28 there is no
  `initialize`; every request names its version (chapter 12).
- **Stack traces in error bodies.** When Opsdesk rejects a session or a header, the SDK answers with its Java exception
  as JSON, stack trace included. Harmless in a lab, but a stack trace tells an attacker which libraries you run; put a
  proper error answer in front of it before a server faces the internet.
- **Spec and docs:** MCP specification, "Architecture", "Lifecycle", "Transports: Streamable HTTP" and "Tools"
  (2025-11-25); JSON-RPC 2.0 specification; Spring AI reference, "MCP Server Boot Starters" and "MCP Annotations".
:::

:::step{type=recap}
You can now:

- say what MCP is for, and what a host, a client and a server are;
- switch on a Spring AI MCP server with the Streamable HTTP transport, a name, a version and instructions;
- turn a Java method into an MCP tool with `@McpTool`, and write a result a model can read;
- talk to your own server with `curl`: initialize, list tools, call a tool;
- tell a JSON-RPC request, response and notification apart, and read an error code;
- walk the MCP lifecycle, and explain what 202, 400 and 404 mean to a client.

Next, chapter 2: tools a model chooses well, and results a program can read.
:::
