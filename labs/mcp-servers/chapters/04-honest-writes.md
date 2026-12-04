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

Now look at what Opsdesk tells clients about its harmless search. Captured in this lab, from `tools/list`:

```text
{"name":"search_incidents","annotations":{"title":"","readOnlyHint":false,"destructiveHint":true,"idempotentHint":false,"openWorldHint":true}}
```

When you do not set annotations, Spring AI uses the specification's defaults, and the defaults are chosen to be
**cautious**: assume a tool may change things, may destroy them, cannot be retried and talks to the outside world. That
is the safe assumption for a client that knows nothing, and the wrong description of a search. A careful host would ask
the engineer "are you sure?" before every search: an assistant that cries wolf on every call teaches people to click
"yes" without reading, which is worse than no question at all.

In Spring AI the hints go on `@McpTool`: `annotations = @McpTool.McpAnnotations(readOnlyHint = ..., destructiveHint = ...,
idempotentHint = ..., openWorldHint = ...)`.

Check yourself: which hint would let an assistant retry `acknowledge_incident` safely after a timeout? (`idempotentHint`:
a second identical call changes nothing.)
:::

:::step{type=concept title="Hints, not guarantees"}
One sentence in the specification matters more than the table: clients **should not rely on annotations** from a server
they do not trust. A malicious server can label a tool that deletes everything as read-only.

So annotations are a promise from an honest server to an honest client. They help a good host ask the right questions
and skip the useless ones. They do not protect anything: when the stakes are real, the server itself must check, as you
will do in chapter 7 by asking the engineer to confirm a production rollback, and in chapter 13 by locking the door.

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

1. Give the four read tools (`search_incidents`, `get_incident`, `service_status`, `incidents_between`) honest
   annotations: `annotations = @McpTool.McpAnnotations(readOnlyHint = true, destructiveHint = false, openWorldHint = false)`.
2. Add `acknowledge_incident(String id, String engineer)`, returning `CallToolResult`:
   - unknown id: an error with close matches, as in chapter 3;
   - already resolved: an error ("nothing to acknowledge");
   - already acknowledged: `Results.ok` saying who acknowledged it (`store.acknowledgedBy(id)`, or "the <team> team" when
     Opsdesk does not know) and that nothing changed;
   - otherwise `store.acknowledge(id, engineer)` and say so.
   Label it: not read-only, not destructive, idempotent, not open-world.

Restart Opsdesk, then:

```bash run
cd /workspace/04-honest-writes && bash wire.sh acknowledge_incident '{"id":"INC-2041","engineer":"meera"}'; bash wire.sh acknowledge_incident '{"id":"INC-2041","engineer":"kabir"}'; bash wire.sh acknowledge_incident '{"id":"INC-2043","engineer":"kabir"}'
```

Captured in this lab with the finished code:

```text
INC-2041 acknowledged by meera.
INC-2041 was already acknowledged by meera. Nothing changed.
INC-2043 was already acknowledged by the growth team. Nothing changed.
```

Kabir's call did not take the incident from Meera: that is what idempotent means in practice. Press **Check**. It reads
every tool's annotations, then acknowledges twice, a resolved incident and an unknown one.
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
Add `rollback_deploy(Service service, String reason)`, returning `CallToolResult`:

1. A blank reason is an error: the reason goes in the deploy log (suggest an incident id).
2. If `deploys.previous(service.id())` is empty, an error naming the only version: nothing to roll back to.
3. Otherwise `deploys.rollBack(...)`, and say from which version to which.
4. Label it: not read-only, **destructive**, **not idempotent**, not open-world; and say in the description that each
   call goes back one more version.

Restart Opsdesk, then:

```bash run
cd /workspace/04-honest-writes && bash wire.sh rollback_deploy '{"service":"CHECKOUT","reason":"INC-2041 card timeouts"}'; bash wire.sh rollback_deploy '{"service":"CHECKOUT","reason":"still failing"}'; bash wire.sh rollback_deploy '{"service":"NOTIFICATIONS","reason":"test"}'
```

Captured in this lab with the finished code:

```text
checkout rolled back from v413 to v412.
checkout rolled back from v412 to v411.
notifications runs v20, its only version. There is nothing to roll back to.
```

Two calls, two versions back: exactly why the label says not idempotent. Press **Check**. It reads the annotations, then
calls the tool without a reason, twice for checkout, and for notifications.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A tool has no annotations at all. What does a client assume about it?
:::
- [ ] That it is read-only
- [x] The cautious defaults: it may change and destroy things, cannot be retried, and reaches the outside world
- [ ] Nothing; the tool cannot be called
:::explain
The specification's defaults assume the worst, which is safe for a client but makes a careful host ask about harmless
tools. Set every hint on purpose.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A server you have never heard of offers `delete_all_backups` labelled `readOnlyHint: true`. What should a client do with
that label?
:::
- [ ] Trust it; the server said so
- [x] Not rely on it: annotations from an untrusted server are only hints
- [ ] Refuse every tool from that server
:::explain
Annotations describe an honest server's tools; they are not a security control. The specification tells clients not to
rely on them from untrusted servers. Real protection is checks on the server and confirmations in the host.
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
- build a write that is truly idempotent, and say so;
- label a destructive, non-idempotent write honestly, and know that annotations are hints, not protection.

The first part of the course is done: Opsdesk speaks MCP, with tools a model chooses well, structured results, helpful errors and honest
labels. Next, chapter 5: more than tools: resources, prompts and completions.
:::
