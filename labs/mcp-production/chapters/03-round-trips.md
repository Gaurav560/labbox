:::step{type=story title="Confirm, without a session"}
Opsdesk's first `rollback_deploy` asked the engineer to confirm in the middle of the call: it sent the client a
request of its own (`elicitation/create`) and **waited** on the open connection for the answer. That needs a session,
the 2026 protocol has none, and in chapter 1 you deleted that version, which Spring AI had been skipping at start-up.

The draft from chapter 2 is ready to be carried out. It still needs the engineer's yes, and now it needs it without
anyone waiting on an open connection, possibly with the answer arriving at a **different copy** of Opsdesk.

The 2026-07-28 revision's answer is **multi round-trip requests**: the server does not ask and wait. It answers "I need
input first", says what input, and hands the client a sealed note to bring back. The client gets the answer from the
person and sends the whole request again, with the answer and the note. Any copy can finish it.

:::mission
Bring back `rollback_deploy` for drafts: the first call returns `input_required` with a confirmation form and the draft
as sealed request state; the retry carries out the draft. Then make it work across two copies of Opsdesk.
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

:::step{type=concept title="input_required, inputResponses, requestState" file="03-round-trips/src/main/java/com/opsdesk/RollbackDrafts.java" line="89-108"}
The flow, from the specification's "Multi Round-Trip Requests" page:

1. The client calls `tools/call` as usual.
2. The server answers with a result whose `resultType` is `input_required`. It holds `inputRequests` (a map: key to an
   `elicitation/create` or similar request) and optionally a `requestState`, an opaque string.
3. The client fulfils the input requests (asks the person) and sends `tools/call` **again**, a new request with a new id,
   with `inputResponses` (the same keys, with the answers) and the `requestState` echoed back exactly.
4. The server finishes, using the answers.

Between steps 2 and 3, the server keeps **nothing**. Everything it needs is in the retry. That is why the state must be
protected: it passes through the client, and the specification says servers must treat it as attacker-controlled. Spring
AI seals it with an HMAC. We decoded one in this lab (the part before the dot is base64 JSON):

```text
{"v":1,"s":"rb_H12PoqAL-9964YRCIviRew","exp":1796333486898,"m":"tools/call","n":"rollback_deploy"}
```

`s` is your state; `exp` an expiry (10 minutes by default); `m` and `n` the method and tool it belongs to; the part after
the dot is the signature. Two lessons from that line:

- **Sealed is not secret.** Anyone can read it. Put a handle in it, never a password or a customer's data.
- **It is bound to the tool, not to its arguments.** We tried it: a retry of `rollback_deploy` for a *different* draft,
  carrying the first draft's state, was accepted by Spring AI. Your code must compare.

The check of the signature also catches tampering. Captured, the same state with its last character changed:

```text
{"jsonrpc":"2.0","id":1,"error":{"code":-32602,"message":"Invalid or expired requestState"}}
```

In Java, Spring AI lets a tool return `McpSchema.CallToolOutcome` (from `io.modelcontextprotocol.modern`): either a
`CallToolResult` or an `InputRequiredResult`. `McpModernSyncRequestContext` tells you `isRetry()`, gives
`requestState()` (already opened and checked) and `inputResponse(key, type)`. `RollbackDrafts.java` already has
`CONFIRM_SCHEMA` (one required checkbox), `problem(handle)` (unknown, expired or used, as in chapter 2) and
`ModernResults` for results in the modern types.

Check yourself: why does a request state expire, even though it is signed? (A signed note can be replayed. Expiry limits
how long a captured confirmation is worth anything; using the draft up stops replays for good.)
:::

:::step{type=task task=input_required title="Your turn: ask, then finish on retry" file="03-round-trips/src/main/java/com/opsdesk/RollbackDrafts.java" line="110-115"}
Add `rollback_deploy` to `RollbackDrafts`, labelled destructive, returning `McpSchema.CallToolOutcome`:

1. Parameters: `McpModernSyncRequestContext ctx` and `String handle`.
2. **First call** (`!ctx.isRetry()`): return `problem(handle)` if there is one. Keep the festival sale change freeze: if
   `deploys.frozen(...)` and `approvals.approved(...)` is empty, return a `ModernResults.error` with the approval page
   (`approvals.request`, `approvals.url`). Otherwise return
   `McpSchema.InputRequiredResult.builder().elicit("confirm", form).requestState(handle).build()`, where `form` is
   `McpSchema.ElicitFormRequest.builder("Roll checkout back from v413 to v412 in production? Reason: ...", CONFIRM_SCHEMA).build()`.
3. **Retry**: take the handle from `ctx.requestState()`. If the argument differs, refuse. Check `problem(...)` again (it
   may have expired, or been carried out by another call). Read the answer with
   `Map<String, Object> answer = ctx.inputResponse("confirm", Map.class)`: its `action`, and `content.confirm`.
4. Roll back only on `accept` with `confirm` true; then `drafts.use(handle)`, and `approvals.use(...)` if one was used.
   Decline or anything else: say nothing changed and which version still runs.

Restart Opsdesk. A client must declare elicitation, or Spring AI refuses with -32021 "Missing required client
capability" (captured in this lab), so `modern.sh` takes `MCP_CAPABILITIES`. Captured with the finished code, for a
checkout draft whose freeze approval (CHG-5012) had been given, the first answer (`_meta` left out):

```text
{"inputRequests":{"confirm":{"params":{"mode":"form","message":"Roll checkout back from v413 to v412 in production? Reason: INC-2041 card timeouts","requestedSchema":{"required":["confirm"],"type":"object","properties":{"confirm":{"description":"Tick to roll back now","type":"boolean"}}}},"method":"elicitation/create"}},"requestState":"eyJ2IjoxLCJzIjoicmJfSDEyUG9xQUwtOTk2NFlSQ0l2aVJldyIsImV4cCI6MTc5NjMzMzQ4Njg5OCwibSI6InRvb2xzL2NhbGwiLCJuIjoicm9sbGJhY2tfZGVwbG95In0.zXrn06bJYdD5sUJS2dVeGgu2JFhdVUIID4lI1VXFwds","resultType":"input_required"}
```

Then the retry with `"inputResponses":{"confirm":{"action":"accept","content":{"confirm":true}}}` and that state, and the
same retry once more:

```text
"checkout rolled back from v413 to v412. Change approval: CHG-5012."
"Draft rb_H12PoqAL-9964YRCIviRew was already carried out. Make a new one with draft_rollback if needed."
```

The replay was stopped by the draft, not by the seal: the state was still valid. Press **Check**. It drafts, asks,
swaps a draft under the state, declines, confirms, and replays.
:::

:::step{type=concept title="Two copies, one key" file="03-round-trips/src/main/resources/application.properties" line="33-37"}
Since Opsdesk moved to the 2026 protocol, its start-up log has had this warning, from the SDK:

```text
HmacRequestStateCodec: no key configured, generated a random per-process key. State sealed by this instance cannot be opened by another ins...
```

(Cut, marked `...`.) Each copy invents its own key. With three copies, state sealed by one cannot be opened by the
others. Captured in this lab, a confirmation asked by the copy on port 8080 and retried on a copy started with a
different key (port 8082), then on one with the same key (port 8081):

```text
retry on 8082 (another key):
{"code":-32602,"message":"Invalid or expired requestState"}
retry on 8081 (same key):
"search rolled back from v151 to v150."
```

Two things must be shared for a retry to finish anywhere:

| Shared | How | In this lab |
|---|---|---|
| the sealing key | `spring.ai.mcp.server.modern.request-state-secret` | from the environment, `OPSDESK_STATE_SECRET` |
| the drafts | a store every copy reads | `DraftStore` now keeps drafts in `opsdesk.shared-dir` (a stand-in for a database) |

The key is a secret: whoever has it can forge request state. It comes from the environment (or a secrets manager), never
from a file in the repository. Your lab machine has `OPSDESK_STATE_SECRET` set, as it has the gateway's settings.

Check yourself: you rotate the key on a Tuesday afternoon. What happens to confirmations in flight? (Their state was
sealed with the old key and is now refused; the engineer is asked again. Rotate when that is acceptable, or accept both
keys for a few minutes.)
:::

:::step{type=task task=two_replicas title="Your turn: the shared key" file="03-round-trips/src/main/resources/application.properties" line="33-37"}
1. In `application.properties`, set `spring.ai.mcp.server.modern.request-state-secret=${OPSDESK_STATE_SECRET}`. With no
   default after the name, a copy started without the variable fails at once, instead of sealing with a random key and
   breaking confirmations later.
2. Start two copies and try it, as we did:

```bash run
cd /workspace/03-round-trips && mvn -q -o package -DskipTests && (java -jar target/opsdesk-1.0.0.jar --server.port=8081 --opsdesk.allowed-hosts=localhost:8081 > /tmp/copy2.log 2>&1 &) && echo started
```

The second copy needs its own host name in the allowlist (a host includes its port). Ask with the copy on 8080 and retry with `MCP_URL=http://localhost:8081/mcp bash modern.sh ...`. Press **Check**. It
starts a second copy of Opsdesk next to the first, sharing the drafts folder, asks on one and confirms on the other.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Between the `input_required` answer and the retry, what does Opsdesk keep about the pending confirmation?
:::
- [ ] The open connection to the client
- [ ] A session with the question in it
- [x] Nothing about the request itself: everything comes back in the retry (the draft lives in its store, as before)
:::explain
That is what lets any copy finish the request. The draft is ordinary application data, shared like any other; the
conversation state travels in `requestState`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A retry carries a valid request state for draft A, but its argument names draft B. What should Opsdesk do?
:::
- [ ] Trust the argument: the client knows best
- [ ] Trust Spring AI: it checked the seal
- [x] Refuse: the confirmation was given for A, and the seal is not bound to the arguments
:::explain
We tried it: Spring AI's seal covers the method and the tool name, not the arguments. The specification asks servers to
bind state to the request's salient parameters; the handle in the state is that binding, if you compare it.
:::
:::

:::step{type=deep-dive title="Go deeper: round trips in practice"}
- **Binding to a person.** The specification says state should include the authenticated principal and be refused for
  anyone else. Opsdesk has no sign-in yet; chapters 6 and 7 add it.
- **Other input requests.** `InputRequiredResult.builder()` can also ask for a URL elicitation (`elicitUrl`) or a model
  completion; the change freeze approval could become a URL input request instead of an error.
- **Clients that cannot answer.** Spring AI refused a client without the elicitation capability before your code ran
  (-32021, with the capability it needed in `data`). A client may also simply never retry: never leave anything half
  done after the first call.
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
- stop swapped and replayed confirmations in your own code;
- share the sealing key from the environment so any copy can finish any request.

Next, chapter 4: lists that change while clients are connected, and how they find out.
:::
