:::step{type=story title="Everyone wants the museum's facts"}
Atlas's tools are good: real opening hours, real show times, the right date maths. Soon other teams ask for them. The
education office uses an AI assistant on their laptops to plan school visits, and wants it to check show times. A
partner, a city tourism app, wants its own assistant to know when the museum is open. Neither is built with Spring,
and neither should copy your Java code.

What they need is a **standard plug**: a way for any AI application to discover what tools a server offers and call
them, whatever language each side is written in. That standard exists, and the big AI companies have all adopted it:
the **Model Context Protocol**, MCP. In this chapter Atlas becomes an MCP **server**, and any MCP-aware assistant can
use the museum's facts.

The MCP documentation describes it with a picture everyone knows: a USB-C port for AI applications. One plug shape,
and any device works with any computer.

:::photo{src="/lesson-images/spring-ai/usb-c.webp" alt="A hand holding two USB-C plugs side by side, one black and one white" credit="Logant547" license="CC BY 4.0" source="https://commons.wikimedia.org/wiki/File:Two_USB-C_connectors_being_held.jpg"}
A USB-C plug: one shape for every device.
:::

:::mission
Turn Atlas into an MCP server that offers its museum tools to any MCP client.
:::
:::

:::step{type=history title="A protocol for tools"}
In chapter 7 you gave tools to **your own** model. Before MCP, every AI application did that in its own way, so a tool
written for one assistant had to be rewritten for the next.

:::before{title="Before MCP"}
Each assistant (ChatGPT plugins, IDE assistants, chat apps, agent frameworks) had its own format for describing tools
and its own way of calling them. Connecting M assistants to N tools meant M times N little integrations, each
maintained by someone, each slightly different.
:::

In **November 2024**, Anthropic published the **Model Context Protocol** as an open standard: a client (the AI
application) and a server (the one with the tools or data) talk JSON-RPC, a simple message format, over standard
input and output or over HTTP. In 2025 OpenAI, Google and Microsoft adopted it, and thousands of MCP servers appeared:
for files, databases, GitHub, calendars, payment systems.

:::solved
**Write a tool once, use it from any assistant.** M plus N, not M times N. The official Java SDK for MCP began in the
Spring AI team, which is why Spring AI's MCP support is among the most complete: a starter turns your `@Tool` methods
into an MCP server with a few lines of configuration.
:::

:::timeline
- **2024** Anthropic publishes the Model Context Protocol (November).
- **2025** OpenAI, Google and Microsoft adopt MCP; Spring AI 1.0 ships MCP starters; the Streamable HTTP transport arrives. In
  December, Anthropic gives the protocol to a new foundation under the Linux Foundation, so that no single company owns it.
- **2026** The revision of 28 July redesigns the protocol: no handshake and no session any more. Spring AI 2.1 (November)
  supports both the old and the new generation.
:::
:::

:::step{type=concept title="Servers, clients and three kinds of things"}
MCP has two roles:

| Role | Is | Example |
|---|---|---|
| **MCP server** | offers capabilities | Atlas, offering museum tools |
| **MCP client** | inside an AI application; discovers and uses them | the education office's assistant |

A server can offer three kinds of things:

1. **Tools**: functions the model can call (what you built in chapter 7).
2. **Resources**: data the application can read (a file, a document, a database row).
3. **Prompts**: ready-made prompt templates a user can pick.

Messages are **JSON-RPC**: small JSON objects with a `method` (like `tools/list` or `tools/call`), `params`, and an `id`
to match each answer to its question. They travel over one of two **transports**: standard input and output (the
client starts the server as a process on the same machine) or **Streamable HTTP** (the server is a web service at an
address like `/mcp`, which is what Atlas will be).

:::diagram{name="ai-mcp"}
The messages of an MCP session with Atlas, sent with curl, and what Atlas answered.
:::

**MCP has two generations**, and you will meet both:

| | Handshake generation (up to 2025-11-25) | Newest generation (2026-07-28) |
|---|---|---|
| Start | `initialize`, then a **session id** in every message | none: each request says which version it speaks |
| The server | remembers its sessions | remembers nothing, so any copy of the server can answer |
| In Spring AI | `STREAMABLE`, called "legacy" | `MODERN` |

The two cannot talk to each other, so a server has to speak what its clients speak. The assistants of our two partners begin
with the handshake. So Atlas does too, in both tasks of this chapter. Spring AI's documentation says that "legacy" does not mean
that it goes away: both are supported. At the end you will see the new one, and it is even simpler.

**Check yourself:** in MCP terms, which part decides **when** to call `openingHours`? (The model inside the client's AI
application. The server only describes and runs the tool.)
:::

:::step{type=example title="Worked example: the starter and its settings" file="10-mcp/pom.xml" line="41"}
`10-mcp/pom.xml` already has the starter for an MCP server on Spring MVC:

```xml
<dependency>
  <groupId>org.springframework.ai</groupId>
  <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
</dependency>
```

The server is configured with properties. This is the server of a weather station, as an example:

```properties
spring.ai.mcp.server.protocol=STATELESS
spring.ai.mcp.server.name=pune-weather
spring.ai.mcp.server.version=2.3.0
spring.ai.mcp.server.instructions=Rain, wind and temperature in Pune, measured every ten minutes.
```

`name` and `version` are shown to clients, and `instructions` is one sentence that tells them what the server is for. `protocol`
chooses how clients talk to it:

| Value | What starts |
|---|---|
| `STREAMABLE` | an MCP server over Streamable HTTP, with sessions, at `/mcp` |
| `STATELESS` | the same without sessions, at `/mcp` |
| `MODERN` | a server of the newest generation, at `/mcp` |
| no `protocol` line | the oldest kind (SSE) at `/sse`, deprecated since Spring AI 2.0 |

Then the tools. The starter offers every **`ToolCallbackProvider`** bean to MCP clients. `MethodToolCallbackProvider`
turns the `@Tool` methods of any object into such a provider:

```java
@Bean
ToolCallbackProvider weatherTools(WeatherService weather) {
    return MethodToolCallbackProvider.builder()
            .toolObjects(weather)
            .build();
}
```

The method gets the object with the tools as its parameter, because Spring passes its beans to a `@Bean` method. The same
`@Tool` annotations from chapter 7, the same descriptions: written once, now usable by Atlas's own model and by any MCP client.
:::

:::step{type=task task=mcp_server title="Your turn: switch on the MCP server" file="10-mcp/src/main/resources/application.properties" line="11"}
In `10-mcp/src/main/resources/application.properties`, switch the MCP server on:

- a server over **Streamable HTTP, with sessions**: choose the value from the table;
- its name is **`atlas-museum`**;
- one sentence in your own words tells clients what this server is for. (Add a version too, if you like.)

The usual slips are quiet ones. In both cases the app starts without any error, but `/mcp` answers 404:

- A misspelled value. We tried `STREAMING`: no MCP server at all.
- No `protocol` line: Spring AI starts the old SSE server at another address.

Start the app in Terminal 1 (stop the app of the chapter before with **Ctrl+C**, if it still runs):

```bash run
cd /workspace/10-mcp && mvn -q -o spring-boot:run
```

In Terminal 2, knock on the server's door. The command sends the first message of an MCP client and prints only the status code
of the answer:

```bash run
curl -sS -o /dev/null -w '%{http_code}\n' -X POST localhost:8080/mcp -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"curl","version":"1"}}}'
```

`200` means that an MCP server is there. With `404`, look at the two slips.

Press **Check**: a real MCP client connects to `/mcp` and reads the server's name and your sentence.
:::

:::step{type=task task=mcp_tools title="Your turn: offer the museum's tools" file="10-mcp/src/main/java/com/atlas/McpConfig.java" line="12"}
The server is there, but it offers nothing yet. In `McpConfig.java`, offer the `@Tool` methods of `MuseumTools` to every MCP
client. Write a method like the one of the weather station: it gets the `MuseumTools`, and it returns them as a
`ToolCallbackProvider`.

The usual slips:

- Forgetting `@Bean`. Then Spring never calls the method. We tried it, and the server answered the question for its tools with an
  empty list: `{"tools":[]}`. No error, again.
- Naming the method `museumTools`. A bean gets the name of its method, and the class `MuseumTools` is a bean with exactly this name
  already. Two beans cannot share a name, so the app does not start: "The bean 'museumTools' ... could not be registered." Any other
  name will do.

Restart the app: **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/10-mcp && mvn -q -o spring-boot:run
```

Press **Check**: the check's client lists your tools and calls two of them. In the next step you do the same by hand.
:::

:::step{type=try title="Speaking MCP by hand"}
MCP is plain HTTP and JSON, so curl can speak it. Work in Terminal 2, while the app runs in Terminal 1. First, the client
introduces itself with `initialize`. The second line keeps the session id from the answer's headers in a small file:

```bash run
curl -sS -D /tmp/h -X POST localhost:8080/mcp -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"curl","version":"1"}}}'; echo
grep -i '^mcp-session-id' /tmp/h | cut -d' ' -f2 | tr -d '\r' | tee /tmp/sid
```

Ours:

```text
{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-11-25","capabilities":{"completions":{},"logging":{},"prompts":{"listChanged":true},"resources":{"subscribe":false,"listChanged":true},"tools":{"listChanged":true}},"serverInfo":{"name":"atlas-museum","version":"1.0.0"},"instructions":"Facts about the Deccan Science Museum in Pune: dates, opening hours and planetarium shows."}}
d0544d65-de2e-46ad-9d7f-dc7166930a9f
```

The server answers with its capabilities, its name and your sentence, and with a **session id** in the header `Mcp-Session-Id`.
The client sends this id with every later message. (A client also sends a short `notifications/initialized` message next; the
server answers `202`.) Then it asks for the tools. This answer comes as a server-sent event, so `sed` keeps only the `data:` line:

```bash run
curl -sS -X POST localhost:8080/mcp -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" -H "Mcp-Session-Id: $(cat /tmp/sid)" -d '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' | sed -n 's/^data://p' | jq -c '.result.tools[] | {name, description}'
```

```text
{"name":"today","description":"Today's date, as YYYY-MM-DD, and its day of the week."}
{"name":"openingHours","description":"The museum's opening hours on one date. The museum is closed on Mondays."}
{"name":"planetariumShows","description":"The planetarium shows on one date, with their start times and free seats."}
{"name":"nextDay","description":"The date of the next given day of the week, counting today. Use it for 'this Saturday' or 'next Monday'."}
```

The four tools of chapter 7, with their descriptions. The order can differ. And now a call, exactly what an assistant's model
would ask for:

```bash run
curl -sS -X POST localhost:8080/mcp -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" -H "Mcp-Session-Id: $(cat /tmp/sid)" -d '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"planetariumShows","arguments":{"date":"2026-11-28"}}}' | sed -n 's/^data://p' | jq -c .result
```

```text
{"content":[{"type":"text","text":"[{\"time\":\"11:00\",\"title\":\"Journey to the Moon\",\"freeSeats\":4},{\"time\":\"14:00\",\"title\":\"The Life of Stars\",\"freeSeats\":0},{\"time\":\"16:00\",\"title\":\"Black Holes\",\"freeSeats\":11}]"}],"isError":false}
```

A Saturday's shows, from your Java code, through a standard that any assistant understands.

If you forget the session id, the server refuses with status 400 and `"message":"Session ID missing"`. (The full answer is very
long: this server also sends its Java stack trace along. That is one more reason to put a security layer in front of it, see
"Go deeper".)
:::

:::step{type=example title="The newest generation: one request is enough" file="10-mcp/src/main/resources/application.properties" line="11"}
Now the same call in the generation of 28 July 2026. We changed one word in `application.properties`, `STREAMABLE` to `MODERN`,
and restarted the app. The Java code stayed as it was. This is a complete conversation, one request and one answer (the list of
shows is shortened here):

```text
curl -sS -X POST localhost:8080/mcp \
  -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" \
  -H "MCP-Protocol-Version: 2026-07-28" -H "Mcp-Method: tools/call" -H "Mcp-Name: planetariumShows" \
  -d '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{
        "_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientCapabilities":{}},
        "name":"planetariumShows","arguments":{"date":"2026-11-28"}}}'

{"jsonrpc":"2.0","id":3,"result":{"content":[{"type":"text","text":"[{\"time\":\"11:00\", ... \"freeSeats\":11}]"}],"isError":false,"resultType":"complete","_meta":{"io.modelcontextprotocol/serverInfo":{"name":"atlas-museum","version":"1.0.0"}}}}
```

What is different?

- **No `initialize` and no session id.** The request says in `_meta` which version it speaks and what the client can do.
- **The method and the tool's name stand in the headers, too.** A program between client and server, such as a load balancer,
  can sort the requests without reading the JSON.
- **The server keeps nothing between two requests.** So ten copies of Atlas can share the work, and it does not matter which one
  answers.

And the two generations really do not understand each other: we sent the old `initialize` to this server, and it answered with
an error, `Missing required header: Mcp-Method`.

If you want to try it yourself, change the word back to `STREAMABLE` before you press Check.
:::

:::step{type=predict title="Guess first"}
:::question
The education office's assistant is written in Python and uses a different model. Can it use Atlas's MCP tools?
:::
- [ ] No: the tools are Java methods, so the client has to run on Java, too
- [ ] Only if its model comes from the same company as Atlas's model
- [x] Yes: any MCP client can list these tools and call them
:::explain
That is the whole point of a protocol: the server describes its tools in JSON and runs them; the client's model only
needs to know how to call tools, which almost all current models do.
:::
:::

:::step{type=concept title="The other side: Spring AI as an MCP client" file="10-mcp/src/main/java/com/atlas/CityGuide.java" line="36"}
Now change sides. The city tourism app from the beginning of this chapter has an assistant of its own, and it wants the museum's
facts. The real one is not written with Spring, and it does not have to be. Here `CityGuide.java` plays it, so that you can see a
client from the inside. It knows the museum only through MCP. (It runs in the same program as your server, which saves you a
terminal. It might as well run in another country.)

Two lines connect it. The second one sends the `initialize` that you sent by hand:

```java
McpSyncClient client = McpClient.sync(HttpClientStreamableHttpTransport.builder("http://localhost:8080").build()).build();
client.initialize();
```

Then the city guide's model gets the museum's tools, next to a tool of its own:

```java
chat.prompt()
        .user(q)
        .tools(new Buses(), new SyncMcpToolCallbackProvider(client))
        .call()
        .content();
```

`SyncMcpToolCallbackProvider` asks the server for its list, and makes a tool for the model out of every entry. `Buses` is an
ordinary class with one `@Tool` method, as in chapter 7. Your app still runs (with the protocol `STREAMABLE`), so ask something
that needs both sides:

```bash run
curl -sS -G localhost:8080/city/ask --data-urlencode "q=We want to see a show at the Deccan Science Museum on Saturday afternoon. What is on, and which bus goes there?"; echo
```

```text
This Saturday, December 26, the planetarium shows are *The Life of Stars* at 2 pm (no free seats) and *Black Holes* at 4 pm (11 free seats). Bus 5 from Pune Station goes to the Deccan Science Museum every 15 minutes; the ride takes 25 minutes.
```

The shows came from the museum's server, and the bus from the city guide itself. The model put them together, and it cannot even
tell the two kinds of tools apart. Nobody copied your Java code. If the museum offers a new tool tomorrow, the city guide has it
with its next question.

**In a project of your own**, the starter `spring-ai-starter-mcp-client` does the connecting. You only list the servers:

```properties
spring.ai.mcp.client.streamable-http.connections.museum.url=http://localhost:8080
```

It keeps the connections open, and gives you the `SyncMcpToolCallbackProvider` as a ready bean. (It is not in your lab machine.
The classes above came along with the starter of the server.)

**Whom do you connect to?** Remember chapter 8. The model believes the descriptions that the other server sends, and it calls its
tools. Whoever runs that server can change both overnight. So connect only to servers you trust, and let a person confirm the
tools that change something (`spring.ai.tools.confirmation.tools=...` works for MCP tools too).
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does `spring.ai.mcp.server.protocol=STREAMABLE` give you?
:::
- [x] An MCP server over HTTP, at the address `/mcp`
- [ ] The model's answers in small pieces, as in chapter 4
- [ ] A connection to the MCP servers of other companies
:::explain
It chooses how clients reach your tools: over Streamable HTTP, served by your Spring MVC app. In spite of its name it has nothing
to do with streaming the model's answers.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You add a new `@Tool` method to `MuseumTools`. What do MCP clients need to change to use it?
:::
- [ ] Their code: each client needs a line for the new tool
- [x] Nothing: they ask the server for its list of tools
- [ ] Their model: it has to be trained on the new tool first
:::explain
Clients find the tools with `tools/list`. Servers can even tell their clients that the list changed (the `listChanged`
capability that you saw in the answer to `initialize`).
:::
:::

:::step{type=deep-dive title="Go deeper: annotations, resources, security"}
**MCP annotations.** Spring AI also has MCP-specific annotations (`@McpTool`, `@McpResource`, `@McpPrompt`) for servers
that want MCP features beyond plain tools, such as progress notifications or asking the user for input mid-call.

**Resources and prompts.** Atlas could offer its exhibit cards as **resources** (a client reads them as documents) and a
"plan a school visit" **prompt** template. Clients show prompts to users as ready-made commands.

**Several copies of a server.** A server with sessions keeps them in its memory, so all messages of one client must reach the same
copy. `STATELESS` and `MODERN` servers keep no session, and scale behind a load balancer like any REST API.

**Security.** The endpoint `/mcp` asks nobody for a password: whoever can reach it can list the tools and call them. An MCP
server is an API that models call on someone's behalf, so protect it like one. Use HTTPS and OAuth2 for remote servers. (HTTPS
comes from the server, or from the proxy in front of it. OAuth2 for Spring AI comes from the community project MCP Security, on top
of Spring Security.) Give each client the fewest tools it needs, and remember that a tool's description is read by a model: never put instructions there that you would not want a
model to follow.
:::

:::step{type=recap}
You can now:

- explain what MCP is and why it exists: one protocol between AI applications and tools, M plus N instead of M times N;
- name the roles (server, client), the capabilities (tools, resources, prompts) and the transports (stdio, Streamable HTTP);
- turn a Spring Boot app into an MCP server with the starter, a few properties and a `ToolCallbackProvider` bean;
- speak MCP by hand with curl (`initialize`, `tools/list`, `tools/call`), and tell the two generations of the protocol apart;
- be the client yourself: connect to an MCP server, and give its tools to your model next to your own.

That ends Part 2. Next, Part 3: knowledge. Chapter 11 starts with embeddings, the idea behind teaching Atlas the museum's
own exhibits.

:::photo{src="/lesson-images/spring-ai/springai-10-notes.webp" alt="Sketchnote, MCP: one plug for tools (the Model Context Protocol): MCP lets any AI application find and call another program's tools. Atlas becomes an MCP server at /mcp. The flow: initialize, Session id, tools/list, tools/call, Real seats back. What we found: 4 tools, with the descriptions from chapter 7; a misspelled protocol: no error, but /mcp 404; no @Bean: the tool list is empty; no session id: the server refuses." ai="true"}
One page of notes for this chapter. It shows the generation with the handshake.
:::
:::
