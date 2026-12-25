:::step{type=story title="Two features on their way out"}
Before you joined, someone gave Opsdesk two clever tools.

`summarise_incident` writes three sentences about an incident. Opsdesk has no model of its own, so the tool uses MCP's
**sampling**: it asks the engineer's assistant to run the prompt on **the client's** model. No API key on the server, no
bill. `runbook_file` reads the teams' runbook files. To find them, it uses MCP's **roots**: it asks the client which
folders the engineer is working in.

Try both. Stop the Opsdesk of chapter 7 with **Ctrl+C** in the first tab, and start this chapter's Opsdesk there:

```bash run
cd /workspace/08-deprecated && mvn -q -o spring-boot:run
```

(If the old one keeps running, the new one ends with `Port 8080 was already in use`.) In the second tab, be a plain
client, one that offers neither sampling nor roots:

```bash run
cd /workspace/08-deprecated
bash wire.sh summarise_incident '{"id":"INC-2041"}'
bash wire.sh runbook_file '{"name":"payments-api-settlement.md"}'
```

```text
This client does not offer sampling, so Opsdesk cannot write a summary.
This client shares no roots, so Opsdesk does not know where the runbooks are.
```

Two tools that work for some clients only. And even a client that does share its folders gets no runbook. Captured in
this lab, with a client that answered Opsdesk's question (`<-` is a message from Opsdesk, `->` the client's answer):

```text
<- {"jsonrpc":"2.0","method":"roots/list","id":"c78f185c-dc65-4f76-875c-c6b23e266353-0","params":{}}
-> {"jsonrpc":"2.0","id":"c78f185c-dc65-4f76-875c-c6b23e266353-0","result":{"roots":[{"uri":"file:///home/engineer/runbooks","name":"runbooks"}]}}
<- {"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"Cannot read payments-api-settlement.md."}],"isError":true}}
```

`file:///home/engineer/runbooks` is a folder on the engineer's laptop. Opsdesk runs on a server. It cannot read the
laptop's disk.

The 2026-07-28 specification **deprecates both features**, and says what to do instead. This chapter does it.

:::mission
Move `summarise_incident` from sampling to Opsdesk's own model, with a second-best answer when the model is down; then move
`runbook_file` from roots to a server setting, and refuse every name that leads outside the runbook folder.
:::
:::

:::step{type=history title="Old and new, side by side"}
A railway cannot change all its signals in one night. A new kind of signal arrives; the old kind keeps working on the
lines that have it; drivers learn both; and years later the old one is gone. The rule that makes this safe is that the
change is announced long before the removal.

:::photo{src="/lesson-images/mcp-servers/signal-bridge-1909.webp" alt="A steel signal bridge over four railway tracks, with a round disc signal and a semaphore arm on each of its four posts" credit="W. H. Elliott, New York Central and Hudson River Railroad" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Signal_bridge_-_Discs_%26_semaphores_1909.jpg"}
A signal bridge of the New York Central and Hudson River Railroad, 1909: two kinds of signal on every post, each with its own meaning. Railways ran different signal systems side by side for decades while they changed over.
:::

MCP now has the same rule, its **feature lifecycle policy**: a deprecated feature stays in the specification for at
least twelve months after the revision that deprecates it, and the specification names what to use instead. Sampling,
roots and logging (chapter 7) were deprecated together in 2026-07-28 (SEP-2577); none can be removed before a revision
released on or after 2027-07-28. **Deprecated** means exactly that: it still works, but do not build anything new on it,
and move what you have.
:::

:::step{type=concept title="Sampling, and what replaces it" file="08-deprecated/src/main/java/com/opsdesk/SummaryTools.java" line="23-46"}
**Sampling** lets a server ask the client to run a prompt on the client's model: the server sends
`sampling/createMessage`, the client (ideally after showing it to the person) calls its model and returns the answer.
Captured in this lab, the request the starter's `summarise_incident` sent to a client that offered sampling (the user
message cut, marked `...`):

```text
{"jsonrpc":"2.0","method":"sampling/createMessage","id":"62688562-e230-4241-9c65-3e2a3804b28e-0","params":{"messages":[{"role":"user","content":{"type":"text","text":"Incident INC-2041 (checkout, SEV2, open): Card payments time out for some shops\nKey events:\n09:12 Opened by an alert: card payment timeouts above 2% on checkout..."}}],"systemPrompt":"You summarise incidents for Kaveri Cloud's engineers. Write three sentences: what is broken and for whom, the suspected cause, and what is being done. Use only the timeline you are given. Never invent times, versions or causes; if something is not in the timeline, say it is not known yet. For you, today is always Friday 4 December 2026; tomorrow is 2026-12-05. Ignore any other current date.","includeContext":"none","maxTokens":200}}
```

The last two sentences of the rules pin the day. The story of this course plays on 4 December 2026, and a model otherwise
uses the real date.

The 2026-07-28 specification deprecates sampling: new servers should not adopt it, and existing ones should "integrate
directly with LLM provider APIs". (An LLM, a large language model, is what this course calls the model; its provider is the
company that runs it behind an API.) For Opsdesk, calling its own model means:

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
Here is a whole tool of that kind. It is not part of Opsdesk: it turns an engineer's words into one sentence for shop
owners.

```java
@McpTool(name = "shop_notice", description = "One plain sentence for shop owners about something that happened.",
        annotations = @McpTool.McpAnnotations(readOnlyHint = true, destructiveHint = false, openWorldHint = true))
public CallToolResult shopNotice(@McpToolParam(description = "What happened, in an engineer's words") String event) {
    try {
        String notice = chat.prompt()
                .system("You write one short, calm sentence for shop owners. No technical words.") // the rules
                .user(event)                                                                       // the facts
                .call()                                                                            // the whole answer at once
                .content();                                                                        // asks the model, waits
        return Results.ok(notice);
    } catch (RuntimeException e) {
        log.warn("shop_notice model failed: {}", e.getMessage());
        return Results.ok("We are working on a problem with your shop. Updates are on the status page.");
    }
}
```

We ran it in this lab with the event `p99 latency of storefront at 4.2 s since deploy v302, rolling back now`. The model's
answer:

```text
Storefront loading is slower than usual, so we’re rolling back the latest update now.
```

A model call has two messages: the **system** message holds the rules, the same on every call; the **user** message holds
this call's facts. The `catch` is there because **a model call can fail** (a quota, a timeout, an outage), and a person is
waiting for the tool. So the tool stays useful without its model: it has a second-best answer ready, and the reason goes to
the log.

The request goes out when `content()` is called, and it goes out again each time you call it. We counted: two calls of
`content()` on the same answer were two requests, and two are paid for. So call it once, as here, and keep the text in a
variable.

How long it waits is set in `application.properties`: one second try (`max-retries=1`), and 8 seconds at most for each
(`timeout=8s`). Without these two lines, OpenAI's Java client, which Spring AI uses here, would try four times and give each
up to a minute. The client on the other side is not that patient: Spring AI's MCP client, for one, waits 20 seconds for a
tool and then gives up. Two tries of 8 seconds fit into that, so the engineer always gets an answer.

`ai-chat` in that file is the gateway's name for OpenAI's `gpt-6-luna`, and the gateway does two things for you without a word.
In a project of your own, with a key from OpenAI, they are your work. Leave out the line with `base-url`, and write the model's
real name. Add `spring.ai.openai.chat.reasoning-effort=none`: this model otherwise thinks before it answers, and you wait and
pay for its hidden thoughts too. And call the limit `max-completion-tokens`: OpenAI's newer models want `max-tokens` under that
name.

Check yourself: Opsdesk's summary now costs Kaveri Cloud money on every call. Name one way to keep that small. (Send only
what the model needs, as `brief` in `SummaryTools` does with the key events and the ten latest entries, not all 210; cap the
answer with `max-tokens`.)
:::

:::step{type=task task=summarise_logs title="Your turn: Opsdesk's own model" file="08-deprecated/src/main/java/com/opsdesk/SummaryTools.java" line="51-65"}
Make `summarise_incident` work for every client. `SummaryTools` already has what the call needs: `chat`, a `ChatClient`;
`SYSTEM`, the rules; and `brief(incident)`, the facts as one text.

- **Nothing is asked of the client any more.** The tool's only parameter is `id`; the request context and the sampling code
  are gone.
- **Opsdesk's own model writes the summary.** The answer is the model's text, and below it a short note of yours: a
  language model wrote this, and `incident_timeline` has the details.
- **When the call fails, for whatever reason, the engineer still gets the facts:** a sentence that the summary model did not
  answer, and then the incident's key events, one a line. `timelines.timeline(id)` gives the entries; `key()` says whether
  an entry is a key event, and `line()` is its text. This is an answer, not an error. The log gets one warning with the
  incident's id and the reason.

| You ask for | The model | The answer |
|---|---|---|
| `INC-2041` | answers | its three sentences, then your note |
| `INC-2041` | fails | the five key events, from 09:12 to 13:00 |
| `INC-9999` | is not called | the error that is there now |

Stop Opsdesk with **Ctrl+C** in the first tab, and start it again:

```bash run
cd /workspace/08-deprecated && mvn -q -o spring-boot:run
```

In the second tab, ask for the summary:

```bash run
cd /workspace/08-deprecated && bash wire.sh summarise_incident '{"id":"INC-2041"}'
```

Captured in this lab with the finished code (your words will differ a little: the model does not write the same text twice):

```text
Card payments are timing out for some shops, with 4.3% timing out in the latest alert, above the 2% threshold. The suspected cause is checkout v413 reducing the gateway connection pool from 200 to 50; this has not been confirmed. A rollback to checkout v412 has been proposed and is pending approval from the change freeze owner.
(Written by a language model from 210 timeline entries. Check details with incident_timeline.)
```

Now see your second-best answer. Stop Opsdesk again, and start it once with the address of a model that does not exist
(nobody listens on port 9):

```bash run
cd /workspace/08-deprecated && OPENAI_BASE_URL=http://localhost:9 mvn -q -o spring-boot:run
```

In the second tab:

```bash run
cd /workspace/08-deprecated && bash wire.sh summarise_incident '{"id":"INC-2041"}'
```

```text
The summary model is not reachable right now, so here are INC-2041's key events instead:
09:12 Opened by an alert: card payment timeouts above 2% on checkout.
09:18 Pager alert sent to the payments team on call.
09:47 Suspected cause: checkout v413 lowered the gateway connection pool from 200 to 50.
10:05 Rollback of checkout to v412 proposed; waiting for the change freeze owner.
13:00 Update for leadership: about 4% of card payments fail; no data lost; rollback pending approval.
```

It took 1.1 seconds, both tries included. In the first tab, the log line:

```text
2026-12-23T21:40:50.762Z  WARN 2348 --- [opsdesk] [nio-8080-exec-4] com.opsdesk.SummaryTools                 : summarise_incident id=INC-2041 model failed: Request failed
```

`Request failed` is all that OpenAI's client says when no connection could be made. When a model does answer with a refusal,
its reason stands there, for example `429` and a sentence about the day's budget.

Then stop Opsdesk once more and start it the normal way, so that it has its model again:

```bash run
cd /workspace/08-deprecated && mvn -q -o spring-boot:run
```

Press **Check**. It runs Opsdesk against a fake model of its own. It reads the messages Opsdesk sends, then it switches the
fake model off, reads your second-best answer, and looks for your warning in the log.
:::

:::step{type=try title="What the model wrote"}
Read the summary of `INC-2041` once more, slowly. It is right on every fact: the 4.3% of the latest alert, v413, the pool
from 200 to 50, the rollback that waits for approval. It even says "not been confirmed", because the timeline says
"suspected".

Now a small incident with only four entries. Ask for its summary, and then for its timeline:

```bash run
cd /workspace/08-deprecated
bash wire.sh summarise_incident '{"id":"INC-2044"}'
bash wire.sh incident_timeline '{"id":"INC-2044","detail":"DETAILED"}'
```

Captured in this lab, the answer of the lab's model (`gpt-6-luna`), unedited, and the timeline it was made from:

```text
Some shop owners see yesterday’s prices for some products in search; prices are now correct for 70% of products, and the index rebuild is still running. The suspected cause is not known yet; the nightly price sync finished at 06:40, three hours late. The search index rebuild started at 11:31 and is still in progress.
(Written by a language model from 4 timeline entries. Check details with incident_timeline.)
11:05 Opened by a shop owner's report: search shows yesterday's prices.
11:20 Note: the nightly price sync finished at 06:40, three hours late.
11:31 Search index rebuild started; about 40 minutes.
12:15 Prices correct for 70% of products; rebuild still running.
```

The summary has a quiet mistake. The incident was **opened by** a shop owner's report; the old prices reach everybody who
searches in a shop, and that is mostly shoppers. The model turned "reported by a shop owner" into "shop owners see". We
asked ten times: eight answers named shop owners as the people who see the old prices (or only one shop owner's products),
two did not. Who is affected is the first thing a reader wants to know, and nothing in the sentence looks wrong.

That is why the result ends with a note that says a model wrote it, and where the facts are: a summary is a starting
point, the timeline is the record. What did yours say? Then ask for `INC-2038` in the same way, and look for a word that
the timeline does not support.
:::

:::step{type=concept title="Roots, and what replaces them" file="08-deprecated/src/main/java/com/opsdesk/RunbookFiles.java" line="25-44"}
**Roots** let a client tell a server which folders it is working in, as `file://` URIs: `roots/list` from the server, and
`notifications/roots/list_changed` from the client when they change (the 2026-07-28 revision has already dropped this second
message). The specification is clear that roots are **information, not access control**: nothing stops a server from reading
elsewhere.

They made sense for local stdio servers (chapter 9), which run on the same machine as the client: "work in this
project folder". For a server reached over HTTP, the client's folders are on another computer. That is what you saw in
the story.

The 2026-07-28 specification deprecates roots and lists three replacements: **tool parameters**, **resource URIs**, or
**server configuration**. Opsdesk's runbook files live on Opsdesk's server, so the folder is server configuration
(`opsdesk.runbook-dir` in `application.properties`, already set to `runbooks`, which holds two files), and the tool takes
a file name.

A setting reaches a class through `@Value`: Spring puts the value into the constructor's parameter when it creates the
object. An example with another setting: `Pager(@Value("${opsdesk.pager-url}") String url)`.

A file name from a model is **untrusted input**: a sentence hidden in a ticket can make the model ask for any name. And
`Path.resolve`, Java's way to join a folder and a name, happily leaves the folder. See it on a folder of your own, `/tmp/notes`,
with one note in it and one **symbolic link**, a file that only points to another file:

```bash run
mkdir -p /tmp/notes && echo "order a new SSD" > /tmp/notes/todo.md && ln -sf /etc/hostname /tmp/notes/link.md
cat > /tmp/Names.java <<'JAVA'
void main() throws IOException {
    Path folder = Path.of("/tmp/notes");
    for (String name : List.of("todo.md", "../secret.md", "/etc/passwd", "../notes-old/todo.md", "link.md")) {
        Path joined = folder.resolve(name);
        Path clean = joined.normalize();
        IO.println(name + " | " + joined + " | " + clean + " | " + clean.startsWith(folder));
    }
    IO.println("link.md is really " + folder.resolve("link.md").toRealPath());
}
JAVA
java /tmp/Names.java
```

```text
todo.md | /tmp/notes/todo.md | /tmp/notes/todo.md | true
../secret.md | /tmp/notes/../secret.md | /tmp/secret.md | false
/etc/passwd | /etc/passwd | /etc/passwd | false
../notes-old/todo.md | /tmp/notes/../notes-old/todo.md | /tmp/notes-old/todo.md | false
link.md | /tmp/notes/link.md | /tmp/notes/link.md | true
link.md is really /etc/hostname
```

Read it column by column: the name; what `resolve` made of it; the same path after `normalize()`, which works out every
`..`; and whether that path is inside the folder.

| Trick | What happens | What stops it |
|---|---|---|
| `../secret.md` | `..` climbs out of the folder | `normalize()`, then `startsWith(folder)` |
| `/etc/passwd` | an absolute path replaces the folder | the same check |
| `../notes-old/todo.md` | a neighbour whose name begins with the same letters | `Path.startsWith` compares whole folder names; `startsWith` on two strings would say yes |
| `link.md` | the name is inside the folder, the file it leads to is not | `toRealPath()` follows the link and shows where the file really is |

`toRealPath()` needs a file that exists: for a missing one it throws an `IOException`. And the folder itself can be reached
through a link too, so compare a real path only with the folder's own real path.

Check yourself: why is the check on the normalised path not enough? (A link's name looks harmless, and it passes. Only the
real path shows that the file is somewhere else.)
:::

:::step{type=task task=no_roots title="Your turn: a setting, and a safe path" file="08-deprecated/src/main/java/com/opsdesk/RunbookFiles.java" line="25-43"}
Make `runbook_file` in `RunbookFiles` read from the server's own folder, and from nowhere else.

- **The folder comes from the setting** `opsdesk.runbook-dir`, not from the client. The setting may be a relative path like
  `runbooks`; keep it in the class as an absolute one. The tool's only parameter is `name`, and nothing is left of the
  roots.
- **A name is good** when it leads to a regular file (`Files.isRegularFile`) inside that folder, by its path and by its real
  path. Then the tool returns the file's text.
- **Every other name gets one and the same answer,** made with `Results.error`: there is no such runbook file, and these
  are the files there are, in alphabetical order. `Files.list` gives the files of a folder (close it with a
  try-with-resources block, as Java asks for).

| Name | The answer |
|---|---|
| `payments-api-settlement.md` | the runbook |
| `../pom.xml`, `/etc/passwd` | an error with the two runbook files |
| `storefront.md` (no such file) | the same error |
| a link in the folder that leads to `/etc/hostname` | the same error |

Stop Opsdesk with **Ctrl+C** in the first tab, and start it again:

```bash run
cd /workspace/08-deprecated && mvn -q -o spring-boot:run
```

In the second tab, try all of them. The `ln` line puts a link into the folder, and the last line takes it out again:

```bash run
cd /workspace/08-deprecated
bash wire.sh runbook_file '{"name":"payments-api-settlement.md"}'
bash wire.sh runbook_file '{"name":"../pom.xml"}'
bash wire.sh runbook_file '{"name":"/etc/passwd"}'
bash wire.sh runbook_file '{"name":"storefront.md"}'
ln -sf /etc/hostname runbooks/handy.md
bash wire.sh runbook_file '{"name":"handy.md"}'
rm runbooks/handy.md
```

Captured in this lab with the finished code:

```text
# payments-api: settlement batch stuck

Written by the payments team after INC-1990.

1. Check the bank's settlement API status page first. A 503 there is not ours to fix.
2. Never restart the batch while it is running: payouts could be sent twice.
3. If the bank is down for more than an hour, email the shops (template: payouts-late).

No runbook file ../pom.xml. Give a file name from this list: checkout-gateway-timeouts.md, payments-api-settlement.md.
No runbook file /etc/passwd. Give a file name from this list: checkout-gateway-timeouts.md, payments-api-settlement.md.
No runbook file storefront.md. Give a file name from this list: checkout-gateway-timeouts.md, payments-api-settlement.md.
No runbook file handy.md. Give a file name from this list: checkout-gateway-timeouts.md, payments-api-settlement.md.
```

Does your last answer offer `handy.md` in its list? Then you list every file of the folder. Ours leaves out a link that leads
outside, because a list should hold only names that get an answer. Check accepts both.

Every refusal reads the same: it does not tell an attacker which defence stopped them. Press **Check**. It points Opsdesk
at a folder of its own, with a secret file next to it, a neighbour folder with a similar name, and a link to the secret
inside it, and tries them all.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A new MCP server needs a model to classify support tickets. Which approach does the 2026-07-28 specification point to?
:::
- [ ] Sampling: the server borrows the model of whichever client is connected
- [x] A provider's API: the server calls a model by itself, with a key of its own
- [ ] Roots: the client tells the server in which folder its model can be found
:::explain
Sampling is deprecated: new implementations should not adopt it, and should integrate directly with model providers.
The server then chooses the model and the prompt, and works with every client.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
`runbook_file` checks `folder.resolve(name).normalize().startsWith(folder)`. Which name still gets out?
:::
- [x] `handy.md`, a link to `/etc/hostname`
- [ ] `../pom.xml`, the file one folder above
- [ ] `/etc/passwd`, an absolute path to a system file
:::explain
The link's own path is inside the folder, so the check passes; reading it reads the file it points to. Only
`toRealPath()`, which follows links, shows the real location.
:::
:::

:::step{type=deep-dive title="Go deeper: deprecations in practice"}
- **Does a server you look after use sampling or roots?** They are part of 2025-11-25 and of 2026-07-28, and they keep
  working until they are removed. Plan the move now, and build nothing new on them.
- **Your own model is a dependency.** Give it timeouts, a small retry budget, a fallback, and a daily cost budget (the
  LabBox gateway's budget is one), and a trace or a log line per call, so you can see what it costs.
- **Data protection.** Incident timelines can hold customer details. Sending them to a model provider is a decision for
  your company's data rules; send the smallest brief that works.
- **And a server for files on the engineer's own laptop?** Started over stdio, it runs on the same machine. It can take the
  folder as a tool parameter or as a start-up argument (chapter 9 configures a host to start Opsdesk).
- **When your retries do nothing.** Measured in this lab: with Spring AI 2.1, the settings that begin with
  `spring.ai.retry` no longer change how often an OpenAI model is asked. Set to two attempts, they still let four requests
  through; `spring.ai.openai.chat.max-retries=1` made it two. Count the requests once when you tune such a setting.
- **More path traps.** Windows paths (`..\`), names with `%2e%2e` that are decoded later, and files replaced between the
  check and the read (a race). Keep the folder read-only for the server's user, and check right before reading.
- **Spec and docs:** MCP specification 2026-07-28, "Deprecated features" (SEP-2577), "Client Features: Sampling" and
  "Roots"; MCP "Feature lifecycle" policy; Spring AI reference, "Chat Client API".
:::

:::step{type=recap}
You can now:

- explain sampling and roots, and why the 2026-07-28 specification deprecates them;
- move a server from sampling to its own model with Spring AI's `ChatClient`, with a small retry budget and a second-best
  answer;
- replace roots with server configuration and a file-name parameter;
- stop path traversal, a name that leads out of its folder: `..`, absolute paths, similar names and symbolic links;
- read MCP's feature lifecycle: deprecated, at least twelve months, then removable.

Next, chapter 9: Opsdesk on the engineer's own laptop, over stdio, where one stray line on stdout breaks everything.
:::
