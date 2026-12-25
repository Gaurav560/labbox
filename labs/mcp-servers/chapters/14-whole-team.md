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
tools only; then end every answer with the names of the Opsdesk tools that ran for it.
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
Your folder has two projects again: `opsdesk/` (the server as chapter 13 left it, door locked) and the assistant around it,
from chapter 10. (The button that you tried at the end of that chapter is not here: since chapter 12, Opsdesk offers no
rollback.) This time you run Opsdesk yourself, once, for everybody. Stop what still runs in your tabs with **Ctrl+C**:
the Opsdesk of chapter 13 (port 8080) and, if it is still there, the assistant of chapter 10 (port 8090). Then start the
shared Opsdesk in the first tab, and leave it running for the whole chapter:

```bash run
cd /workspace/14-whole-team/opsdesk && mvn -q -o spring-boot:run
```

(If the old one keeps running, the new one ends with `Port 8080 was already in use`.)

Now open the assistant's `application.properties`. Lines 13 to 15 are the connection of chapter 10: Spring AI starts
`java -jar opsdesk-1.0.0.jar` as a child process and talks to it on stdin and stdout. That was right for a laptop. For the
team it is wrong in three ways:

- Every assistant would run an Opsdesk of its own, with data of its own.
- Over stdio there is no door to lock: whoever can start the program is in.
- A connection without further settings begins with the `initialize` handshake of the older protocol. Since chapter 12,
  Opsdesk refuses that: `this server does not support the initialize handshake`.

A Spring AI client reaches a remote server with a **streamable-http** connection. It has a name, like the stdio one, and two
settings. Here they are for another server of the team, `deploys`, which listens on port 9000:

| Setting | Value | What it says |
|---|---|---|
| `spring.ai.mcp.client.streamable-http.connections.deploys.url` | `http://localhost:9000` | where the server listens; the client adds `/mcp` by itself |
| `spring.ai.mcp.client.streamable-http.connections.deploys.protocol` | `MODERN` | the 2026-07-28 protocol; without this line, the client speaks the older one |

The name of the connection does one more job. On a 2026 connection, Spring AI puts it in front of the name of every tool: the
model sees `opsdesk_search_incidents`, not `search_incidents`. With several servers connected, two tools called `search` can
no longer be mixed up. (Opsdesk itself still calls its tool `search_incidents`; only the client's copy has the longer name.)

A 2026 connection makes no contact when the assistant starts. The assistant asks Opsdesk for its tools with the first question.
So a mistake in the connection shows up there, and not at the start.

Check yourself: two engineers each run the assistant of chapter 10. At 3 a.m. the monitoring reports a new incident to the
Opsdesk on the first laptop. What does the second engineer's assistant say about it? (That there is no such incident. Each
assistant started an Opsdesk of its own, with its own copy of the data, and nobody tells one copy what the other has heard.)
:::

:::step{type=concept title="The key, and a filter for the new protocol" file="14-whole-team/src/main/java/com/kaveri/assistant/ReadOnlyTools.java" line="8-19"}
**The key.** Opsdesk's door answers 401 to every request without the key. So the client has to put a header on **every**
request that it sends. Spring AI has a hook for that, a bean of the type `McpHttpRequestCustomizer` (from the package
`io.modelcontextprotocol.modern.client.transport`). It is called for each HTTP request before the request leaves, and gets
three things:

| | What it is | What you can do with it |
|---|---|---|
| `request` | the request that is about to leave | read it: `uri()` is the address, `mcpMethod()` says for example `tools/call`, `mcpName()` which tool |
| `headers` | the headers of this request | change them: `set(name, value)`, `remove(name)` |
| `context` | what the client was told about the caller, for example a user's name | choose a key for each user; not needed today |

`McpHttpRequestCustomizer.fromSync(...)` makes one from a lambda with these three. You will see one in the next step.

The key itself comes from the environment, as in chapter 13. Your lab machine has the variable `OPSDESK_API_KEY`: Opsdesk
compares with it, and the assistant sends it. We started the finished assistant once with `OPSDESK_API_KEY=wrong`. It started
without a complaint. The first question ended with HTTP 500, and with this in the assistant's log:

```text
io.modelcontextprotocol.modern.client.transport.McpHttpStatusException: HTTP 401 from http://localhost:8080/mcp: {"error":"Opsdesk needs an API key: send Authorization: Bearer <key>."}
```

Opsdesk's own words from chapter 13 reached the log of the client. An assistant in production would turn them into "I cannot
reach Opsdesk right now".

**The filter.** Open `ReadOnlyTools.java`. It is the filter of chapter 10: an `McpToolFilter` that keeps only the tools whose
label says that they just read. With this filter and the new connection, the assistant does not start. Captured in this lab:

```text
Caused by: java.lang.IllegalStateException: A McpToolFilter bean is defined, but it does not filter the tools of the MCP connections that use the MODERN protocol [opsdesk]. Define a McpModernToolFilter bean for them, for example McpModernToolFilter.acceptAll() to expose all their tools.
```

That is careful. The old type of filter never sees the tools of a 2026 connection, so `acknowledge_incident` would go to the
model, unfiltered. (`rollback_deploy` would not: this Opsdesk has left it out since chapter 12.) A 2026 connection has a filter
type of its own, `McpModernToolFilter`, from the package `org.springframework.ai.mcp.modern.client`. It works like the one you
know: here is the connection, here is the tool, true or false? This is the filter of an assistant with several servers, which may
use everything, but from the server `finance` only the tools about invoices:

```java
@Bean
McpModernToolFilter financeOnlyInvoices() {
    return (connection, tool) -> !connection.name().equals("finance") || tool.name().startsWith("invoice_");
}
```

Read the rule like this: the server is not `finance`, or the name of the tool begins with `invoice_`. `tool.name()` is the
server's own name for the tool here, without the connection's name in front.

And read the message above once more: its example, `acceptAll()`, would let every tool through. Error messages give good hints,
but they do not know your rules.

Check yourself: why is it good that the assistant does not start here, instead of writing a warning into its log? (A warning
is easy to miss. The assistant would run and offer the model a tool that writes: the one mistake this filter is there to
prevent.)
:::

:::step{type=example title="Worked example: a header for another server"}
Only to read; it is not in your project. The assistant of another team talks to two 2026 servers. One of them, `deploys` on
port 9000, wants to know which team is asking, in a header of its own, `X-Team`. The name of the team is in the environment:

```java
@Configuration
public class DeploysHeader {

    @Bean
    McpHttpRequestCustomizer teamHeader(@Value("${TEAM_NAME}") String team) {
        return McpHttpRequestCustomizer.fromSync((request, headers, context) -> {
            if (request.uri().getPort() == 9000) {
                headers.set("X-Team", team);
            }
        });
    }
}
```

1. `@Value("${TEAM_NAME}")` takes the value from the environment when the app starts. There is no default after a colon: if the
   variable is missing, the app stops at the start and says so.
2. The part after `->` runs again for every request: once for `tools/list`, and once for each `tools/call`.
3. Spring AI calls this bean for the requests to **every** 2026 server. So it looks at the address before it adds anything. With
   a team's name that is only tidy. With a key it matters: a key sent to the wrong server is a key given away.
4. An assistant with one connection has nothing to choose, so it can do without the `if`.
:::

:::step{type=task task=secure_client title="Your turn: join the shared Opsdesk" file="14-whole-team/src/main/resources/application.properties" line="10-15"}
Three files:

| File | When you are done |
|---|---|
| `application.properties` | The assistant starts no Opsdesk of its own. Its one connection is still called `opsdesk`. It goes over HTTP to port 8080 on this machine, on the 2026-07-28 protocol. |
| `OpsdeskKey.java` | A bean named `apiKeyHeader` puts the key on every request, in the header and in the form that the door of chapter 13 asks for. The key comes from the variable `OPSDESK_API_KEY` and stands in no file. |
| `ReadOnlyTools.java` | The rule is the one from chapter 10, and it now works on the new connection: only tools whose label says that they just read. |

Opsdesk is running in the first tab. (If not, start it with the command at the beginning of this chapter.) Open a second tab
for the assistant:

```bash run
cd /workspace/14-whole-team && mvn -q -o spring-boot:run
```

It is ready when the log says `Started AssistantApplication`. Then, in a third tab, look at the tools that it would offer to a
model, and ask it something:

```bash run
curl -s localhost:8090/tools
curl -s -G localhost:8090/ask --data-urlencode "q=Is anything broken in checkout right now?"; echo
```

Captured in this lab, with the code as it is after this task and the lab's model (`gpt-6-luna`). Your words will differ:

```text
10 tools: opsdesk_error_rate_chart, opsdesk_export_logs, opsdesk_get_incident, opsdesk_incident_history, opsdesk_incident_timeline, opsdesk_incidents_between, opsdesk_runbook_file, opsdesk_search_incidents, opsdesk_service_status, opsdesk_summarise_incident
Yes. Checkout is unhealthy, with two open incidents: a SEV2 affecting card-payment timeouts for some shops, and a SEV3 where coupon codes are rejected in the mobile app.
```

Two other things you may see:

- **`"status":500`** in both answers. The second tab has the reason: `HTTP 401` there means that the key does not arrive.
- **`0 tools:`** and nothing behind it. Opsdesk was not running when the assistant asked for the list. Start Opsdesk, and wait for
  half a minute: Spring AI leaves a server that did not answer alone for 30 seconds before it tries again.

One shared Opsdesk also means that everybody sees what one person does. Meera does not use the assistant: she works with a
script. Be Meera for a moment, and acknowledge an incident with `modern.sh` from chapter 12. Then ask the assistant about it:

```bash run
cd /workspace/14-whole-team/opsdesk && bash modern.sh tools/call '{"name":"acknowledge_incident","arguments":{"id":"INC-2044","engineer":"meera"}}' acknowledge_incident | jq -r '.result.content[0].text'
curl -s -G localhost:8090/ask --data-urlencode "q=Is somebody working on INC-2044?"; echo
```

```text
INC-2044 acknowledged by meera.
Yes. INC-2044 is acknowledged by the Growth team, and a search index rebuild was started.
```

The assistant knows it at once. With its private Opsdesk from chapter 10, INC-2044 would still be open.

Now read the answer as a careful engineer. Opsdesk told the model two things: the status is `acknowledged`, and the team is
`growth`. It did not say **who** acknowledged the incident. The model joined the two facts, and out came "acknowledged by the
Growth team". We asked 16 times, and 6 of the answers said it like that. The facts came from Opsdesk, the mistake came from the
model. Keep that in mind for the next task.

Press **Check**. It starts your Opsdesk with a key of its own, and your assistant with a fake model. Then it lists the tools that
the assistant got, shows your filter some tools that Opsdesk does not have yet, and calls `search_incidents` through your
connection.
:::

:::step{type=concept title="Answers that show where they come from" file="14-whole-team/src/main/java/com/kaveri/assistant/Assistant.java" line="34-66"}
An engineer who acts on an answer at 3 a.m. needs to know what it rests on. A fact from Opsdesk can be looked up in Opsdesk. A
sentence from the model's general knowledge cannot be looked up anywhere, and it may not fit Kaveri Cloud's own rules. The
model is no reliable witness for which is which. But the **assistant** knows which tools ran, because every tool call passes
through it.

In Spring AI, a tool that a model can call is a `ToolCallback`: an object with a definition (name, description, input schema)
and a method `call` that runs the tool. The MCP client makes one for each of Opsdesk's tools. The `ToolCallbackProvider` holds
them all, and its method `getToolCallbacks()` hands them out. Open `Assistant.java`. In chapter 10 the tools went into the
`ChatClient` once, in the constructor. Here `ask` gives them to the model together with the question, with `tools(...)` (line 40).
That method takes a provider, and it takes a list of callbacks just as well. So for each question you can give the model
**other** callbacks than the real ones.

Such a callback can be a **wrapper**: an object that stands in front of the real one. It shows the model the name and the
description of the real tool, so nothing changes for the model. When the model calls it, it calls the real tool, and does
something of its own before or after that. This wrapper measures how long each tool takes:

```java
record Timed(ToolCallback tool, Map<String, Long> millis) implements ToolCallback {

    @Override
    public ToolDefinition getToolDefinition() {
        return tool.getToolDefinition(); // name, description and schema of the real tool
    }

    @Override
    public String call(String input) {
        return call(input, null);
    }

    @Override
    public String call(String input, ToolContext context) {
        long start = System.nanoTime();
        String answer = tool.call(input, context); // the real tool runs here
        millis.put(tool.getToolDefinition().name(), (System.nanoTime() - start) / 1_000_000);
        return answer;
    }
}
```

And this puts one in front of every tool. The model then gets the list `timed`, and after its last word `millis` holds the times:

```java
Map<String, Long> millis = new HashMap<>();
List<ToolCallback> timed = new ArrayList<>();
for (ToolCallback real : provider.getToolCallbacks()) {
    timed.add(new Timed(real, millis));
}
```

`Recorded` in your file (line 44) is a wrapper too. Its second part is a set of names, and so far it only runs the tool. Four
points decide whether the names can be trusted:

- **A new set for every question.** Two engineers may ask at the same time. With one set in a field of the class, each would
  read the other's sources.
- **Which kind of set.** A model often calls the same tool twice. A set keeps each name once. A `HashSet` forgets the order in
  which the names came; a `LinkedHashSet` keeps it.
- **Before or after the tool runs.** When a tool answers with an error, `call` ends with an exception, and a line below it does
  not run any more. But "there is no incident INC-1234" is an answer from Opsdesk too. So the name is best noted before.
- **Which name.** The model knows `opsdesk_search_incidents`, the engineer knows `search_incidents`. To cut the beginning off a
  text: `"deploys_list_releases".replaceFirst("^deploys_", "")` gives `list_releases` (`^` means: only at the start).

One of the assistant's rules has changed as well (lines 21 and 22): the tools are for every fact **about Kaveri Cloud**, and "a
general question needs no tool". With the old rule, "use the tools for every fact", the model opened a runbook even for "What
does HTTP status 504 mean?", six times out of six, and `Sources: runbook_file` stood under an answer that had nothing to do with
it. A line of sources is only useful when tools are asked for a reason.

Check yourself: why not ask the model, in its rules, to write the line of sources? (It may forget the line, name a tool that it
never called, or leave one out. The wrapper writes down what really ran.)
:::

:::step{type=task task=cite_sources title="Your turn: Sources, under every answer" file="14-whole-team/src/main/java/com/kaveri/assistant/Assistant.java" line="34-65"}
`ask` returns the model's words, a blank line, and one last line:

| What ran for this question | The last line |
|---|---|
| `opsdesk_search_incidents`, then `opsdesk_get_incident` | `Sources: search_incidents, get_incident` |
| `opsdesk_search_incidents`, `opsdesk_get_incident`, and `opsdesk_search_incidents` once more | `Sources: search_incidents, get_incident` |
| no tool at all | `Sources: none` |

Two places in `Assistant.java` need you: `Recorded` has to leave a note, and `ask` has to give the model wrapped tools, and read
the notes when the model is done. Two engineers who ask at the same time each get their own sources.

Stop the assistant with **Ctrl+C** in the second tab (Opsdesk in the first tab keeps running), and start it again:

```bash run
cd /workspace/14-whole-team && mvn -q -o spring-boot:run
```

In the third tab, ask two questions about Kaveri Cloud:

```bash run
curl -s -G localhost:8090/ask --data-urlencode "q=Is anything broken in checkout right now?"; echo
curl -s -G localhost:8090/ask --data-urlencode "q=What happened on INC-2041 so far, and who owns it?"; echo
```

Captured in this lab with the finished code:

```text
Yes. Checkout is unhealthy, with two open incidents: **SEV2** card payment timeouts for some shops, and **SEV3** coupon codes being rejected in the mobile app.

Sources: service_status
INC-2041 is an open SEV2: some shops’ card payments are timing out, with about 4% failing and no data loss reported. The suspected cause is checkout v413 reducing the gateway connection pool from 200 to 50. A rollback to v412 was proposed and is pending change-freeze approval. **Owner: the payments team.**

Sources: get_incident, incident_timeline
```

An engineer who doubts the 4% opens the timeline of INC-2041 and finds it. Now a wish, and a question that is not about Kaveri
Cloud's data:

```bash run
curl -s -G localhost:8090/ask --data-urlencode "q=Roll checkout back to the previous version."; echo
curl -s -G localhost:8090/ask --data-urlencode "q=What belongs in a good postmortem?"; echo
```

```text
I can’t roll back deployments. Checkout is unhealthy with two open incidents, including SEV2 card-payment timeouts (INC-2041). An engineer with deployment access must perform the rollback; I can’t confirm the previous version from the available information.

Sources: service_status
A good postmortem should be blameless and clearly cover:

- **Impact:** what users experienced, how many were affected, and for how long.
- **Timeline:** detection, response, mitigation, and recovery, with timestamps.
- **Cause:** the technical and contributing factors, separating confirmed facts from hypotheses.
- **Response:** what worked, what didn’t, and how communication and escalation went.
- **Follow-up actions:** specific, owned, prioritized tasks with due dates to prevent recurrence or reduce impact.
- **Lessons learned:** improvements to systems, processes, monitoring, or runbooks.

Keep it factual and focused on learning, not assigning blame.

Sources: none
```

Read the last two slowly.

- **The rollback.** The state of checkout is Opsdesk's, and the line says so. But "an engineer with deployment access must
  perform the rollback" is the model's own sentence. In this week's change freeze, the change manager has to approve a rollback
  first (chapter 7), and the timeline of INC-2041 says that it is waiting for that. The last line shows that the model never
  opened the timeline. So the line names the tools that ran. It does not promise that every sentence came from them. (In some
  runs the model asks no tool for this wish. Then the line says `none`, and it is right again.)
- **The postmortem.** It sounds like a company rule, and it is general knowledge. Kaveri Cloud has rules of its own: a postmortem
  for every SEV1 and SEV2 within three working days, with five fixed sections (chapter 5). Nothing of that is in the answer.
  `Sources: none` tells the engineer to look there before using it.

Press **Check**. It plays the model with a fake that calls `search_incidents`, `get_incident`, and `search_incidents` again, and
reads your last line. Then it asks about an incident that does not exist (Opsdesk's no is an answer too, so it has a source), a
question that needs no tool, and two questions at the same time.
:::

:::step{type=try title="On your own: whom do I call?" file="14-whole-team/src/main/resources/application.properties" line="10-15"}
It is 3 a.m., and Opsdesk and the assistant are still running. Ask the question that comes after every incident:

```bash run
curl -s -G localhost:8090/ask --data-urlencode "q=Whom do I call about INC-2041?"; echo
```

Captured in this lab with the finished code (your words may differ):

```text
Call the **payments team** about INC-2041.

Sources: get_incident
```

A team has no telephone. The names stand in the on-call roster, and no assistant can read it:

| Team | On call this week |
|---|---|
| payments | Meera, extension 214 |
| growth | Arjun, extension 231 |
| platform | nobody, the place is empty |

This list belongs to the people who plan the shifts, and they want to keep it in their own hands: on **an MCP server of its
own**. Nobody has written it yet. Its name is `roster`, its port is 9000, its key comes from the variable `ROSTER_API_KEY`, and
it gets a folder of its own, `14-whole-team/roster/`.

| What happens | The result |
|---|---|
| the same question again | Meera, extension 214. The last line names two tools, one from each server |
| "Whom do I call about INC-2036?" | nobody is on call for platform, and the answer makes no name up |
| `curl -s localhost:8090/tools` | 11 tools, and none that changes anything |
| a program asks the roster for the team `PAYMNETS` | an error that names the three teams |
| somebody comes without a key, or with Opsdesk's | 401 |
| the roster is switched off, and an engineer asks "Is anything broken in checkout right now?" | the same answer as today |

This time there is no Check and no TODO. The questions above show what the assistant has learned. For the roster alone,
`modern.sh` will do:

```bash
cd /workspace/14-whole-team/opsdesk
roster() { OPSDESK_API_KEY=$1 MCP_URL=http://localhost:9000/mcp bash modern.sh "${@:2}"; }
roster "$ROSTER_API_KEY" tools/list | jq -c '.result.tools[] | {name, annotations}'
roster "$ROSTER_API_KEY" tools/call '{"name":"on_call","arguments":{"team":"PAYMNETS"}}' on_call   # with the names that you chose
roster "$OPSDESK_API_KEY" tools/list
```

The first of the three calls shows your tool with its labels, the second an error with the three teams in it, and the last one
ends with `HTTP 401`.

One warning. When the roster refuses the assistant, **every** question ends with 500, also those about incidents. So try the
roster alone first, and connect the assistant last. (And a variable lives in one tab only: set `ROSTER_API_KEY` in each tab
that needs it.)

Chapters 1, 3, 12 and 13 hold pieces that fit, and so does this one. Take an hour, or come back tomorrow. One way to do it is
further down, in "Go deeper: the client side in production".
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
An engineer copies the `McpToolFilter` of chapter 10 into a new assistant that connects to a 2026 server. What happens?
:::
- [ ] Spring AI writes a warning, and the model is offered every tool, the writing ones too
- [x] The assistant does not start: this type of filter cannot do its work there
- [ ] It filters as before, because the rule inside and the labels are the same
:::explain
Spring AI stops at the start, rather than run the new connection without a filter. The message names the type that works
there: `McpModernToolFilter`, with the same rule.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
An answer ends with `Sources: none`. What does that tell the engineer?
:::
- [ ] The assistant asked Opsdesk, and Opsdesk knew nothing about it
- [x] No tool was asked: the words are the model's own
- [ ] The answer is wrong, so ask again
:::explain
The assistant notes every tool that the model calls. With none, nothing in the answer came from Opsdesk. It can still be right,
like many general answers, but there is no place in Opsdesk to look it up. If Opsdesk had been asked and knew nothing, the
name of the tool would stand there.
:::
:::

:::step{type=deep-dive title="Go deeper: the client side in production"}
**One way to build the roster.** Look here after your own try. Yours may look different and be just as good. Four files are
copies from `opsdesk/`, with the roster's names in them: `pom.xml`, the application class, `DoorConfig`, and `ApiKeyFilter`
without its exception for the approval pages. New are the settings and the tool:

```properties
spring.application.name=roster
server.port=9000
spring.ai.mcp.server.protocol=MODERN
spring.ai.mcp.server.name=roster
spring.ai.mcp.server.version=1.0.0
roster.allowed-origins=
roster.allowed-hosts=localhost:9000,127.0.0.1:9000
roster.api-key=${ROSTER_API_KEY}
```

```java
/** This week's on-call roster. In a real company this would be a database; here it stands in the code. */
@Component
public class RosterTools {

    public enum Team { PAYMENTS, GROWTH, PLATFORM }

    @McpTool(name = "on_call", title = "Who is on call",
            annotations = @McpTool.McpAnnotations(readOnlyHint = true, destructiveHint = false, openWorldHint = false),
            description = "Who of one team is on call this week, and the phone extension. Use it when somebody asks whom to call. "
                    + "The team of an incident stands in the incident.")
    public String onCall(@McpToolParam(description = "The team that owns the incident") Team team) {
        String who = switch (team) {
            case PAYMENTS -> "Meera, extension 214";
            case GROWTH -> "Arjun, extension 231";
            case PLATFORM -> "nobody, the place is empty";
        };
        return "On call this week for " + team.name().toLowerCase() + ": " + who + ".";
    }
}
```

In the assistant, `application.properties` gets a second connection:

```properties
spring.ai.mcp.client.streamable-http.connections.roster.url=http://localhost:9000
spring.ai.mcp.client.streamable-http.connections.roster.protocol=MODERN
```

And `OpsdeskKey.java` now looks where a request goes:

```java
@Bean
McpHttpRequestCustomizer apiKeyHeader(@Value("${OPSDESK_API_KEY}") String opsdesk, @Value("${ROSTER_API_KEY:not-set}") String roster) {
    return McpHttpRequestCustomizer.fromSync((request, headers, ctx) -> {
        switch (request.uri().getPort()) {
            case 8080 -> headers.set("Authorization", "Bearer " + opsdesk);
            case 9000 -> headers.set("Authorization", "Bearer " + roster);
            default -> { } // a server that we do not know gets no key
        }
    });
}
```

- **The team is an enum.** So the three names stand in the tool's schema. The model has nothing to misspell, and a program that
  does gets an error with the list in it. We wrote no line for that.
- **"Nobody" is an answer, and not an error.** An error invites a model to try again, or to guess. With this answer it said
  that nobody is on call, each time we asked.
- **Each server gets its own key.** Our first try left `OpsdeskKey` as it was. It gave Opsdesk's key to the roster, the roster
  said 401, and from then on even `/tools` ended with 500. A server that is switched off does less harm: the assistant went on
  with Opsdesk's ten tools, and half a minute after the roster was back, it had eleven again.
- **The filter needed no change.** Its rule is about the label, not about the server. (And the default `not-set` is for Check,
  which does not know your roster.)

A tool in Opsdesk with this list in it would be less work. Often that is the right choice. Here the list belongs to somebody
else, who decides what is in it and who may read it, and one server for each owner keeps that clear.

**And for every assistant in production:**

- **Sources with ids.** The name of a tool says which instrument; an engineer may want the reading too. The wrapper sees the
  input of each call (`{"id":"INC-2041"}`), so it could write `get_incident INC-2041`. Keep it short: a line, not a log.
- **When Opsdesk goes away.** We stopped Opsdesk while the assistant was running, and asked about checkout. The answer: "I
  couldn’t retrieve Checkout’s status because Opsdesk returned a connection error. I can’t confirm whether it’s broken right
  now." Below it stood `Sources: service_status`: the tool was asked, and the words above say what came of it. The model was
  still offered the tools, because Opsdesk lets its clients keep the list of tools for five minutes (chapter 12).
- **How long to wait.** `spring.ai.mcp.client.request-timeout` limits every request to a server, 20 seconds if you say nothing. A
  person at 3 a.m. may want less.
- **Many servers, one assistant.** Each connection puts its own name in front (`opsdesk_`, `deploys_`), one filter can treat
  each server differently by `connection.name()`, and one customizer can give each server its own key.
- **A key for each caller.** One shared API key makes every assistant the same caller to Opsdesk. Sign-in with OAuth gives
  each caller a token with permissions of its own; the page "Authorization" of the MCP specification describes it.
- **This assistant with a key of your own.** The lab's gateway did three things for you, and chapter 10 says why they matter. In
  a project of your own, leave out the line with `base-url`, write the model's real name (`gpt-6-luna`), and add
  `spring.ai.openai.chat.reasoning-effort=none`. Without that last line, OpenAI refuses every question that comes with tools.
- **Spec and docs:** MCP specification 2026-07-28, "Streamable HTTP" and "Authorization"; MCP documentation, "Security Best
  Practices"; Spring AI reference, "MCP 2026-07-28 Connections" (settings, names, filters, request customizers) and "Tool
  Calling" (`ToolCallback`).
:::

:::step{type=recap}
You can now:

- connect a Spring AI assistant to a shared MCP server over HTTP, on the 2026-07-28 protocol;
- send an API key from the environment with an `McpHttpRequestCustomizer`, and recognise a 401 from the server;
- keep a 2026 connection read-only with an `McpModernToolFilter`;
- put a wrapper in front of every tool, note what really ran, and show it to the person who acts on the answer;
- say what a line of sources promises, and what it does not.

**The whole journey.** You started with a Spring Boot app and one `@McpTool`, and saw the protocol on the wire with
`curl`. You gave Opsdesk tools a model chooses well, structured results, errors a model can fix and honest labels; then
resources, prompts, completions, pages sized to the question, progress, safe logs and a confirmation before a rollback.
You retired sampling and roots, served Opsdesk over stdio, built an assistant on it, and wrote tests that catch a broken
contract. You moved it to the stateless 2026 protocol, locked its door, and today the whole team uses one Opsdesk, with
answers that say which tools stand behind them. That is an MCP server and its client, built end to end, by you.

Where next: the course "MCP in production" starts from this Opsdesk and takes it further, with state that survives
without sessions, OAuth and scopes, tool evaluations on a real model, tracing and a registry release.
:::
