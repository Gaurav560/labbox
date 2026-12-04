:::step{type=story title="Two features on their way out"}
Before you joined, someone gave Opsdesk two clever tools.

`summarise_incident` writes three sentences about an incident. Opsdesk has no model of its own, so it uses MCP's
**sampling**: it asks the engineer's assistant to run the prompt on **the client's** model. No API key on the server, no
bill. Clever, until a client that does not offer sampling calls it. Captured in this lab, our plain `curl` client:

```text
{"content":[{"type":"text","text":"This client does not offer sampling, so Opsdesk cannot write a summary."}],"isError":true}
```

`runbook_file` reads the teams' runbook files. To find them, it uses MCP's **roots**: it asks the client which folders
the engineer is working in. Captured, a client that answered with its folder:

```text
{"jsonrpc":"2.0","method":"roots/list","id":"428d86c6-0a53-4f8e-b748-d9c828180657-0","params":{}}
{"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"Cannot read payments-api-settlement.md."}],"isError":true}}
```

The client said `file:///home/engineer/runbooks`, a folder on the engineer's laptop. Opsdesk runs on a server. It
cannot read the laptop's disk.

The 2026-07-28 specification **deprecates both features**, and says what to do instead. This chapter does it.

:::mission
Move `summarise_incident` from sampling to Opsdesk's own model, with a fallback when the model is down; then move
`runbook_file` from roots to a server setting, and refuse every name that leads outside the runbook folder.
:::
:::

:::step{type=history title="Old and new, side by side"}
Railways never switch signalling systems overnight. A new kind of signal arrives; the old kind keeps working on the
lines that have it; drivers learn both; and years later the old one is gone. The rule that makes this safe is that the
change is announced long before the removal.

:::photo{src="/lesson-images/mcp-servers/signal-bridge-1909.webp" alt="A steel signal bridge over four railway tracks, with a round disc signal and a semaphore arm on each of its four posts" credit="W. H. Elliott, New York Central and Hudson River Railroad" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Signal_bridge_-_Discs_%26_semaphores_1909.jpg"}
A signal bridge of the New York Central and Hudson River Railroad, 1909: two kinds of signal on every post, each with its own meaning. Railways ran different signal systems side by side for decades while they changed over.
:::

MCP now has the same rule, its **feature lifecycle policy**: a deprecated feature stays in the specification for at
least twelve months after the revision that deprecates it, and the specification names what to use instead. Sampling,
roots and logging (chapter 7) were deprecated together in 2026-07-28 (SEP-2577); none can be removed before a revision
released on or after 2027-07-28.
:::

:::step{type=concept title="Sampling, and what replaces it" file="08-deprecated/src/main/java/com/opsdesk/SummaryTools.java" line="23-46"}
**Sampling** lets a server ask the client to run a prompt on the client's model: the server sends
`sampling/createMessage`, the client (ideally after showing it to the person) calls its model and returns the answer.
Captured in this lab, the request the starter's `summarise_incident` sent to a client that offered sampling (the user
message cut, marked `...`):

```text
{"jsonrpc":"2.0","method":"sampling/createMessage","id":"462c3ec3-4a4f-4272-ae72-3dce7ab672f0-0","params":{"messages":[{"role":"user","content":{"type":"text","text":"Incident INC-2041 (checkout, SEV2, open): Card payments time out for some shops\nKey events:\n09:12 Opened by an alert: card payment timeouts above 2% on checkout..."}}],"systemPrompt":"You summarise incidents for Kaveri Cloud's engineers. Write three sentences: what is broken and for whom, the suspected cause, and what is being done. Use only the timeline you are given. Never invent times, versions or causes; if something is not in the timeline, say it is not known yet.","includeContext":"none","maxTokens":200}}
```

The 2026-07-28 specification deprecates it: new servers should not adopt it, and existing ones should "integrate directly
with LLM provider APIs". For Opsdesk, calling its own model means:

| | Sampling (the client's model) | Opsdesk's own model |
|---|---|---|
| works with | only clients that offer sampling | every client |
| model and prompt | whatever the client picks | Opsdesk's choice, tested |
| cost | paid by the client | paid by Kaveri Cloud |
| API key | none on the server | on the server, kept secret |
| where incident data goes | to the client's model provider | to Opsdesk's provider, which the company reviewed |
| checkable offline | hard | yes, with a fake model (as this chapter's check does) |

In Spring AI, "your own model" is a `ChatClient`, built from the `ChatClient.Builder` that the OpenAI starter provides
(the pom now includes `spring-ai-starter-model-openai`, and `application.properties` points it at the LabBox gateway).
`SummaryTools` already has `chat`, the `SYSTEM` prompt, and `brief(incident)`, the facts the model reads.

One more thing changes: **a model call can fail** (a quota, a timeout, an outage), and a person is waiting for the tool.
`application.properties` limits Spring AI to two attempts with a short pause, instead of its default of ten with growing
pauses. And the tool should still be useful when the model is not.

Check yourself: Opsdesk's summary now costs Kaveri Cloud money on every call. Name one way to keep that small. (Send only
what the model needs, as `brief` does with the key events and the ten latest entries, not all 210; cap the answer with
`max-tokens`.)
:::

:::step{type=task task=summarise_logs title="Your turn: Opsdesk's own model" file="08-deprecated/src/main/java/com/opsdesk/SummaryTools.java" line="50-65"}
In `summariseIncident`:

1. Remove the `McpSyncRequestContext` parameter and the sampling code.
2. Call the model: `chat.prompt().system(SYSTEM).user(brief(incident.get())).call().content()`, and return its text,
   followed by a short note that a language model wrote it and that `incident_timeline` has the details.
3. Catch `RuntimeException` around the call. Log a warning (SLF4J, chapter 7) and answer with the incident's key events
   instead (`Entry.key()`, one `line()` each). Not an error: the engineer still gets the facts.

Restart Opsdesk. Captured in this lab with the finished code, on a day when the lab gateway refused the call because
the test account had used up its daily budget, the result:

```text
{"content":[{"type":"text","text":"The summary model is not reachable right now, so here are INC-2041's key events instead:\n09:12 Opened by an alert: card payment timeouts above 2% on checkout.\n09:18 Acknowledged by the payments on-call engineer.\n09:47 Suspected cause: checkout v413 lowered the gateway connection pool from 200 to 50.\n10:05 Rollback of checkout to v412 proposed; waiting for the change freeze owner.\n13:00 Update for leadership: about 4% of card payments fail; no data lost; rollback pending approval."}],"isError":false}
```

And the server's log line:

```text
2026-12-03T20:18:27.365Z  WARN 551 --- [opsdesk] [nio-8080-exec-3] com.opsdesk.SummaryTools                 : summarise_incident id=INC-2041 model failed: 429: Your AI budget for today is used up (529,219 of 50,000 tokens). It resets at midnight UTC.
```

The whole call took about 4 seconds, two attempts included. Press **Check**. It runs Opsdesk against a fake model: it reads the messages Opsdesk
sends, then switches the fake model off.
:::

:::step{type=try title="What the model wrote"}
With the gateway answering, we asked the finished Opsdesk for three summaries. Captured in this lab, gpt-4o-mini's
answers, unedited:

```text
The incident INC-2041 involves card payment timeouts affecting some shops, with failure rates currently around 4%. The suspected cause is a recent change in checkout version v413, which lowered the gateway connection pool from 200 to 50. A rollback to checkout v412 has been proposed and is currently pending approval from the change freeze owner.
(Written by a language model from 210 timeline entries. Check details with incident_timeline.)
```

```text
The search functionality is broken for a shop owner, displaying yesterday's prices for some products. The suspected cause is a delay in the nightly price sync, which finished three hours late. A search index rebuild was initiated at 11:31, and as of 12:15, prices are correct for 70% of products, with the rebuild still ongoing.
(Written by a language model from 4 timeline entries. Check details with incident_timeline.)
```

The first is right on every fact: the 4%, v413, the pool from 200 to 50, the pending rollback. The second has a quiet
mistake. The timeline says the incident was **opened by** a shop owner's report; the stale prices affect every shopper.
The model turned "reported by a shop owner" into "broken for a shop owner". That is why the result ends with a note
saying a model wrote it, and where the facts are: a summary is a starting point, the timeline is the record.

Ask for `INC-2038` in your lab, and compare it with `incident_timeline` for the same incident. Your words will differ:
the model does not give the same answer twice.
:::

:::step{type=concept title="Roots, and what replaces them" file="08-deprecated/src/main/java/com/opsdesk/RunbookFiles.java" line="25-44"}
**Roots** let a client tell a server which folders it is working in, as `file://` URIs: `roots/list` from the server,
`notifications/roots/list_changed` from the client when they change. The specification is clear that roots are
**information, not access control**: nothing stops a server from reading elsewhere.

They made sense for local stdio servers (chapter 9), which run on the same machine as the client: "work in this
project folder". For a server reached over HTTP, the client's folders are on another computer. That is what you saw in
the story.

The 2026-07-28 specification deprecates roots and lists three replacements: **tool parameters**, **resource URIs**, or
**server configuration**. Opsdesk's runbook files live on Opsdesk's server, so the folder is server configuration
(`opsdesk.runbook-dir` in `application.properties`, already set to `runbooks`, which holds two files), and the tool takes
a file name.

A file name from a model is **untrusted input**. `Path.resolve` happily follows it anywhere:

| Name sent | `folder.resolve(name)` gives | Defence |
|---|---|---|
| `payments-api-settlement.md` | the file in the folder | none needed |
| `../pom.xml` | a file **above** the folder | `normalize()`, then check `startsWith(folder)` |
| `/etc/passwd` | `/etc/passwd`: an absolute path replaces the folder | the same `startsWith` check |
| `handy.md`, a symbolic link to `/etc/hostname` | a name inside the folder, a file outside it | compare `toRealPath()` with the folder's real path |

Check yourself: why compare real paths, and not only normalised ones? (A link's name looks harmless; only `toRealPath()`
follows the link and shows where the file really is.)
:::

:::step{type=task task=no_roots title="Your turn: a setting, and a safe path" file="08-deprecated/src/main/java/com/opsdesk/RunbookFiles.java" line="25-44"}
In `RunbookFiles`:

1. Add a constructor that takes `@Value("${opsdesk.runbook-dir}") String folder` and keeps it as an absolute, normalised
   `Path`.
2. In `runbookFile`, remove the `McpSyncRequestContext` parameter and the roots code.
3. Resolve the name against the folder's real path, `normalize()` it, and refuse it with `Results.error` unless it is
   inside the folder, is a regular file, and its `toRealPath()` is inside the folder too.
4. For any refusal or miss, list the files that do exist (sorted), so the model can pick the right one.

Restart Opsdesk. Captured in this lab with the finished code, a good name, then `../pom.xml`, `/etc/passwd`, a missing
runbook, and a symbolic link we made in the folder:

```text
# payments-api: settlement batch stuck

Written by the payments team after INC-1990.
...
{"content":[{"type":"text","text":"No runbook file ../pom.xml. Give a file name from this list: checkout-gateway-timeouts.md, payments-api-settlement.md."}],"isError":true}
{"content":[{"type":"text","text":"No runbook file /etc/passwd. Give a file name from this list: checkout-gateway-timeouts.md, payments-api-settlement.md."}],"isError":true}
{"content":[{"type":"text","text":"No runbook file storefront.md. Give a file name from this list: checkout-gateway-timeouts.md, payments-api-settlement.md."}],"isError":true}
{"content":[{"type":"text","text":"No runbook file handy.md. Give a file name from this list: checkout-gateway-timeouts.md, payments-api-settlement.md."}],"isError":true}
```

(The runbook's last three lines cut, marked `...`.) Every refusal reads the same: it does not tell an attacker which
defence stopped them. Press **Check**. It points Opsdesk at a folder of its own, with a secret file next to it and a
link to the secret inside it, and tries all four.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A new MCP server needs a model to classify support tickets. Which approach does the 2026-07-28 specification point to?
:::
- [ ] Sampling, so the server needs no API key
- [x] Calling a model provider's API from the server
- [ ] Asking the client for roots
:::explain
Sampling is deprecated: new implementations should not adopt it, and should integrate directly with model providers.
The server then chooses the model and the prompt, and works with every client.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
`runbook_file` checks `folder.resolve(name).normalize().startsWith(folder)`. Which name still gets out?
:::
- [ ] `../pom.xml`
- [ ] `/etc/passwd`
- [x] `handy.md`, a symbolic link inside the folder that points to `/etc/hostname`
:::explain
The link's own path is inside the folder, so the check passes; reading it reads the file it points to. Only
`toRealPath()`, which follows links, shows the real location.
:::
:::

:::step{type=deep-dive title="Go deeper: deprecations in practice"}
- **Still on today's protocol?** Sampling and roots work in 2025-11-25 and keep working until they are removed. If a
  server you maintain uses them, plan the move now; do not build new features on them.
- **Your own model is a dependency.** Give it timeouts, a small retry budget, a fallback, and a daily cost budget (the
  LabBox gateway's budget is one), and a trace or a log line per call, so you can see what it costs.
- **Data protection.** Incident timelines can hold customer details. Sending them to a model provider is a decision for
  your company's data rules; send the smallest brief that works.
- **Where roots still help.** A local stdio server for files on the engineer's own laptop can take a folder as a tool
  parameter or a start-up argument (chapter 9 configures a host to start Opsdesk).
- **More path traps.** Windows paths (`..\\`), names with `%2e%2e` that are decoded later, and files replaced between the
  check and the read (a race). Keep the folder read-only for the server's user, and check right before reading.
- **Spec and docs:** MCP specification 2026-07-28, "Deprecated features" (SEP-2577), "Client Features: Sampling" and
  "Roots"; MCP "Feature lifecycle" policy; Spring AI reference, "Chat Client API".
:::

:::step{type=recap}
You can now:

- explain sampling and roots, and why the 2026-07-28 specification deprecates them;
- move a server from sampling to its own model with Spring AI's `ChatClient`, with a small retry budget and a fallback;
- replace roots with server configuration and a file-name parameter;
- stop path traversal: `..`, absolute paths and symbolic links;
- read MCP's feature lifecycle: deprecated, at least twelve months, then removable.

Next, chapter 9: Opsdesk on the engineer's own laptop, over stdio, where one stray line on stdout breaks everything.
:::
