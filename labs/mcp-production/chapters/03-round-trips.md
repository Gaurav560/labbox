:::step{type=story title="Confirm, without a session"}
Opsdesk's first `rollback_deploy` asked the engineer to confirm in the middle of the call: it sent the client a
request of its own (`elicitation/create`) and **waited** on the open connection for the answer. That needs a session,
the 2026 protocol has none, and in chapter 1 you deleted that version, which Spring AI had been skipping at start-up.

The draft from chapter 2 is ready to be carried out. It still needs the engineer's yes, and now it needs it without
anyone waiting on an open connection, possibly with the answer arriving at a **different copy** of Opsdesk.

The 2026-07-28 revision's answer is **multi round-trip requests**: the server does not ask and wait. It answers "I need
input first", says what input, and hands the client a sealed note to bring back. The client gets the answer from the
person and sends the whole request again, with the answer and the note. Any copy can finish it.

There is one more thing to get right. An engineer may need two minutes to read a form, and in those two minutes other
people go on working. A yes is only worth something if production still looks the way the form said.

:::mission
Bring back `rollback_deploy` for drafts: the first call returns `input_required` with a confirmation form and the draft
as sealed request state; the retry looks at production again, and only then carries out the draft. Then make it work
across two copies of Opsdesk.
:::
:::

:::step{type=history title="Postage for the answer, paid in advance"}
In the late nineteenth century, post offices began to sell **reply-paid postcards**: two cards joined at a fold, both with postage printed on
them. You wrote your question on one half and posted the pair. The person who received it tore off the second half,
already addressed back to you and already paid, and wrote the answer on it.

:::photo{src="/lesson-images/mcp-servers/reply-paid-card-japan.webp" alt="A folded cream postal card with red printed borders and a 2 sen stamp design, shown closed and then open, its second half marked Carte postale universelle, Réponse" credit="La Treniere" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Carte_postale_avec_coupon_r%C3%A9ponse_Japon.jpg"}
A Japanese postal card with paid reply, around 1890 to 1900: one half for the question, the attached half (marked Réponse) for the answer. Nobody had to wait at the counter for the reply.
:::

An `input_required` result is that card: the question, and everything needed to send the answer back, travel together.
:::

:::step{type=concept title="input_required, inputResponses, requestState" file="03-round-trips/src/main/java/com/opsdesk/RollbackDrafts.java" line="91-109"}
The flow, from the specification's "Multi Round-Trip Requests" page:

1. The client calls `tools/call` as usual.
2. The server answers with a result whose `resultType` is `input_required`. It holds `inputRequests` (a map: key to an
   `elicitation/create` or similar request) and optionally a `requestState`, an opaque string.
3. The client fulfils the input requests (asks the person) and sends `tools/call` **again**, a new request with a new id,
   with `inputResponses` (the same keys, with the answers) and the `requestState` echoed back exactly.
4. The server finishes, using the answers.

Between steps 2 and 3, the server keeps **nothing**. Everything it needs is in the retry. That is why the state must be
protected: it passes through the client, and the specification says servers must treat it as attacker-controlled. Spring
AI seals it with an HMAC, a signature made with a secret key. The part before the dot is ordinary base64 JSON. You will
open one yourself in a few minutes; this is one of ours:

```text
{"v":1,"s":"rb_7GX7-k4OcZQYFPZl3F_jig","exp":1798061427625,"m":"tools/call","n":"rollback_deploy"}
```

`s` is your state; `exp` an expiry (10 minutes by default); `m` and `n` the method and tool it belongs to; the part after
the dot is the signature. Two lessons from that line:

- **Sealed is not secret.** Anyone can read it. Put a handle in it, never a password or a customer's data.
- **It is bound to the tool, not to its arguments.** We tried it: a retry of `rollback_deploy` for a *different* draft,
  carrying the first draft's state, was accepted by Spring AI. Your code must compare.

The check of the signature also catches tampering. Captured, a state with its last character changed:

```text
{"jsonrpc":"2.0","id":1,"error":{"code":-32602,"message":"Invalid or expired requestState"}}
```

`RollbackDrafts.java` already has two helpers for you: `CONFIRM_SCHEMA`, a form with one required checkbox, and
`problem(handle)`, which says why a draft cannot be used (unknown, expired or used, as in chapter 2).

Check yourself: why does a request state expire, even though it is signed? (A signed note can be replayed. Expiry limits
how long a captured confirmation is worth anything; using the draft up stops replays for good.)
:::

:::step{type=example title="Worked example: who takes this incident?"}
Here is the whole pattern on another tool. `take_incident` puts an engineer on an open incident, and asks first who that
is. The class is not in your project; we added it to a copy of Opsdesk to run it.

```java
static final Map<String, Object> WHO_SCHEMA = Map.of("type", "object",
        "properties", Map.of("engineer", Map.of("type", "string", "description", "Who takes it?")),
        "required", List.of("engineer"));

@McpTool(name = "take_incident", description = "Puts an engineer on an open incident, after asking who takes it.",
        requiredCapabilities = McpClientCapability.ELICITATION_FORM)                                        // 1
public McpSchema.CallToolOutcome takeIncident(McpModernSyncRequestContext ctx, String id) {                 // 2
    if (ctx.isRetry() && !id.equals(ctx.requestState())) {                                                  // 3
        return ModernResults.error("Nobody took " + id + ": this answer was given for another incident.");
    }
    var incident = store.find(id);
    if (incident.isEmpty() || !incident.get().status().equals("OPEN")) {                                    // 4
        return ModernResults.error("Nobody took " + id + ": it is not open now.");
    }
    var answer = ctx.inputResponse("who", McpSchema.ElicitResult.class);                                    // 5
    if (answer == null) {
        var form = McpSchema.ElicitFormRequest.builder("Who takes " + id + " (" + incident.get().title() + ")?", WHO_SCHEMA).build();
        return McpSchema.InputRequiredResult.builder().elicit("who", form).requestState(id).build();        // 6
    }
    if (answer.action() != McpSchema.ElicitResult.Action.ACCEPT) {                                          // 7
        return ModernResults.ok("Nobody took " + id + ". It is still open.");
    }
    String engineer = (String) answer.content().get("engineer");
    store.acknowledge(id, engineer);
    return ModernResults.ok(id + " is taken by " + engineer + ".");
}
```

1. The tool cannot work without a client that can show a form. A client that did not declare it is refused with -32021
   "Missing required client capability", before your code runs.
2. A `CallToolOutcome` is one of two things: a finished `CallToolResult`, or an `InputRequiredResult`. Spring AI fills in
   `ctx`; clients see only `id` in the tool's input schema.
3. `isRetry()` is true when the request brings an answer or a state. `requestState()` is the state **you** gave out, already
   opened and checked. If it names another incident, this answer was given for something else.
4. This line runs on **both** calls. The next step is about why.
5. The answer to the form called `who`, or `null` when there is none yet: then it is time to ask.
6. The question under its key, and the state. After this line the server remembers nothing.
7. A person can `ACCEPT`, `DECLINE`, or close the form (`CANCEL`). `content()` holds the form's fields, only after an accept.

There are two classes called `McpSchema`. `io.modelcontextprotocol.spec.McpSchema` holds the types of the older
revisions, and `io.modelcontextprotocol.modern.McpSchema` those of 2026-07-28. Everything above is from the modern one, and
`RollbackDrafts.java` imports that one. `ModernResults` is Opsdesk's small helper for finished results in the modern types.

What the client sends the second time, and what comes back:

```text
{"name":"take_incident","arguments":{"id":"INC-2044"},
 "inputResponses":{"who":{"action":"accept","content":{"engineer":"Meera"}}},
 "requestState":"eyJ2IjoxLCJzIjoiSU5DLTIwNDQiLCJleHAiOjE3OT..."}

INC-2044 is taken by Meera.
```

Arjun had asked for the same incident a moment earlier, and answers his form now. Line 4 stops him, although his state is
genuine and his answer is a clear yes:

```text
Nobody took INC-2044: it is not open now.
```
:::

:::step{type=concept title="Look again before you act" file="03-round-trips/src/main/java/com/opsdesk/DeployStore.java" line="50-64"}
With incidents, a late yes is a small annoyance. With production it is not. The first version of this chapter's tool looked
at the draft and the change freeze only on the **first** call. It passed all its tests. Then we let two engineers use it at the
same time, during the freeze, with one approval:

:::trace{title="Two forms, one after the other"}
| step | who | what happens | checkout runs |
|---|---|---|---|
| 1 | Meera | drafts a rollback, v413 to v412 | v413 |
| 2 | Arjun | drafts the same rollback, v413 to v412 | v413 |
| 3 | change manager | approves CHG-5012 | v413 |
| 4 | Meera | gets the form: "from v413 to v412" | v413 |
| 5 | Arjun | gets the form: "from v413 to v412" | v413 |
| 6 | Meera | ticks the box | v412 |
| 7 | Arjun | ticks the box | v411 |
:::

Captured, the two answers:

```text
checkout rolled back from v413 to v412. Change approval: CHG-5012.
checkout rolled back from v413 to v411.
```

Read the second line slowly. Nobody ever confirmed v411. The service is frozen, and no approval is named. Yet every request
was valid, and every seal was genuine. The code trusted a picture of production that was a minute old.

So the rule for every confirmation: **on the retry, look again, as if it were the first call.** For a rollback, three things
may have changed:

| What may have changed | Where to look |
|---|---|
| the draft expired, or it was carried out | `problem(handle)` |
| the service runs another version than the form said | `deploys.current(service)`, compared with the draft's `from()` |
| the freeze began, or the approval was taken back | `deploys.frozen(service)` and `approvals.approved(handle)` |

One small gap is left: between your look and your change, another copy of Opsdesk can be a few milliseconds faster. That gap
can only be closed where the change happens. `deploys.rollBack(service, from, reason)` compares and changes in **one step**: it
goes back only if the service still runs `from`, and returns an empty `Optional` if not. Databases do the same with
`update ... where version = 'v413'`, and then look at how many rows changed. The name for it is **compare and set**.

An approval belongs to **one draft**. `approvals.request(handle, change)` opens a request for a draft (or returns the one that
is open already), `approvals.url(...)` is the page where the change manager says yes, and `approvals.approved(handle)` is the
approval of that draft, if there is one.

Check yourself: `rollBack` compares the version anyway. Why look at it on the first call too? (So that nobody is asked to
confirm something that can no longer happen. And the engineer learns at once which version runs now.)
:::

:::step{type=task task=input_required title="Your turn: ask, then finish on retry" file="03-round-trips/src/main/java/com/opsdesk/RollbackDrafts.java" line="111-114"}
Add the tool `rollback_deploy` to `RollbackDrafts`, at the TODO. It takes a draft's `handle`, returns a
`McpSchema.CallToolOutcome`, needs a client that can show a form, and is labelled destructive. This is what it must do:

| When | What happens | What the answer says |
|---|---|---|
| the first call, or a retry that brings no answer, and nothing stands in the way | nothing changes | the form `confirm` (use `CONFIRM_SCHEMA`), naming the service, both versions and the reason, with the handle as request state |
| the retry names another draft than its state | nothing changes | an error: this confirmation was not given for this draft |
| on both calls: the draft has a `problem(...)` | nothing changes | that problem |
| on both calls: the service no longer runs the draft's `from()` | nothing changes | an error that names the version it runs now |
| on both calls: the service is frozen and this draft is not approved | an approval request is opened | an error with the address of the approval page |
| the engineer declines, closes the form, or leaves the box empty | nothing changes | which version still runs |
| the engineer accepts, with `confirm` ticked | the service goes back, and the draft is used up (`drafts.use`) | the version it runs now |
| the engineer accepts, but another copy was faster: `rollBack` returns an empty `Optional` | nothing changes | an error that names the version it runs now |

Every error is a `ModernResults.error(...)`, a sentence the assistant can act on. The three "on both calls" rows are one
method if you want: it returns the refusal, or `null` when the way is free.

Press **Check**. It plays all of these cases, and two engineers with a form each. The next step has the commands to try it
by hand.
:::

:::step{type=try title="Try it: ask, answer, and answer again"}
Stop the Opsdesk of chapter 2 if it still runs (**Ctrl+C** in its terminal): both want port 8080. Then start this chapter's
Opsdesk:

```bash run
rm -rf /tmp/opsdesk-shared && cd /workspace/03-round-trips && mvn -q -o spring-boot:run
```

From this chapter on, Opsdesk keeps its drafts, approvals and running versions in the folder `/tmp/opsdesk-shared`. The `rm`
empties it, so every service runs its newest version again: checkout v413, search v151.

Open a second terminal. `rollback.sh` in the chapter's folder sends the calls an MCP client would send. It declares that it can show
a form, and between two calls it remembers the handle and the request state. First a draft for checkout, and the first call:

```bash run
cd /workspace/03-round-trips
bash rollback.sh draft CHECKOUT "INC-2041 card timeouts"
bash rollback.sh ask
```

```text
Draft rb_6IgzsMpwMppfeBGVmf8fkA: roll checkout back from v413 to v412 (INC-2041 card timeouts). Nothing has changed yet. The draft is valid until 2026-12-23T21:33:01Z.
Nothing was changed: checkout is in the festival sale change freeze, so the change manager must approve this draft first. Approval request CHG-5012 is open at http://localhost:8080/approvals/CHG-5012. Once it is approved, call rollback_deploy again with the same handle.
```

The freeze stops it. Now be the change manager: the button on the approval page sends this request, and then the engineer asks
again.

```bash run
curl -s -X POST localhost:8080/approvals/CHG-5012/approve; echo
bash rollback.sh ask
```

```text
<!doctype html><p>CHG-5012 approved. You can close this page.</p>
{
  "inputRequests": {
    "confirm": {
      "params": {
        "mode": "form",
        "message": "Roll checkout back from v413 to v412 in production? Reason: INC-2041 card timeouts",
        "requestedSchema": {
          "required": [
            "confirm"
          ],
          "type": "object",
          "properties": {
            "confirm": {
              "description": "Tick to roll back now",
              "type": "boolean"
            }
          }
        }
      },
      "method": "elicitation/create"
    }
  },
  "requestState": "eyJ2IjoxLCJzIjoicmJfNklnenNNcHdNcHBmZUJHVm1mOGZrQSIsImV4cCI6MTc5ODA2MTU4MjA1NSwibSI6InRvb2xzL2NhbGwiLCJuIjoicm9sbGJhY2tfZGVwbG95In0.S7pbxWhGa66R2j8Sax25FjmPdoagkDyUwCFDk0wHSMA",
  "resultType": "input_required"
}
```

That is the form, and the sealed state. Open the state: the part before the dot is base64.

```bash run
jq -R 'split(".")[0] | @base64d | fromjson' /tmp/rollback-me.state
```

```text
{
  "v": 1,
  "s": "rb_6IgzsMpwMppfeBGVmf8fkA",
  "exp": 1798061582055,
  "m": "tools/call",
  "n": "rollback_deploy"
}
```

Now the engineer answers. First with an empty box, then with a tick, and then the same tick is sent once more:

```bash run
bash rollback.sh answer unticked
bash rollback.sh answer yes
bash rollback.sh answer yes
```

```text
sent: {"name":"rollback_deploy","arguments":{"handle":"rb_6IgzsMpwMppfeBGVmf8fkA"},"inputResponses":{"confirm":{"action":"accept","content":{"confirm":false}}},"requestState":"eyJ2IjoxLCJzIjoi..."}
Not rolled back: the engineer did not confirm. checkout still runs v413. The draft stays valid until 2026-12-23T21:33:01Z.
sent: {"name":"rollback_deploy","arguments":{"handle":"rb_6IgzsMpwMppfeBGVmf8fkA"},"inputResponses":{"confirm":{"action":"accept","content":{"confirm":true}}},"requestState":"eyJ2IjoxLCJzIjoi..."}
checkout rolled back from v413 to v412. Change approval: CHG-5012.
sent: {"name":"rollback_deploy","arguments":{"handle":"rb_6IgzsMpwMppfeBGVmf8fkA"},"inputResponses":{"confirm":{"action":"accept","content":{"confirm":true}}},"requestState":"eyJ2IjoxLCJzIjoi..."}
Draft rb_6IgzsMpwMppfeBGVmf8fkA was already carried out. Make a new one with draft_rollback if needed.
```

The lines that start with `sent:` show the parameters of the retry, with the state cut short. The last call was stopped by the
draft, not by the seal: the state was still valid.

Last, two engineers and one version. `WHO=arjun` keeps a second engineer's draft apart from yours:

```bash run
bash rollback.sh draft SEARCH "INC-2044 old prices" && bash rollback.sh ask > /dev/null
WHO=arjun bash rollback.sh draft SEARCH "INC-2044 old prices" && WHO=arjun bash rollback.sh ask > /dev/null
bash rollback.sh answer yes
WHO=arjun bash rollback.sh answer yes
```

```text
Draft rb_lIEKc5zd2YrNOjqtzeCrAw: roll search back from v151 to v150 (INC-2044 old prices). Nothing has changed yet. The draft is valid until 2026-12-23T21:33:02Z.
Draft rb_D68e1X_ojQPAKIUNVZQuXA: roll search back from v151 to v150 (INC-2044 old prices). Nothing has changed yet. The draft is valid until 2026-12-23T21:33:02Z.
sent: {"name":"rollback_deploy","arguments":{"handle":"rb_lIEKc5zd2YrNOjqtzeCrAw"},"inputResponses":{"confirm":{"action":"accept","content":{"confirm":true}}},"requestState":"eyJ2IjoxLCJzIjoi..."}
search rolled back from v151 to v150.
sent: {"name":"rollback_deploy","arguments":{"handle":"rb_D68e1X_ojQPAKIUNVZQuXA"},"inputResponses":{"confirm":{"action":"accept","content":{"confirm":true}}},"requestState":"eyJ2IjoxLCJzIjoi..."}
Nothing was changed: draft rb_D68e1X_ojQPAKIUNVZQuXA is out of date. search runs v150 now, not v151. Make a new one with draft_rollback.
```

Your handles will differ. Arjun's yes changed nothing, and the answer tells his assistant what to do next.
:::

:::step{type=concept title="Two copies, one key" file="03-round-trips/src/main/resources/application.properties" line="33-43"}
Look at what Opsdesk printed when you started it. One of the lines is a warning (`WARN`) from the SDK:

```text
HmacRequestStateCodec: no key configured, generated a random per-process key. State sealed by this instance cannot be opened by another instance; configure a shared key for multi-instance deployments.
```

Each copy invents its own key. With three copies, state sealed by one cannot be opened by the others, and a confirmation
that lands on the wrong copy is refused.

Four things must be the same for every copy, or a retry cannot finish anywhere:

| Shared | How | In this lab |
|---|---|---|
| the sealing key | the setting `spring.ai.mcp.server.modern.request-state-secret` | from the environment, `OPSDESK_STATE_SECRET` |
| the drafts | a store every copy reads | `DraftStore` |
| the approvals | the same: the change manager may approve on another copy | `ApprovalStore` |
| the running versions | the company's deploy system | `DeployStore` |

The last three are done already. In this chapter's code, those stores write to the folder `opsdesk.shared-dir` through
`SharedFolder.java`, a stand-in for a database. We learned the third row the hard way: while approvals still lived in each
copy's memory, an approval given on one copy did not exist on the next one.

The key is a secret: whoever has it can forge request state. It comes from the environment (or a secrets manager), never
from a file in the repository. Your lab machine has `OPSDESK_STATE_SECRET` set, as it has Opsdesk's API key. Line 34
shows how a setting takes its value from the environment: `opsdesk.api-key=${OPSDESK_API_KEY}`.

There is **no default** in that line. Spring also understands `${NAME:something}`, which uses `something` when the
variable is missing. For a secret that is the wrong kindness: a copy that was started without its key would run, and break
confirmations later. Without a default it stops at once and says which variable is missing.

Check yourself: you rotate the key on a Tuesday afternoon. What happens to confirmations in flight? (Their state was
sealed with the old key and is now refused; the engineer is asked again. Rotate when that is acceptable, or accept both
keys for a few minutes.)
:::

:::step{type=task task=two_replicas title="Your turn: the shared key" file="03-round-trips/src/main/resources/application.properties" line="42-43"}
Give every copy of Opsdesk the same sealing key, at the TODO in `application.properties`:

- the setting is the one in the table above;
- its value comes from the environment variable `OPSDESK_STATE_SECRET`;
- a copy that is started without the variable must stop at once.

Press **Check**. It starts a second copy of Opsdesk next to the first, asks on one and confirms on the other, and lets the
change manager approve on the copy the engineer did not use.
:::

:::step{type=try title="Try it: three copies"}
This takes four terminals. In the first one, stop Opsdesk (**Ctrl+C**) and start it again, so it reads the new setting:

```bash run
rm -rf /tmp/opsdesk-shared && cd /workspace/03-round-trips && mvn -q -o spring-boot:run
```

The warning about the missing key is gone. In the second terminal, build the jar and start another copy on port 8081. A copy
needs its own host name in the allowlist, because a host includes its port:

```bash run
cd /workspace/03-round-trips && mvn -q -o package -DskipTests && java -jar target/opsdesk-1.0.0.jar --server.port=8081 --opsdesk.allowed-hosts=localhost:8081
```

In the third, a copy that somebody started with another key:

```bash run
cd /workspace/03-round-trips && OPSDESK_STATE_SECRET=a-key-that-only-this-one-copy-knows-1 java -jar target/opsdesk-1.0.0.jar --server.port=8082 --opsdesk.allowed-hosts=localhost:8082
```

In the fourth, ask on 8080. Then send the engineer's yes to 8082, and after that to 8081:

```bash run
cd /workspace/03-round-trips
bash rollback.sh draft SEARCH "INC-2044 old prices"
bash rollback.sh ask > /dev/null
MCP_URL=http://localhost:8082/mcp bash rollback.sh answer yes
MCP_URL=http://localhost:8081/mcp bash rollback.sh answer yes
```

```text
Draft rb_mgdLcvK433K1GR_H0xYibg: roll search back from v151 to v150 (INC-2044 old prices). Nothing has changed yet. The draft is valid until 2026-12-23T21:33:24Z.
sent: {"name":"rollback_deploy","arguments":{"handle":"rb_mgdLcvK433K1GR_H0xYibg"},"inputResponses":{"confirm":{"action":"accept","content":{"confirm":true}}},"requestState":"eyJ2IjoxLCJzIjoi..."}
HTTP/1.1 400 
error -32602: Invalid or expired requestState
sent: {"name":"rollback_deploy","arguments":{"handle":"rb_mgdLcvK433K1GR_H0xYibg"},"inputResponses":{"confirm":{"action":"accept","content":{"confirm":true}}},"requestState":"eyJ2IjoxLCJzIjoi..."}
search rolled back from v151 to v150.
```

The copy with the other key could not open the state, and nothing changed. The copy with the same key finished what another copy
had begun. And the first copy, which only asked, knows the new version too:

```bash run
bash rollback.sh draft SEARCH "once more"
```

```text
search runs v150, its only version. There is nothing to roll back to.
```

Stop all three copies with **Ctrl+C** when you are done.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Between the `input_required` answer and the retry, what does Opsdesk keep about the pending confirmation?
:::
- [ ] The open connection to the client, until the engineer has answered
- [ ] A session with the question in it, to match the answer to the right call
- [x] Nothing: the engineer's answer and the sealed state both come back with the retry request
:::explain
That is what lets any copy finish the request. The draft is ordinary application data in its own store, shared like any
other; what belongs to the conversation travels in `requestState`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A retry carries a genuine state for draft A and a ticked box. The form said "from v413 to v412", and checkout runs v412 now. What should Opsdesk do?
:::
- [x] Refuse it, and say that checkout runs v412 now, not v413 as in the form
- [ ] Roll back one version, because the engineer said yes and the seal is genuine
- [ ] Trust Spring AI: it would have refused a state that is no longer true
:::explain
The engineer agreed to one exact change, and that change has already happened. A second one would go to v411, which nobody
confirmed. The seal proves that Opsdesk wrote the state, not that production still looks the same.
:::
:::

:::step{type=deep-dive title="Go deeper: round trips in practice"}
- **Binding to a person.** The specification says state should include the authenticated principal and be refused for
  anyone else. Opsdesk has no sign-in yet. Chapter 6 adds it, and from chapter 7 a draft belongs to whoever made it.
- **When the answer is missing.** A retry may bring the state without the form's answer. The specification says to ask again,
  not to fail. The worked example does that by itself: no answer means "ask".
- **Other input requests.** `InputRequiredResult.builder()` can also send the person to a web page (`elicitUrl`), or ask the
  client's model for a completion (`createMessage`). The approval page could become such a URL request instead of an error. Leave the
  second one alone in new code: the specification of 2026-07-28 marks it (**sampling**) as deprecated, and tells a server that needs a
  model to call the model's own API.
- **Clients that cannot answer.** Without `requiredCapabilities`, Spring AI refuses a client without forms only **after** your
  method has run. For a frozen service that would be too late: the approval request would be open already. Also, a client may
  never retry. So never leave anything half done after the first call.
- **Prompts and resources too.** `prompts/get` and `resources/read` may also answer `input_required`, for example to ask
  which team's runbook to read.
- **Spec and docs:** MCP specification 2026-07-28, "Multi Round-Trip Requests" and its security considerations; Spring
  AI reference, "MCP 2026-07-28 (Modern) Servers" (`InputRequiredResult`, `request-state-secret`).
:::

:::step{type=recap}
You can now:

- explain multi round-trip requests: `input_required`, `inputRequests`, `inputResponses`, `requestState`;
- return an `InputRequiredResult` from a Spring AI tool and finish the work on the retry;
- read what Spring AI's sealed state contains, and what it does and does not protect;
- look at the draft, the version and the freeze again before you act on a yes, and change production with compare and set;
- stop swapped and replayed confirmations in your own code;
- share the key, the drafts, the approvals and the versions, so any copy can finish any request.

Next, chapter 4: lists that change while clients are connected, and how they find out.
:::
