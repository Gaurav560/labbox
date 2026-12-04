:::step{type=story title="Where did the state go?"}
Without sessions (the 2026-07-28 protocol, as in chapter 1's tour), any copy of Opsdesk answers any request. That is good for the load balancer and awkward
for work that takes more than one step.

A production rollback is such work. Kaveri Cloud wants it in two steps: first a **draft** that says exactly what would
change ("roll checkout back from v413 to v412, because of INC-2041"), which an engineer and the model can read and
discuss; later, separately, the draft is **carried out**. Between the two steps, something must remember the draft. In
the old protocol that something was the session. Now it has to be explicit: the server stores the draft and gives the
client a **handle**, a short string the client sends back to mean "that draft".

A colleague wrote the first version. Captured in this lab, two drafts in a row:

```text
Draft rb-1: roll checkout back from v413 to v412 (INC-2041 card timeouts). Nothing has changed yet.
Draft rb-2: roll checkout back from v413 to v412 (INC-2041 card timeouts). Nothing has changed yet.
```

Anyone can guess `rb-3`. And these drafts never expire: a draft made in November could be carried out in March, long
after `v412` stopped being the right version.

:::mission
Give drafts unguessable handles and a lifetime; then make `draft_status` refuse unknown and expired handles with a
message that says what to do next.
:::
:::

:::step{type=history title="A ticket for the thing you left"}
At a railway left-luggage office, you hand over your bags and receive a numbered ticket. The bags stay with the railway;
you carry only the ticket. To collect them, you show it. When the bags go back, the clerk crosses the ticket out, so it
cannot be used again.

:::photo{src="/lesson-images/mcp-servers/left-luggage-ticket-1987.webp" alt="A Czechoslovak railway left-luggage ticket numbered K 006993, for four bicycles, stamped at Karlstejn station and crossed out with a large X in purple ink" credit="Czechoslovak State Railways (ČSD)" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Left_luggage_ticket_CSD_Karlstejn_1987.jpg"}
A left-luggage ticket from Karlštejn station, Czechoslovakia, 1987, for four bicycles. It was crossed out when the bicycles were collected, so it could not be used again.
:::

A handle is that ticket. The state stays on the server; the client carries a token that names it; the server checks the
token every time, and a token works for a limited time and, once used, never again.
:::

:::step{type=concept title="Handles: state the client carries a name for" file="02-handles/src/main/java/com/opsdesk/DraftStore.java" line="1-34"}
The 2026-07-28 revision gives servers two ways to keep state across requests without sessions:

| | Handle (this chapter) | Request state (chapter 3) |
|---|---|---|
| where the state lives | on the server (a store, a database) | inside the message, sealed by the server |
| what the client holds | a short id, like `rb_BFL3nBrz6HUz-f0hKDHkvg` | an opaque sealed blob |
| good for | things people and models talk about, look up, share | one tool call that needs an answer to continue |
| lifetime | you decide, and enforce | set by the server, checked when unsealed |

A handle is safe only if three things hold:

1. **Unguessable.** It must be random enough that nobody can find someone else's: 16 bytes (128 bits) from
   `java.security.SecureRandom`, not a counter and not `java.util.Random` (which is predictable).
2. **Short-lived.** It expires. A rollback draft from yesterday describes yesterday's versions.
3. **Checked every time.** Unknown, expired or already used: refused, with a message that tells the model what to do.

Open `DraftStore.java`: a `Draft` record (handle, service, from, to, reason, `expiresAt`, `used`), `save`, `find` and
`use`. In a company with three copies of Opsdesk, this store must be shared (a database table or Redis): a handle made by
one copy must be found by another. Here, one copy, it is a map. The lifetime is `opsdesk.draft-ttl=10m` in
`application.properties`.

Check yourself: why is a draft's handle not simply the service name, `checkout`? (Two engineers could draft different
rollbacks of checkout; and anyone could "carry out" a draft by guessing the name.)
:::

:::step{type=task task=draft_handle title="Your turn: unguessable, and expiring" file="02-handles/src/main/java/com/opsdesk/RollbackDrafts.java" line="45-51"}
In `draftRollback`:

1. Replace the counter with a `SecureRandom` field. Make the handle `"rb_"` + 16 random bytes, encoded with
   `Base64.getUrlEncoder().withoutPadding()`: 22 characters that are safe in JSON and URLs.
2. Set `expiresAt` to `Instant.now().plus(ttl)`, truncated to seconds (`.truncatedTo(ChronoUnit.SECONDS)`), instead of
   `Instant.MAX`.
3. End the answer with when the draft stops being valid: `The draft is valid until 2026-12-03T21:10:31Z.`

Restart Opsdesk and draft one:

```bash run
cd /workspace/02-handles && bash modern.sh tools/call '{"name":"draft_rollback","arguments":{"service":"CHECKOUT","reason":"INC-2041 card timeouts"}}' draft_rollback
```

Captured in this lab with the finished code:

```text
Draft rb_BFL3nBrz6HUz-f0hKDHkvg: roll checkout back from v413 to v412 (INC-2041 card timeouts). Nothing has changed yet. The draft is valid until 2026-12-03T21:10:31Z.
```

Press **Check**. It makes three drafts and looks at the handles, the expiry, and storefront's version (which must not
change).
:::

:::step{type=concept title="Refusals that help" file="02-handles/src/main/java/com/opsdesk/RollbackDrafts.java" line="53-65"}
`draft_status` reads a draft. The colleague's version calls `orElseThrow()`. Captured in this lab, an unknown handle:

```text
No value present
No value present
```

An old lesson again: a thrown exception arrives twice, in Java's words. A model given "No value present" has no
idea what to do next. The answer should say what happened and what to do instead, the same for every refusal:

| Handle | Answer (`Results.error`) |
|---|---|
| not found | no such draft; drafts last 10 minutes; `draft_rollback` makes a new one |
| expired | expired at what time; `draft_rollback` makes a new one |
| already used | already carried out (chapter 3 uses this); a new draft if needed |

Notice what the "not found" message does **not** say: whether the handle ever existed. To a guesser, every wrong
handle looks the same.

Check yourself: why compare `Instant.now()` with `expiresAt` on every read, instead of deleting drafts with a timer?
(The check is what matters: a timer can run late or not at all, and the draft would still work. A clean-up job may
delete old drafts as well, to save space.)
:::

:::step{type=task task=handle_checks title="Your turn: check every handle" file="02-handles/src/main/java/com/opsdesk/RollbackDrafts.java" line="53-65"}
In `draftStatus`, before describing the draft:

1. Not found: `Results.error("No draft " + handle + ". Drafts last 10 minutes; make a new one with draft_rollback.")`
   (say the real lifetime from `ttl`).
2. Expired (`Instant.now().isAfter(expiresAt)`): `Results.error` with when it expired, and `draft_rollback`.
3. Used: `Results.error` saying it was already carried out.
4. Otherwise, describe it, with `Valid until ...`.

Captured in this lab with the finished code and drafts lasting 5 seconds (started with `--opsdesk.draft-ttl=5s`): a
fresh draft's status, the same handle six seconds later, and the colleague's `rb-1`:

```text
{"content":[{"type":"text","text":"Draft rb_BFL3nBrz6HUz-f0hKDHkvg: roll checkout back from v413 to v412 (INC-2041 card timeouts). Valid until 2026-12-03T21:10:31Z."}],"isError":false,...}
{"content":[{"type":"text","text":"Draft rb_BFL3nBrz6HUz-f0hKDHkvg expired at 2026-12-03T21:10:31Z. Make a new one with draft_rollback."}],"isError":true,...}
{"content":[{"type":"text","text":"No draft rb-1. Drafts last 10 minutes; make a new one with draft_rollback."}],"isError":true}
```

(The `resultType` and `_meta` at the end of each result cut, marked `...`.) Our first version said "Drafts last 0
minutes" with the 5-second setting; the finished code says seconds when the lifetime is under a minute. Press **Check**.
It runs Opsdesk with drafts lasting 2 seconds, asks for an unknown handle, a fresh one, and the same one 2.6 seconds
later.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why `SecureRandom` and not `java.util.Random` for handles?
:::
- [ ] `SecureRandom` is faster
- [x] `java.util.Random` is predictable: from a few outputs, the next ones can be worked out
- [ ] `java.util.Random` cannot make 16 bytes
:::explain
`java.util.Random` is a simple formula seeded once; seeing a few values is enough to compute the rest. `SecureRandom` is
built for secrets: session ids, tokens, handles.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Opsdesk runs as three copies, each with its own in-memory `DraftStore`. An engineer drafts on copy A; the next request
goes to copy B. What happens?
:::
- [ ] Copy B finds the draft through the protocol
- [x] Copy B answers "No draft ...": the store must be shared, like a database table
- [ ] The client sends the draft itself along with the handle
:::explain
A handle names state on the server, so every copy must see the same store. The protocol made requests independent of
copies; your data still has to live somewhere they all can reach.
:::
:::

:::step{type=deep-dive title="Go deeper: handles in practice"}
- **Bind handles to people.** Today any caller holding a handle can use it. Chapter 7 adds identity; a handle then
  belongs to the engineer who made it, and another engineer's handle is refused even if they learn it.
- **Handles in logs.** A handle is a capability: whoever has it can act. Log that a draft was made, not the whole handle
  (or only its first characters), as `export_logs` masks card numbers.
- **Signed handles instead of stored ones.** A server can put the draft itself into the handle and sign it (an HMAC, or
  a JWT). Nothing to store, but nothing to revoke either; chapter 3's request state works that way, for one call.
- **Expiry and clocks.** With several copies, compare against one clock source (the database's time), or allow a few
  seconds of skew.
- **Spec and docs:** MCP specification 2026-07-28, "Overview" (state and sessions) and "Security best practices";
  Java, `java.security.SecureRandom`.
:::

:::step{type=recap}
You can now:

- explain why a stateless protocol needs explicit state, and where handles fit next to request state;
- make handles unguessable with `SecureRandom` and base64url;
- give state a lifetime and check it on every use;
- refuse unknown, expired and used handles with messages that tell the model what to do, and give a guesser nothing.

Next, chapter 3: carrying out a draft, with a confirmation that travels in the requests themselves.
:::
