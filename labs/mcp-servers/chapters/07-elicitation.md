:::step{type=story title="Who said yes?"}
In chapter 4 you made `rollback_deploy` honest: it is labelled destructive, so a careful host asks the engineer before
calling it. But "a careful host" is the weak part. Some hosts ask; some let the engineer turn asking off; some agents run
with no person watching at all. And a host's question is generic: "Allow rollback_deploy?" It does not say **which**
version will run afterwards.

Kaveri Cloud has two rules for production:

1. **The engineer confirms every rollback**, knowing exactly what will change.
2. During the **festival sale change freeze** (1 to 7 December, checkout and payments-api), **the change manager
   approves** each change first, in the company's approval system, a web page.

Neither rule can be left to the model: it is the one asking to act. Opsdesk itself must ask the person, in the middle
of the tool call. MCP calls this **elicitation**: the server asks the client to ask the user.

:::mission
Make `rollback_deploy` ask the engineer to confirm with a form, and handle every answer (accept, decline, cancel, and no
answer at all) and clients that cannot ask; then, during the freeze, send the engineer to the change approval page with a
URL elicitation, and go on only once exactly this change is approved.
:::
:::

:::step{type=history title="An order is not done until it is answered"}
On a steamship, the officer on the bridge could not reach the engines. Orders went down by **engine order telegraph**:
the officer moved the handle to, say, HALF ASTERN; a bell rang in the engine room, and a pointer there moved to the
same words. The engineers then moved **their** handle to match, which moved a second pointer on the bridge. Until the
two pointers agreed, the order had not been accepted.

:::photo{src="/lesson-images/mcp-servers/engine-order-telegraph.webp" alt="A polished brass engine order telegraph on a ship's bridge, its dial marked Stop, Stand by, Dead slow, Slow, Half and Full, ahead and astern" credit="TedColes" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Engine_order_telegraph_close-up.jpg"}
One of the engine order telegraphs on the bridge of RMS Queen Mary (1936), now a museum ship in Long Beach, California. The engine room had to answer every order on its own telegraph before the bridge knew it was understood.
:::

Elicitation gives a server the same loop: before a change, the person who is responsible sees exactly what will happen,
and answers.
:::

:::step{type=concept title="Since chapter 6: a tool that talks while it works" file="07-elicitation/src/main/java/com/opsdesk/ExportTools.java" line="31-58"}
Asking the person means talking to the client **during** a tool call. Opsdesk already does a simpler kind of that, and it
is the place to start. Open `ExportTools.java`: `export_logs` collects a service's logs for the last few hours of 3
December, so the assistant can say what happened. Every hour comes from cold storage: about a second for 24 hours here,
minutes in a real company. Without help, the engineer's assistant shows a spinner and nothing else.

Its first parameter is `McpSyncRequestContext ctx`. Spring AI fills it in and leaves it out of the input schema (the
model never sees it); it is the tool's line back to the client. `export_logs` uses it for **progress** (the
specification's "Progress" page):

1. A client that wants progress adds a **progress token** to its request: `"_meta": {"progressToken": "export-1"}`.
2. While the work runs, the server sends `notifications/progress` with that token, a `progress` value that **must go
   up**, and optionally a `total` and a `message`.
3. With no token, the server sends nothing. (Line 39 checks `ctx.requestMeta()` first: Spring AI would otherwise log a
   warning for every report nobody asked for.)

On Streamable HTTP the notifications travel in the same response stream as the result, before it: the reason every
request accepts `text/event-stream`. Watch it. Stop the Opsdesk of chapter 6 with **Ctrl+C** in the first tab, and start
this chapter's Opsdesk there:

```bash run
cd /workspace/07-elicitation && mvn -q -o spring-boot:run
```

(If the old one keeps running, the new one ends with `Port 8080 was already in use`.) In the second tab, export the last 3
hours with a progress token (`cut` shortens the long last line):

```bash run
cd /workspace/07-elicitation && bash rpc.sh tools/call '{"name":"export_logs","arguments":{"service":"CHECKOUT","hours":3},"_meta":{"progressToken":"export-1"}}' | cut -c1-205
```

```text
{"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"export-1","progress":1.0,"total":3.0,"message":"Read hour 1 of 3","_meta":{}}}
{"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"export-1","progress":2.0,"total":3.0,"message":"Read hour 2 of 3","_meta":{}}}
{"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"export-1","progress":3.0,"total":3.0,"message":"Read hour 3 of 3","_meta":{}}}
{"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"Exported 225 lines of checkout logs (the last 3 hours of 3 December); 45 card numbers masked. The last five:\n23:56:32 INFO  order KC-8
```

Check yourself: why does the client, not the server, choose the progress token? (A client may have several requests
running at once; its own token tells it which progress bar to move.)
:::

:::step{type=concept title="One log line, and no card numbers" file="07-elicitation/src/main/java/com/opsdesk/ExportTools.java" line="43-60"}
`export_logs` has a second audience: the people who run Opsdesk. They get **one** log line per export, from an SLF4J logger,
with counts instead of the data (line 59). And every line of the exported logs passes through `Redact.cards` before it goes
anywhere, so a card number becomes `card **** 4444` (line 45).

Look at the first tab, where Opsdesk writes its log. Captured in this lab for the export of 3 hours that you just made:

```text
2026-12-23T21:27:25.931Z  INFO 448 --- [opsdesk] [nio-8080-exec-8] com.opsdesk.ExportTools                  : export_logs service=checkout hours=3 lines=225 warnings=27 cardNumbersMasked=45
```

Three habits are behind that line: log a summary, not the data (log storage is paid for by the gigabyte); never log
secrets or personal data (PCI DSS, the card industry's standard, requires card numbers to be unreadable wherever they
are stored, and logs are storage); and clean data before it leaves, in the result too, because that goes into a model's
context. And never `println`: it has no level and no time, and on a **stdio** server (chapter 9) stdout carries the
protocol itself, so one stray line corrupts the conversation.

:::photo{src="/lesson-images/mcp-servers/ship-log-1827.webp" alt="A newspaper column headed Narrative of the loss of His Majesty's ship Nimrod, with entries like 12.30, 1.50 and 8.20 followed by what was done to the sails in a gale" credit="Samuel Sparshott; printed in the Sun (London), 30 January 1827" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Log_of_HMS_Nimrod_13-15_January_1827_(1).JPG"}
The log of HMS Nimrod for 13 January 1827, printed in a London newspaper after the ship was lost in a storm. Every entry starts with its time and says one thing that happened. Good server logs still follow that form; nobody copied the cargo manifest into the log.
:::

MCP once had its own way to send log messages to the client (`notifications/message`, with `logging/setLevel`), and
Spring AI still advertises it (`"logging":{}` in the capabilities). The **2026-07-28 specification deprecates it** and
says to log to stderr or use OpenTelemetry instead, so Opsdesk does not use it.

Check yourself: a colleague wants the exported lines in Opsdesk's own log too, "to be safe". What do you answer? (No. The log
would repeat thousands of lines that are stored already, and the first line that `Redact` misses puts a card number into it.)
:::

:::step{type=concept title="Elicitation: the server asks the person" file="07-elicitation/src/main/java/com/opsdesk/RollbackConfirmation.java" line="1-5"}
Elicitation was added in the 2025-06-18 specification; 2025-11-25 added a second mode. The flow, in the middle of a
`tools/call`:

1. The server sends the client a **request** of its own, `elicitation/create`, with a message and what it wants.
2. The client shows it to the person, who answers.
3. The client sends the answer back; the tool continues.

The answer has one of three **actions**, and each means something different:

| Action | The person | A good server |
|---|---|---|
| `accept` | submitted the form | uses the data (here: rolls back if `confirm` is ticked) |
| `decline` | said no, explicitly | does nothing, and says so; does not ask again |
| `cancel` | closed it without choosing | does nothing, and says so; may ask later |

The rules that matter here, from the specification:

- A client that can elicit **declares** it: `"capabilities": {"elicitation": {"form": {}, "url": {}}}`. A server must
  not send a mode the client did not declare.
- **Form mode** asks for a flat object of simple fields (strings, numbers, booleans, enums), described by a JSON Schema.
  Servers must not use it for sensitive information such as passwords.
- **URL mode** sends the person to a web page instead, for anything that must not pass through the client: a login,
  a payment, an approval in another system.

In Spring AI, a tool method with a `McpSyncRequestContext` parameter (as in `export_logs`) can call
`ctx.elicit(e -> e.message("..."), RollbackConfirmation.class)`. Spring AI builds the form's schema from the record, and
returns a `StructuredElicitResult` with `action()` and `structuredContent()`, the record filled in. `ctx.elicitEnabled()`
says whether this client declared elicitation at all.

**How long may a person think?** The tool call stands still until the answer comes, and Spring AI's server waits only 20
seconds. That is short for somebody who reads the question first. We tried it with an earlier version of `rollback_deploy` and
an engineer who said nothing. After 20 seconds nothing was rolled back, and the model got the words of a Java exception:

```text
java.util.concurrent.TimeoutException: Did not observe any item or terminal signal within 20000ms in 'source(MonoCreate)' (and no fallback has been configured)
```

Two things repair that:

1. **More time.** This chapter's `application.properties` says `spring.ai.mcp.server.request-timeout=5m`. (Is the line missing
   in your file? Then you began this chapter before we added it. Write it in.)
2. **Words for the silence.** Five minutes end too: the engineer went to a meeting, or closed the laptop. Then `ctx.elicit`
   throws an exception. The tool catches it and answers with an error that says what did not happen.

The client has a clock of its own for every tool call. Chapter 10 comes back to it.

Check yourself: why should the question name the versions ("from v413 to v412") and not just say "Roll back checkout?"
(The person must know exactly what they approve. A vague question gets a reflex yes.)
:::

:::step{type=example title="Worked example: what the client receives"}
Only to read; it is not in your project. A tool that calls a team lead's phone, at any hour. Waking somebody up deserves a
question first:

```java
public record PageConfirmation(boolean confirm) {}

@McpTool(name = "page_lead", title = "Page a team lead", description = "Calls a team lead's phone, at any hour.")
public CallToolResult pageLead(McpSyncRequestContext ctx, @McpToolParam(description = "The team, like payments") String team) {
    if (!ctx.elicitEnabled()) {
        return Results.error("Nobody was paged: this client cannot ask the engineer first.");
    }
    StructuredElicitResult<PageConfirmation> answer;
    try {
        answer = ctx.elicit(e -> e.message("Page the " + team + " lead now? It is 02:10 at night."), PageConfirmation.class);
    } catch (RuntimeException e) {
        return Results.error("Nobody was paged: the engineer did not answer.");
    }
    return switch (answer.action()) {
        case DECLINE -> Results.ok("Nobody was paged: the engineer said no.");
        case CANCEL -> Results.ok("Nobody was paged: the engineer closed the question.");
        case ACCEPT -> answer.structuredContent().confirm()
                ? Results.ok("The " + team + " lead was paged.")
                : Results.ok("Nobody was paged: the engineer did not tick confirm.");
    };
}
```

We added it to a copy of Opsdesk, and called it with `answer.sh`, a script in this chapter's folder. It is a client that
can be asked: it declares elicitation, calls a tool, and answers the question as you tell it to. (In chapter 10 your own
Java client does that.) `<-` is a message from Opsdesk, `->` is the answer that goes back. Captured in this lab, with the
answers `accept` and `decline`:

```text
<- {"jsonrpc":"2.0","method":"elicitation/create","id":"632f5a01-b4d6-4e9b-b60e-23dfc9bda475-0","params":{"message":"Page the payments lead now? It is 02:10 at night.","requestedSchema":{"type":"object","properties":{"confirm":{"type":"boolean"}},"required":["confirm"]},"_meta":{},"mode":"form"}}
-> {"jsonrpc":"2.0","id":"632f5a01-b4d6-4e9b-b60e-23dfc9bda475-0","result":{"action":"accept","content":{"confirm":true}}}
<- {"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"The payments lead was paged."}],"isError":false}}
<- {"jsonrpc":"2.0","method":"elicitation/create","id":"33c14cf3-33ab-43d5-ac07-7717de083a1f-0","params":{"message":"Page the payments lead now? It is 02:10 at night.","requestedSchema":{"type":"object","properties":{"confirm":{"type":"boolean"}},"required":["confirm"]},"_meta":{},"mode":"form"}}
-> {"jsonrpc":"2.0","id":"33c14cf3-33ab-43d5-ac07-7717de083a1f-0","result":{"action":"decline"}}
<- {"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"Nobody was paged: the engineer said no."}],"isError":false}}
```

And with the answer `silence`: the same question, nobody answers, and when the server's clock runs out:

```text
<- {"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"Nobody was paged: the engineer did not answer."}],"isError":true}}
```

1. The server sent a **request** (it has an `id`) inside the response stream of the client's `tools/call`: MCP is
   two-way. The answer carries the same `id`.
2. `requestedSchema` was built from the record `PageConfirmation`: one required boolean. A host draws it as a checkbox.
3. Only after the answer did the tool finish and send its result, with the `id` 2 of the original call.
4. "Accept" only means that the form was sent. Whether the box was ticked is in `structuredContent()`, the filled-in record.
5. "No" and "cancel" are normal results: the tool did its work, and the person decided. Silence is an error result
   (`isError: true`): the tool could not find out what the person wants.
:::

:::step{type=task task=confirm_rollback title="Your turn: confirm before production" file="07-elicitation/src/main/java/com/opsdesk/IncidentTools.java" line="169-187"}
`rollback_deploy` still acts without asking. Make it ask first. For that, its method needs the request context as well.

1. A client that cannot ask the engineer: nothing is rolled back, and an error says so, and why.
2. Every other client is asked, with the form `RollbackConfirmation`. The question says exactly what will happen: the
   service, the version that runs now, the version it goes back to, and the reason that was given.
3. The rollback happens only when the engineer accepts **and** has ticked `confirm`. In the three other cases (decline,
   cancel, accept without the tick) the tool returns a normal result: it says that nothing changed, and which version still
   runs.
4. When no answer comes, nothing is rolled back either. The tool returns an error in your own words, not in Java's, and it
   too names the version that still runs.

Stop Opsdesk with **Ctrl+C** in the first tab, and start it again:

```bash run
cd /workspace/07-elicitation && mvn -q -o spring-boot:run
```

In the second tab, let the engineer decline, then accept. After that, `wire.sh` asks for a rollback: it is a client that
declares nothing, so it cannot be asked:

```bash run
cd /workspace/07-elicitation
bash answer.sh decline rollback_deploy '{"service":"STOREFRONT","reason":"INC-2036 slow shop pages"}'
bash answer.sh accept rollback_deploy '{"service":"STOREFRONT","reason":"INC-2036 slow shop pages"}'
bash wire.sh rollback_deploy '{"service":"SEARCH","reason":"INC-2044 stale prices"}'
```

Captured in this lab with the finished code (the long ids are new in every run):

```text
<- {"jsonrpc":"2.0","method":"elicitation/create","id":"0caa8a96-7e28-4530-8051-fa1e42f6bfba-0","params":{"message":"Roll storefront back from v302 to v301 in production? Reason: INC-2036 slow shop pages","requestedSchema":{"type":"object","properties":{"confirm":{"type":"boolean"}},"required":["confirm"]},"_meta":{},"mode":"form"}}
-> {"jsonrpc":"2.0","id":"0caa8a96-7e28-4530-8051-fa1e42f6bfba-0","result":{"action":"decline"}}
<- {"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"Not rolled back: the engineer declined. storefront still runs v302. Do not try again unless they ask."}],"isError":false}}
<- {"jsonrpc":"2.0","method":"elicitation/create","id":"e3e0bebf-115a-4850-bf6f-f939d40b4ab5-0","params":{"message":"Roll storefront back from v302 to v301 in production? Reason: INC-2036 slow shop pages","requestedSchema":{"type":"object","properties":{"confirm":{"type":"boolean"}},"required":["confirm"]},"_meta":{},"mode":"form"}}
-> {"jsonrpc":"2.0","id":"e3e0bebf-115a-4850-bf6f-f939d40b4ab5-0","result":{"action":"accept","content":{"confirm":true}}}
<- {"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"storefront rolled back from v302 to v301."}],"isError":false}}
Nothing was changed: rolling back search in production needs the engineer's confirmation, and this client cannot ask for it. Ask the engineer to roll back from the deploy console instead.
```

`answer.sh` knows two more answers: `cancel`, and `unticked`, which sends the form without the tick. Try them with search.
When nothing happened, your result says so clearly; otherwise the model could report a rollback that never took place.

And an engineer who does not answer? Nobody wants to wait five minutes for that here. Stop Opsdesk with **Ctrl+C**, and start
it once with a clock of 3 seconds. (A setting on the command line wins over the file.)

```bash run
cd /workspace/07-elicitation && mvn -q -o spring-boot:run -Dspring-boot.run.arguments=--spring.ai.mcp.server.request-timeout=3s
```

In the second tab:

```bash run
cd /workspace/07-elicitation && bash answer.sh silence rollback_deploy '{"service":"SEARCH","reason":"INC-2044 stale prices"}'
```

```text
<- {"jsonrpc":"2.0","method":"elicitation/create","id":"501104d2-8111-4fa6-9bd4-c5ab96ce3987-0","params":{"message":"Roll search back from v151 to v150 in production? Reason: INC-2044 stale prices","requestedSchema":{"type":"object","properties":{"confirm":{"type":"boolean"}},"required":["confirm"]},"_meta":{},"mode":"form"}}
   (nobody answers)
<- {"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"Not rolled back: no answer came from the engineer. search still runs v151. Ask them in the chat before trying again."}],"isError":true}}
```

Press **Check**. It plays the engineer: accepts for storefront, then declines, cancels, leaves the box unticked and stays
silent for search, and finally calls from a client that cannot ask.
:::

:::step{type=concept title="URL mode: approval somewhere else" file="07-elicitation/src/main/java/com/opsdesk/ApprovalStore.java" line="18-66"}
The change manager's approval cannot be a checkbox in the engineer's chat. It belongs in the approval system, where the
change manager signs in and the decision is recorded. URL mode is made for this:

1. The server sends `elicitation/create` with `mode: "url"`, a `message`, the `url` and an `elicitationId`.
2. The client asks the person whether to open the page. `accept` here only means "I opened it", not "it is done".
3. The work happens on the page, outside MCP: nothing typed there passes through the client or the model. Here, the engineer
   passes the page on to the change manager. The real page would ask who you are; ours has only a button, so that you can play
   the change manager too.
4. When it is done, the server may send `notifications/elicitation/complete` with the same `elicitationId`, so the
   client can retry.

(The `elicitationId` and this notification belong to version 2025-11-25. The 2026-07-28 specification removed both: there
the client learns the outcome by calling again.)

Follow one rollback of checkout through the whole freeze, with every message in its order:

:::trace{title="One rollback during the freeze"}
| from | to | message | checkout runs | note |
|---|---|---|---|---|
| client | Opsdesk | tools/call rollback_deploy | v413 | the model asks for the rollback |
| Opsdesk | client | elicitation/create, mode url | v413 | here is the page of approval request CHG-5012 |
| client | Opsdesk | accept | v413 | the engineer opened the page and passes it on; nothing is approved yet |
| Opsdesk | client | result: waiting for approval | v413 | the first tool call is over |
| change manager | the web page | presses Approve | v413 | outside MCP: the client and the model see nothing of it |
| Opsdesk | client | notifications/elicitation/complete | v413 | now the client knows that it can try again |
| client | Opsdesk | tools/call rollback_deploy | v413 | a second call; CHG-5012 approves exactly this change, so Opsdesk goes on |
| Opsdesk | client | elicitation/create, mode form | v413 | roll back from v413 to v412? |
| client | Opsdesk | accept, confirm ticked | v413 | the engineer says yes |
| Opsdesk | client | result: rolled back | v412 | and CHG-5012 is used up |
:::

Open `ApprovalStore.java`. It has four methods for your tool:

- `approvals.request(service, from, to, reason, sessionId)` opens a request like CHG-5012. It remembers which MCP session asked
  (`ctx.sessionId()` is the session of the call).
- `approvals.url(a)` is the address of its page.
- `approvals.approved(service, from, to)` finds an approved request for this change that no rollback has used yet.
- `approvals.use(id)` uses it up.

**An approval is for one exact change**: this service, from this version to that one. The change manager read "roll checkout
back from v413 to v412" and said yes to that. The next rollback of checkout would go from v412 to v411, and nobody has said yes
to it. And one approval serves once. If v413 comes back next week and fails again, the change manager decides again.

`ApprovalController.java` is an ordinary web page with an Approve button. On approval it calls `sendElicitationComplete` on
Spring AI's `McpSyncServer`, which sends the notification to the session that asked. The page shows the reason through
`HtmlUtils.htmlEscape`, because a model wrote it: a tag in it appears as text and does nothing in the change manager's browser.

In Java, a URL elicitation is an `ElicitUrlRequest`, passed to `ctx.elicit(...)`. If the pager of the worked example had a
sign-in page of its own, the tool could send the engineer there first:

```java
var can = ctx.clientCapabilities() == null ? null : ctx.clientCapabilities().elicitation();
if (can != null && can.url() != null) {
    var opened = ctx.elicit(new McpSchema.ElicitUrlRequest("Sign in to the pager before you call the payments lead.",
            "https://pager.kaveri.example/requests/PG-7", "PG-7", null));
}
```

The four values are the message, the address, the `elicitationId`, and optional extra data (none here). The `if` around it
matters: a server must not send a URL elicitation to a client that did not declare URL mode, and a client that declared
nothing has no `elicitation()` at all. For such a client, put the page's address in an error result, so that the person can
still open it.

Check yourself: the engineer accepts the URL elicitation. Has the change been approved? (No. Accept means the engineer
agreed to open the page. Approval comes later, on the page, and Opsdesk checks it on the next call.)
:::

:::step{type=task task=url_approval title="Your turn: the change freeze" file="07-elicitation/src/main/java/com/opsdesk/IncidentTools.java" line="180-181"}
During the freeze, `rollback_deploy` needs the change manager's approval before it may ask the engineer to confirm.
`deploys.frozen(...)` says whether a service is in the freeze.

1. A frozen service without an approval for exactly this change: open an approval request. Then send the engineer to its page
   with a URL elicitation; the request's id is the `elicitationId`. Nothing is rolled back in this call, whatever the engineer
   does with the page. The answer names the request by its id, and says that it is open and that nothing was changed yet.
2. A client that did not declare URL mode must not get a URL elicitation. It gets an error that holds the page's address.
3. A frozen service **with** an approval for exactly this change goes on to the confirmation, as before. After the rollback,
   the approval is used up, and the answer names it. When the engineer says no to the confirmation, the approval stays: nothing
   has used it.

Services outside the freeze work as before.

Stop Opsdesk with **Ctrl+C** in the first tab, and start it again:

```bash run
cd /workspace/07-elicitation && mvn -q -o spring-boot:run
```

`answer.sh approve` plays two people: the engineer opens the page, and then the change manager presses Approve on it. The
second command is the call after that:

```bash run
cd /workspace/07-elicitation
bash answer.sh approve rollback_deploy '{"service":"CHECKOUT","reason":"INC-2041 card timeouts"}'
bash answer.sh accept rollback_deploy '{"service":"CHECKOUT","reason":"INC-2041 card timeouts"}'
```

Captured in this lab with the finished code:

```text
<- {"jsonrpc":"2.0","method":"elicitation/create","id":"4cb5d0a6-bc5d-44dc-acc1-c124b4d5d825-0","params":{"message":"The festival sale change freeze is on: the change manager must approve rolling checkout back from v413 to v412.","url":"http://localhost:8080/approvals/CHG-5012","elicitationId":"CHG-5012","mode":"url"}}
-> {"jsonrpc":"2.0","id":"4cb5d0a6-bc5d-44dc-acc1-c124b4d5d825-0","result":{"action":"accept"}}
<- {"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"Waiting for approval: CHG-5012 was opened for the change manager. Nothing was changed yet. Once it is approved, call rollback_deploy again."}],"isError":false}}
   (the change manager presses Approve on http://localhost:8080/approvals/CHG-5012)
<- {"jsonrpc":"2.0","method":"notifications/elicitation/complete","params":{"elicitationId":"CHG-5012"}}
<- {"jsonrpc":"2.0","method":"elicitation/create","id":"751deef8-0a9e-46ad-a40e-943fbe4c365e-0","params":{"message":"Roll checkout back from v413 to v412 in production? Reason: INC-2041 card timeouts","requestedSchema":{"type":"object","properties":{"confirm":{"type":"boolean"}},"required":["confirm"]},"_meta":{},"mode":"form"}}
-> {"jsonrpc":"2.0","id":"751deef8-0a9e-46ad-a40e-943fbe4c365e-0","result":{"action":"accept","content":{"confirm":true}}}
<- {"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"checkout rolled back from v413 to v412. Change approval: CHG-5012."}],"isError":false}}
```

Now read the page the change manager saw, and ask for payments-api from a client that cannot open pages:

```bash run
cd /workspace/07-elicitation
curl -s -w "\n" localhost:8080/approvals/CHG-5012
bash wire.sh rollback_deploy '{"service":"PAYMENTS_API","reason":"INC-2038 settlement stuck"}'
```

```text
<!doctype html><title>CHG-5012</title><h1>Change approval CHG-5012</h1><p>Festival sale change freeze. Requested: roll checkout back from v413 to v412 (INC-2041 card timeouts)</p><p>Approved.</p>
Nothing was changed: payments-api is in the festival sale change freeze, so the change manager must approve this rollback first. Approval request CHG-5013 is open at http://localhost:8080/approvals/CHG-5013. Once it is approved, call rollback_deploy again.
```

(The numbers go up with every request. A restart begins again at CHG-5012.) Press **Check**. It plays the engineer and the
change manager for checkout. After the approval the engineer first says no, then yes. Then Check tries to use the approval
again, for the same change and for the next one, and calls for payments-api from clients that cannot open pages.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
The engineer presses Cancel on the confirmation form. What should `rollback_deploy` return?
:::
- [x] A result: nothing changed, v413 still runs
- [ ] An error: the rollback did not happen
- [ ] The same question once more, until the engineer accepts or declines
:::explain
Cancel is a valid answer: "not now". The tool worked; the outcome is "no rollback". Say so plainly, with the version
still running, so the model reports the truth. A question that comes back at once only teaches people to click yes.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Opsdesk needs the engineer's password for the deploy system. Which mode should it use?
:::
- [ ] Form mode, with a text field named password that the host shows as dots
- [ ] Neither: the model asks for it in the chat, and sends it as an argument
- [x] URL mode, with the deploy system's own page
:::explain
The specification forbids sensitive information in form mode: what is typed in a form passes through the client, and
possibly its logs. URL mode keeps it on the page that needs it.
:::
:::

:::step{type=deep-dive title="Go deeper: elicitation in practice"}
- **Bind approvals to people, not sessions.** The specification says elicitation state must be tied to the user's
  identity, never to a session id alone. Opsdesk has no users: anyone who can reach it can use CHG-5012. A server with sign-in
  ties each approval to the engineer who asked.
- **Look again after the answer.** Minutes can pass between the question and the yes. Meanwhile somebody else may have rolled
  back, or deployed. The finished code compares the running version once more before it acts, and refuses when it is not the one
  that the engineer read in the question.
- **Cancelling.** A client that no longer wants an answer can say so: in version 2025-11-25 with the message
  `notifications/cancelled`. We sent it to Opsdesk in the middle of an export. The library wrote `No handler registered for
  notification method` into the log, and the export ran to its end. Chapter 12 looks at this again, with the new protocol.
- **URL safety.** The URL must not carry credentials or personal data, and must not be "pre-signed" so that opening it
  grants access: a malicious client could use it. Clients should show the full address before opening it.
- **The URL-required error.** In version 2025-11-25, a server may also answer with error code -32042
  (`URLElicitationRequiredError`) and list the URL elicitations needed before a retry. Opsdesk sends the elicitation
  directly, because its clients can. (The 2026-07-28 specification no longer has this error.)
- **Defaults and enums.** Form fields may have defaults and titled enum options (since 2025-11-25), such as a rollback
  reason picked from a list.
- **In the 2026 protocol** a server cannot send requests in the middle of a call any more; it returns "input required"
  and the client calls again with the answer. Chapter 12 shows what that means for a tool written like this one. The
  questions, the three answers and the two modes stay the same.
- **Spec and docs:** MCP specification 2025-11-25, "Client Features: Elicitation"; Spring AI reference, "MCP Annotations"
  (`McpSyncRequestContext`, `elicit`).
:::

:::step{type=recap}
You can now:

- explain elicitation: the server asks the client to ask the person, in the middle of a tool call;
- ask for a confirmation with a form built from a record, and treat accept, decline and cancel differently;
- give a person enough time to answer, and say something useful when no answer comes;
- refuse a destructive change when a client cannot ask, and always say what did and did not happen;
- send the person to another system with URL mode, and continue when `notifications/elicitation/complete` arrives;
- bind an approval to one exact change, and use it once;
- keep sensitive input out of forms;
- report progress only to a client that asked, and write one safe log line instead of `println`.

Next, chapter 8: two features the 2026 specification deprecates, sampling and roots, and what to do instead.
:::
