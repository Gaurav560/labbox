:::step{type=story title="Show me the graph"}
When an incident starts, the first thing every engineer at Kaveri Cloud asks for is the same: "show me the graph". One
look at a service's error rate over the last day answers questions that take paragraphs in words: when did it start,
how bad is it, is it getting worse, did the rollback help.

Engineers also attach **screenshots** to incidents: the error page a shop owner saw, the coupon message on the mobile
app. Those are evidence, and they are pictures.

MCP is not limited to text. A tool result can carry an **image**, and a resource can be **binary** data of any kind. Many
assistants show images to the person, and models that can read images use them too. This chapter gives Opsdesk both: a
chart tool, and incident screenshots as resources.

:::mission
Add an `error_rate_chart` tool that returns a PNG chart with a text alternative; then offer incident screenshots as
binary resources through a template.
:::
:::

:::step{type=history title="A picture that changed a policy"}
In 1858 Florence Nightingale, back from the Crimean War, had to convince the British government that most of its
soldiers had died not of wounds but of diseases that better hospitals would have prevented. Tables of numbers had not
moved anyone. So she drew this: each wedge is a month, and its area shows how many soldiers died, of preventable
disease (blue), of wounds (red), or of other causes (black). The blue is overwhelming.

:::photo{src="/lesson-images/mcp-servers/nightingale-1858.webp" alt="Two circular wedge diagrams, mostly pale blue, with smaller red and black wedges, titled Diagram of the Causes of Mortality in the Army in the East" credit="Florence Nightingale" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Diagram_of_the_Causes_of_Mortality_in_the_Army_in_the_East._(IA_dr_diagram-of-the-causes-of-mortality-in-the-army-in-the-east-10563002).jpg"}
Florence Nightingale's diagram of the causes of death in the British army in the East, April 1854 to March 1856, from her 1858 report. A picture made the case that tables could not; it helped bring sanitary reform to army hospitals.
:::

A chart is not decoration. For the right question it is the fastest way to the answer, which is why Opsdesk should be
able to return one.
:::

:::step{type=concept title="Binary data in a JSON protocol" file="09-binary-content/src/main/java/com/opsdesk/Charts.java" line="20-50"}
MCP messages are JSON, and JSON holds text, not bytes. So binary data travels as **base64**: the bytes written with 64
safe characters (letters, digits, `+` and `/`), four characters for every three bytes, about a third larger than the
original. In Java, `Base64.getEncoder().encodeToString(bytes)` does it.

Two places carry it:

| Where | Content type | Fields |
|---|---|---|
| a tool result | `ImageContent` (and `AudioContent`) | `data` (base64), `mimeType` (`image/png`) |
| a resource | `BlobResourceContents`, instead of text | `uri`, `mimeType`, `blob` (base64) |

Two rules come with images. First, **always add a text alternative**: many models cannot see images at all, some hosts
do not show them, and a person using a screen reader hears only text. The text should carry the facts the picture shows.
Second, **keep images small**. A model that reads an image pays for it in context, as it does for text; a 480 by 200
chart is enough to read a trend.

Open `Charts.java`. `lineChart(title, values)` (line 22) draws a line chart with plain Java (no libraries, no screen) and
returns PNG bytes. `MetricsStore` holds each service's error rate for every hour of 3 December.

Check yourself: why does `error_rate_chart` return text as well as the image? (Models that cannot read images, hosts
that do not show them, and screen readers all get the same facts from the text.)
:::

:::step{type=example title="Worked example: an image in a result"}
Only to read. The shape of a result with a text alternative and an image, in Java:

```java
byte[] png = Charts.lineChart("search error rate, 3 December", metrics.errorRate("search"));
return CallToolResult.builder().content(List.of(
        new McpSchema.TextContent("search error rate: now 0.6%, peak 0.6% at 11:00."),
        new McpSchema.ImageContent(null, Base64.getEncoder().encodeToString(png), "image/png"))).isError(false).build();
```

1. The content list holds two items, text first: a client that cannot use the image still has the answer.
2. `ImageContent` takes annotations (here `null`), the base64 data, and the MIME type.
3. Nothing else changes: the same `CallToolResult` as chapter 5, with a different kind of item in it.
:::

:::step{type=task task=chart_image title="Your turn: the error rate chart" file="09-binary-content/src/main/java/com/opsdesk/IncidentTools.java" line="192-194"}
Add a read-only tool `error_rate_chart(Service service)` returning `CallToolResult`:

1. Get the 24 values from `metrics.errorRate(service.id())`; find the latest value and the peak with its hour.
2. First item: a sentence with the rate now, the peak and when, like
   `checkout error rate, last 24 hours: now 3.8%, peak 4.6% at 09:00.` (`String.format("%.1f%%", value)` writes a
   percentage, `%02d:00` an hour).
3. Second item: `new McpSchema.ImageContent(null, base64, "image/png")` with `Charts.lineChart(...)`'s bytes.
4. Label it read-only, like the other read tools.

Restart Opsdesk and call it for checkout. Captured in this lab with the finished code, the two content items (the image's
base64 shown by its length):

```text
[{"type":"text","text":"checkout error rate, last 24 hours: now 3.8%, peak 4.6% at 09:00.","mimeType":null,"base64_length":0},{"type":"image","text":null,"mimeType":"image/png","base64_length":7976}]
```

Press **Check**. It decodes your image to make sure it is a real PNG of a sensible size, and reads the text alternative.
:::

:::step{type=try title="What the tool returned"}
We decoded the base64 from that call and saved it. This is the image your tool returns for checkout: the 09:00 spike, the
card timeouts of INC-2041, plain to see.

:::photo{src="/lesson-images/mcp-servers/opsdesk-error-chart.png" alt="A line chart titled checkout error rate, 3 December, flat near zero until a sharp rise around 09:00 that stays high for the rest of the day" credit="Opsdesk, captured in this lab" license="Own work" source="this course"}
The PNG returned by error_rate_chart for checkout, decoded from its base64. Under 6 KB: enough to read a trend, cheap in a model's context.
:::

Try a healthy service too (`NOTIFICATIONS`): a flat line, and a text whose "now" and "peak" are both 0.1%.
:::

:::step{type=concept title="Binary resources" file="09-binary-content/src/main/java/com/opsdesk/ScreenshotStore.java" line="1-26"}
A screenshot attached to an incident is not the answer to a question, so it is not a tool. It is a document that belongs
to the incident: a **resource**, like chapter 7's runbooks, but binary.

A resource method can return a `McpSchema.ReadResourceResult` holding `McpSchema.BlobResourceContents(uri, mimeType,
base64)` instead of a string. With a template (`opsdesk://incidents/{id}/screenshot`), one method serves every incident's
screenshot. Open `ScreenshotStore.java`: `screenshot(id)` returns the PNG bytes when there is one, and `incidents()` lists
the incidents that have a screenshot (drawn at start-up, so the lab needs no image files).

As in chapter 7, a missing one should fail with a message that says what exists.
:::

:::step{type=task task=blob_resource title="Your turn: screenshots as resources" file="09-binary-content/src/main/java/com/opsdesk/OpsdeskResources.java" line="38-40"}
In `OpsdeskResources`, add a resource method:

1. `@McpResource(uri = "opsdesk://incidents/{id}/screenshot", name = ..., description = ..., mimeType = "image/png")`,
   taking `String id`.
2. Return `new McpSchema.ReadResourceResult(List.of(new McpSchema.BlobResourceContents(uri, "image/png", base64)))`.
3. For an incident without a screenshot, throw with a message listing `screenshots.incidents()`.

Restart Opsdesk. Captured in this lab with the finished code: reading INC-2041's screenshot (the blob by its length), then
INC-2030's:

```text
{"uri":"opsdesk://incidents/INC-2041/screenshot","mimeType":"image/png","blob_length":6240}
"No screenshot for INC-2030. Incidents with a screenshot: INC-2041, INC-2043."
```

And decoded, the screenshot a host would show:

```text
Payment failed
The bank did not answer in time (timeout after 30 s).
Order KC-88412, Mysuru, 09:14
```

Press **Check**. It reads INC-2041's screenshot and decodes it, and asks for one that does not exist.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does binary data travel as base64 in MCP?
:::
- [ ] Base64 compresses images
- [x] MCP messages are JSON, which carries text; base64 writes bytes as text
- [ ] Base64 encrypts the data
:::explain
Base64 is only a way to write bytes with safe characters. It makes data about a third larger, and protects nothing.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A tool returns only a chart image, with no text. Who misses out?
:::
- [ ] Nobody
- [x] Models that cannot read images, hosts that do not show them, and people using screen readers
- [ ] Only the server's logs
:::explain
An image without a text alternative is invisible to everything that reads only text. Put the facts in words too.
:::
:::

:::step{type=deep-dive title="Go deeper: binary content in practice"}
- **Size limits.** Hosts and models limit how much they accept; large images may be refused or shrunk. Keep charts small
  and offer the full-size version as a resource link (chapter 7) if someone needs it.
- **Other types.** `AudioContent` carries sound the same way; a resource can be any MIME type, a PDF or a CSV export.
- **Privacy.** A screenshot can contain a customer's details. Treat binary resources like any other data: chapter 24
  decides who may read which.
- **Do not trust what a model says it saw.** A model describing an image can be wrong. When the facts matter, put them in
  the text alternative yourself, from the data, as `error_rate_chart` does.
- **Spec and docs:** MCP specification 2025-11-25, "Tools: Image Content" and "Resources: Binary Content"; Spring AI
  reference, "MCP Annotations".
:::

:::step{type=recap}
You can now:

- explain how binary data travels in a JSON protocol, and what base64 costs;
- return an image from a tool, with a text alternative that carries the same facts;
- offer binary files as resources, through a template, with a helpful miss;
- keep images small enough for a model's context.

Next, chapter 10: long lists, read a page at a time, and answers sized to the question.
:::
