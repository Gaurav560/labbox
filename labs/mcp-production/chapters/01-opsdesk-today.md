:::step{type=story title="The server you are taking to production"}
Kaveri Cloud is a Bengaluru company that runs online checkout for about four thousand small shops. Five services do the
work (`storefront`, `search`, `checkout`, `payments-api`, `notifications`), and when one of them breaks, an **incident**
is opened and the engineer on call works it until it is resolved. The incidents live in **Opsdesk**, the company's
incident desk, and Opsdesk is an **MCP server**: any engineer's AI assistant can connect to it, list what it offers, and
use it.

Opsdesk works. It has tools, resources and prompts, it speaks the stateless 2026-07-28 protocol, and it has a locked
door. Now the platform team wants to run it for the whole company, and production asks harder questions. What happens
to a two-step rollback when there are no sessions? How do clients hear that the tool list changed? Who exactly is
calling, and what may they do? Does a real model pick the right tool? What happens when an incident note contains
instructions? Where did that slow call spend its time? How do you release a new version without breaking anyone?

This course answers those questions, one chapter each. This first chapter is the tour: what is in the code you start
from, and two small jobs that make you touch it.

:::mission
Find your way around Opsdesk; add a desk overview resource that shows every service at a glance; then delete the one
piece of code the 2026 protocol has made dead.
:::
:::

:::step{type=history title="Taking the baton"}
The Olympic 4 by 100 metre relay was run for the first time in Stockholm, in July 1912. Each runner carries the baton a
hundred metres and hands it over inside a marked zone. The handover is where races are lost: the faster runner has to
start moving before the baton arrives, and both have to know exactly what is being passed.

:::photo{src="/lesson-images/mcp-servers/relay-1912.webp" alt="Two runners crossing the finish line of a relay race in a stadium full of spectators, one in a vest with a British flag, the other with an eagle, both holding batons, officials kneeling at the line" credit="Photographer of the IOC" license="Public domain" source="https://commons.wikimedia.org/wiki/File:1912_Athletics_men%27s_4x100_metre_final2.JPG"}
The final of the men's 4 by 100 metre relay at the 1912 Summer Olympics in Stockholm. Great Britain (left) won; Germany (right) finished second and was later disqualified, over a baton change.
:::

Picking up a codebase is a handover too. Before you change Opsdesk, you need to know what you are holding.
:::

:::step{type=concept title="A tour of Opsdesk" file="01-opsdesk-today/src/main/resources/application.properties" line="1-34"}
Open `01-opsdesk-today`. Opsdesk is a Spring Boot 4.2 application with Spring AI 2.1's MCP server starter
(`spring-ai-starter-mcp-server-webmvc`). Everything an MCP client sees is a Java method with an annotation, and
everything else is plain Spring:

| Where | What it is | What a client sees |
|---|---|---|
| `IncidentTools` | `@McpTool` methods: search, details, status, dates, acknowledge, the error rate chart | tools |
| `HistoryTools`, `ExportTools`, `RunbookFiles`, `SummaryTools` | past incidents in pages, log exports with progress, runbook files, a summary from Opsdesk's own model | tools |
| `OpsdeskResources` | `@McpResource` methods: the on-call policy, runbooks, screenshots, timelines | resources and templates |
| `OpsdeskPrompts` | `@McpPrompt`: write a postmortem, with completions for its arguments | prompts |
| `*Store` classes | the data, in memory (a real company would use a database) | nothing |
| `DoorConfig`, `ApiKeyFilter` | which web pages and host names may knock, and the API key | 403, 421 or 401 |
| `ApprovalController` | the change manager's approval pages, for people in a browser | nothing |

Now `application.properties`, top to bottom:

| Lines | Setting | What it does |
|---|---|---|
| 3 | `protocol=MODERN` | the **2026-07-28** protocol. There are no sessions: every request carries the protocol version and the client's details in `_meta`, plus the headers `Mcp-Method`, `MCP-Protocol-Version` and (for a tool, prompt or resource) `Mcp-Name`, which Opsdesk checks against the body |
| 12 to 15 | address, key and name of a model | Opsdesk's **own model**, through the LabBox gateway. `summarise_incident` writes with it, in at most 200 tokens |
| 17 and 18 | `max-retries`, `timeout` | when a call to that model fails, Opsdesk tries once more and then gives up. One try may take 20 seconds |
| 25 to 28 | `ttl` and `cache-scope` | **caching hints**: `server/discover` may be reused for an hour and lists for five minutes, by anyone (`PUBLIC`) |
| 31 | `allowed-origins` | the **door**: a request from any other web page gets 403 |
| 32 | `allowed-hosts` | a request addressed to another host name gets 421. A host includes its port |
| 34 | `api-key` | every path except the approval pages needs `Authorization: Bearer <key>`, or it gets 401. The key comes from the environment variable `OPSDESK_API_KEY`, which your lab machine sets. If the variable is empty, Opsdesk refuses to start: a request without a key would then have the right one |

`ai-chat` is the gateway's name for OpenAI's `gpt-6-luna`. This model thinks before it answers unless somebody switches that off, and
the gateway does so for you, without a word. In a project of your own, with your own key, write the model's real name in line 14,
add `spring.ai.openai.chat.reasoning-effort=none`, and call the limit in line 15 `max-completion-tokens`. While the model thinks,
OpenAI's Chat Completions API, the one that Spring AI calls here, takes no tools: an assistant like the one in chapter 8 would get
an error instead of an answer.

Lines 17 and 18 are there because a person is waiting. We pointed Opsdesk at a model that was down: two calls, half a second
apart, and 1.2 seconds after the question the tool answered with the incident's own timeline instead of a summary.

Two scripts talk to Opsdesk by hand. `modern.sh` sends one 2026 request with `curl`, with the key, and prints the JSON answer.
`wire.sh` is from the older protocol: it asks for a session, gets none, and says that no MCP server answered.

Start Opsdesk. The first start compiles the code, so give it a few seconds, until the log says `Started OpsdeskApplication`:

```bash run
cd /workspace/01-opsdesk-today && mvn -q -o spring-boot:run
```

It keeps running in this terminal. Open a second terminal and ask what Opsdesk offers. The last line knocks without the key:

```bash run
cd /workspace/01-opsdesk-today
bash modern.sh tools/list | jq -r '.result.tools[].name' | tr '\n' ' '; echo
curl -s -w ' %{http_code}\n' -X POST localhost:8080/mcp
```

```text
acknowledge_incident error_rate_chart export_logs get_incident incident_history incident_timeline incidents_between runbook_file search_incidents service_status summarise_incident 
{"error":"Opsdesk needs an API key: send Authorization: Bearer <key>."} 401
```

Eleven tools, and a stranger without the key is turned away before MCP sees the request.

Check yourself: a gateway in front of Opsdesk wants to send every `acknowledge_incident` call to an audited pool. Does it
have to parse the JSON body? (No. On the 2026 protocol the tool's name is in the `Mcp-Name` header, and Opsdesk refuses
a request whose header disagrees with its body. The gateway must read the header the way MCP does, though: the name may
arrive encoded. Chapter 7 shows what goes wrong otherwise.)
:::

:::step{type=concept title="Resources, and how long they may be reused" file="01-opsdesk-today/src/main/java/com/opsdesk/OverviewResource.java" line="1-21"}
Tools are chosen by a model during a conversation. **Resources** are documents a host or a person attaches: they have a
URI, a MIME type and content, and reading one changes nothing. Opsdesk's are in `OpsdeskResources`; look at the first:

```java
@McpResource(uri = "opsdesk://oncall-policy", name = "oncall-policy", title = "On-call policy", mimeType = "text/markdown",
        ttlMs = 3600000, cacheScope = io.modelcontextprotocol.modern.McpSchema.CacheScope.PUBLIC,
        description = "Kaveri Cloud's on-call rules: how fast to acknowledge, when to page, when to roll back.")
public String oncallPolicy() {
    return RunbookStore.ONCALL_POLICY;
}
```

`ttlMs` and `cacheScope` are the 2026 protocol's **caching hints** for this one resource: a client or a gateway may
reuse the answer for an hour (3,600,000 milliseconds), and may share it between users (`PUBLIC`), because the policy is
the same for everyone. A screenshot that can show a customer's order is the opposite: `PRIVATE`, never shared.

The platform team wants one more resource, for the dashboard in their MCP host: every service at a glance, how many
incidents are open, and the worst one. It changes whenever an incident does, so a one-minute hint fits: fresh enough for
a dashboard, and it saves a request from every viewer in that minute. `OverviewResource.java` has the store and a TODO.
`incidents.open(service)` returns a service's open incidents, worst first, so the worst is the first one.

Check yourself: two engineers from different teams open the dashboard within the same minute. May a gateway give the
second one the first one's copy of the overview? (Yes: it is `PUBLIC`, the same for everyone. If the overview ever showed
only the caller's own team, it would have to become `PRIVATE`.)
:::

:::step{type=example title="Worked example: a resource with a caching hint"}
Only to read; it is not in your project. A resource listing who is on call, which changes at the start of each shift:

```java
@McpResource(uri = "opsdesk://on-call-now", name = "on-call-now", title = "On call now", mimeType = "text/markdown",
        ttlMs = 300000, cacheScope = io.modelcontextprotocol.modern.McpSchema.CacheScope.PUBLIC,
        description = "Who is on call right now, per team.")
public String onCallNow() {
    return "| Team | On call |\n|---|---|\n| payments | meera |\n| growth | kabir |\n";
}
```

1. `@McpResource` needs one import: `org.springframework.ai.mcp.annotation.McpResource`. The text is a Markdown table: plain text
   that a host can show as a table and a model can read as it is.
2. Spring AI puts the hint on the read result, next to `contents` (`"ttlMs":300000,"cacheScope":"public"`), so every
   client sees how long this answer stays good.
3. Five minutes here, because a shift changes rarely; your overview changes more often, so it gets one minute.
:::

:::step{type=task task=desk_overview title="Your turn: the desk overview" file="01-opsdesk-today/src/main/java/com/opsdesk/OverviewResource.java" line="16-20"}
In `OverviewResource.java`, replace the TODO with a method that gives the platform team its overview. The worked example has
the shape. These are the values:

| What | Value |
|---|---|
| the URI | `opsdesk://overview` |
| the name and the title | `overview`, and `Desk overview` |
| the MIME type | the one for Markdown, so a host can draw the table |
| the caching hint | one minute, and the same for everyone |
| the description | your own words: what will a host find here? |

The text is a Markdown table. Its first two lines are the header, `| Service | Open | Worst |`, and the line of dashes,
`|---|---|---|`. Then comes one row for each service in `IncidentStore.SERVICES`, like `| checkout | 2 | SEV2 INC-2041 |`: the
service, how many of its incidents are open, and the severity and id of the worst one. When nothing is open, the last cell
says `none`.

Press **Check**. It reads the resource with a 2026 MCP client and compares every row with Opsdesk's data. Then it looks at the
caching hint, and at what the list of resources says about the overview.
:::

:::step{type=try title="Try it: the whole company in a few lines"}
A change in the code needs a restart. Go to the first terminal, stop Opsdesk with **Ctrl+C**, and start it again:

```bash run
cd /workspace/01-opsdesk-today && mvn -q -o spring-boot:run
```

Then read your resource in the second terminal:

```bash run
cd /workspace/01-opsdesk-today && bash modern.sh resources/read '{"uri":"opsdesk://overview"}' opsdesk://overview | jq -r '.result.contents[0].text'
```

```text
| Service | Open | Worst |
|---|---|---|
| checkout | 2 | SEV2 INC-2041 |
| payments-api | 1 | SEV1 INC-2038 |
| notifications | 0 | none |
| search | 1 | SEV4 INC-2044 |
| storefront | 0 | none |
```

The payments-api settlement batch (INC-2038) is the one to worry about. And the caching hint travels next to the text:

```bash run
bash modern.sh resources/read '{"uri":"opsdesk://overview"}' opsdesk://overview | jq -c '.result | {ttlMs, cacheScope}'
```

```text
{"ttlMs":60000,"cacheScope":"public"}
```
:::

:::step{type=concept title="Code that can never run" file="01-opsdesk-today/src/main/java/com/opsdesk/IncidentTools.java" line="164-239"}
Look at what Opsdesk printed when it started, in the first terminal. Two lines are warnings (`WARN`). One says that no key is
configured for request state: that is chapter 3's subject, and nothing uses it yet. The other one is about our code (its
beginning, the time and the names, is left out here):

```text
Skipping method on the 2026-07-28 (modern) server: Modern (2026-07-28) methods must not declare parameter of type org.springframework.ai.mcp.annotation.context.McpSyncRequestContext; use McpModernRequestContext instead. Method: rollbackDeploy in com.opsdesk.IncidentTools
```

`rollback_deploy` (line 168) rolls a service back in production. It was written for the older protocol: it takes a
`McpSyncRequestContext` and, in the middle of the call, sends the client a request of its own (`elicitation/create`)
asking the engineer to confirm, then **waits** on the open connection for the answer. That needs a session, and the 2026
protocol has none. So Spring AI skips the method at start-up, with a warning, not an error: Opsdesk starts, and the tool
is simply missing from the list above.

That is the safe way to lose a tool, but it leaves a trap: about 70 lines that look alive, are reviewed and maintained, and
can never run. The next person to read `IncidentTools` will think Opsdesk can roll back. Dead code like this belongs in the
version history, not in the file. Chapters 2 and 3 of this course build the rollback again, the 2026 way: a draft in a
handle, and a confirmation that travels in the requests themselves.
(Did you write a `ModernRollback.java` at the end of chapter 12 of the course before? It was the short way. Here you build the
long one from the ground up, so this Opsdesk comes without that file.)

`RollbackConfirmation.java` (the record behind the confirmation form) is used only by this method, so it goes too.

Check yourself: Opsdesk starts fine, with a warning. Why not leave the method in until its replacement is ready? (It
cannot run anyway, and while it stays, the code says Opsdesk can do something it cannot. The history keeps it if you
ever need to read it again.)
:::

:::step{type=task task=clean_start title="Your turn: a clean start" file="01-opsdesk-today/src/main/java/com/opsdesk/IncidentTools.java" line="164-239"}
The editor shows lines 164 to 239: the TODO, `rollback_deploy` and its helper `askForApproval`.

1. Delete those lines, and no more. The comment that comes next, `The incident's details, plus a link ...`, belongs to
   `withRunbookLink`, which `get_incident` needs.
2. Delete the import of `McpSyncRequestContext` at the top of the file. Nothing uses it now.
3. Delete the file `RollbackConfirmation.java`: in the editor's file list, or with the command below.
4. Two of the class's helpers have no user any more: `deploys` and `approvals`. Take them out of the fields and the
   constructor. (**Check** does not insist on this one. A colleague who reads your change would.)

```bash run
rm /workspace/01-opsdesk-today/src/main/java/com/opsdesk/RollbackConfirmation.java
```

`DeployStore` and `ApprovalStore` themselves stay in the project: the new rollback of chapters 2 and 3 needs them.

Restart Opsdesk (**Ctrl+C**, then the same start command) and read the log again: the "Skipping method" line is gone. The tool
list is the same eleven tools, because the old rollback was never on it.

Press **Check**. It reads `IncidentTools.java`, looks for `RollbackConfirmation.java`, and lists the tools to make sure
nothing else went. It also tries `ApiKeyFilter` with an empty key: nobody may get in then.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A tool method takes `McpSyncRequestContext`, and the server runs `protocol=MODERN`. What happens at start-up?
:::
- [x] The app starts with a warning, and the tool is missing from the list
- [ ] The app does not start, and an error names the method
- [ ] The tool is listed and works, but its question to the engineer is left out
:::explain
A modern server has no session to give such a method, so it is skipped. Read the start-up log after any change of
protocol: a missing tool only shows up there.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which Opsdesk result should carry `cacheScope` PRIVATE?
:::
- [ ] The on-call policy, because it is meant for engineers only
- [ ] The desk overview, because it changes whenever an incident does
- [x] An incident's screenshot, because it can show a customer's name and order
:::explain
`PUBLIC` means a gateway may give one caller's copy to another. Anything that differs by caller, or can hold personal
data, is `PRIVATE`.
:::
:::

:::step{type=deep-dive title="Go deeper: reading a codebase you inherit"}
- **Start from what the client sees.** `tools/list`, `resources/list` and `prompts/list` are the server's real surface;
  the annotations in the code should match them one for one.
- **Read the start-up log.** Skipped methods, generated keys and missing settings show up there first. A warning at
  start-up is often a bug that has not happened yet.
- **Follow one request.** Pick one tool and trace it from the HTTP filter (`ApiKeyFilter`) to the method and the store.
  That one path shows where every later change will go.
- **Delete with confidence.** Version control keeps everything. Code that cannot run is a cost, not a backup.
- **A page in place of a table.** Each host draws your overview in its own way. With the extension **MCP Apps**, a server brings a page of
  its own: a resource whose address begins with `ui://`, written in HTML and JavaScript. A tool names it, and the host shows it inside the
  chat, in a closed frame. A click there can call one of the server's tools. Claude, VS Code and some other hosts can do this. All others
  show the tool's normal answer, so that must always make sense alone.
- **Spec and docs:** MCP specification 2026-07-28, "Overview", "Caching" and "Resources"; Spring AI reference, "MCP
  2026-07-28 (Modern) Servers" and "MCP Annotations".
:::

:::step{type=recap}
You can now:

- find your way around Opsdesk: tools, resources, prompts, stores, the door and the settings;
- read a 2026 server's settings: the protocol, its own model, caching hints and the door;
- add a resource with a caching hint chosen from what the data is;
- recognise a method a 2026 server skips, and remove code that can never run.

Next, chapter 2: a rollback that takes two steps, without a session to remember the first.
:::
