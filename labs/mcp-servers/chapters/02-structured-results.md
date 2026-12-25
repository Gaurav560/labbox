:::step{type=story title="A status page that reads Opsdesk"}
Kaveri Cloud's shops see a status page: one line per service, green or red. Today someone updates it by hand, which
means it is wrong exactly when it matters, during an incident. The platform team wants it to ask Opsdesk directly, and
so do two internal dashboards and the on-call bot that posts in the team chat.

None of these is a person reading text. They are programs, and a program cannot read "INC-2041 SEV2 open: Card payments
time out..." reliably: it needs fields. Is the service healthy? How many incidents are open? Which is the worst?

MCP has a place for exactly this. Since the 2025-06-18 revision of the specification, a tool can declare an **output
schema** (the shape of its result, in JSON Schema) and return **structured content** that matches it. Models read it
too, and they read it better than prose: a field called `healthy` set to `false` leaves no room for interpretation.

:::mission
Add a `service_status` tool that returns a Java record, with its output schema advertised; then make the result valid
for healthy services too, where there is no worst incident to report.
:::
:::

:::step{type=concept title="Since chapter 1: tools a model can choose" file="02-structured-results/src/main/java/com/opsdesk/IncidentTools.java" line="19-41"}
Before the new tool, look at what changed in `IncidentTools.java` since chapter 1. Picture an engineer's assistant on a
busy morning, connected to Opsdesk, GitHub and a database server: perhaps forty tools in all. It reads forty names,
descriptions and input schemas, and picks one tool and its arguments. It never sees a line of your Java, so what Opsdesk
**advertises** is all that matters.

Look at that list the way a client does. Every chapter has a folder of its own, with its own copy of Opsdesk. So first
stop the Opsdesk of chapter 1, if it is still running: go to the first terminal tab and press **Ctrl+C**. Then start this
chapter's Opsdesk there:

```bash run
cd /workspace/02-structured-results && mvn -q -o spring-boot:run
```

Only one program at a time can listen on port 8080. If the old Opsdesk is still there, the new one stops at once with
`Web server failed to start. Port 8080 was already in use.` Then stop the old one, and start again.

In the second tab, ask for the tool list. `rpc.sh` lies in this folder next to the `wire.sh` you know. It opens a session,
sends one MCP message of any kind, and prints the answer as raw JSON. `jq` then keeps the parts that matter here, one tool
per line:

```bash run
cd /workspace/02-structured-results
bash rpc.sh tools/list | jq -c '.result.tools[] | {name, title, description} + (.inputSchema | {properties, required})'
```

Captured in this lab, before you change anything:

```text
{"name":"get_incident","title":"Incident details","description":"Everything about one incident, open or resolved, by its id (like INC-2041): service, severity, status, title, team and when it was opened. Use it after search_incidents, or when the user names an incident.","properties":{"id":{"type":"string","description":"The incident id, like INC-2041"}},"required":["id"]}
{"name":"search_incidents","title":"Search incidents","description":"Open incidents of one Kaveri Cloud service, worst first. Use it to answer whether a service is broken right now. Resolved incidents are not included.","properties":{"service":{"type":"string","enum":["CHECKOUT","PAYMENTS_API","NOTIFICATIONS","SEARCH","STOREFRONT"],"description":"The service to search"},"minSeverity":{"type":"string","enum":["SEV1","SEV2","SEV3","SEV4"],"description":"Only incidents at least this bad (SEV1 is the worst). Leave it out for all."}},"required":["service"]}
```

A tool has four things a client reads, and each has a job:

| Part | Read by | Job |
|---|---|---|
| `name` | the model | a short, stable identifier in lowercase with underscores; this is what the model writes to call it |
| `title` | people | a friendly name the host shows in its interface ("Search incidents") |
| `description` | the model | what the tool returns, when to use it, and when not to |
| `inputSchema` | the model and the server | every argument: its type, a description, and, where possible, the exact allowed values |

In the code, `@McpTool` takes the `name`, `title` and `description`. `@McpToolParam`, on each parameter, takes a
`description` and `required` (an optional parameter arrives as `null`). Three habits made this list good:

- **Names** are identifiers: lowercase words joined by underscores, a verb and a noun (`get_incident`), unique within the
  server, and never changed once published, because clients and saved conversations refer to them.
- **Titles** are for people: the host shows "Incident details", not `get_incident`.
- **Descriptions** say what the tool returns, what to pass, with an example of the format ("like INC-2041"), and when to
  use it compared with the server's other tools ("Use it after search_incidents"). Anthropic's 2025 advice: describe a
  tool the way you would describe it to a new hire, and make the context in your head explicit.

:::photo{src="/lesson-images/mcp-servers/shadow-board.webp" alt="A white board on an engine room wall with wrenches, sockets and screwdrivers hanging over their own red painted outlines" credit="Max Schiraldi" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Shadowboard-mmschiraldi.jpg"}
A shadow board in the engine room of an icebreaker. Every tool has its outline and its place, so the right one is found at a glance. Names, titles and descriptions do that for a model choosing among forty tools.
:::

Check yourself: a second server the assistant uses has a tool named `search`. Why is `search_incidents` the safer name?
(It says what it acts on, so the model is less likely to confuse Opsdesk's tool with the other server's.)
:::

:::step{type=concept title="Closed lists, and Spring AI checks them for you" file="02-structured-results/src/main/java/com/opsdesk/Service.java" line="1-24"}
Open `Service.java`. It is an enum of the five services, each with its id in Opsdesk's data:
`PAYMENTS_API("payments-api")`. `Severity.java` lists `SEV1` to `SEV4`, with a helper: `atLeast(other)` says whether a
severity is at least as bad as another.

The parameter's Java **type** decides its schema. A `String` becomes `{"type": "string"}`, and a model may send
`payments`, `Payments` or `the payments service`. A Java **enum** becomes `{"type": "string", "enum": [...]}`, a closed
list it must choose from. And something useful happens next: Spring AI **checks every call's arguments against the
schema** before it runs your method. Be that model for a moment, and send `payments` (in the second tab, with Opsdesk
running in the first):

```bash run
cd /workspace/02-structured-results && bash wire.sh search_incidents '{"service":"payments"}'
```

```text
Tool (search_incidents) input validation failed: Validation failed: JSON schema validation errors: [/service: does not have a value in the enumeration ["CHECKOUT", "PAYMENTS_API", "NOTIFICATIONS", "SEARCH", "STOREFRONT"]]
```

That message goes to the model, which can read the allowed values and try again with `PAYMENTS_API`. Your method never
saw the bad value. Chapter 3 is about writing errors like this on purpose.

One detail to know: the schema uses the enum's **constant names**. Spring AI ignores Jackson's `@JsonProperty` when it
builds the schema, but uses it when it converts the argument, so the two can disagree. Keep enum values as plain
constant names, and map them to your own ids in code, as `Service.id()` does.
:::

:::step{type=concept title="Text for people, structure for programs" file="02-structured-results/src/main/java/com/opsdesk/ServiceStatus.java" line="1-13"}
Until now Opsdesk's tools returned a `String`, which reaches the client as one **text** content item. A tool result can
carry two things at once:

| Field | What it holds | Who reads it |
|---|---|---|
| `content` | a list of items: text, images, links to resources | people, and models |
| `structuredContent` | one JSON object | programs, and models |

When a tool declares an `outputSchema`, the specification says its `structuredContent` must match that schema, and, for
older clients that only read `content`, the server should also put the same JSON in a text item.

Spring AI does all of this from one switch. Return a Java **record** (or any class) from an `@McpTool` method and set
`generateOutputSchema = true`: Spring AI builds the output schema from the record's fields, sends the record as
`structuredContent`, and adds the JSON as text.

Open `ServiceStatus.java`. It is the record a status page needs: the service, `healthy`, the number of open incidents,
the worst severity, and the incidents themselves as `IncidentSummary` records (`IncidentSummary.of(incident)` makes
one).

Check yourself: the on-call bot reads `structuredContent.healthy`. An old client reads only `content`. Do they both get
the answer? (Yes: Spring AI sends the same data in both places.)
:::

:::step{type=example title="Worked example: a record becomes a schema"}
Only to read; it is not in your project. A tool that reports the current on-call shift:

```java
@Component
public class ShiftTools {

    public record Shift(String team, String until, int engineers) {}

    @McpTool(name = "current_shift", title = "Current shift", generateOutputSchema = true,
            description = "The on-call shift right now: which team, until when, and how many engineers.")
    public Shift currentShift() {
        return new Shift("platform", "08:00", 3);
    }
}
```

We added it to a copy of Opsdesk. Captured in this lab: the output schema a client sees, then the full result of a call:

```text
{"$schema":"https://json-schema.org/draft/2020-12/schema","type":"object","properties":{"engineers":{"type":"integer","format":"int32"},"team":{"type":"string"},"until":{"type":"string"}},"required":["engineers","team","until"]}
{"content":[{"type":"text","text":"{\"team\":\"platform\",\"until\":\"08:00\",\"engineers\":3}"}],"isError":false,"structuredContent":{"team":"platform","until":"08:00","engineers":3}}
```

1. Each record component (each field in the brackets) became a property with a JSON type: `int` is an integer, `String` a
   string.
2. **Every** component is listed under `required`. Remember that; it matters in a minute.
3. The result carries the same data twice: as `structuredContent`, and as JSON text in `content`.

Your tool also has to find the *worst* of several severities. Java compares two enum constants by their place in the
declaration: the one that is written first is the smallest. So the minimum of a stream of constants is the one declared
first. With an enum of sizes:

```java
enum Size { SMALL, MEDIUM, LARGE }

Stream.of(Size.LARGE, Size.SMALL).min(Enum::compareTo)                 // Optional[SMALL]
Stream.of(Size.LARGE, Size.SMALL).min(Enum::compareTo).orElse(null)    // SMALL
Stream.<Size>empty().min(Enum::compareTo).orElse(null)                 // null
```

A stream can be empty, and then there is no smallest one. That is why `min` returns an **`Optional`**: a box that holds
one value, or nothing. `.orElse(null)` opens the box, and gives you `null` when it is empty.
:::

:::step{type=task task=output_schema title="Your turn: the service_status tool" file="02-structured-results/src/main/java/com/opsdesk/IncidentTools.java" line="43-45"}
In `IncidentTools`, replace the TODO with a tool for the status page:

1. Its name is `service_status`, its title `Service status`, and its description says what it returns. It takes one
   argument named `service`, a `Service`, and returns a `ServiceStatus`, with the output schema advertised.
2. It reports the service's **open** incidents: `service` is the service's id (`checkout`), `healthy` is true when nothing
   is open, `openIncidents` is how many are open, and `incidents` holds an `IncidentSummary` for each, worst first (the
   order in which `store.open` gives them).
3. `worstSeverity` is the worst severity among the open incidents; `SEV1` is worse than `SEV2`. When nothing is open, put
   `null` there for now.

Stop Opsdesk with **Ctrl+C** in the first tab, and start it again with your tool:

```bash run
cd /workspace/02-structured-results && mvn -q -o spring-boot:run
```

Then ask for checkout's status in the second tab:

```bash run
cd /workspace/02-structured-results && bash wire.sh service_status '{"service":"CHECKOUT"}'
```

`wire.sh` prints the text item of the result, and that is the JSON a dashboard reads in `structuredContent`. Captured in
this lab with the finished code:

```text
{"service":"checkout","healthy":false,"openIncidents":2,"worstSeverity":"SEV2","incidents":[{"id":"INC-2041","severity":"SEV2","status":"OPEN","title":"Card payments time out for some shops"},{"id":"INC-2043","severity":"SEV3","status":"ACKNOWLEDGED","title":"Coupon codes rejected on the mobile app"}]}
```

Press **Check**. It reads the advertised output schema and checkout's structured result. Then ask for a healthy service,
before you read on. Notifications has one incident, and that one is resolved:

```bash run
cd /workspace/02-structured-results && bash wire.sh service_status '{"service":"NOTIFICATIONS"}'
```

Is that the answer you expected? The next step is about it.
:::

:::step{type=concept title="Spring AI checks your output too" file="02-structured-results/src/main/java/com/opsdesk/ServiceStatus.java" line="9-13"}
You asked for a healthy service. The record says `Severity worstSeverity`, your tool passed `null` for it, and the client
received this instead of a status. Captured in this lab:

```text
Tool (service_status) output validation failed: Validation failed: JSON schema validation errors: [/worstSeverity: null found, string expected, /worstSeverity: does not have a value in the enumeration ["SEV1", "SEV2", "SEV3", "SEV4"]]
```

Earlier in this chapter you saw that Spring AI checks a call's **arguments** against the input schema. It checks your **result**
against the output schema as well, and refuses to send a result that breaks its own promise. The schema said, as in the
worked example, that the field is **required** and is one of the four severities. `null` is not one of them, so the
client received an error instead of "notifications is healthy". A status page would show notifications as broken
because it is fine.

That is the right behaviour: a schema is a contract, and a program that trusts it should never receive something else.
So the fix belongs in the contract: the type of the field must say that it may be empty. We tried three ways on the worked
example, in this lab, with Spring AI 2.1. The shift got one more field, `deputy`, the engineer who steps in when the first
one does not answer. Tonight there is none, so the tool returned an empty `deputy`:

| Field written as | The schema says | The result without a deputy |
|---|---|---|
| `String deputy` | required, a string | error: `/deputy: null found, string expected` |
| `@Nullable String deputy` | not required, a string | the same error, because the JSON still says `"deputy": null` |
| `Optional<String> deputy` | required, **a string or null** | valid: `{"team":"platform","deputy":null}` |

(`@Nullable` is a label for people and tools: "this may be null". Spring AI reads it as "not required", which is not the
same as "null is allowed".) `Optional` says "this may be empty" in the type itself, and Spring AI turns that into
`"type": ["string", "null"]`. The client then knows that `null` can come, and the result keeps its promise. In Java, such
a field holds `Optional.of("Meera")` or `Optional.empty()`. (`Optional.of(null)` is no way to say "empty": it throws an
exception.)

Check yourself: why is "refuse to send an invalid result" better than "send it anyway"? (A program that reads the
result relies on the schema. Sending `null` where the schema promised a severity breaks it later, somewhere far from the
cause.)
:::

:::step{type=history title="A form a machine can read, 1890"}
Data that a machine can read without a person is older than computers. After its census of 1880, the United States Census
Bureau had more forms than its clerks could count, so in 1888 it held a competition: three contestants processed the same
old census forms from St. Louis. Herman Hollerith, who had worked there, put each person's answers on a card as punched
holes, and a machine counted the holes. Once the data was captured, the other two needed 44.5 and 55.5 hours to prepare it
for counting. Hollerith needed 5.5 hours, and his machines counted the census of 1890.

:::photo{src="/lesson-images/mcp-servers/hollerith-card.webp" alt="A rectangular card printed with rows of numbers and letters, with round holes punched in some positions" credit="Unknown author" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Hollerith_Punched_Card.jpg"}
A punched card for Herman Hollerith's tabulating machine, built for the 1890 United States census. Every position on the card had one meaning, so a machine could read a person's record without anyone reading it. An output schema makes the same promise about a tool's result.
:::

It worked because everyone agreed first what each place on the card means. A hole in the wrong place is not "roughly
right", it is a wrong answer. The same is true for a field in your result, and that is why Spring AI refuses to send one
that does not fit the schema.
:::

:::step{type=task task=optional_fields title="Your turn: a valid result for healthy services" file="02-structured-results/src/main/java/com/opsdesk/ServiceStatus.java" line="9-13"}
Make `ServiceStatus` honest about what may be empty:

1. In `ServiceStatus.java`, change the type of the one field that can be empty, so that its schema allows `null`, and
   delete the TODO.
2. The compiler then points at the line in `service_status` that no longer fits: give the field a value of its new type.
   (Look again at what `min` returns.)

A healthy service must now get a valid result with `"worstSeverity": null`. A service with open incidents must still show
its worst severity.

Stop Opsdesk with **Ctrl+C** in the first tab, and start it again:

```bash run
cd /workspace/02-structured-results && mvn -q -o spring-boot:run
```

Ask for a healthy service in the second tab:

```bash run
cd /workspace/02-structured-results && bash wire.sh service_status '{"service":"NOTIFICATIONS"}'
```

Captured in this lab with the finished code:

```text
{"service":"notifications","healthy":true,"openIncidents":0,"worstSeverity":null,"incidents":[]}
```

And look at what the schema now says about that one field:

```bash run
cd /workspace/02-structured-results && bash rpc.sh tools/list | jq -c '.result.tools[] | select(.name == "service_status") | .outputSchema.properties.worstSeverity'
```

```text
{"anyOf":[{"type":"null"},{"$ref":"#/$defs/Severity"}]}
```

`anyOf` means that one of the two must fit: `null`, or a `Severity`. (`$ref` points to the list of the four severities,
which stands once in the same schema.)

Press **Check**. It asks for notifications (healthy), then search (one SEV4) and payments-api (a SEV1), and expects the
worst severity filled in whenever something is open.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A tool returns a record with `generateOutputSchema = true`. What does an old client that ignores `structuredContent`
receive?
:::
- [ ] Nothing: the call ends with an error that asks for a newer client
- [x] The same data, as JSON in a text item
- [ ] Only the output schema, so it has to make a second call for the data
:::explain
The specification asks servers to put the serialized JSON in a text item too, for backwards compatibility, and Spring
AI does it for you.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You add a field `String acknowledgedBy` to `ServiceStatus`, which is `null` until someone acknowledges an incident. What
happens to `service_status` for checkout?
:::
- [x] While the field is `null`, the client gets an error instead of the status
- [ ] The status arrives, and Spring AI leaves the new field out of the schema and the result
- [ ] The status arrives, with an empty text in place of the `null`
:::explain
Every record component becomes a required, non-null property, and Spring AI refuses to send a result that breaks the
schema. A value that can be missing must say so in its type, here `Optional<String>`, so that the schema can say so to
clients.
:::
:::

:::step{type=deep-dive title="Go deeper: structured results in practice"}
- **When to use it.** Structured results suit anything a program or a dashboard reads: statuses, counts, lists of ids.
  For long human answers (a runbook), text or a link to a resource is better.
- **Models read structure well.** A model given `{"healthy": false, "openIncidents": 2}` rarely misreads it; the same
  facts buried in a sentence are easier to get wrong.
- **Keep schemas stable.** Clients write code against your output schema. Adding an optional field is safe; renaming or
  removing one breaks them, just like renaming a tool.
- **Another way to say "may be missing".** You can also leave an empty field out of the JSON entirely: put
  `@JsonInclude(JsonInclude.Include.NON_NULL)` on the record, and `@Nullable` on the field, so that the schema does not
  require it. That gave a valid result in our tests, and the first annotation alone did not (`required property 'deputy'
  not found`). `Optional` keeps the field in every result, so a client always finds it in the same place.
- **Spec and docs:** MCP specification 2025-11-25, "Tools: Structured Content" and "Output Schema" (added in 2025-06-18);
  Spring AI reference, "MCP Annotations" (`generateOutputSchema`).
:::

:::step{type=recap}
You can now:

- return a Java record from an MCP tool and advertise its output schema with `generateOutputSchema`;
- explain `content` and `structuredContent`, and why a result carries both;
- read the schema Spring AI generates, and know that every record field is required unless its type says otherwise;
- use `Optional` for a value that may be empty, so a result always keeps the schema's promise;
- name, title and describe tools for a model choosing among many, and use enums for closed lists.

Next, chapter 3: errors a model can fix by itself.
:::
