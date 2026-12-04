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
**advertises** is all that matters. Here is that list now, exactly as a client receives it from `tools/list` (captured in
this lab, one tool per line):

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
schema** before it runs your method. Captured in this lab, a call with `service` set to `payments`:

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

1. Each record component became a property with a JSON type: `int` is an integer, `String` a string.
2. **Every** component is listed under `required`. Remember that; it matters in a minute.
3. The result carries the same data twice: as `structuredContent`, and as JSON text in `content`.
:::

:::step{type=task task=output_schema title="Your turn: the service_status tool" file="02-structured-results/src/main/java/com/opsdesk/IncidentTools.java" line="43-45"}
In `IncidentTools`, add a tool:

1. `@McpTool(name = "service_status", title = "Service status", generateOutputSchema = true, description = "...")`, taking
   `@McpToolParam(...) Service service` and returning a `ServiceStatus`.
2. Read `store.open(service.id())`. The service is `healthy` when nothing is open; `openIncidents` is the count;
   the incidents are `IncidentSummary.of(i)` for each, in the store's order (worst first).
3. `worstSeverity` is the lowest of their severities (`SEV1` is the worst). With a stream of summaries:
   `.map(IncidentSummary::severity).min(Enum::compareTo)`, which gives an `Optional`.

Restart Opsdesk, and ask for checkout's status:

```bash run
cd /workspace/02-structured-results && bash wire.sh service_status '{"service":"CHECKOUT"}'
```

`wire.sh` prints the text item, which is the JSON. Captured in this lab, the `structuredContent` a dashboard reads:

```text
{"service":"checkout","healthy":false,"openIncidents":2,"worstSeverity":"SEV2","incidents":[{"id":"INC-2041","severity":"SEV2","status":"OPEN","title":"Card payments time out for some shops"},{"id":"INC-2043","severity":"SEV3","status":"ACKNOWLEDGED","title":"Coupon codes rejected on the mobile app"}]}
```

Press **Check**. It reads the advertised output schema and checkout's structured result. Then try a healthy service,
`{"service":"NOTIFICATIONS"}`, before you read on.
:::

:::step{type=concept title="Spring AI checks your output too" file="02-structured-results/src/main/java/com/opsdesk/ServiceStatus.java" line="9-13"}
If you kept `Severity worstSeverity` as it was and passed `null` for a healthy service, notifications gave you this.
Captured in this lab:

```text
Tool (service_status) output validation failed: Validation failed: JSON schema validation errors: [/worstSeverity: null found, string expected, /worstSeverity: does not have a value in the enumeration ["SEV1", "SEV2", "SEV3", "SEV4"]]
```

Earlier in this chapter you saw that Spring AI checks a call's **arguments** against the input schema. It checks your **result**
against the output schema as well, and refuses to send a result that breaks its own promise. The schema said, as in the
worked example, that `worstSeverity` is **required** and is one of the four severities. `null` is neither, so the
client received an error instead of "notifications is healthy". A status page would show notifications as broken
because it is fine.

That is the right behaviour: a schema is a contract, and a program that trusts it should never receive something else.
So the fix belongs in the contract. We tried the obvious ways in this lab, against Spring AI 2.1:

| Field written as | Schema says | Result for a healthy service |
|---|---|---|
| `Severity worstSeverity` | required, a severity | error: null found |
| `@Nullable Severity worstSeverity` | not required, a severity | error: null found (the JSON still has `null`) |
| `Optional<Severity> worstSeverity` | required, **a severity or null** | valid: `"worstSeverity": null` |

`Optional` says, in Java, "this may be empty", and Spring AI turns that into the schema `anyOf: [null, severity]`. The
client then knows to expect `null`, and the result keeps its promise.

Check yourself: why is "refuse to send an invalid result" better than "send it anyway"? (A program that reads the
result relies on the schema. Sending `null` where the schema promised a severity breaks it later, somewhere far from the
cause.)
:::

:::photo{src="/lesson-images/mcp-servers/hollerith-card.webp" alt="A rectangular card printed with rows of numbers and letters, with round holes punched in some positions" credit="Unknown author" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Hollerith_Punched_Card.jpg"}
A punched card for Herman Hollerith's tabulating machine, built for the 1890 United States census. Every position on the card had one meaning, so a machine could read a person's record without anyone reading it. An output schema makes the same promise about a tool's result.
:::

:::step{type=task task=optional_fields title="Your turn: a valid result for healthy services" file="02-structured-results/src/main/java/com/opsdesk/ServiceStatus.java" line="9-13"}
Make `ServiceStatus` honest about what may be empty:

1. In `ServiceStatus.java`, change `Severity worstSeverity` to `Optional<Severity> worstSeverity` (import
   `java.util.Optional`), and delete the TODO.
2. In `service_status`, pass the `Optional` from `min(...)` directly; for a healthy service it is empty.

Restart Opsdesk and ask for a healthy service:

```bash run
cd /workspace/02-structured-results && bash wire.sh service_status '{"service":"NOTIFICATIONS"}'
```

Captured in this lab with the finished code:

```text
{"service":"notifications","healthy":true,"openIncidents":0,"worstSeverity":null,"incidents":[]}
```

And the schema now says, for that one field:

```text
"worstSeverity":{"anyOf":[{"type":"null"},{"$ref":"#/$defs/Severity"}]}
```

Press **Check**. It asks for notifications (healthy), then search (one SEV4) and payments-api (a SEV1), and expects the
worst severity filled in whenever something is open.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A tool returns a record with `generateOutputSchema = true`. What does an old client that ignores `structuredContent`
receive?
:::
- [ ] Nothing; it cannot use the tool
- [x] The same data as JSON in a text content item
- [ ] Only the output schema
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
- [ ] Nothing; extra fields are ignored
- [x] It fails output validation whenever the field is null, until you make it `Optional<String>`
- [ ] The schema leaves the field out
:::explain
Every record component becomes a required, non-null property. A value that can be missing must say so in its type, so
the schema can say so to clients.
:::
:::

:::step{type=deep-dive title="Go deeper: structured results in practice"}
- **When to use it.** Structured results suit anything a program or a dashboard reads: statuses, counts, lists of ids.
  For long human answers (a runbook), text or a link to a resource is better.
- **Models read structure well.** A model given `{"healthy": false, "openIncidents": 2}` rarely misreads it; the same
  facts buried in a sentence are easier to get wrong.
- **Keep schemas stable.** Clients write code against your output schema. Adding an optional field is safe; renaming or
  removing one breaks them, just like renaming a tool.
- **Other ways to say "may be missing".** Leaving a null field out of the JSON entirely (`@JsonInclude(NON_NULL)`) and
  marking it not required also produced valid results in our tests; `Optional` keeps the field present and says so in
  the schema, which most clients find simpler.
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
