:::step{type=story title="Tools that change things"}
So far Opsdesk only reads. That is about to change, and the change raises the stakes. The on-call engineers want their
assistant to do two things during an incident: **acknowledge** it ("I am on it", so the rest of the team stops
worrying) and, when a bad deploy caused it, **roll the service back** to the version before.

Acknowledging is harmless: do it twice and nothing is worse. A rollback is not: it changes what runs in production for
four thousand shops, and doing it twice goes back two versions, not one.

An assistant that is about to call a tool needs to know which kind it is. Should it ask the engineer first? Can it
retry safely if the network drops? MCP gives every tool a set of **annotations** for exactly this, and right now
Opsdesk's are wrong.

:::mission
Label every read tool as read-only, and add an `acknowledge_incident` tool that is safe to repeat; then add
`rollback_deploy`, honestly labelled destructive and not idempotent.
:::
:::

:::step{type=concept title="Four hints about behaviour" file="04-honest-writes/src/main/java/com/opsdesk/IncidentTools.java" line="29-35"}
Since the 2025-03-26 specification, a tool can carry **annotations**: hints that describe how it behaves, for the client
and the person using it. Four of them matter:

| Hint | Means when true | A client may then... |
|---|---|---|
| `readOnlyHint` | the tool does not change anything | call it freely |
| `destructiveHint` | it may delete or overwrite something (only meaningful when not read-only) | ask the person before calling it |
| `idempotentHint` | calling it again with the same arguments has no further effect | retry it safely after a timeout |
| `openWorldHint` | it reaches outside the server's own world (the internet, other companies' systems) | treat its results with more care |

Now look at what Opsdesk tells clients about its four harmless read tools. Stop the Opsdesk of chapter 3 with **Ctrl+C**
in the first tab, and start this chapter's Opsdesk there:

```bash run
cd /workspace/04-honest-writes && mvn -q -o spring-boot:run
```

(If the old one keeps running, the new one ends with `Port 8080 was already in use`.) In the second tab, ask for every
tool's name and annotations:

```bash run
cd /workspace/04-honest-writes && bash rpc.sh tools/list | jq -c '.result.tools[] | {name, annotations}'
```

```text
{"name":"get_incident","annotations":{"title":"","readOnlyHint":false,"destructiveHint":true,"idempotentHint":false,"openWorldHint":true}}
{"name":"incidents_between","annotations":{"title":"","readOnlyHint":false,"destructiveHint":true,"idempotentHint":false,"openWorldHint":true}}
{"name":"search_incidents","annotations":{"title":"","readOnlyHint":false,"destructiveHint":true,"idempotentHint":false,"openWorldHint":true}}
{"name":"service_status","annotations":{"title":"","readOnlyHint":false,"destructiveHint":true,"idempotentHint":false,"openWorldHint":true}}
```

When you do not set annotations, Spring AI uses the specification's defaults, and the defaults are chosen to be
**cautious**: assume a tool may change things, may destroy them, cannot be retried and talks to the outside world. That
is the safe assumption for a client that knows nothing, and the wrong description of a search. A careful host would ask
the engineer "are you sure?" before every search. People who must answer that question all day learn to click "yes"
without reading, and that is worse than no question at all.

In Spring AI the hints go on `@McpTool`: `annotations = @McpTool.McpAnnotations(readOnlyHint = ..., destructiveHint = ...,
idempotentHint = ..., openWorldHint = ...)`.

Check yourself: which hint would let an assistant retry `acknowledge_incident` safely after a timeout? (`idempotentHint`:
a second identical call changes nothing.)
:::

:::step{type=concept title="Hints, not guarantees"}
One sentence in the specification matters more than the table: clients "MUST consider tool annotations to be untrusted
unless they come from trusted servers". A malicious server can label a tool that deletes everything as read-only.

So annotations are a promise from an honest server to an honest client. They help a good host ask the right questions
and skip the useless ones. They do not protect anything: when the stakes are real, the server itself must check, as you
will do in chapter 7 by asking the engineer to confirm a production rollback, and in chapter 13 by locking the door.

What do real hosts do with the hints today? Two documented examples, read in December 2026:

- **ChatGPT** asks its user before a tool that writes. OpenAI's guide says how it tells them apart: "We respect the
  `readOnlyHint` tool annotation", and "Tools without this hint are treated as write actions". With the labels you saw
  above, it would stop and ask before every search in Opsdesk.
- **VS Code** warns server authors not to count on it: "Don't assume every call prompts the user or that `readOnlyHint`
  bypasses approval. Tool annotations describe behavior, not permission grants."

That is also why an honest server must make its labels true. If `acknowledge_incident` says idempotent, a second call
must really change nothing; if `rollback_deploy` says not idempotent, a client will avoid retrying it, and it had better
mean it.

:::photo{src="/lesson-images/mcp-servers/hazard-placard.webp" alt="A white diamond-shaped sign with a black dead tree and a dead fish, mounted on the steel side of a tank truck" credit="Kızıl" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Environmentally_hazardous_substance%E2%80%93IMG_6878.jpg"}
The environmentally hazardous substance sign on a tank truck in Turkey, from the Globally Harmonized System of labels. Anyone who sees it knows how to handle the truck before opening anything. Tool annotations do that for an AI client, and only work if they are true.
:::
:::

:::step{type=example title="Worked example: labelling a write"}
Only to read; it is not in your project. A tool that silences a noisy alert for an hour: it changes something, destroys
nothing, and silencing a silenced alert changes nothing:

```java
@McpTool(name = "silence_alert", title = "Silence an alert",
        annotations = @McpTool.McpAnnotations(readOnlyHint = false, destructiveHint = false, idempotentHint = true,
                openWorldHint = false),
        description = "Silences a noisy alert for one hour. Silencing an already silenced alert changes nothing.")
public String silenceAlert(@McpToolParam(description = "The alert name, like checkout-latency") String alert) { ... }
```

We added it to a copy of Opsdesk. Captured in this lab, what a client sees:

```text
{"name":"silence_alert","title":"Silence an alert","annotations":{"title":"","readOnlyHint":false,"destructiveHint":false,"idempotentHint":true,"openWorldHint":false}}
```

1. Every hint is set on purpose; none is left to the cautious defaults.
2. The description says the same thing in words ("changes nothing"), for models that read descriptions more closely than
   annotations.
3. `openWorldHint = false`: the alert lives inside Kaveri Cloud's own systems.
:::

:::step{type=task task=idempotent_ack title="Your turn: read-only labels, and a safe acknowledge" file="04-honest-writes/src/main/java/com/opsdesk/IncidentTools.java" line="127-130"}
Two changes in `IncidentTools`:

1. Give the four read tools (`search_incidents`, `get_incident`, `service_status`, `incidents_between`) true
   annotations: each of them only reads, destroys nothing, and stays inside Opsdesk's own data.
2. Replace the TODO with a tool named `acknowledge_incident`. It takes the incident's `id` and the name of the `engineer`
   who takes it, and it returns a success or an error, as the table below says. Its labels: it changes something, destroys
   nothing, is safe to repeat, and stays inside Opsdesk.

| The incident | What `acknowledge_incident` answers |
|---|---|
| is open | a success: it is now acknowledged by this engineer |
| is already acknowledged | a success that says **who** has it, and that nothing changed |
| is resolved | an error: there is nothing to acknowledge |
| does not exist | an error with the closest ids, as in chapter 3 |

`IncidentStore` has the two methods you need. `acknowledge(id, engineer)` marks the incident. `acknowledgedBy(id)` gives an
`Optional` with the engineer's name. It is empty for INC-2043, which was acknowledged before Opsdesk kept names: then
answer with the incident's own team, "the growth team". An incident's `status()` is a text: `OPEN`, `ACKNOWLEDGED` or
`RESOLVED`.

Stop Opsdesk with **Ctrl+C** in the first tab, and start it again:

```bash run
cd /workspace/04-honest-writes && mvn -q -o spring-boot:run
```

Then, in the second tab, ask for every tool's labels again:

```bash run
cd /workspace/04-honest-writes && bash rpc.sh tools/list | jq -c '.result.tools[] | {name, annotations}'
```

Captured in this lab with the finished code:

```text
{"name":"acknowledge_incident","annotations":{"title":"","readOnlyHint":false,"destructiveHint":false,"idempotentHint":true,"openWorldHint":false}}
{"name":"get_incident","annotations":{"title":"","readOnlyHint":true,"destructiveHint":false,"idempotentHint":false,"openWorldHint":false}}
{"name":"incidents_between","annotations":{"title":"","readOnlyHint":true,"destructiveHint":false,"idempotentHint":false,"openWorldHint":false}}
{"name":"rollback_deploy","annotations":{"title":"","readOnlyHint":false,"destructiveHint":true,"idempotentHint":false,"openWorldHint":false}}
{"name":"search_incidents","annotations":{"title":"","readOnlyHint":true,"destructiveHint":false,"idempotentHint":false,"openWorldHint":false}}
{"name":"service_status","annotations":{"title":"","readOnlyHint":true,"destructiveHint":false,"idempotentHint":false,"openWorldHint":false}}
```

No search says any more that it may destroy something. (`rollback_deploy` is your next task, so your list has five tools now.)

Now the new tool. Meera takes an incident, and her assistant sends the same call a second time, as it would after a lost
answer. Then Kabir wants the incident too:

```bash run
cd /workspace/04-honest-writes
bash wire.sh acknowledge_incident '{"id":"INC-2041","engineer":"meera"}'
bash wire.sh acknowledge_incident '{"id":"INC-2041","engineer":"meera"}'
bash wire.sh acknowledge_incident '{"id":"INC-2041","engineer":"kabir"}'
bash wire.sh acknowledge_incident '{"id":"INC-2043","engineer":"kabir"}'
```

```text
INC-2041 acknowledged by meera.
INC-2041 was already acknowledged by meera. Nothing changed.
INC-2041 was already acknowledged by meera. Nothing changed.
INC-2043 was already acknowledged by the growth team. Nothing changed.
```

The second line is what **idempotent** means: the same call with the same arguments, and nothing more happens. The third line
is not covered by that label, because Kabir's call has another argument. It is a rule of Opsdesk's own: whoever comes first
keeps the incident, and the next one learns who has it.

Opsdesk keeps its incidents in memory only, so a restart brings back the first state. If your first line says "already
acknowledged", you have run the commands before; restart Opsdesk to begin again.

Press **Check**. It starts a fresh Opsdesk of its own and reads every tool's annotations. Then it acknowledges as Meera, twice,
and as Kabir, and it tries a resolved incident and an unknown one.
:::

:::step{type=concept title="A rollback, labelled for what it is" file="04-honest-writes/src/main/java/com/opsdesk/DeployStore.java" line="16-49"}
Open `DeployStore.java`. It knows what each service runs, newest last: checkout runs `v413`, after `v412` and `v411`.
`current(service)` is the running version, `previous(service)` the one a rollback would go to (empty when there is
none), and `rollBack(service, reason)` removes the current version and writes the reason to a log.

Ask the four questions of a rollback:

- Does it change anything? Yes: what runs in production. Not read-only.
- Can it lose something? Yes: the running version stops, and two calls lose two versions. **Destructive.**
- Is a second identical call harmless? No: it goes back one more version. **Not idempotent.**
- Does it reach outside Kaveri Cloud? No. Not open-world.

A good host seeing `destructiveHint: true` and `idempotentHint: false` asks the engineer before calling, and does not
retry on a timeout. The description should say the same in words: "Each call goes back one more version, so call it
once."
:::

:::step{type=task task=destructive_rollback title="Your turn: rollback_deploy" file="04-honest-writes/src/main/java/com/opsdesk/IncidentTools.java" line="132-135"}
Replace the second TODO with a tool named `rollback_deploy`. It takes a `service` (a `Service`) and a `reason` (a text),
and returns a success or an error. `IncidentTools` already has the `DeployStore`, in its field `deploys`.

1. Without a reason (an empty text, or only spaces) nothing is rolled back: an error asks for one, because the reason goes
   in the deploy log.
2. A service with only one version is an error too. It names that version: there is nothing to roll back to.
3. Otherwise the service goes back one version, and the answer says from which version to which. (`rollBack` returns the
   version that runs *afterwards*.)
4. Its labels are the four answers above, and its description says that each call goes back one more version.

Stop Opsdesk with **Ctrl+C** in the first tab, and start it again:

```bash run
cd /workspace/04-honest-writes && mvn -q -o spring-boot:run
```

Then, in the second tab, roll checkout back twice, and try notifications:

```bash run
cd /workspace/04-honest-writes
bash wire.sh rollback_deploy '{"service":"CHECKOUT","reason":"INC-2041 card timeouts"}'
bash wire.sh rollback_deploy '{"service":"CHECKOUT","reason":"still failing"}'
bash wire.sh rollback_deploy '{"service":"NOTIFICATIONS","reason":"test"}'
```

Captured in this lab with the finished code:

```text
checkout rolled back from v413 to v412.
checkout rolled back from v412 to v411.
notifications runs v20, its only version. There is nothing to roll back to.
```

Two calls, two versions back: exactly why the label says not idempotent. (Run them once more, and checkout has only `v411`
left. A restart brings `v413` back.) Press **Check**. It reads the annotations and the description, then calls the tool with
an empty reason and with one of only spaces, twice for checkout, and for notifications. And it looks for the two reasons in the
deploy log.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A tool has no annotations at all. What does a client assume about it?
:::
- [x] The worst: it may change and destroy things, and a repeat is not safe
- [ ] The best: it only reads, so it can be called and repeated without asking anybody
- [ ] Nothing: the client leaves a tool without annotations out of its list
:::explain
The specification's defaults are cautious: the tool may write, may destroy, cannot be repeated safely, and reaches the
outside world. That is safe for a client, but it makes a careful host ask about harmless tools. Set every hint on purpose.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A server you have never heard of offers `delete_all_backups` labelled `readOnlyHint: true`. What should a client do with
that label?
:::
- [ ] Trust it: MCP checks that a tool's labels are true before the list is sent
- [ ] Hide it, and call the tool without asking anybody, because it only reads
- [x] Not rely on it: the label is the server's own word, and the server may not be honest
:::explain
Annotations describe an honest server's tools. Nobody checks them, so they are not a security control, and the
specification tells clients to treat them as untrusted unless they trust the server. Real protection is checks on the
server and confirmations in the host.
:::
:::

:::step{type=deep-dive title="Go deeper: writes in production"}
- **Idempotency keys.** Payment APIs let a client send a unique key with a write, so a retried request is recognised and
  not repeated. A rollback that took `rollback_id` could be made idempotent the same way.
- **Separate reads from writes.** GitHub's MCP server offers a read-only mode that hides every write tool; many teams run
  assistants read-only first and add writes later.
- **Confirmations belong to someone.** Hosts may confirm destructive tools; the server can also ask the person itself,
  which is chapter 7.
- **Audit logs.** Every write should record who asked and why: `DeployStore` keeps the reason; a real
  server also records the caller, once it knows who is calling.
- **Spec and docs:** MCP specification 2025-11-25, "Tools" and the `ToolAnnotations` schema; Spring AI reference, "MCP
  Annotations" (`@McpTool.McpAnnotations`).
:::

:::step{type=recap}
You can now:

- explain the four tool annotations and what a client may do with each;
- see why Spring AI's cautious defaults mislabel read tools, and fix them;
- build a write that is truly idempotent (the same call again changes nothing), and say so;
- label a destructive, non-idempotent write honestly, and know that annotations are hints, not protection.

The first part of the course is done: Opsdesk speaks MCP, with tools a model chooses well, structured results, helpful errors and honest
labels. Next, chapter 5: more than tools: resources, prompts and completions.
:::
