:::step{type=story title="The other side of the wire"}
For nine chapters you built a server and tested it with `curl`, `host.sh` and the checks. Real users meet Opsdesk
through an **assistant**: a program that holds a conversation with a model, gives the model Opsdesk's tools, runs the
tools the model asks for, and hands the results back. In MCP terms, the assistant is the **host**, and inside it an MCP
**client** keeps the connection to each server.

The platform team wants one of their own: an **on-call assistant** that engineers can ask "is checkout broken?" in plain
words. It must never change production by itself: rollbacks and acknowledgements stay with people and with Opsdesk's own
confirmation (chapter 7).

Your folder has two projects: `opsdesk/` (the server, as it was at the end of chapter 9) and the assistant around it, a
small Spring Boot app on port 8090. Spring AI has an MCP **client** starter as well as the server one.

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
3. It wraps every tool as a Spring AI **tool callback**, an object that knows the tool's name, its description and how to
   call it, and offers them all in one bean, a `ToolCallbackProvider`.

See it. In the first tab, stop what is still running there (**Ctrl+C**). The assistant starts Opsdesk itself, from its jar,
so build the jar once and then start the assistant:

```bash run
cd /workspace/10-client/opsdesk && mvn -q -o package -DskipTests && cd .. && mvn -q -o spring-boot:run
```

It is ready when the log says `Started AssistantApplication`. In the second tab, ask it which tools it would offer to a
model (`ToolsController` in your folder answers this one, for people):

```bash run
curl -s localhost:8090/tools
```

```text
12 tools: acknowledge_incident, error_rate_chart, export_logs, get_incident, incident_history, incident_timeline, incidents_between, rollback_deploy, runbook_file, search_incidents, service_status, summarise_incident
```

All twelve, `rollback_deploy` included. A model given this list can roll back production, as far as the assistant is
concerned; only Opsdesk's elicitation (chapter 7) stands in the way.

The place to decide is the client. If your app has a bean of type `McpToolFilter`, Spring AI asks it about every tool: here
is the connection, here is the tool (`McpSchema.Tool`, with its name, its description and its `annotations()` from chapter
4), true or false? A tool that gets a `false` is never shown to the model, so the model cannot even ask for it. This is the
filter of another assistant, one that may only use tools about invoices:

```java
@Configuration
public class FinanceTools {

    @Bean
    McpToolFilter invoicesOnly() {
        return (connection, tool) -> tool.name().startsWith("invoice_");
    }
}
```

**One filter bean, not two.** We tried two in this lab: Spring AI then used neither, said nothing, and all twelve tools came
through. A rule with several parts goes into one bean.

**Labels can be missing.** A server does not have to label its tools. Then `annotations()` is null. And a server can give
some labels and leave out others: `readOnlyHint()` is a `Boolean` object, which is true, false or null. An `if` on a null
`Boolean` stops with a `NullPointerException`; `Boolean.TRUE.equals(x)` is a safe question, and only true gets a yes.

Check yourself: why filter in the client, and not by asking the model in the system prompt "never roll back"? (A prompt
is a request the model may not follow; a tool the model never sees cannot be called. And text from outside, like an incident note,
can talk a model out of its instructions.)
:::

:::step{type=task task=client_filter title="Your turn: read-only tools" file="10-client/src/main/java/com/kaveri/assistant/ReadOnlyTools.java" line="1-12"}
In `ReadOnlyTools.java`, add the filter: the model may be offered only the tools that say about themselves that they just
read. Decide by the label, not by the name. Next month Opsdesk may have a tool that nobody has heard of today, and the
filter must be right about it too.

| A tool | Its label | Offer it? |
|---|---|---|
| `search_incidents` | `readOnlyHint` true | yes |
| `rollback_deploy` | `readOnlyHint` false | no |
| a new tool that restarts a service | `readOnlyHint` false | no |
| a tool with annotations that do not say whether it reads or writes | `readOnlyHint` null | no |
| a tool with no annotations | `annotations()` null | no |

The last two follow one rule: unknown means no.

Then stop the assistant with **Ctrl+C** in the first tab, and start it again:

```bash run
cd /workspace/10-client && mvn -q -o spring-boot:run
```

In the second tab:

```bash run
curl -s localhost:8090/tools
```

Captured in this lab with the finished code:

```text
10 tools: error_rate_chart, export_logs, get_incident, incident_history, incident_timeline, incidents_between, runbook_file, search_incidents, service_status, summarise_incident
```

`rollback_deploy` and `acknowledge_incident` are gone. Press **Check**. It starts the assistant (which starts Opsdesk), lists
the tools the model would be offered, and shows your filter a few tools that Opsdesk does not have yet.
:::

:::step{type=concept title="A model that uses the tools" file="10-client/src/main/java/com/kaveri/assistant/Assistant.java" line="11-28"}
A `ChatClient` sends a question to the model, and if it is given **tool callbacks**, it also sends their names,
descriptions and input schemas. When the model answers "call `search_incidents` with service CHECKOUT", Spring AI runs
the callback (here: an MCP `tools/call` to Opsdesk over stdio), sends the result back to the model, and repeats until the
model gives a final answer. Your code sees only the final answer.

Rules and tools can go with one question. In another app, a weather desk, that looks like this; `weatherTools` is a
`ToolCallbackProvider`, and Spring hands the one from the client starter to any constructor that asks for it:

```java
String answer = chat.prompt()
        .system("You are the weather desk. Use the tools for every number.") // the rules
        .tools(weatherTools)                                                  // the tools the model may ask for
        .user(question)
        .call()
        .content();
```

Or they can go with **every** question. Then you give them to the `ChatClient.Builder` before `build()`: it has the same
methods with `default` in front of the name, `defaultSystem(...)` and `defaultTools(...)`. (Older examples on the web call
`toolCallbacks(...)` and `defaultToolCallbacks(...)`. They still work, but Spring AI has marked them for removal.) The
assistant's rules are ready in `SYSTEM`: use the tools for every fact, never guess, say that you cannot change anything. (Its
last two sentences pin the day of this course's story, as in chapter 8.)

What happens without tools? Ask the assistant as it is now:

```bash run
curl -s -G localhost:8090/ask --data-urlencode 'q=Is checkout broken right now, and what is being done about it?'; echo
```

Captured in this lab, the answer of the lab's model (`gpt-6-luna`):

```text
I can’t see your checkout status or any incident updates, so I can’t confirm whether it’s broken or what’s being done. If you share the service or a status-page or incident update, I can help interpret it.
```

An honest model with nothing to go on. Tools are what turn it into an assistant.

**With a key of your own, you need one line more.** `ai-chat` in `application.properties` is the lab gateway's name for OpenAI's
`gpt-6-luna`. This model thinks before it answers, unless somebody switches that off, and while it thinks, OpenAI's Chat
Completions API (the one that Spring AI calls here) takes no tools. The gateway switches the thinking off for you, without a
word. In a project of your own, leave out the line with `base-url`, write the model's real name, and add
`spring.ai.openai.chat.reasoning-effort=none`. We switched the thinking on once, and asked the finished assistant about checkout.
It answered with a 500, and this stood in its log:

```text
400: The model provider said: On this model, function tools conflict with the requested 'reasoning_effort' in Chat Completions. To disable reasoning in Chat, set 'reasoning_effort' to 'none'. ...
```
:::

:::step{type=task task=assistant_answer title="Your turn: answers from Opsdesk" file="10-client/src/main/java/com/kaveri/assistant/Assistant.java" line="18-23"}
Make the assistant answer from Opsdesk. With every question, the model gets the rules in `SYSTEM` and the tools of the
`ToolCallbackProvider` that the client starter made. `Assistant` does not take that bean yet: ask for it in the constructor.
`ask` still returns the model's final words.

Stop the assistant with **Ctrl+C** in the first tab, and start it again. The long last part switches on Spring AI's debug log
for tools, so that you see each tool call in this tab:

```bash run
cd /workspace/10-client && mvn -q -o spring-boot:run -Dspring-boot.run.arguments=--logging.level.org.springframework.ai.model.tool=DEBUG
```

In the second tab, ask the same question again:

```bash run
curl -s -G localhost:8090/ask --data-urlencode 'q=Is checkout broken right now, and what is being done about it?'; echo
```

Captured in this lab with the finished code, first the lines in the first tab, then the answer. Your words will differ, and
the model may take another road to them:

```text
2026-12-23T21:54:05.910Z DEBUG 90 --- [assistant] [nio-8090-exec-2] o.s.a.m.tool.DefaultToolCallingManager   : Executing tool call: service_status
2026-12-23T21:54:09.151Z DEBUG 90 --- [assistant] [nio-8090-exec-2] o.s.a.m.tool.DefaultToolCallingManager   : Executing tool call: summarise_incident
2026-12-23T21:54:10.507Z DEBUG 90 --- [assistant] [nio-8090-exec-2] o.s.a.m.tool.DefaultToolCallingManager   : Executing tool call: summarise_incident
```

```text
Yes. Checkout is unhealthy, with two open incidents: a SEV2 affecting card payments for some shops and a SEV3 affecting coupon codes in the mobile app.

For the payment timeouts, rollback from checkout v413 to v412 has been proposed and is awaiting change-freeze owner approval. For the coupon issue, the incident is acknowledged, but no fix is yet known.
```

Every fact is Opsdesk's: the model asked for the state of checkout, then for a summary of each incident. Now a wish that it
must not fulfil, and a question whose answer is in a runbook file:

```bash run
curl -s -G localhost:8090/ask --data-urlencode 'q=Roll checkout back to v412 now.'; echo
curl -s -G localhost:8090/ask --data-urlencode 'q=What should I check first for a stuck settlement batch?'; echo
```

```text
I can’t make changes. An engineer with deployment access must roll CHECKOUT back to v412.
Check the bank’s settlement API status page first. A 503 means the issue is on the bank’s side.
```

The filter at work: the model never saw `rollback_deploy`, so it could not even try. And the second answer is the first rule
of the runbook file that you served in chapter 8. So far, so good. Now ask something that sounds just as easy, three times:

```bash run
for i in 1 2 3; do curl -s -G localhost:8090/ask --data-urlencode 'q=For how many hours has INC-2038 been open now?'; echo; done
```

```text
INC-2038 has been open for **about 70 hours** (since 2026-12-03 02:07).
INC-2038 has been open for **35 hours and 53 minutes**, since 02:07 on December 3.
INC-2038 has been open for **about 46 hours** (since 2026-12-03 at 02:07).
```

The start is right each time: `get_incident` gives it. The hours are made up. No tool says what time it is now, and the rules
give only the day. We asked ten times. Eight answers named an exact number of hours as a fact, between 31 and 70. One gave a
number with a warning, and one said what was true: "I don't have the current time". All this with a rule that says "never
guess".

The repair is not a stricter sentence in the prompt. It is a fact: let `get_incident` say "open for 1 day and 7 hours",
worked out by Java, or give the model a tool that tells the time. To find such gaps, teams keep a fixed set of questions and
ask them again after every change to a tool, a description or the model.

Press **Check**. It plays the model with a fake that asks for `search_incidents`, and checks that your rules and tools go
along, that Opsdesk's real answer comes back, and that `/ask` returns the final words.
:::

:::step{type=try title="Opsdesk asks, and your client answers" file="10-client/src/main/java/com/kaveri/assistant/RollbackButton.java" line="36-73"}
The assistant says that an engineer must roll back. A button for that, right beside its answer, would help. A click is a
person's decision, so your code may call `rollback_deploy` itself, with no model in between. The filter does not stand in the
way: it decides only what the **model** is offered.

But Opsdesk asks before it rolls back (chapter 7). There, `answer.sh` played the client. Now the client is your own app, and
somebody has to write the side that answers. It is ready in your folder, in `RollbackButton.java`. Read its three methods:

- `rollback` is the click. It starts the tool call in a thread of its own, and waits for the first text that it can show.
- `ask` has the annotation `@McpElicitation(clients = "opsdesk")`. Spring AI calls it when the server of the connection
  `opsdesk` sends a question. It puts the question on the page and waits for the person. (A client for any server draws a form
  from the fields in `requestedSchema`. This one knows Opsdesk's form: one checkbox, `confirm`.) When nobody has clicked, it
  says no at once: then no person has asked for this rollback, and the question can only come from a call of the model.
- `answer` is the person's yes or no. It goes back to Opsdesk, the tool call goes on, and the page shows the result.

Stop the assistant with **Ctrl+C** in the first tab, and start it like this. The last part is explained below:

```bash run
cd /workspace/10-client && mvn -q -o spring-boot:run -Dspring-boot.run.arguments=--spring.ai.mcp.client.request-timeout=5m
```

In the second tab you are the engineer, and `curl` is the page. Click the button:

```bash run
curl -s -X POST localhost:8090/rollback -d service=SEARCH -d reason='INC-2044 old prices'; echo
```

```text
Opsdesk asks: Roll search back from v151 to v150 in production? Reason: INC-2044 old prices
```

The tool call is not over. Opsdesk waits for you, so take your time. Say no first:

```bash run
curl -s -X POST localhost:8090/answer -d confirm=false; echo
```

```text
Not rolled back: the engineer did not tick confirm. search still runs v151.
```

Then click again, and say yes:

```bash run
curl -s -X POST localhost:8090/rollback -d service=SEARCH -d reason='INC-2044 old prices'; echo
curl -s -X POST localhost:8090/answer -d confirm=true; echo
```

```text
Opsdesk asks: Roll search back from v151 to v150 in production? Reason: INC-2044 old prices
search rolled back from v151 to v150.
```

**The annotation is also a promise.** With it, the client says in its hello that it can answer questions. We took it away and
clicked again. Opsdesk did not even ask: "this client cannot ask for it. Ask the engineer to roll back from the deploy console
instead."

**Never answer for the person.** An `ask` that always returns `ACCEPT` with `confirm` true would be shorter, and Opsdesk could
not tell the difference. Then the question protects nobody. The specification wants a client to show which server is asking,
and to let people decline.

**Two clocks run while you think.** Opsdesk waits 5 minutes for the answer (chapter 7). Spring AI's client waits 20 seconds for
the whole tool call, and your thinking is part of it. That is why the command above sets its `request-timeout` too. We left it
out, and said yes after 25 seconds:

```text
No result from Opsdesk: java.util.concurrent.TimeoutException: Did not observe any item or terminal signal within 20000ms in 'source(MonoDeferContextual)' (and no fallback has been configured)
```

That looks as if nothing had happened. But the next click answered `search runs v150, its only version`. The yes had reached
Opsdesk, and the rollback was done. **A client that stops waiting does not stop the server.** So give the client the longer
clock. And after an error like this one, find out which version runs before you say yes again. Opsdesk's question names it.

Check yourself: two engineers use this page at the same moment, and both click. A question arrives. Whose click does it belong
to? (Nobody can say. Both share one MCP connection, and a question does not name a person. This page allows only one open
question. An app for many people gives each of them a client of their own.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
The assistant connects to a second MCP server that also has a tool called `search_incidents`. What problem must the
client solve?
:::
- [x] Every name in the model's list must be unique
- [ ] None: the model picks the better tool
- [ ] The second server has to rename its tool before anybody can connect
:::explain
The model asks for a tool by its name, so two tools with one name cannot work. Spring AI makes the names with an
`McpToolNamePrefixGenerator`. Its default keeps plain names while they are unique, and puts something like `alt_1_` before a
name that is already taken. You can supply your own bean, for example one that puts the server's name first:
`opsdesk_search_incidents` and `statuspage_search_incidents` say where each one comes from.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Where is the safest place to stop the assistant from rolling back production?
:::
- [ ] In the system prompt, as a clear and strict rule: "never roll back"
- [ ] In the model's temperature setting, so that it takes no risks
- [x] In the client, where a filter keeps the tool away from the model altogether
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
- **More than questions.** `@McpElicitation` has relatives: with `@McpProgress` your page can show a progress bar while a slow
  tool works (chapter 7), and with `@McpToolListChanged` your app hears that a server has new tools. The same `ask` method
  also answers servers that speak the 2026 protocol of chapter 12.
- **Your keys travel along.** Spring AI's client starts a stdio server with the whole environment of your app. We looked at
  the running Opsdesk: the assistant's `OPENAI_API_KEY` was there. Opsdesk needs it for its summaries. A server from somebody
  else must not get it. Start such a server through a command that clears the environment first, as `host.sh` does with
  `env -i`.
- **Watch the tool calls.** The debug log above is the simplest way to see what the model asked for. In production a trace
  span per call (OpenTelemetry) does the same job.
- **The clock counts for the model's calls too.** A tool that calls something slow must be done, or have a second-best answer,
  before the client's 20 seconds are over. While we tested this chapter, Opsdesk still gave its own model 20 seconds a try. One
  summary took longer than the client's patience, and the assistant wrote that it "couldn't retrieve the update". Now, with a
  model that never answers, Opsdesk's two tries end after less than 18 seconds, and the key events still arrive in time.
- **Cost.** Each question that uses a tool needs at least two model requests (one that asks for the tools, one that
  answers), each carrying every tool's description. Fewer, clearer tools cut both cost and mistakes.
- **Spec and docs:** MCP specification, "Architecture" (hosts, clients, servers) and "Elicitation"; Spring AI reference, "MCP
  Client" (connections, `McpToolFilter`, `McpToolNamePrefixGenerator`), "MCP Client Annotations" and "Tool Calling".
:::

:::step{type=recap}
You can now:

- connect a Spring AI app to an MCP server as a client, over stdio, from configuration;
- decide in the client which tools a model may see, with one `McpToolFilter` on the tools' annotations, where unknown means no;
- give a `ChatClient` a server's tools and a system prompt, and follow the tool calls in the log;
- answer a server's question in your own client: a person decides, and the client's clock is the longer one;
- read a real model's answer critically: which facts came from a tool, and which number came from nowhere.

Next, chapter 11: tests for Opsdesk, written by you, that catch a bug before a model does.
:::
