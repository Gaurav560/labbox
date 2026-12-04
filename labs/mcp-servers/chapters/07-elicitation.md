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
Make `rollback_deploy` ask the engineer to confirm with a form, and handle every answer (accept, decline, cancel) and
clients that cannot ask; then, during the freeze, send the engineer to the change approval page with a URL elicitation,
and go on only once it is approved.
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

:::step{type=concept title="Since chapter 6: a tool that talks while it works" file="07-elicitation/src/main/java/com/opsdesk/ExportTools.java" line="31-63"}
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
request accepts `text/event-stream`. Captured in this lab, a 3-hour export with a progress token:

```text
{"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"export-1","progress":1.0,"total":3.0,"message":"Read hour 1 of 3","_meta":{}}}
{"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"export-1","progress":2.0,"total":3.0,"message":"Read hour 2 of 3","_meta":{}}}
{"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"export-1","progress":3.0,"total":3.0,"message":"Read hour 3 of 3","_meta":{}}}
{"content":[{"type":"text","text":"Exported 225 lines of checkout logs (the last 3 hours of 3 December); 45 card numbers masked. The last five:\n..."}],"isError":false}
```

The same method shows the other audience a server has: the people who run it. They get **one** log line per export,
from an SLF4J logger, with counts instead of the data (line 59), and every log line passes through `Redact.cards`
before it goes anywhere, so a card number becomes `card **** 4444`. Captured from Opsdesk's log, 24 hours of checkout:

```text
2026-12-03T19:56:59.016Z  INFO 857 --- [opsdesk] [nio-8080-exec-3] com.opsdesk.ExportTools                  : export_logs service=checkout hours=24 lines=1719 warnings=135 cardNumbersMasked=279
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

Check yourself: why does the client, not the server, choose the progress token? (A client may have several requests
running at once; its own token tells it which progress bar to move.)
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

Check yourself: why should the question name the versions ("from v413 to v412") and not just say "Roll back checkout?"
(The person must know exactly what they approve. A vague question gets a reflex yes.)
:::

:::step{type=example title="Worked example: what the client receives"}
Only to read. With the finished code, we sent a rollback for search from a client that declared elicitation, using
`curl`, and answered the question by hand. Captured in this lab, the response stream:

```text
{"jsonrpc":"2.0","method":"elicitation/create","id":"31d1901f-7dd9-4249-b1eb-9a0a9fef3d53-0","params":{"message":"Roll search back from v151 to v150 in production? Reason: INC-2041 card timeouts","requestedSchema":{"type":"object","properties":{"confirm":{"type":"boolean"}},"required":["confirm"]},"_meta":{},"mode":"form"}}
{"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"search rolled back from v151 to v150."}],"isError":false}}
```

Between the two lines, our script posted the answer `{"action":"accept","content":{"confirm":true}}` with the
request's id.

1. The server sent a **request** (it has an `id`) inside the response stream of the client's `tools/call`: MCP is
   two-way.
2. `requestedSchema` was built from `RollbackConfirmation`: one required boolean. A host draws it as a checkbox.
3. Only after the answer did the tool finish and send its result.
:::

:::step{type=task task=confirm_rollback title="Your turn: confirm before production" file="07-elicitation/src/main/java/com/opsdesk/IncidentTools.java" line="169-185"}
In `rollbackDeploy`:

1. Add a first parameter `McpSyncRequestContext ctx`.
2. If `ctx.elicitEnabled()` is false, return `Results.error` saying nothing changed and why. Never roll back
   unconfirmed.
3. Ask with `ctx.elicit(e -> e.message(...), RollbackConfirmation.class)`. The message names the service, both versions
   (`deploys.previous(...)` is the one it goes back to) and the reason.
4. Switch on `answer.action()`. Roll back only on `ACCEPT` with `confirm` ticked. For `DECLINE`, `CANCEL`, or accept
   without the tick, return a result that says nothing changed and which version still runs.

Restart Opsdesk. Captured in this lab with the finished code: the engineer declines storefront's rollback, then a
client without elicitation (our plain `curl`) asks for one:

```text
{"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"Not rolled back: the engineer declined. storefront still runs v302. Do not try again unless they ask."}],"isError":false}}
{"content":[{"type":"text","text":"Nothing was changed: rolling back storefront in production needs the engineer's confirmation, and this client cannot ask for it. Ask the engineer to roll back from the deploy console instead."}],"isError":true}
```

Both say clearly that nothing happened, so the model cannot report a rollback that never happened. Press **Check**. It
plays the engineer: accepts for storefront, then declines, cancels and leaves the box unticked for search, and finally
calls from a client that cannot ask.
:::

:::step{type=concept title="URL mode: approval somewhere else" file="07-elicitation/src/main/java/com/opsdesk/ApprovalStore.java" line="12-66"}
The change manager's approval cannot be a checkbox in the engineer's chat. It belongs in the approval system, where the
change manager signs in and the decision is recorded. URL mode is made for this:

1. The server sends `elicitation/create` with `mode: "url"`, a `message`, the `url` and an `elicitationId`.
2. The client asks the person whether to open the page. `accept` here only means "I opened it", not "it is done".
3. The work happens on the page, outside MCP: nothing typed there passes through the client or the model.
4. When it is done, the server may send `notifications/elicitation/complete` with the same `elicitationId`, so the
   client can retry.

Open `ApprovalStore.java` and `ApprovalController.java`. `approvals.request(service, change, sessionId)` opens a request
(like CHG-5012) and remembers which MCP session asked; `approvals.url(a)` is its page; `approvals.approved(service)` finds
an approved one that no change has used yet; `approvals.use(id)` uses it up. The controller is an ordinary web page with
an Approve button; on approval it calls `sendElicitationComplete` on Spring AI's `McpSyncServer`, which sends the
notification to the session that asked.

In Java, a URL elicitation is `new McpSchema.ElicitUrlRequest(message, url, elicitationId, null)`, passed to
`ctx.elicit(...)`. Only send it if the client declared URL mode: `ctx.clientCapabilities().elicitation().url()` is not
null. Otherwise, put the page's address in an error result, so the person can still open it.

Check yourself: the engineer accepts the URL elicitation. Has the change been approved? (No. Accept means the engineer
agreed to open the page. Approval comes later, on the page, and Opsdesk checks it on the next call.)
:::

:::step{type=task task=url_approval title="Your turn: the change freeze" file="07-elicitation/src/main/java/com/opsdesk/IncidentTools.java" line="180-181"}
Before asking the engineer to confirm, handle the freeze:

1. If `deploys.frozen(service.id())` and `approvals.approved(service.id())` is empty: open a request with
   `approvals.request(service.id(), "roll ... back from ... to ... (reason)", ctx.sessionId())`.
2. If the client declared URL mode, send `new McpSchema.ElicitUrlRequest(message, approvals.url(a), a.id(), null)` and
   return a result saying the approval request is open and nothing changed yet. If it did not, return `Results.error`
   with the page's address.
3. With an approval, go on to the confirmation as before; after rolling back, `approvals.use(a.id())`, and name the
   approval in the result.

Restart Opsdesk. Captured in this lab with the finished code, the rollback for checkout during the freeze:

```text
{"jsonrpc":"2.0","method":"elicitation/create","id":"827a37d3-e20b-494a-9a90-255786c95d2c-0","params":{"message":"The festival sale change freeze is on: the change manager must approve rolling checkout back from v413 to v412.","url":"http://localhost:8080/approvals/CHG-5012","elicitationId":"CHG-5012","mode":"url"}}
{"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"Waiting for approval: CHG-5012 was opened for the change manager. Nothing was changed yet. Once it is approved, call rollback_deploy again."}],"isError":false}}
```

Then we pressed Approve on the page. The client's session received, on its listening stream:

```text
{"jsonrpc":"2.0","method":"notifications/elicitation/complete","params":{"elicitationId":"CHG-5012"}}
```

And the next call asked the engineer to confirm, then:

```text
{"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"checkout rolled back from v413 to v412. Change approval: CHG-5012."}],"isError":false}}
```

You can read the page yourself after a request: `curl localhost:8080/approvals/CHG-5012`. Press
**Check**. It plays the engineer and the change manager for checkout, then calls for payments-api from a client that
cannot open URLs.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
The engineer presses Cancel on the confirmation form. What should `rollback_deploy` return?
:::
- [ ] An error, because the tool failed
- [x] A result that says nothing was changed and which version still runs
- [ ] The same question again, until they answer
:::explain
Cancel is a valid answer: "not now". The tool worked; the outcome is "no rollback". Say so plainly, with the version
still running, so the model reports the truth. Asking again in a loop would be harassment.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Opsdesk needs the engineer's password for the deploy system. Which mode should it use?
:::
- [ ] Form mode, with a string field called password
- [x] URL mode: the person types it on the deploy system's own page
- [ ] Neither: ask the model for it
:::explain
The specification forbids sensitive information in form mode: what is typed in a form passes through the client, and
possibly its logs. URL mode keeps it on the page that needs it.
:::
:::

:::step{type=deep-dive title="Go deeper: elicitation in practice"}
- **Bind approvals to people, not sessions.** The specification says elicitation state must be tied to the user's
  identity, never to a session id alone. Opsdesk has no users: anyone who can reach it can use CHG-5012. A server with sign-in
  ties each approval to the engineer who asked.
- **URL safety.** The URL must not carry credentials or personal data, and must not be "pre-signed" so that opening it
  grants access: a malicious client could use it. Clients should show the full address before opening it.
- **The URL-required error.** Instead of a result, a server may answer with error code -32042
  (`URLElicitationRequiredError`) listing the URL elicitations needed before a retry. Opsdesk sends the elicitation
  directly, because its clients can.
- **Defaults and enums.** Form fields may have defaults and titled enum options (since 2025-11-25), such as a rollback
  reason picked from a list.
- **In the 2026 protocol** a server cannot send requests in the middle of a call any more; it returns "input required"
  and the client calls again with the answer. Chapter 12 shows what that means for a tool written like this one.
- **Spec and docs:** MCP specification 2025-11-25, "Client Features: Elicitation"; Spring AI reference, "MCP Annotations"
  (`McpSyncRequestContext`, `elicit`).
:::

:::step{type=recap}
You can now:

- explain elicitation: the server asks the client to ask the person, in the middle of a tool call;
- ask for a confirmation with a form built from a record, and treat accept, decline and cancel differently;
- refuse a destructive change when a client cannot ask, and always say what did and did not happen;
- send the person to another system with URL mode, and continue when `notifications/elicitation/complete` arrives;
- keep sensitive input out of forms;
- report progress only to a client that asked, and write one safe log line instead of `println`.

Next, chapter 8: two features the 2026 specification deprecates, sampling and roots, and what to do instead.
:::
