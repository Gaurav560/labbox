:::step{type=story title="Stop all changes"}
Late on the night of the festival sale, the payments-api settlement batch is stuck (INC-2038) and a second rollback
could make it worse. The platform lead decides: **no changes to production through Opsdesk** until the morning. Every
assistant connected to Opsdesk must stop offering rollbacks, now, not in five minutes when its cached tool list expires
(the caching hints from chapter 1's tour).

The same night, engineers keep asking their assistants "what is checkout's status now?", every minute, because they
cannot know when it changed.

Both problems have one answer in MCP: the server **tells** clients when something changes. In the 2026-07-28 protocol,
a client opens a long-lived stream with `subscriptions/listen`, says which changes it wants to hear about, and the
server sends a notification each time one happens.

:::mission
Build the emergency change stop: take the rollback tools out of the tool list at run time, so listening clients hear
`tools/list_changed`; then give each service a status resource whose subscribers hear when it changes.
:::
:::

:::step{type=history title="Prices that came to you"}
Before 1867, a broker who wanted the price of a stock sent a runner to the exchange. Then telegraph companies began to
deliver prices themselves: a **stock ticker** in the broker's office printed each trade on a paper tape the moment it
was reported, symbol and price, for every subscriber at once. Brokers stopped asking; the news came to them.

:::photo{src="/lesson-images/mcp-servers/edison-stock-ticker.webp" alt="A brass printing telegraph under a glass dome on a black and gold base marked Gold and Stock Telegraph Co. Universal Printer, Edison's patent, with a paper tape wheel at the top" credit="Jaclyn Nash, National Museum of American History" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Thomas_Edison_stock_ticker_NMAH-JN2014-3625.jpg"}
Thomas Edison's improved stock ticker for the Gold and Stock Telegraph Company, submitted with the patent issued in 1873. Tickers printed each price on paper tape as it happened, in every subscribing office.
:::

`subscriptions/listen` is a ticker for an MCP server: the client says which tape it wants, and the server prints to it.
:::

:::step{type=concept title="subscriptions/listen" file="04-live-lists/listen.sh" line="1-10"}
From the 2026-07-28 specification ("Subscriptions"), which replaces the old `resources/subscribe` and the session's GET
stream:

1. The client sends `subscriptions/listen` with a filter, `notifications`: `toolsListChanged`, `promptsListChanged`,
   `resourcesListChanged` (booleans) and `resourceSubscriptions` (a list of resource URIs).
2. The server answers on a stream that stays open. Its **first** message is
   `notifications/subscriptions/acknowledged`, with the filter it **agreed** to honour: anything it does not support is
   left out.
3. After that, each matching change arrives as a notification, carrying `io.modelcontextprotocol/subscriptionId` in
   `_meta` (the listen request's id).
4. The client ends it by closing the stream.

A notification only says **that** something changed, not what: on `tools/list_changed`, the client calls `tools/list`
again; on `resources/updated`, it reads the resource again. The notification also makes any cached copy stale at once,
whatever its `ttlMs` said.

Open a stream yourself. Stop the Opsdesk of chapter 3 if it still runs (**Ctrl+C** in its terminal: both want port 8080), and
start this chapter's:

```bash run
rm -rf /tmp/opsdesk-shared && cd /workspace/04-live-lists && mvn -q -o spring-boot:run
```

In a second terminal, `listen.sh` opens a stream with `curl` and prints each message as it comes. This one asks for two
things: changes of the tool list, and changes of checkout's status.

```bash run
cd /workspace/04-live-lists && bash listen.sh '{"toolsListChanged":true,"resourceSubscriptions":["opsdesk://status/checkout"]}'
```

```text
{"jsonrpc":"2.0","method":"notifications/subscriptions/acknowledged","params":{"notifications":{"toolsListChanged":true},"_meta":{"io.modelcontextprotocol/subscriptionId":7}}}
```

Compare the two filters. You asked for checkout's status, and the acknowledgement left it out, without an error. Opsdesk does not
support that yet; it is your second task. A client that does not read the acknowledgement would wait for news that never
comes. End the stream with **Ctrl+C**. (The 7 is the id that `listen.sh` gave its request.)

Check yourself: why does the notification not include the new list? (Lists can be large, and clients may filter or page
them; a small "it changed" lets each client re-read only if and when it needs to.)
:::

:::step{type=example title="Worked example: one tool leaves the list, and comes back"}
On a modern server, Spring AI keeps the tools in a bean, an `InMemorySyncToolRepository`. It can be changed while Opsdesk runs.
Suppose the metrics store is down. Then nobody should be offered `error_rate_chart`, because it can only fail. This code is not
in your project; we added it to a copy of Opsdesk to try it:

```java
McpSyncTool chart = tools.find(null, "error_rate_chart");   // 1
tools.remove("error_rate_chart");                           // 2

// ... later, when the metrics store answers again:
tools.add(chart);                                           // 3
```

1. `find` gives back the registered tool: its name, its description, and the code that runs it. The first argument is the
   request that asks; nobody is asking here, so it is `null`.
2. The tool is out of the list, and every listening client hears `tools/list_changed` by itself. You send nothing.
3. The same object goes back in. Whoever listens hears it again.

A client that still has the old list and calls the tool in between gets this answer, captured:

```text
{"jsonrpc":"2.0","id":1,"error":{"code":-32602,"message":"Unknown tool: error_rate_chart"}}
```

So a tool that left the list cannot be called either. That makes this good enough for a safety switch.

Two details that we checked, because they matter when something happens twice. After the first `remove`, `find` returns `null`,
and a second `remove` returns `false` and tells nobody. But adding a tool that is there already is an error:

```text
java.lang.IllegalArgumentException: Tool with name 'error_rate_chart' already exists
```
:::

:::step{type=task task=tool_list_changed title="Your turn: the change stop" file="04-live-lists/src/main/java/com/opsdesk/ChangeStop.java" line="32-41"}
`AdminController` gives the platform lead a switch: `POST /admin/change-stop` starts the change stop, `DELETE` ends it. It
calls `ChangeStop`, which you finish. `CHANGE_TOOLS` names the two tools that change production, `removed` is a list for the
tools you take out, and `active()` says whether the stop is on.

| Call | What must happen |
|---|---|
| `start()` | both tools leave the list, and `removed` keeps them |
| `start()` again, while the stop is on | nothing changes, and nothing fails: at night, people press a switch twice |
| `end()` | both tools are back, and `removed` is empty, so the next change stop works too |
| `end()`, when no stop is on | nothing changes, and nothing fails |

Press **Check**. It listens, presses the switch in all of these ways, and reads the list each time.
:::

:::step{type=try title="Try it: stop all changes"}
Stop Opsdesk in the first terminal (**Ctrl+C**) and start it again with your code:

```bash run
rm -rf /tmp/opsdesk-shared && cd /workspace/04-live-lists && mvn -q -o spring-boot:run
```

In the second terminal, listen for changes of the tool list:

```bash run
cd /workspace/04-live-lists && bash listen.sh '{"toolsListChanged":true}'
```

In a third terminal, press the switch. It needs Opsdesk's key, like every path except the approval pages:

```bash run
cd /workspace/04-live-lists
curl -sS -X POST localhost:8080/admin/change-stop -H "Authorization: Bearer $OPSDESK_API_KEY"; echo
bash modern.sh tools/list | jq -c '[.result.tools[].name]'
bash modern.sh tools/call '{"name":"draft_rollback","arguments":{"service":"SEARCH","reason":"INC-2044 old prices"}}' draft_rollback
curl -sS -X DELETE localhost:8080/admin/change-stop -H "Authorization: Bearer $OPSDESK_API_KEY"; echo
bash modern.sh tools/list | jq -c '[.result.tools[].name]'
```

```text
Change stop is ON: changes to production are not offered.
["acknowledge_incident","draft_status","error_rate_chart","export_logs","get_incident","incident_history","incident_timeline","incidents_between","runbook_file","search_incidents","service_status","summarise_incident"]
HTTP/1.1 400 
{"jsonrpc":"2.0","id":1,"error":{"code":-32602,"message":"Unknown tool: draft_rollback"}}
Change stop is off.
["acknowledge_incident","draft_rollback","draft_status","error_rate_chart","export_logs","get_incident","incident_history","incident_timeline","incidents_between","rollback_deploy","runbook_file","search_incidents","service_status","summarise_incident"]
```

During the stop, the list has 12 tools, and a client that calls `draft_rollback` from memory is refused. After it, both tools
are back. And this is what the second terminal printed:

```text
{"jsonrpc":"2.0","method":"notifications/subscriptions/acknowledged","params":{"notifications":{"toolsListChanged":true},"_meta":{"io.modelcontextprotocol/subscriptionId":7}}}
{"jsonrpc":"2.0","method":"notifications/tools/list_changed","params":{"_meta":{"io.modelcontextprotocol/subscriptionId":7}}}
{"jsonrpc":"2.0","method":"notifications/tools/list_changed","params":{"_meta":{"io.modelcontextprotocol/subscriptionId":7}}}
{"jsonrpc":"2.0","method":"notifications/tools/list_changed","params":{"_meta":{"io.modelcontextprotocol/subscriptionId":7}}}
{"jsonrpc":"2.0","method":"notifications/tools/list_changed","params":{"_meta":{"io.modelcontextprotocol/subscriptionId":7}}}
```

Notice the pairs: two tools removed, two notifications; two added back, two more. A good client waits a moment and
re-reads once.

And an engineer who has the confirmation form of chapter 3 open right now? We tried it: asked before the switch, and answered
yes during the stop. The retry is a call of `rollback_deploy`, and that tool is gone:

```text
error -32602: Unknown tool: rollback_deploy
```
:::

:::step{type=concept title="Resources that announce their changes" file="04-live-lists/src/main/java/com/opsdesk/OpsdeskResources.java" line="66-78"}
Opsdesk has a status resource per service, `opsdesk://status/{service}`, public with a 30-second TTL. Read checkout's:

```bash run
cd /workspace/04-live-lists && bash modern.sh resources/read '{"uri":"opsdesk://status/checkout"}' opsdesk://status/checkout | jq -c '.result | {text: .contents[0].text, ttlMs, cacheScope}'
```

```text
{"text":"checkout: 2 open: INC-2041 SEV2 open, INC-2043 SEV3 acknowledged; running v413.","ttlMs":30000,"cacheScope":"public"}
```

A client that cares can put `opsdesk://status/checkout` in `resourceSubscriptions` and stop polling. For that, two
things must be true:

1. **The server accepts resource subscriptions.** Spring AI's default is not to: that is why the acknowledgement at the start
   of this chapter left the status out. The setting is `spring.ai.mcp.server.modern.resource-subscribe`, a boolean.
2. **Your code says when it changed.** Spring AI cannot know that acknowledging INC-2041 changes checkout's status. Only you
   know that. The resources live in a repository bean too, an `InMemorySyncResourceRepository`, and its method
   `resourceUpdated(uri)` notifies exactly the subscribers of that URI.

An example with another resource. An engineer saves a new version of checkout's runbook, and Opsdesk tells whoever follows it:

```java
resources.ifAvailable(r -> r.resourceUpdated("opsdesk://runbooks/checkout"));
```

`resources` is an `ObjectProvider`, Spring's way to say "this bean, if there is one". `ifAvailable` runs the code with the bean,
or does nothing when Opsdesk runs without that repository.

The order matters. A client reads the resource again the moment it hears the news. So first change the thing, then
announce it. The other way round, a fast client reads the old text, and nobody tells it again.

Check yourself: INC-2044 (search) is acknowledged. Who should hear about it? (Only subscribers of
`opsdesk://status/search`. A checkout subscriber must not be woken for search's news.)
:::

:::step{type=task task=status_subscription title="Your turn: status subscribers" file="04-live-lists/src/main/java/com/opsdesk/StatusUpdates.java" line="17-22"}
Let clients follow a service's status:

1. `StatusUpdates.changed(service)` tells the subscribers of that service's status resource that it was updated. This is the
   one place in Opsdesk that does it.
2. Call it in the two places where a status changes, each time right after the change: in `acknowledge_incident`
   (`IncidentTools`, at its TODO), for the incident's service, and in `RollbackDrafts` (at its TODO), for the service that was
   rolled back.
3. Let clients subscribe to resources at all, in `application.properties`.

Press **Check**. It subscribes to checkout's status, acknowledges a search incident (no news expected), then a checkout one, and
the same one again (no news: nothing changes). Then it follows storefront through a whole rollback: no news at the question and at a
"no", one at the change. When there is news, it reads the status in that very moment, as a fast client would, and expects the new text
there.
:::

:::step{type=try title="Try it: hear the news"}
Stop Opsdesk in the first terminal and start it again. Then follow checkout's status in the second terminal:

```bash run
rm -rf /tmp/opsdesk-shared && cd /workspace/04-live-lists && mvn -q -o spring-boot:run
```

```bash run
cd /workspace/04-live-lists && bash listen.sh '{"resourceSubscriptions":["opsdesk://status/checkout"]}'
```

```text
{"jsonrpc":"2.0","method":"notifications/subscriptions/acknowledged","params":{"notifications":{"resourceSubscriptions":["opsdesk://status/checkout"]},"_meta":{"io.modelcontextprotocol/subscriptionId":7}}}
```

This time the acknowledgement repeats what you asked for. In the third terminal, two engineers take an incident each, one in
search and one in checkout:

```bash run
cd /workspace/04-live-lists
bash modern.sh tools/call '{"name":"acknowledge_incident","arguments":{"id":"INC-2044","engineer":"arjun"}}' acknowledge_incident | jq -r '.result.content[0].text'
bash modern.sh tools/call '{"name":"acknowledge_incident","arguments":{"id":"INC-2041","engineer":"meera"}}' acknowledge_incident | jq -r '.result.content[0].text'
bash modern.sh resources/read '{"uri":"opsdesk://status/checkout"}' opsdesk://status/checkout | jq -r '.result.contents[0].text'
```

```text
INC-2044 acknowledged by arjun.
INC-2041 acknowledged by meera.
checkout: 2 open: INC-2041 SEV2 acknowledged, INC-2043 SEV3 acknowledged; running v413.
```

The second terminal printed one line, for checkout, and none for search:

```text
{"jsonrpc":"2.0","method":"notifications/resources/updated","params":{"uri":"opsdesk://status/checkout","_meta":{"io.modelcontextprotocol/subscriptionId":7}}}
```
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Opsdesk's tool list is cached for 5 minutes (`list-ttl=5m`). The change stop starts. When does a listening client stop
offering `rollback_deploy`?
:::
- [ ] After the 5 minutes, because a cached list stays fresh for as long as its TTL says
- [x] At once: it hears `tools/list_changed` and reads the list again
- [ ] When it connects again, because a list belongs to a connection
:::explain
TTLs and notifications work together: the TTL avoids pointless re-reads, the notification forces a re-read when it
matters. A client that does not listen still waits for the TTL, which is why critical changes should not rely on TTL
alone.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A client asks to subscribe to `opsdesk://status/checkout`, but the server does not support resource subscriptions. What
does the client see?
:::
- [ ] An error as the answer to `subscriptions/listen`, with the resource it cannot follow
- [ ] A stream that opens and stays silent, with no acknowledgement
- [x] An acknowledgement whose filter leaves `resourceSubscriptions` out
:::explain
You saw it at the start of this chapter: the server acknowledges only what it will honour. A careful client compares the
acknowledgement with its request and falls back (here: reading the status now and then).
:::
:::

:::step{type=deep-dive title="Go deeper: live lists in practice"}
- **Several copies.** `InMemorySyncToolRepository` lives in one process. With three copies of Opsdesk, the change stop
  must reach all three (a shared flag they all watch, or a message on a queue), or listeners on two copies never hear it.
- **Lists that differ per user.** Removing a tool from the repository removes it for everyone. Per-user tool lists
  (chapter 7) come from filtering at `tools/list`, and then the lists are `private` in the cache.
- **Debounce.** A burst of changes means a burst of notifications; clients should wait briefly and re-read once, and
  servers may group changes.
- **Long streams and proxies.** Idle streams can be cut by proxies; Spring AI sends keep-alives
  (`spring.ai.mcp.server.modern.keep-alive-interval`, 30 seconds by default). A cut stream ends the subscription; the
  client opens a new one and re-reads what it cares about.
- **One key opens the switch.** `/admin/change-stop` needs the API key, like every path, so every caller that has the
  key can stop all changes. Chapter 7 gives the switch a permission of its own.
- **Spec and docs:** MCP specification 2026-07-28, "Subscriptions", "Tools: List Changed Notification", "Resources:
  Subscriptions"; Spring AI reference, "MCP 2026-07-28 (Modern) Servers" (repositories, `resource-subscribe`).
:::

:::step{type=recap}
You can now:

- open and read a `subscriptions/listen` stream, and check the acknowledged filter;
- add and remove tools at run time through Spring AI's tool repository, and know clients hear it at once;
- turn on resource subscriptions and announce a resource's change with `resourceUpdated`;
- combine TTLs and notifications: cache by default, re-read when told.

Next, chapter 5: a job too long for one request, with a handle, progress and a way to cancel it.
:::
