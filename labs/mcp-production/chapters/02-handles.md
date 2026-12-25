:::step{type=story title="Where did the state go?"}
Opsdesk speaks the 2026-07-28 protocol, and that protocol has no sessions: any copy of Opsdesk can answer any request. That is
good for the load balancer, and awkward for work that takes more than one step.

A production rollback is such work. Kaveri Cloud wants it in two steps: first a **draft** that says exactly what would
change ("roll checkout back from v413 to v412, because of INC-2041"), which an engineer and the model can read and
discuss; later, separately, the draft is **carried out**. Between the two steps, something must remember the draft. In
the old protocol that something was the session. Now it has to be explicit: the server stores the draft and gives the
client a **handle**, a short string the client sends back to mean "that draft".

A colleague wrote the first version, and you will run it in a moment. It calls its drafts `rb-1`, `rb-2` and so on, so anyone
can guess the next one. And its drafts never expire: a draft made in November could be carried out in March, long after `v412`
stopped being the right version.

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

:::step{type=try title="Try it: two drafts in a row"}
Each chapter has its own copy of Opsdesk in its own folder, and all of them use port 8080. So stop the Opsdesk of chapter 1
first, if it still runs (**Ctrl+C** in its terminal). Then start this chapter's:

```bash run
cd /workspace/02-handles && mvn -q -o spring-boot:run
```

In a second terminal, make two drafts in a row:

```bash run
cd /workspace/02-handles
for i in 1 2; do
  bash modern.sh tools/call '{"name":"draft_rollback","arguments":{"service":"CHECKOUT","reason":"INC-2041 card timeouts"}}' draft_rollback | jq -r '.result.content[0].text'
done
```

```text
Draft rb-1: roll checkout back from v413 to v412 (INC-2041 card timeouts). Nothing has changed yet.
Draft rb-2: roll checkout back from v413 to v412 (INC-2041 card timeouts). Nothing has changed yet.
```

`draft_status` tells what a draft would do. Ask it for a draft that nobody made:

```bash run
bash modern.sh tools/call '{"name":"draft_status","arguments":{"handle":"rb-9"}}' draft_status | jq '.result | {isError, content}'
```

```text
{
  "isError": true,
  "content": [
    {
      "type": "text",
      "text": "No value present\nNo value present"
    }
  ]
}
```

Remember both answers. You will repair the first one in this chapter's first task, and the second one in its second task.
:::

:::step{type=concept title="Handles: state the client carries a name for" file="02-handles/src/main/java/com/opsdesk/DraftStore.java" line="1-34"}
Without sessions, a server has two ways to keep state from one request to the next:

| | Handle (this chapter) | Request state (chapter 3) |
|---|---|---|
| where the state lives | on the server (a store, a database) | inside the message, sealed by the server |
| what the client holds | a short id, like `rb_BFL3nBrz6HUz-f0hKDHkvg` | an opaque sealed blob |
| what the protocol says | nothing: to MCP it is an ordinary string | it is part of the protocol |
| good for | things people and models talk about, look up, share | one tool call that needs an answer to continue |
| lifetime | you decide, and enforce | set by the server, checked when unsealed |

A handle is safe only if three things hold:

1. **Unguessable.** It must be random enough that nobody can find someone else's: 16 bytes (128 bits) from
   `java.security.SecureRandom`, not a counter and not `java.util.Random` (which is predictable). `UUID.randomUUID()` would be safe
   too: it has 122 random bits, also from a secure generator. We make our own because 22 characters are shorter than its 36.
2. **Short-lived.** It expires. A rollback draft from yesterday describes yesterday's versions.
3. **Checked every time.** Unknown, expired or already used: refused, with a message that tells the model what to do.

Open `DraftStore.java`: a `Draft` record (handle, service, from, to, reason, `expiresAt`, `used`), `save`, `find` and
`use`. Here, with one copy of Opsdesk, the store is a map in memory. A company with three copies needs a store that all of them
share (a database table, or Redis), because a handle made by one copy must be found by another. The lifetime of a draft is
`opsdesk.draft-ttl=10m` in `application.properties` (`ttl` is short for "time to live").

Check yourself: why is a draft's handle not simply the service name, `checkout`? (Two engineers could draft different
rollbacks of checkout; and anyone could "carry out" a draft by guessing the name.)
:::

:::step{type=example title="Worked example: a link that nobody can guess, for one hour"}
Only to read; it is not in your project. A small class that shares a log file by a link. The link has a random code and stops
working after an hour, the two things your drafts need:

```java
record Link(String code, String file, Instant validUntil) {}

class Links {
    private final SecureRandom random = new SecureRandom();

    Link share(String file) {
        byte[] bytes = new byte[12];
        random.nextBytes(bytes);
        String code = "dl-" + HexFormat.of().formatHex(bytes);
        return new Link(code, file, Instant.now().plus(Duration.ofHours(1)).truncatedTo(ChronoUnit.SECONDS));
    }

    String open(Link link) {
        if (Instant.now().isAfter(link.validUntil())) {
            return "This link ended at " + link.validUntil() + ". Share the file again for a new one.";
        }
        return "Here is " + link.file() + ".";
    }
}
```

We shared the same file twice, then opened the first link, and then the same link two hours older:

```text
Link[code=dl-0fe53c0caaa6551dfd96ad70, file=checkout-0912.log, validUntil=2026-12-23T22:52:25Z]
Link[code=dl-a26441830ac807643b044f4e, file=checkout-0912.log, validUntil=2026-12-23T22:52:25Z]
Here is checkout-0912.log.
This link ended at 2026-12-23T20:52:25Z. Share the file again for a new one.
```

1. `nextBytes` fills the array with random bytes. One `SecureRandom` serves the whole class, so it is a field.
2. Raw bytes are not text, so they must be written with letters and digits. `HexFormat` uses 16 of them: 12 bytes become 24
   characters. **Base64url** uses 64 (letters, digits, `-` and `_`), so it is shorter: 16 bytes become 22 characters. In Java,
   `Base64.getUrlEncoder()` is the encoder for it, and `.withoutPadding()` leaves out the `=` signs at the end.
3. `Instant.now()` is this moment, and `plus` adds a `Duration`. `truncatedTo(ChronoUnit.SECONDS)` cuts off the parts of a
   second: people and models read `22:52:25Z` more easily than `22:52:25.800147460Z`. The `Z` means UTC.
4. `open` looks at the clock each time. The refusal says what happened, and what to do now.
:::

:::step{type=task task=draft_handle title="Your turn: unguessable, and expiring" file="02-handles/src/main/java/com/opsdesk/RollbackDrafts.java" line="45-51"}
`draftRollback` makes the drafts. Change three things about them:

| What | Now | Wanted |
|---|---|---|
| the handle | `rb-1`, `rb-2` | `rb_`, then 16 random bytes from a `SecureRandom`, in base64url without padding: 22 characters |
| when it expires | `Instant.MAX`, so never | now plus `ttl`, to the second |
| the answer | ends with `Nothing has changed yet.` | one sentence more, with the time when the draft expires, for example `The draft is valid until 2026-12-24T09:10:31Z.` |

`ttl` is already in the class: it is the setting `opsdesk.draft-ttl`, as a `Duration`. The rest stays as it is. A draft still
changes nothing on the service.

Press **Check**. It makes three drafts that last 5 seconds, and looks at the handles, at the time in the answer, and at
storefront's version, which must not change.
:::

:::step{type=try title="Try it: a handle worth keeping"}
Restart Opsdesk in the first terminal (**Ctrl+C**, then the same command):

```bash run
cd /workspace/02-handles && mvn -q -o spring-boot:run
```

Then draft again in the second terminal:

```bash run
cd /workspace/02-handles && bash modern.sh tools/call '{"name":"draft_rollback","arguments":{"service":"CHECKOUT","reason":"INC-2041 card timeouts"}}' draft_rollback | jq -r '.result.content[0].text'
```

```text
Draft rb_1elYcfEfSzWFGLBApIS7mg: roll checkout back from v413 to v412 (INC-2041 card timeouts). Nothing has changed yet. The draft is valid until 2026-12-23T22:08:42Z.
```

Your handle and your time are different. Ten minutes from now, this draft should be worth nothing. It is not so yet: nobody
looks at the time.
:::

:::step{type=concept title="Refusals that help" file="02-handles/src/main/java/com/opsdesk/RollbackDrafts.java" line="53-65"}
You asked the colleague's `draft_status` for `rb-9`, and it said `No value present`, twice. Those are Java's own words: the code
calls `orElseThrow()`, and when a tool method throws, Spring AI answers with two lines: the exception's message, and the message of
the exception that caused it. This one has no other cause, so both lines are the same. A model that reads "No value present" has no
idea what to do next.

The answer should say what happened and what to do instead. The specification asks for the same: an expired or unknown handle
gets a tool error that says so, so that the model can recover and make a new one. `Results.error` makes such an error:

| Handle | What the answer should say |
|---|---|
| not found | no such draft; how long drafts last; `draft_rollback` makes a new one |
| expired | when it expired; `draft_rollback` makes a new one |
| already used | already carried out (chapter 3 does that); a new draft if needed |

Notice what the "not found" message does **not** say: whether the handle ever existed. To a guesser, every wrong
handle looks the same.

Check yourself: why compare `Instant.now()` with `expiresAt` on every read, instead of deleting drafts with a timer?
(The check is what matters: a timer can run late or not at all, and the draft would still work. A clean-up job may
delete old drafts as well, to save space.)
:::

:::step{type=task task=handle_checks title="Your turn: check every handle" file="02-handles/src/main/java/com/opsdesk/RollbackDrafts.java" line="53-65"}
In `draftStatus`, look at the handle before you describe the draft. There are four cases:

| The handle | Answer with | It says |
|---|---|---|
| nobody made it | `Results.error` | there is no such draft, how long drafts last, and `draft_rollback` |
| its time is over | `Results.error` | when the draft expired, and `draft_rollback` |
| already carried out | `Results.error` | that it was carried out, and `draft_rollback` |
| good | `Results.ok` | what the draft would do, as now, and until when it is valid |

- `drafts.find(handle)` returns an `Optional`, a box with one draft or with none. `isEmpty()` asks whether there is none, and
  `get()` takes the draft out.
- Take the lifetime from `ttl`, and do not write "10 minutes": the setting can change, and in the check it is 5 seconds.
  `toMinutes()` and `toSeconds()` give whole numbers, rounded down. (Our own first version told people that drafts last
  0 minutes.)

Press **Check**. It asks for an unknown handle, for a fresh one, for the same one after its 5 seconds, and for one that was used.
:::

:::step{type=try title="Try it: a draft that runs out"}
Ten minutes is long to wait. Start Opsdesk with drafts that last 5 seconds. A setting on the command line wins over the one in
`application.properties`:

```bash run
cd /workspace/02-handles && mvn -q -o spring-boot:run -Dspring-boot.run.arguments=--opsdesk.draft-ttl=5s
```

In the second terminal, make a draft, ask for its status now and six seconds later, and then ask for the colleague's `rb-1`:

```bash run
cd /workspace/02-handles
status() { bash modern.sh tools/call "{\"name\":\"draft_status\",\"arguments\":{\"handle\":\"$1\"}}" draft_status | jq -r '.result | "isError \(.isError): \(.content[0].text)"'; }
H=$(bash modern.sh tools/call '{"name":"draft_rollback","arguments":{"service":"CHECKOUT","reason":"INC-2041 card timeouts"}}' draft_rollback | grep -o 'rb_[A-Za-z0-9_-]*')
status "$H"
sleep 6
status "$H"
status rb-1
```

```text
isError false: Draft rb_6Vl2m-OeDv8K30BUtMRMPw: roll checkout back from v413 to v412 (INC-2041 card timeouts). Valid until 2026-12-23T21:59:01Z.
isError true: Draft rb_6Vl2m-OeDv8K30BUtMRMPw expired at 2026-12-23T21:59:01Z. Make a new one with draft_rollback.
isError true: No draft rb-1. Drafts last 5 seconds; make a new one with draft_rollback.
```

A model that reads the second or the third line knows what to do next. (The fourth case, a draft that was carried out, has to
wait for chapter 3.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why `SecureRandom` and not `java.util.Random` for handles?
:::
- [ ] `SecureRandom` is faster, and a busy server makes many handles
- [x] From a few values of `java.util.Random`, the next ones can be worked out
- [ ] `java.util.Random` makes only numbers, and a handle needs letters and signs as well
:::explain
`java.util.Random` is a simple formula with one starting number; seeing a few values is enough to compute the rest.
`SecureRandom` is built for secrets: session ids, tokens, handles. It is slower, and both can fill an array with bytes.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Opsdesk runs as three copies, each with its own in-memory `DraftStore`. An engineer drafts on copy A; the next request
goes to copy B. What happens?
:::
- [x] Copy B says that there is no such draft, although copy A has it
- [ ] Copy B asks copy A for the draft, because the protocol connects them
- [ ] Copy B finds the draft, because the client sends it along with the handle
:::explain
A handle names state on the server, so every copy must see the same store, like a database table. The protocol made requests
independent of copies; your data still has to live somewhere they all can reach.
:::
:::

:::step{type=deep-dive title="Go deeper: handles in practice"}
- **Bind handles to people.** Today any caller holding a handle can use it. Chapter 7 adds identity; a handle then
  belongs to the engineer who made it, and another engineer's handle is refused even if they learn it. The specification says
  it in one line: with signed-in callers, a handle is a name, not a permission.
- **Handles in logs.** Until then, whoever reads a handle can act with it. Log that a draft was made, not the whole handle
  (or only its first characters), as `export_logs` masks card numbers.
- **Say the lifetime in the tool's description.** The specification advises it, so that a model knows it before it makes a
  draft. `draft_rollback` says it only in its answer. You could add it.
- **Signed handles instead of stored ones.** A server can put the draft itself into the handle and sign it (an HMAC, or
  a JWT). Nothing to store, but nothing to revoke either; chapter 3's request state works that way, for one call.
- **Expiry and clocks.** With several copies, compare against one clock source (the database's time), or allow a few
  seconds of skew.
- **Spec and docs:** MCP specification 2026-07-28, "Tools" (section "Stateful Tools") and "Security best practices"; Java,
  `java.security.SecureRandom`.
:::

:::step{type=recap}
You can now:

- explain why a stateless protocol needs explicit state, and where handles fit next to request state;
- make handles unguessable with `SecureRandom` and base64url;
- give state a lifetime and check it on every use;
- refuse unknown, expired and used handles with messages that tell the model what to do, and give a guesser nothing.

Next, chapter 3: carrying out a draft, with a confirmation that travels in the requests themselves.
:::
