:::step{type=story title="Too much of a good thing"}
The payments team lead asks their assistant: "How often has checkout broken this autumn, and is it getting worse?"
Opsdesk knows: 64 checkout incidents were resolved between September and November. Then an engineer asks: "What has
happened on INC-2041 so far?" Opsdesk knows that too: 210 timeline entries since 09:12, most of them the same alert
every two minutes.

The easy server would answer both with everything. That is the wrong answer, for three reasons:

- **The model's context is limited.** INC-2041's whole timeline is 17,410 characters, about 4,350 tokens. A few answers
  like that and the conversation is full.
- **Everything is sent again.** A tool result stays in the conversation, and the whole conversation is sent to the
  model on every turn. Ten turns later, those 4,350 tokens have been paid for ten times.
- **More text is not more understanding.** A model looking for the cause has to find five lines among 210. It may
  miss them.

So a good MCP server answers **in pages** when a list is long, and **at the right size** when an answer could grow.

:::mission
Give `incident_history` cursor-based pages that a client walks one at a time; then give `incident_timeline` a concise
and a detailed answer, with a character budget and an honest note when it cuts the answer short.
:::
:::

:::step{type=history title="The book you read one page at a time"}
The first telephone directory was printed in New Haven, Connecticut, in February 1878: a single sheet of cardboard with
50 entries. Nobody needed help finding a name on it. Within a few decades a big city's directory ran to hundreds of
pages, then thousands, then several volumes.

:::photo{src="/lesson-images/mcp-servers/telephone-directory-1878.webp" alt="The printed cover of a booklet reading The Telephone Directory, November 1878, New Haven, Conn., published by the Conn. District Telephone Co." credit="Connecticut District Telephone Company" license="Public domain" source="https://commons.wikimedia.org/wiki/File:New_haven_directory_1878.jpg"}
The telephone directory of New Haven, Connecticut, November 1878, months after the first one. Directories grew from one page to thousands, and readers learned to open one at the right page instead of reading it all.
:::

Readers never read a directory from the start. They opened it at the right place, using the first and last names
printed at the top of each page, and read one page. A cursor in MCP is the same idea: a marker that says "carry on from
here", so a client reads a long list one page at a time.
:::

:::step{type=concept title="Cursors, not page numbers" file="06-pagination/src/main/java/com/opsdesk/HistoryStore.java" line="12-45"}
MCP's own list methods (`tools/list`, `resources/list`, `resources/templates/list`, `prompts/list`) can return results in
pages. The specification's rules, from its "Pagination" page:

| Rule | What it means |
|---|---|
| the **server** chooses the page size | clients must not assume one |
| a page that has more ends with `nextCursor` | no `nextCursor` means the end |
| the client sends the cursor back as `cursor` | unchanged |
| cursors are **opaque** | clients must not read, build or change them |
| an invalid cursor is an error | code -32602 (invalid params) for the list methods |

Why a cursor and not "page 3"? Because the server decides what the cursor means. Today Opsdesk's cursor is "checkout,
start at 10"; tomorrow it could be "after INC-2002", which keeps working even when new incidents arrive while a client is
reading. Clients never notice, because they never looked inside.

Does Spring AI page its own lists? We asked Opsdesk for `tools/list` in this lab. Captured:

```text
{"n":9,"nextCursor":null,"keys":["tools"]}
```

Nine tools in about 6,600 bytes, in one page, with no `nextCursor`. That is fine for nine tools. The lists that grow in real
servers are not the tools but the **data**: incidents, files, orders. Those are your job, inside your tools, with the same
idea. Open `HistoryStore.java`: 160 incidents resolved before December, `resolved(service)` newest first, and
`PAGE_SIZE`, which is 10.

Check yourself: a client receives `"nextCursor": ""` (an empty string). Is it the last page? (No. The specification says
an empty string is a valid cursor; only a missing `nextCursor` means the end.)
:::

:::step{type=example title="Worked example: an opaque cursor in Java"}
Only to read. The cursor for "search's history, starting at item 10":

```java
String plain = "search" + ":" + 10;
String cursor = Base64.getUrlEncoder().withoutPadding().encodeToString(plain.getBytes(StandardCharsets.UTF_8));
// cursor is "c2VhcmNoOjEw"

String back = new String(Base64.getUrlDecoder().decode(cursor), StandardCharsets.UTF_8);
// back is "search:10"; a string that is not base64 throws IllegalArgumentException
```

1. Base64 is not secrecy: anyone can decode it. It only makes the cursor one safe token that nobody is
   tempted to edit.
2. The URL-safe alphabet without padding (`-` and `_`, no `=`) keeps the cursor easy to copy into JSON, a URL or a log.
3. The service is inside the cursor, so Opsdesk can tell when a cursor is used for the wrong question.
:::

:::step{type=task task=cursor_pages title="Your turn: pages of past incidents" file="06-pagination/src/main/java/com/opsdesk/HistoryTools.java" line="27-30"}
Open `HistoryTools.java`, a new class for looking back. Add a read-only tool `incident_history(Service service, String
cursor)` returning `CallToolResult`:

1. `cursor` is optional (`required = false`): the first page has none.
2. Take `history.resolved(service.id())` from the cursor's position, `HistoryStore.PAGE_SIZE` at a time. One line per
   incident, starting with its id, like `INC-2029 SEV3 resolved 2026-11-30: UPI payments not confirmed`.
3. When more remain, end with: `More: call incident_history again with cursor "<cursor>".` The cursor holds the service
   and the next position, base64-encoded. On the last page, say that is all.
4. A cursor that does not decode, or holds another service, gets `Results.error` saying how to start again.
5. Write the description so a model knows to pass the cursor back unchanged.

Restart Opsdesk. Captured in this lab with the finished code, the first page of checkout:

```text
checkout: 64 resolved incidents, newest first. Showing 1 to 10.
INC-2029 SEV3 resolved 2026-11-30: UPI payments not confirmed
INC-2022 SEV4 resolved 2026-11-27: Cart totals wrong after a coupon
...
INC-2002 SEV3 resolved 2026-11-15: Card payments slow for some shops
More: call incident_history again with cursor "Y2hlY2tvdXQ6MTA".
```

(Eight lines left out, marked `...`.) The last page, and search's cursor `c2VhcmNoOjEw` used for checkout:

```text
checkout: 64 resolved incidents, newest first. Showing 61 to 64.
INC-1879 SEV3 resolved 2026-09-07: Checkout page blank on old phones
INC-1872 SEV4 resolved 2026-09-03: Card payments slow for some shops
INC-1871 SEV4 resolved 2026-09-03: Card payments slow for some shops
INC-1870 SEV1 resolved 2026-09-02: Card payments slow for some shops
That is all 64.
{"content":[{"type":"text","text":"That cursor does not belong to checkout's history. Pass back the cursor from the previous page unchanged, or leave cursor out to start from the first page."}],"isError":true}
```

Press **Check**. It walks every page of checkout's history like a client, then tries a made-up cursor and search's.
:::

:::step{type=concept title="Answers sized to the question" file="06-pagination/src/main/java/com/opsdesk/TimelineStore.java" line="15-25"}
Pages fix long **lists**. A single answer can be too big too: INC-2041's timeline is one incident, but 210 entries.

A rough rule for English text: **one token is about four characters**. So:

| Answer | Characters | About |
|---|---|---|
| INC-2041's 5 key events | 466 | 120 tokens |
| a detailed answer within Opsdesk's budget | 3,920 | 1,000 tokens |
| the whole timeline | 17,410 | 4,350 tokens |

Anthropic's engineering guide "Writing effective tools for agents" (September 2025) recommends two habits, and this task
uses both:

1. **Let the caller choose the detail.** A `response_format` parameter with values like concise and detailed. In the
   guide's Slack example, the detailed answer was 206 tokens and the concise one 72. Opsdesk's `Detail` enum (`CONCISE`,
   `DETAILED`) does this, with concise as the default, because most questions need only the key events.
2. **Put a ceiling on the answer, and say so when you hit it.** The guide notes that Claude Code limits a tool result to
   25,000 tokens by default. A server should not lean on a host's limit: cut the answer itself, and tell the model what
   was cut and how to get the rest. A silent cut is worse than none, because the model believes it has seen everything.

Open `TimelineStore.java`: each `Entry` has a time, a text, and `key` (true for the events a summary needs); `line()`
writes it as one line; `BUDGET` is 4,000 characters. The full timeline is already a resource,
`opsdesk://incidents/{id}/timeline`, for the rare reader who wants every line.

Check yourself: why name the resource in the note, instead of offering a third value, `FULL`? (The whole timeline is
rarely needed by a model. As a resource, a person or a host can open it, and the tool's answers stay small.)
:::

:::step{type=task task=token_budget title="Your turn: concise, detailed, and a budget" file="06-pagination/src/main/java/com/opsdesk/HistoryTools.java" line="32-35"}
Add a read-only tool `incident_timeline(String id, Detail detail)`:

1. `detail` is optional; left out, it means `CONCISE`.
2. `CONCISE`: only the key entries, one `line()` each, then a short note: how many key events of how many entries, and
   that `DETAILED` gives every one.
3. `DETAILED`: entries oldest first, adding lines while they fit in `TimelineStore.BUDGET` characters (leave room for the
   note). When some do not fit, end with how many were left out and the full timeline's resource, like
   `(164 more entries not shown: ... The full timeline is the resource opsdesk://incidents/INC-2041/timeline.)`
4. An unknown incident gets `Results.error`.

Restart Opsdesk. Captured in this lab with the finished code, the concise answer for INC-2041:

```text
09:12 Opened by an alert: card payment timeouts above 2% on checkout.
09:18 Acknowledged by the payments on-call engineer.
09:47 Suspected cause: checkout v413 lowered the gateway connection pool from 200 to 50.
10:05 Rollback of checkout to v412 proposed; waiting for the change freeze owner.
13:00 Update for leadership: about 4% of card payments fail; no data lost; rollback pending approval.
(5 key events of 210 entries. Ask with detail DETAILED for every one.)
```

And the end of the detailed one (46 entries and the note, 3,920 characters in all):

```text
10:32 Alert: 3.6% of card payments timed out in the last 2 minutes (threshold 2%).
10:34 Alert: 4.1% of card payments timed out in the last 2 minutes (threshold 2%).
(164 more entries not shown: answers are limited to 4000 characters. The full timeline is the resource opsdesk://incidents/INC-2041/timeline.)
```

The concise answer holds everything a postmortem needs, in an eighth of the detailed answer's size. And a value the enum does not have is
refused before your code runs, as in chapter 2. Captured, with `"detail":"FULL"`:

```text
Tool (incident_timeline) input validation failed: Validation failed: JSON schema validation errors: [/detail: does not have a value in the enumeration ["CONCISE", "DETAILED"]]
```

Press **Check**. It asks for INC-2041 concise and detailed, and INC-2044 detailed, whose whole timeline fits.
:::

:::step{type=history title="Sometimes a picture is the short answer"}
Size cuts the other way too. When an incident starts, every engineer at Kaveri Cloud asks for the same thing: "show me the
graph". One look at a service's error rate over the day answers what takes paragraphs in words: when it started, how bad
it is, whether the rollback helped. Opsdesk already has a tool for it, `error_rate_chart`, and it is worth reading how it
works, because MCP is not limited to text.

In 1858 Florence Nightingale had to convince the British government that most of its soldiers in the Crimean War had
died not of wounds but of diseases that better hospitals would have prevented. Tables had moved nobody. So she drew
this: each wedge is a month, and its area shows how many died of preventable disease (blue), of wounds (red), or of
other causes (black).

:::photo{src="/lesson-images/mcp-servers/nightingale-1858.webp" alt="Two circular wedge diagrams, mostly pale blue, with smaller red and black wedges, titled Diagram of the Causes of Mortality in the Army in the East" credit="Florence Nightingale" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Diagram_of_the_Causes_of_Mortality_in_the_Army_in_the_East._(IA_dr_diagram-of-the-causes-of-mortality-in-the-army-in-the-east-10563002).jpg"}
Florence Nightingale's diagram of the causes of death in the British army in the East, April 1854 to March 1856, from her 1858 report. A picture made the case that tables could not; it helped bring sanitary reform to army hospitals.
:::

A chart is not decoration. For the right question it is the fastest way to the answer.
:::

:::step{type=concept title="Since chapter 5: pictures in a JSON protocol" file="06-pagination/src/main/java/com/opsdesk/Charts.java" line="20-50"}
MCP messages are JSON, and JSON holds text, not bytes. So binary data travels as **base64**: the bytes written with 64
safe characters, four characters for every three bytes, about a third larger than the original
(`Base64.getEncoder().encodeToString(bytes)` in Java). Two places carry it:

| Where | Content type | Fields |
|---|---|---|
| a tool result | `ImageContent` (and `AudioContent`) | `data` (base64), `mimeType` (`image/png`) |
| a resource | `BlobResourceContents`, instead of text | `uri`, `mimeType`, `blob` (base64) |

Open `Charts.java`: `lineChart(title, values)` draws a line chart with plain Java and returns PNG bytes.
`error_rate_chart` in `IncidentTools.java` returns that image **and** a text alternative with the facts it shows
(many models cannot see images, some hosts do not show them, and a screen reader only reads text). And the image is
small, 480 by 200: a model pays for an image in context, as it does for text. Here is what it returns for checkout,
decoded:

:::photo{src="/lesson-images/mcp-servers/opsdesk-error-chart.png" alt="A line chart titled checkout error rate, 3 December, flat near zero until a sharp rise around 09:00 that stays high for the rest of the day" credit="Opsdesk, captured in this lab" license="Own work" source="this course"}
The PNG returned by error_rate_chart for checkout, decoded from its base64. Under 6 KB: enough to read a trend, cheap in a model's context.
:::

The screenshots engineers attach to incidents are binary too, but they are not answers to questions: they are documents
that belong to an incident, so they are **resources**. `OpsdeskResources.screenshot` serves them through the template
`opsdesk://incidents/{id}/screenshot`, returning a `ReadResourceResult` that holds `BlobResourceContents`. Captured in
this lab, reading INC-2041's (the blob by its length), then INC-2030's, which has none:

```text
{"uri":"opsdesk://incidents/INC-2041/screenshot","mimeType":"image/png","blob_length":6240}
"No screenshot for INC-2030. Incidents with a screenshot: INC-2041, INC-2043."
```

Check yourself: why does `error_rate_chart` return text as well as the image? (Models that cannot read images, hosts
that do not show them, and screen readers all get the same facts from the text.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A client reading `incident_history` notices the cursor `Y2hlY2tvdXQ6MTA` decodes to `checkout:10`. Should it build the
cursor for page 4 itself, as `checkout:30`?
:::
- [ ] Yes, it saves a request
- [x] No: cursors are opaque, and the server may change what they mean at any time
- [ ] Only if the page size is 10
:::explain
The specification says clients must not parse or build cursors. Opsdesk could switch to "after INC-2002" tomorrow; a
client that built its own cursors would break, and a client that passed them back would not notice.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A tool cuts its answer at a budget but adds no note. What goes wrong?
:::
- [ ] Nothing; shorter is always better
- [x] The model believes it saw everything, and answers from a part as if it were the whole
- [ ] The client refuses the result
:::explain
An honest cut says what was left out and where the rest is. Then the model can say "the first 46 entries show..." or
read more, instead of drawing conclusions from a fragment it thinks is complete.
:::
:::

:::step{type=deep-dive title="Go deeper: paging and budgets in practice"}
- **Offsets drift.** Opsdesk's cursor holds a position (item 10). If a new incident arrived between two pages, every item
  would shift by one, and the client would see one incident twice. Real servers often put the last item's key in the
  cursor instead ("after INC-2002"), as databases do with keyset pagination. Clients cannot tell the difference, which
  is the point of opaque cursors.
- **Sign cursors you cannot trust.** A cursor can carry filters, a tenant or a position. If a changed cursor could show
  someone else's data, sign it (an HMAC) or keep its meaning on the server.
- **Which part to keep.** Opsdesk keeps the oldest entries because a postmortem reads from the start. A "what is
  happening now?" tool would keep the newest. Decide per tool.
- **Filters beat pages.** A model that needs checkout's SEV1s should not page through 64 incidents. A `minSeverity`
  filter (chapter 2) or a date range (chapter 3) is the better answer; pages are for when the list is still long.
- **The 2026 protocol** keeps cursors for the list methods and adds caching hints to list results (`ttlMs`,
  `cacheScope`), so clients re-read lists less often. Chapter 12 uses them.
- **Spec and docs:** MCP specification, "Server Utilities: Pagination"; Anthropic, "Writing effective tools for agents"
  (2025).
:::

:::step{type=recap}
You can now:

- explain MCP's cursor pagination: the server's page size, `nextCursor`, opaque cursors, and an error for a bad one;
- page a long list inside a tool, with a cursor that belongs to its question;
- estimate an answer's tokens from its characters, and why every token is paid for again on every turn;
- offer concise and detailed answers, keep a budget, and say honestly what was left out and where it is;
- read how images and binary resources travel as base64, always with a text alternative.

Next, chapter 7: asking the person before a risky change.
:::
