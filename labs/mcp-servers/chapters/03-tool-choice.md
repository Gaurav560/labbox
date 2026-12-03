:::step{type=story title="The model only sees the label"}
Picture an engineer's assistant on a busy morning. It is connected to Opsdesk, to GitHub and to a database server:
perhaps forty tools in all. The engineer types "is anything wrong with payments?". The model now reads forty names,
forty descriptions and forty input schemas, and picks one tool and its arguments. It never sees a line of your Java.

So what Opsdesk **advertises** is all that matters. A tool called `getData` described as "Gets data." will be ignored
when it is needed and called when it is not. A `service` parameter that is just "a string" invites the model to send
`payments`, `Payments` or `the payments service`, while Opsdesk only knows `payments-api`.

Anthropic's engineers, who build both models and tools, gave this advice in 2025: describe a tool the way you would
describe it to a new hire on your team, and make the context you carry in your head explicit. This chapter does that for
Opsdesk.

:::mission
Give `search_incidents` described parameters with closed lists and an optional severity filter; then turn a vague
hackathon tool, `getData`, into `get_incident`, with a title and a description a model can act on.
:::
:::

:::step{type=concept title="What a client sees" file="03-tool-choice/src/main/java/com/opsdesk/IncidentTools.java" line="18-36"}
Here is Opsdesk's tool list as it stands, exactly as a client receives it from `tools/list` (captured in this lab,
one tool per line):

```text
{"name":"getData","title":"getData","description":"Gets data.","properties":{"x":{"type":"string"}},"required":["x"]}
{"name":"search_incidents","title":"search_incidents","description":"Open incidents of one Kaveri Cloud service, worst first.","properties":{"service":{"type":"string"}},"required":["service"]}
```

Read it as a model would. `getData` takes an `x`, which could be anything, and "gets data", which could mean anything.
`search_incidents` needs a `service`, but which values exist? Nothing says. Both tools show their code name as their
`title`, because no title was set.

A tool has four things a client reads, and each has a job:

| Part | Read by | Job |
|---|---|---|
| `name` | the model | a short, stable identifier in lowercase with underscores; this is what the model writes to call it |
| `title` | people | a friendly name the host shows in its interface ("Search incidents") |
| `description` | the model | what the tool returns, when to use it, and when not to |
| `inputSchema` | the model and the server | every argument: its type, a description, and, where possible, the exact allowed values |

Open `IncidentTools.java`. `@McpTool` takes the `name`, `title` and `description`. `@McpToolParam`, on each parameter,
takes a `description` and `required`. And the parameter's Java **type** decides its schema: a `String` becomes
`{"type": "string"}`, but a Java **enum** becomes `{"type": "string", "enum": [...]}`, a closed list the model must
choose from.

Check yourself: the model must look up incident INC-2041. Which tool in the list above would it call, and with which
argument name? (Most likely `getData` with `x`, but only by guessing; nothing in the list says so.)
:::

:::step{type=concept title="Closed lists, and Spring AI checks them for you" file="03-tool-choice/src/main/java/com/opsdesk/Service.java" line="1-24"}
Open `Service.java`. It is an enum of the five services, each with its id in Opsdesk's data: `PAYMENTS_API("payments-api")`.
`Severity.java` lists `SEV1` to `SEV4`, with a small helper: `atLeast(other)` says whether a severity is at least as bad
as another (SEV1 is the worst).

When a parameter is an enum, the schema's `enum` lists its constant names (`PAYMENTS_API`), and the model must send one
of them. Something useful happens next, which we found while building this course: Spring AI **checks every call's
arguments against the schema** before it runs your method. Send a value that is not in the list, and the client gets a
tool error back, not an exception and not a wrong answer. Captured in this lab, after your change:

```text
Tool (search_incidents) input validation failed: Validation failed: JSON schema validation errors: [/service: does not have a value in the enumeration ["CHECKOUT", "PAYMENTS_API", "NOTIFICATIONS", "SEARCH", "STOREFRONT"]]
```

That message goes to the model, which can read the allowed values and try again with `PAYMENTS_API`. Chapter 5 is about
writing errors like this on purpose.

One detail to know: the schema uses the enum's **constant names**. Spring AI ignores Jackson's `@JsonProperty` when it
builds the schema, but uses it when it converts the argument, so the two can disagree. Keep enum values as plain
constant names, and map them to your own ids in code, as `Service.id()` does.

A parameter a caller may leave out needs `required = false`; it then arrives as `null` in Java.
:::

:::step{type=example title="Worked example: an enum parameter, from code to call"}
Only to read; it is not in your project. A tool that says who is on call for a team:

```java
@Component
public class OnCallTools {

    public enum Team { PAYMENTS, GROWTH, PLATFORM }

    @McpTool(name = "on_call", title = "Who is on call", description = "The engineer on call for one team tonight.")
    public String onCall(@McpToolParam(description = "The team") Team team) {
        return switch (team) {
            case PAYMENTS -> "Payments: on call until 08:00.";
            case GROWTH -> "Growth: on call until 08:00.";
            case PLATFORM -> "Platform: on call until 08:00.";
        };
    }
}
```

We added it to a copy of Opsdesk. Captured in this lab: what a client sees, then a good call and an invented team:

```text
{"name":"on_call","title":"Who is on call","description":"The engineer on call for one team tonight.","properties":{"team":{"type":"string","enum":["PAYMENTS","GROWTH","PLATFORM"],"description":"The team"}},"required":["team"]}
Growth: on call until 08:00.
Tool (on_call) input validation failed: Validation failed: JSON schema validation errors: [/team: does not have a value in the enumeration ["PAYMENTS", "GROWTH", "PLATFORM"]]
```

1. The enum became `"enum": ["PAYMENTS", "GROWTH", "PLATFORM"]`: the model can see every allowed value.
2. The parameter's description and the tool's title are in the schema, exactly as written.
3. "marketing" never reached the method; Spring AI refused it against the schema.
:::

:::step{type=task task=tool_params title="Your turn: parameters a model fills in correctly" file="03-tool-choice/src/main/java/com/opsdesk/IncidentTools.java" line="18-27"}
Change `searchIncidents`:

1. Take `Service service` instead of `String service`, with `@McpToolParam(description = "...")`, and look the incidents up
   with `store.open(service.id())`.
2. Add a second parameter, `Severity minSeverity`, with `@McpToolParam(description = "...", required = false)`: when it is
   given, keep only incidents whose severity is at least that bad (`Severity.valueOf(i.severity()).atLeast(minSeverity)`).
   Say in the description that SEV1 is the worst.
3. Improve the tool's description: when should a model use it, and what does it leave out?

Restart Opsdesk, and in a second terminal (the values are now the enum's names):

```bash run
cd /workspace/03-tool-choice && bash wire.sh search_incidents '{"service":"CHECKOUT","minSeverity":"SEV2"}'; bash wire.sh search_incidents '{"service":"payments"}'
```

Captured in this lab with the finished code:

```text
INC-2041 SEV2 open: Card payments time out for some shops (team payments, since 2026-12-03T09:12)
Tool (search_incidents) input validation failed: Validation failed: JSON schema validation errors: [/service: does not have a value in the enumeration ["CHECKOUT", "PAYMENTS_API", "NOTIFICATIONS", "SEARCH", "STOREFRONT"]]
```

INC-2043, a SEV3, is left out; "payments" is refused with the list of real values. Press **Check**. It reads your schema as
a client does, then calls the tool with and without the filter.
:::

:::step{type=concept title="Names for models, titles for people"}
Now the hackathon tool. Three rules for names and descriptions, all from the MCP specification and from what model makers
publish about tool use:

- **Names** are identifiers: lowercase words joined by underscores, a verb and a noun (`get_incident`,
  `search_incidents`), short, with no spaces, and unique within the server. They should never change once
  published, because clients and saved conversations refer to them.
- **Titles** are for people. The host shows "Incident details" in its interface, not `get_incident`.
- **Descriptions** say what the tool returns, what to pass (with an example of the format: "like INC-2041") and when to
  use it, especially compared with the server's other tools: "Use it after `search_incidents`, or when the user names an
  incident."

A parameter's name is part of the schema too: `x` tells the model nothing, `id` with "The incident id, like INC-2041"
tells it everything. In Spring AI the schema's parameter name is the Java parameter's name.

Check yourself: a second server the assistant uses also has a tool named `search`. Why are `search_incidents` and
`get_incident` safer names than `search` and `get`? (They say what they act on, so the model is less likely to confuse
Opsdesk's tools with another server's; chapter 16 shows how clients add prefixes too.)
:::

:::photo{src="/lesson-images/mcp-servers/shadow-board.webp" alt="A white board on an engine room wall with wrenches, sockets and screwdrivers hanging over their own red painted outlines" credit="Max Schiraldi" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Shadowboard-mmschiraldi.jpg"}
A shadow board in the engine room of an icebreaker. Every tool has its outline and its place, so the right one is found at a glance. Names, titles and descriptions do that for a model choosing among forty tools.
:::

:::step{type=task task=tool_names title="Your turn: fix the vague tool" file="03-tool-choice/src/main/java/com/opsdesk/IncidentTools.java" line="29-34"}
Turn `getData` into a tool a model can use:

1. Name it `get_incident`, with the title "Incident details" (or similar).
2. Rename its parameter from `x` to `id`, with `@McpToolParam(description = "The incident id, like INC-2041")`.
3. Write a description that says what it returns, shows the id format ("like INC-2041"), and says when to use it.
4. For an id that does not exist, return a sentence that names the id ("No incident INC-9999."), not "not found".
5. Give `search_incidents` a title too ("Search incidents").

Restart Opsdesk, then list the tools with `curl` (the same `tools/list` as chapter 1) or call the new one:

```bash run
cd /workspace/03-tool-choice && bash wire.sh get_incident '{"id":"INC-2030"}'
```

Captured in this lab with the finished code:

```text
INC-2030 (notifications, SEV3, resolved)
Order SMS delayed by up to 20 minutes
Team: platform. Opened: 2026-12-01T18:22.
```

And the tool as a client now sees it:

```text
{"name":"get_incident","title":"Incident details","description":"Everything about one incident, open or resolved, by its id (like INC-2041): service, severity, status, title, team and when it was opened. Use it after search_incidents, or when the user names an incident.","properties":{"id":{"type":"string","description":"The incident id, like INC-2041"}},"required":["id"]}
```

Press **Check**. It reads every tool's name, title and description, and calls `get_incident` for a resolved incident and
for one that does not exist.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why is `Service service` better than `String service` for `search_incidents`?
:::
- [ ] Enums are faster in Java
- [x] The schema lists the five allowed values, so the model chooses one instead of guessing, and a wrong value is refused
- [ ] Strings cannot be described
:::explain
A closed list in the schema tells the model exactly what exists. Spring AI then checks the argument against the list
and returns a readable tool error for anything else.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Kaveri Cloud renames `get_incident` to `fetch_incident` in version 1.1 "because it reads better". What breaks?
:::
- [ ] Nothing; models read descriptions
- [x] Clients, saved prompts and other teams' code that call `get_incident` by name
- [ ] Only the title
:::explain
A tool's name is its public identifier, like a URL. Change titles and descriptions freely; keep names stable, and when
one must change, keep the old one working for a while (chapter 28 does this properly).
:::
:::

:::step{type=deep-dive title="Go deeper: tool design that scales"}
- **Fewer, task-shaped tools.** Servers that wrap every endpoint of an API one to one confuse models. GitHub's MCP
  server groups its many tools into toolsets that a client switches on as needed; Anthropic's 2025 guidance is to build
  tools around the tasks people do ("find the incidents for a service"), not around tables.
- **Examples in descriptions.** A short example of the expected value ("like INC-2041") often helps a model more than a
  paragraph of rules.
- **Name rules in the spec.** The 2025-11-25 specification gives guidance for tool names: short, without spaces, using
  letters, digits and a few separators such as underscore, and unique within a server.
- **Annotations come later.** Every tool also carries hints about its behaviour (read-only, destructive); right now
  Spring AI fills them with careful but wrong defaults. Chapter 6 makes them honest.
- **Spec and docs:** MCP specification 2025-11-25, "Server Features: Tools"; Spring AI reference, "MCP Annotations";
  Anthropic engineering, "Writing effective tools for agents" (2025).
:::

:::step{type=recap}
You can now:

- read a tool list as a model reads it, and spot what it cannot tell;
- describe parameters with `@McpToolParam`, mark optional ones, and use enums for closed lists;
- rely on Spring AI's schema check to refuse invented values with a readable error;
- name tools for models, title them for people, and write descriptions that say what, how and when.

Next, chapter 4: results a program can read, not just a person.
:::
