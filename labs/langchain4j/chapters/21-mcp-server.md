:::step{type=story title="Setu's tools, for everyone"}
The fare and date tools from chapter 19 live inside Setu. Now other teams want them: the ticket office's new booking
app, a developer's coding assistant, the operations team's desktop AI app. Copying `RailTools` into each would be
chapter 20's problem again, from the other side.

So Sahyadri Rail will run its own **MCP server**: the same `RailTools` class, offered over MCP, so any MCP client can
start it and call `fare` and `nextDate`. In Java, with LangChain4j's community MCP server module, that is a dozen lines.

:::mission
Serve `RailTools` as a stdio MCP server, then connect to it from Java the way chapter 20 connected to the filesystem
server.
:::
:::

:::step{type=concept title="Your @Tool methods, served over MCP" file="21-mcp-server/src/main/java/com/setu/RailMcpServer.java" line="12-18"}
Two words first. Every program has a **standard input** (stdin), where it reads, and a **standard output** (stdout),
where `System.out.println` writes. A **stdio** server talks to its client through exactly these two streams: the
client writes requests into the server's stdin and reads answers from its stdout. The messages are **JSON-RPC**: one
JSON object per line, a request with an `id`, a `method` and `params`, and an answer with the same `id` and a
`result` or an `error`.

The module `langchain4j-community-mcp-server` turns `@Tool` methods into such a server. Here it is for another team, only to
read. The lost-property office has a class `LostProperty` with a `@Tool` method that says how long an item is kept:

```java
McpImplementation about = new McpImplementation();      // who this server is
about.setName("lost-property");
about.setVersion("2.1.0");
McpServer office = new McpServer(List.of(new LostProperty()), about);   // the objects whose @Tool methods it serves
StdioMcpServerTransport transport = new StdioMcpServerTransport(System.in, System.out, office);
transport.awaitClose();                                 // stay here until the client has gone
```

The **transport** connects the server with the two streams: it listens on stdin and answers on stdout.

The last line needs a word too. The transport reads its requests on a **background** thread. Such a thread does not keep a Java
program alive: when `main` ends, the program ends. `awaitClose()` holds `main` until the client closes the connection. That is
what a server like this should do: live as long as its client needs it, and no longer.

(LangChain4j's guide waits with `Thread.currentThread().join()`: a thread that waits for itself waits for ever. It works too,
but such a server does not notice that its client has gone. We closed the connection and looked: the server with `awaitClose()`
ended after 0.1 seconds, the one with `join()` was still running after 15.)

The tools stay what they are: the `@Tool` text becomes the description of the MCP tool, and the `@P` texts become the
descriptions of its parameters. One class then serves Setu's own AI Service **and** any outside client.

Two rules from LangChain4j's server guide matter:

1. **Nothing else may write to `System.out`.** Standard output **is** the protocol. The MCP specification says the
   server "MUST NOT write anything to its stdout that is not a valid MCP message", and the guide warns that the client
   will disconnect. Logs go to standard error (`System.err`), which the specification allows. This project's logger is
   silent (`slf4j-nop`).
2. **Parameter names come from the compiled code**, so compile with the option `-parameters` (Spring Boot's parent already
   does). Without it, this chapter's client sees the parameter of `fare` as `arg0`. A caller that sends
   `{"destination": "Ratnagiri"}` then gets this back: `Cannot invoke "String.trim()" because "destination" is null`.
:::

:::step{type=task task=mcp_server title="Your turn: the server" file="21-mcp-server/src/main/java/com/setu/RailMcpServer.java" line="12-18"}
`RailMcpServer.main` is empty, so the program ends at once. Turn it into a server that any MCP client can start:

| What | Its value |
|---|---|
| the server's name | `sahyadri-rail` |
| its version | `1.0.0` |
| the tools it serves | those of `RailTools`, the class from chapter 19 |
| where it reads and writes | the program's own standard input and output |
| how long it runs | at least as long as its client is connected |

A client that lists the tools must see `fare` and `nextDate`, and `fare` with Ratnagiri must answer 420.

The usual slip: leaving out the waiting at the end. `main` returns, the program ends, and the client waits half a minute for
an answer that never comes. Then it reports a timeout. You will meet that message in a moment.

Press **Check**.
:::

:::step{type=concept title="Connecting to your own server" file="21-mcp-server/src/main/java/com/setu/RailClient.java" line="16-21"}
A stdio server is just a program, so a client starts it with a command, as in chapter 20. A compiled Java program is started
with the program `java`, the **classpath** (the folders and jar files where Java finds the classes) and the class whose
`main` it should run. In a terminal, the lost-property server would start like this:

```text
java -cp /opt/office/classes:/opt/office/lib/tools.jar com.setu.office.LostPropertyServer
```

As a command for `StdioMcpTransport`, the same line is a list with four elements: `java`, `-cp`, the classpath, the class. The
classpath is **one** element, however many folders it names. (They are separated by `:`, on Windows by `;`.)

Other MCP clients take the same two things, a program and its arguments, from a configuration file. This one, `.mcp.json`,
is read by many of them:

```json
{"mcpServers": {"lost-property": {"command": "java", "args": ["-jar", "/opt/office/lost-property-server.jar"]}}}
```

(In production you would pack the server and its libraries into one runnable jar, as here. Then the command is `java -jar`
with one path.)
:::

:::step{type=task task=own_server_client title="Your turn: the client" file="21-mcp-server/src/main/java/com/setu/RailClient.java" line="16-21"}
`RailClient.connect(classpath)` returns `null`. Make it start **your** server and return a client that is connected to it, as
you did in chapter 20 for the filesystem server:

- the server is the class `com.setu.RailMcpServer`, and `classpath` says where its classes are;
- the client's key is `sahyadri-rail`;
- the client is returned open.

The usual slip: a typo in the class name, such as `com.setu.RailMcpServr`. Java cannot find the class, the server
process ends at once, and the client reports a timeout again. Be patient, that takes up to a minute: the client asks twice, and
waits up to 30 seconds each time.

Then run the whole chain: your client starts your server, and Setu uses it.

```bash run
cd /workspace/21-mcp-server && mvn -q compile exec:java
```

Press **Check**.
:::

:::step{type=try title="Your tools, over MCP"}
This is what your run printed (your words will differ in the last line):

```text
fare: The fare in rupees for one adult ticket from Pune to a station. Children under 5 travel free.
nextDate: The date (YYYY-MM-DD) of the next given day of the week, after today
fare(Ratnagiri) over MCP = 420

> How much do two adults pay from Pune to Lonavala?
Two adults pay ₹180 from Pune to Lonavala.
```

Read it from the top. Your client started your server and listed both tools, with the descriptions from your annotations. Then
it called
`fare("Ratnagiri")` directly over MCP, with no model involved: an MCP tool is just a method in another program. Last, Setu
got the server's tools through a `McpToolProvider` and priced two tickets to Lonavala. The model asked for the fare, and a
separate Java process answered: 90 rupees for one adult, so 180 for two.
:::

:::step{type=try title="Careful: a timeout that was not a timeout" file="21-mcp-server/src/main/java/com/setu/Setu.java" line="15-26"}
`Setu.java` has a method `classpath()` that looks too complicated. Java already keeps the classpath in a property, so why
not write `System.getProperty("java.class.path")`? With that line the program says nothing for about a minute, and then:

```text
[ERROR] Failed to execute goal org.codehaus.mojo:exec-maven-plugin:3.8.0:java (default-cli) on project setu: An exception occurred while executing the Java class. java.util.concurrent.TimeoutException. The server answered neither the 2026-07-28 protocol detection request nor the 2025-11-25 initialization that followed it. If the server does not tolerate being sent a method it does not know, skip detection by setting the protocol version explicitly, for example .protocolVersion("2025-11-25"). -> [Help 1]
```

The message suggests a problem with the protocol. The real cause is more basic: `mvn exec:java` runs your program **inside
Maven's own Java process**, and there the property holds Maven's classpath, not your project's. In this lab it is
`/opt/maven/boot/plexus-classworlds-2.12.2.jar`, Maven's own launcher. Start the server by hand with that classpath, and you
see the real problem in one second:

```bash run
java -cp /opt/maven/boot/plexus-classworlds-2.12.2.jar com.setu.RailMcpServer
```

```text
Error: Could not find or load main class com.setu.RailMcpServer
Caused by: java.lang.ClassNotFoundException: com.setu.RailMcpServer
```

The server started, did not find its class, and ended. The client only saw that no answer came. (`Setu.classpath()`
therefore takes the classpath from the class loader, the part of Java that really loaded your classes.)

The lesson for every stdio server: when a client times out, **run the server's command yourself** first. A server
that cannot start always looks like a server that does not answer. In this chapter three different mistakes all give the same
timeout message. We tried each of them:

| The mistake | The client gave up after |
|---|---|
| a wrong classpath | 63 seconds |
| a typo in the class name | 32 to 65 seconds, in four tries |
| no waiting at the end of `main` | 32 seconds |

Why so different, when the server is dead in every case? The client asks twice, in a new and in an older version of the protocol
(the message names both), and waits up to 30 seconds each time. When it sees the server's program end while the first question is
still open, it drops that question at once, and only the second one costs 30 seconds. A server that ends even faster is gone before
the first question is on its way, and then the client waits both times.
:::

:::step{type=concept title="What travels between them"}
These are the real messages of one run of `Setu.java`. The command `tee`, which copies a stream into a file as it passes, was
put on both of the server's streams. Each line is one JSON-RPC message, shortened here:

```text
client -> server  {"id":0,"method":"server/discover","params":{... "protocolVersion":"2026-07-28" ...}}
server -> client  {"id":0,"error":{"code":-32601,"message":"Method not found: server/discover"}}
client -> server  {"id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25", ...}}
server -> client  {"id":1,"result":{"protocolVersion":"2025-06-18","serverInfo":{"name":"sahyadri-rail","version":"1.0.0"}, ...}}
client -> server  {"method":"notifications/initialized"}
client -> server  {"id":3,"method":"tools/list"}
server -> client  {"id":3,"result":{"tools":[{"name":"fare", ...},{"name":"nextDate", ...}]}}
client -> server  {"id":4,"method":"tools/call","params":{"name":"fare","arguments":{"destination":"Ratnagiri"}}}
server -> client  {"id":4,"result":{"content":[{"text":"420","type":"text"}]}}
```

:::diagram{name="l4j-mcp-wire"}
The real messages of one run.
:::

Three things to notice:

- **The first request fails, on purpose.** The versions of MCP are dates. LangChain4j's client first asks in the newest one it
  knows, 2026-07-28. The filesystem server of chapter 20 understands that. Your server is made with the community module,
  which does not know this version yet, so it says "Method not found" (-32601 is JSON-RPC's code for that). The client then
  greets it in the older way, with `initialize`. The server answers with the version it speaks, 2025-06-18, and from there on
  they understand each other. That is also why the timeout message names two versions: the client had tried both ways.
- **Answers are matched by `id`**, not by order. The line without an `id` is a notification: it needs no answer.
- **The tool list carries your annotations.** The `@Tool` text became `description`, and the `@P` text became the
  description of the `destination` parameter. That is all an outside client knows about your tool.
:::

:::step{type=predict title="Guess first"}
:::question
Somebody adds `System.out.println("server started")` as the first line of `RailMcpServer.main`. `Setu.java` still works: LangChain4j's
client skips a line that is no message. May the line stay?
:::
- [ ] Yes: it works, and a line for the log is useful
- [x] No: another client may stop there. Log to `System.err`
- [ ] Yes, but only as the first line, before the server is made
:::explain
In the lab, the client listed both tools and got 420 for Ratnagiri; the stray line was dropped and shown nowhere. That is
luck, not a rule. The MCP specification forbids it, LangChain4j's own guide warns that the client will disconnect, and the next
version may do just that. With `System.out.print`, without a line end, it already goes wrong today: the text and the server's first
answer stand on one line, the client cannot read them, and it waited 30 seconds before it asked again.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does an MCP client need to use a stdio server?
:::
- [x] The command that starts the server
- [ ] The address and the port where the server listens
- [ ] The source code of the server's tools
:::explain
The client starts the command and speaks MCP over the program's standard streams. That is why one entry in `.mcp.json` is
enough to add a server to an app. An address is what a server with the HTTP transport needs.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why serve `RailTools` over MCP instead of copying the class into each app?
:::
- [ ] A call over MCP is faster than a call of a Java method in the same program
- [ ] A model can only use tools that come from an MCP server
- [x] There is one copy to maintain, and clients in any language can use it
:::explain
A new fare is changed in one place, and every client gets it, Java or not. The price is a second program that must run.
:::
:::

:::step{type=deep-dive title="Go deeper: servers for real"}
**HTTP servers.** A stdio server serves one client per process. A service that many clients share uses Streamable HTTP. The
community module offers that too, since version 1.24.0-beta34: `JdkHttpMcpServerTransport` puts the same `McpServer` behind a
URL, with the small HTTP server that is part of Java, and `McpHttpHandler` fits it into a web server you already run, such as
Spring Boot. It serves many clients at the same time, up to 64 requests at once unless you set another number: four calls of a
tool that needs two seconds, sent together, were all answered after 2.2 seconds. But it is **stateless**. Every request stands
alone, and the server cannot send messages on its own, for example that its list of tools has changed. For tools that is enough.
For more, LangChain4j's guide names five other Java projects: Helidon MCP, the official MCP Java SDK (Spring AI's MCP support is
built on it), Micronaut MCP, Quarkus MCP Server and Tachyon. They are not maintained by the LangChain4j team.

**Security.** A tool served over HTTP is an API on the network. By default, everyone who can reach it can call it. Ask clients
for a token (the module has `McpHttpAuthenticator` for that), limit how often they may call, and never offer a tool that
changes data without checks inside it.

**Versioning.** Clients read your tool descriptions at run time, so renaming a tool or a parameter breaks them. Treat
tool names like a public API.

**Testing.** Test the tools as plain Java (as chapter 19's check does with a fixed clock), and test the server once
end to end, as this chapter's check does.
:::

:::step{type=recap}
You can now:

- serve `@Tool` methods as a stdio MCP server with `McpServer` and `StdioMcpServerTransport`;
- connect to your own server with a `java` command, from Java or from any MCP client's configuration;
- read the JSON-RPC messages a client and a server exchange;
- keep standard output clean on a stdio server, and debug a server that will not start;
- explain when to choose stdio and when Streamable HTTP.

Next, chapter 22: knowledge. Embedding models and embedding stores, the database half of retrieval.

:::photo{src="/lesson-images/langchain4j/l4j-21-notes.webp" alt="Handwritten notes titled Your own MCP server: McpServer serves your @Tool methods over standard input and output, one JSON message per line; the client starts the server, then initialize, tools/list, tools/call fare, answer 420; a wrong classpath, a typo or no join all give the same timeout; run the server command yourself to see the real error; without -parameters the client sees arg0; logs go to stderr, never stdout" ai="true"}
One page of notes for this chapter. (Its server waits with `join()`, the way of LangChain4j's guide.)
:::
:::
