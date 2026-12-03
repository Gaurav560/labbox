:::step{type=story title="The export nobody could watch"}
A colleague added `export_logs` to Opsdesk in a hurry: it collects a service's logs for the last few hours of 3 December,
so the assistant can say what happened. It works. Two things about it are wrong, and both are about **telling people
what is going on**.

First, it is slow. Every hour of logs comes from cold storage, so 24 hours take about a second here, and minutes in a
real company. The engineer's assistant shows a spinner and nothing else. Is it stuck? Should they cancel?

Second, it reports to the people who run Opsdesk with `println`. Captured in this lab, what one export of one hour of
checkout wrote to the server's output:

```text
export_logs checkout 1h
warning in export: 23:00:00 WARN  gateway timeout for order KC-81380 (card 5555 5555 5555 4444) after 30000 ms
warning in export: 23:07:49 WARN  gateway timeout for order KC-81387 (card 5555 5555 5555 4444) after 30000 ms
warning in export: 23:14:38 WARN  gateway timeout for order KC-81394 (card 5555 5555 5555 4444) after 30000 ms
```

(Four of its ten lines.) Card numbers, in logs that are kept for months and read by many people. (They are the
industry's well-known test numbers here; in production they would be real.) And the same card numbers go to the model in
the tool's result.

:::mission
Make `export_logs` report progress as it reads each hour, so a client can show a real progress bar; then replace its
`println`s with one safe log line per export, and mask card numbers before anything leaves the tool.
:::
:::

:::step{type=history title="Where the word log comes from"}
On a sailing ship, speed was measured with a **chip log**: a weighted piece of wood (the log) tied to a long line with
knots at regular spaces. A sailor threw it over the stern and counted how many knots ran out while a sand glass emptied.
That count is why a ship's speed is still given in **knots**. The result went into the ship's **log book** every hour,
with the wind, the sails set and anything that happened.

:::photo{src="/lesson-images/mcp-servers/ship-log-1827.webp" alt="A newspaper column headed Narrative of the loss of His Majesty's ship Nimrod, with entries like 12.30, 1.50 and 8.20 followed by what was done to the sails in a gale" credit="Samuel Sparshott; printed in the Sun (London), 30 January 1827" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Log_of_HMS_Nimrod_13-15_January_1827_(1).JPG"}
The log of HMS Nimrod for 13 January 1827, printed in a London newspaper after the ship was lost in a storm. Every entry starts with its time and says one thing that happened. Good server logs still follow that form.
:::

Software borrowed both words. A log is a timestamped record of what a program did, kept for the people who run it. The
rules a ship's officer followed still hold: write what matters, with the time, so a stranger can read it later. Nobody
copied the cargo manifest into the log.
:::

:::step{type=concept title="Progress: a token and a counter" file="11-progress-and-logs/src/main/java/com/opsdesk/ExportTools.java" line="26-29"}
MCP's progress works like this (the specification's "Progress" page, the same in today's protocol and in 2026-07-28):

1. A client that wants progress adds a **progress token** to its request, in `_meta`:
   `"_meta": {"progressToken": "export-1"}`. The client chooses the token.
2. While the work runs, the server sends `notifications/progress` with that token, a `progress` value, and optionally
   a `total` and a `message`.
3. `progress` **must go up** with every notification, even if there is no total.
4. With no token, the server sends nothing. The client did not ask.

On Streamable HTTP these notifications travel in the same response stream as the result, before it: that is why the
`Accept` header from chapter 2 includes `text/event-stream`.

In Spring AI, a tool method that wants to talk to the client while it runs takes a `McpSyncRequestContext` parameter.
Spring AI fills it in, and does not list it in the tool's input schema: the model never sees it. One of its methods:

```java
ctx.progress(p -> p.progress(2).total(6).message("Read hour 2 of 6"));
```

We tried it in this lab: when the request has no progress token, this call sends nothing, but Spring AI logs a warning
each time, captured from Opsdesk's log:

```text
WARN 80 --- [opsdesk] [boundedElastic-1] o.s.a.m.a.c.DefaultMcpSyncRequestContext : Progress notification not supported by the client!
```

A 24-hour export would write that 24 times. So report progress only when the client asked: the token is in
`ctx.requestMeta()`, under `progressToken`.

Check yourself: why does the client, not the server, choose the token? (A client may have several requests running at
once. Its own token tells it which progress bar to move.)
:::

:::step{type=task task=export_progress title="Your turn: progress, hour by hour" file="11-progress-and-logs/src/main/java/com/opsdesk/ExportTools.java" line="26-29"}
In `ExportTools.java`:

1. Add a first parameter `McpSyncRequestContext ctx` to `exportLogs` (import
   `org.springframework.ai.mcp.annotation.context.McpSyncRequestContext`).
2. Before the loop, find out whether the client wants progress:
   `boolean wantsProgress = ctx.requestMeta() != null && ctx.requestMeta().get("progressToken") != null;`
3. After each hour is read, if it does, report it: `progress` is the number of hours done, `total` is `hours`, and the
   `message` says which hour, like `Read hour 2 of 6`. (A lambda needs a final variable: compute `int done = ...` inside
   the loop.)

Restart Opsdesk and send a request with a progress token:

```bash run
cd /workspace/11-progress-and-logs && bash wire.sh export_logs '{"service":"CHECKOUT","hours":3}'
```

`wire.sh` sends no progress token, so it prints only the result's text. Captured in this lab with the finished code, the whole response stream of a request
with `"_meta":{"progressToken":"export-1"}`:

```text
{"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"export-1","progress":1.0,"total":3.0,"message":"Read hour 1 of 3","_meta":{}}}
{"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"export-1","progress":2.0,"total":3.0,"message":"Read hour 2 of 3","_meta":{}}}
{"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"export-1","progress":3.0,"total":3.0,"message":"Read hour 3 of 3","_meta":{}}}
{"content":[{"type":"text","text":"Exported 225 lines of checkout logs (the last 3 hours of 3 December); 45 card numbers masked. The last five:\n..."}],"isError":false}
```

(The result's last five lines are cut, marked `...`; the masking comes in the next task.) Three notifications, then the
result. The colleague's version sent the result alone. Press **Check**. It exports 6 hours with a progress token and reads
every notification.
:::

:::step{type=concept title="Logs for the people who run the server" file="11-progress-and-logs/src/main/java/com/opsdesk/Redact.java" line="1-21"}
A server has two audiences, and they need different things:

| Audience | Gets | Through |
|---|---|---|
| the person and the model using the tool | the result, and progress | the MCP response |
| the people who run Opsdesk | what the server did, when, and how it went | the server's logs |

`println` is the wrong tool for the second. It has no level (is this a warning or a note?), no time, no name of the class
that wrote it, and it cannot be turned down or sent elsewhere. A **logger** (SLF4J, which Spring Boot sets up for you,
with Logback behind it) has all four. One more reason matters for MCP in particular: a **stdio** server (chapter 14)
uses stdout for the protocol itself, so one stray `println` corrupts the conversation. A logger can be pointed at stderr
or a file with one setting; a `println` cannot.

Three habits make logs safe:

1. **Log a summary, not the data.** One line per export with counts (`lines=1719 warnings=135`) tells the operators
   everything; a line per warning floods the logs, and log storage is paid for by the gigabyte.
2. **Never log secrets or personal data.** Card numbers, passwords, tokens and customers' details do not belong in logs.
   (PCI DSS, the card industry's security standard, requires full card numbers to be unreadable wherever they are
   stored, and logs are storage.)
3. **Clean data before it leaves.** The tool's result goes into a model's context and the assistant's history. Mask
   before returning, too.

Open `Redact.java`: `Redact.cards(text)` replaces every card number with its last four digits, like `card **** 4444`.

**And MCP's own logging?** Today's protocol also lets a server send log messages to the client (`notifications/message`,
with levels the client can raise or lower via `logging/setLevel`). Spring AI advertises it on every server; Opsdesk's
capabilities, captured in this lab:

```text
{"completions":{},"logging":{},"prompts":{"listChanged":true},"resources":{"subscribe":false,"listChanged":true},"tools":{"listChanged":true}}
```

We tried it in a copy of Opsdesk with `ctx.info(...)` and `ctx.log(...)`. Captured, the response stream of one call:

```text
{"jsonrpc":"2.0","method":"notifications/message","params":{"level":"info","logger":"server","data":"Export of checkout started"}}
{"jsonrpc":"2.0","method":"notifications/message","params":{"level":"warning","logger":"opsdesk.export","data":"279 card numbers masked","_meta":{}}}
{"content":[{"type":"text","text":"done"}],"isError":false}
```

After `logging/setLevel` with `warning`, the info message no longer arrived: Spring AI filters by the client's level for
you. But the **2026-07-28 specification deprecates this feature**: it says new implementations should not adopt it, and
should log to stderr (for stdio) or use OpenTelemetry (chapter 27) instead. So Opsdesk does not use it. Your logs go where
the operators look: the server's logger.

Check yourself: the colleague's line `warning in export: ... (card 5555 5555 5555 4444) ...` breaks which habits? (All
three: one line per warning, a card number, and it went out unmasked.)
:::

:::step{type=task task=safe_logging title="Your turn: one safe log line" file="11-progress-and-logs/src/main/java/com/opsdesk/ExportTools.java" line="33-46"}
In `exportLogs`:

1. Add a logger to the class:
   `private static final Logger log = LoggerFactory.getLogger(ExportTools.class);` (from `org.slf4j`).
2. Remove every `println`. Instead, count while you read (lines, warnings, card numbers masked), and after the loop
   log **one** line at INFO with the service, the hours and the counts.
3. Pass every line through `Redact.cards` before adding it, and count the lines it changed.
4. Put the masked count in the result too, so the person knows.

Restart Opsdesk and export 24 hours of checkout. Captured in this lab with the finished code, the server's log line:

```text
2026-12-03T19:56:59.016Z  INFO 857 --- [opsdesk] [nio-8080-exec-3] com.opsdesk.ExportTools                  : export_logs service=checkout hours=24 lines=1719 warnings=135 cardNumbersMasked=279
```

One line, instead of 135 `warning in export` lines, with the time, the level and the class added by the logger. And the
end of a 3-hour export's result:

```text
23:56:32 WARN  gateway timeout for order KC-81436 (card **** 4444) after 30000 ms
```

Press **Check**. It looks for `println` in your code, exports 24 hours of checkout while recording every log event, and
searches the logs and the result for card numbers.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Opsdesk's code calls `ctx.progress(...)` for every hour. A client calls `export_logs` without a progress token. What
happens?
:::
- [ ] The call fails: progress needs a token
- [x] No progress notifications are sent; the result arrives as usual
- [ ] Progress is sent with an empty token
:::explain
Progress is opt-in for the client. We tried it in this lab: without a token, Spring AI's `ctx.progress` sends nothing
(and logs a warning, which is why Opsdesk checks for the token first).
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why log `cardNumbersMasked=279` instead of the 279 lines that had card numbers?
:::
- [ ] Log lines have a length limit
- [x] Operators need to know it happened and how often; the lines would put card numbers, and a flood of text, in the logs
- [ ] SLF4J cannot log long messages
:::explain
A count answers the operator's question ("is the payment library still logging card numbers?") without keeping the
data. If someone needs the details, they can look at the source system, which is protected for that.
:::
:::

:::step{type=deep-dive title="Go deeper: progress and logs in practice"}
- **How often to report.** The specification asks both sides to rate-limit progress. Once per meaningful step (an hour
  of logs) or once a second, whichever is less often; not once per line.
- **Unknown totals.** If you do not know how much work is left, send `progress` without `total`. It must still go up.
- **Progress is not cancel.** A client that gives up sends `notifications/cancelled`; on Streamable HTTP in the
  2026-07-28 specification, closing the response stream is the cancel. Chapter 21 handles cancellation for long jobs.
- **Structured logs.** `key=value` pairs (or JSON log output) make logs searchable: "every export with
  cardNumbersMasked above 0" is one query. Spring Boot can write JSON logs with `logging.structured.format.console`.
- **Traces beat logs for requests.** One export is one tool call; chapter 27 records it as an OpenTelemetry span, with
  its duration and outcome, which is what the 2026 specification recommends instead of protocol logging.
- **Spec and docs:** MCP specification 2025-11-25, "Utilities: Progress" and "Server Utilities: Logging"; 2026-07-28,
  "Deprecated features" (Logging, SEP-2577); Spring AI reference, "MCP Annotations" (`McpSyncRequestContext`).
:::

:::step{type=recap}
You can now:

- report progress from a long tool with `McpSyncRequestContext`: a client's token, values that go up, a total and a
  message;
- explain why progress is opt-in, and how it travels in the response stream before the result;
- log for operators with SLF4J: one summary line with counts, no `println`, no secrets;
- mask sensitive data before it reaches a log or a model;
- explain MCP's own logging, and why the 2026 specification deprecates it.

Next, chapter 12: asking the person a question in the middle of a tool call, before Opsdesk rolls back production.
:::
