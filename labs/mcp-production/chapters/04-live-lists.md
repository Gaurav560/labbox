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

:::step{type=concept title="subscriptions/listen" file="04-live-lists/listen.sh" line="1-9"}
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

In Spring AI on a modern server, the tool list lives in an `InMemorySyncToolRepository` bean: `find(null, name)` gives
a registered tool, `remove(name)` takes it out, `add(tool)` puts it back. We tried it in this lab: removing or adding a
tool sends `tools/list_changed` to every listener by itself. `listen.sh` in your folder opens a stream with `curl` and
prints each message as it comes.

Check yourself: why does the notification not include the new list? (Lists can be large, and clients may filter or page
them; a small "it changed" lets each client re-read only if and when it needs to.)
:::

:::step{type=task task=tool_list_changed title="Your turn: the change stop" file="04-live-lists/src/main/java/com/opsdesk/ChangeStop.java" line="29-42"}
`AdminController` gives the platform lead a switch: `POST /admin/change-stop` starts it, `DELETE` ends it. It calls
`ChangeStop`, which you finish:

1. `start()`: for each name in `CHANGE_TOOLS` (`draft_rollback`, `rollback_deploy`), keep the tool
   (`tools.find(null, name)`) in `removed`, then `tools.remove(name)`. Starting twice must change nothing.
2. `end()`: `tools.add(...)` every kept tool, and clear `removed`.

Restart Opsdesk. In one terminal, listen:

```bash run
cd /workspace/04-live-lists && bash listen.sh '{"toolsListChanged":true}'
```

In another, with the key (every path except the approval pages needs it):
`curl -X POST localhost:8080/admin/change-stop -H "Authorization: Bearer $OPSDESK_API_KEY"`, then the same with
`-X DELETE`.
Captured in this lab with the finished code, the tool list during the stop:

```text
["acknowledge_incident","draft_status","error_rate_chart","export_logs","get_incident","incident_history","incident_timeline","incidents_between","runbook_file","search_incidents","service_status","summarise_incident"]
```

and the listener's stream (a status subscription was open too; its line is explained in the next step):

```text
{"jsonrpc":"2.0","method":"notifications/subscriptions/acknowledged","params":{"notifications":{"toolsListChanged":true,"resourceSubscriptions":["opsdesk://status/checkout"]},"_meta":{"io.modelcontextprotocol/subscriptionId":7}}}
{"jsonrpc":"2.0","method":"notifications/tools/list_changed","params":{"_meta":{"io.modelcontextprotocol/subscriptionId":7}}}
{"jsonrpc":"2.0","method":"notifications/tools/list_changed","params":{"_meta":{"io.modelcontextprotocol/subscriptionId":7}}}
{"jsonrpc":"2.0","method":"notifications/resources/updated","params":{"uri":"opsdesk://status/checkout","_meta":{"io.modelcontextprotocol/subscriptionId":7}}}
{"jsonrpc":"2.0","method":"notifications/tools/list_changed","params":{"_meta":{"io.modelcontextprotocol/subscriptionId":7}}}
{"jsonrpc":"2.0","method":"notifications/tools/list_changed","params":{"_meta":{"io.modelcontextprotocol/subscriptionId":7}}}
```

Notice the pairs: two tools removed, two notifications; two added back, two more. A good client waits a moment and
re-reads once. Press **Check**. It listens, starts and ends the change stop, and reads the list each time.
:::

:::step{type=concept title="Resources that announce their changes" file="04-live-lists/src/main/java/com/opsdesk/OpsdeskResources.java" line="66-79"}
Opsdesk now has a status resource per service, `opsdesk://status/{service}`, public with a 30-second TTL. Captured in this
lab:

```text
{"text":"checkout: 2 open: INC-2041 SEV2 acknowledged, INC-2043 SEV3 acknowledged; running v413.","ttlMs":30000,"cacheScope":"public"}
```

A client that cares can now put `opsdesk://status/checkout` in `resourceSubscriptions` and stop polling. For that, two
things must be true:

1. **The server accepts resource subscriptions.** Spring AI's default is not to. Captured in this lab before this task,
   a listener asked for tools and checkout's status; the acknowledgement quietly left the status out:

   ```text
   {"jsonrpc":"2.0","method":"notifications/subscriptions/acknowledged","params":{"notifications":{"toolsListChanged":true},"_meta":{"io.modelcontextprotocol/subscriptionId":7}}}
   ```

   `spring.ai.mcp.server.modern.resource-subscribe=true` turns it on.
2. **Your code says when it changed.** Spring AI cannot know that acknowledging INC-2041 changes checkout's status. The
   `InMemorySyncResourceRepository` bean has `resourceUpdated(uri)`, which notifies exactly the subscribers of that URI.
   `StatusUpdates.changed(service)` is the one place Opsdesk will do it from.

Check yourself: INC-2044 (search) is acknowledged. Who should hear about it? (Only subscribers of
`opsdesk://status/search`. A checkout subscriber must not be woken for search's news.)
:::

:::step{type=task task=status_subscription title="Your turn: status subscribers" file="04-live-lists/src/main/java/com/opsdesk/StatusUpdates.java" line="16-23"}
1. In `StatusUpdates.changed(service)`: `resources.ifAvailable(r -> r.resourceUpdated("opsdesk://status/" + service))`.
2. Call `statusUpdates.changed(i.service())` in `acknowledge_incident` after the incident is acknowledged (`IncidentTools`,
   at its TODO), and `statusUpdates.changed(d.service())` in `RollbackDrafts` after a rollback.
3. Set `spring.ai.mcp.server.modern.resource-subscribe=true`.

Restart, listen to checkout's status, and acknowledge INC-2041 from another terminal:

```bash run
cd /workspace/04-live-lists && bash modern.sh tools/call '{"name":"acknowledge_incident","arguments":{"id":"INC-2041","engineer":"meera"}}' acknowledge_incident
```

The listener should print `notifications/resources/updated` for `opsdesk://status/checkout`, as in the stream above. Press
**Check**. It subscribes to checkout's status, acknowledges a search incident (no news expected), then a checkout one.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Opsdesk's tool list is cached for 5 minutes (`list-ttl=5m`). The change stop starts. When does a listening client stop
offering `rollback_deploy`?
:::
- [ ] After the 5 minutes run out
- [x] At once: `tools/list_changed` makes the cached list stale, and the client re-reads it
- [ ] Only after reconnecting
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
- [ ] An error on `subscriptions/listen`
- [x] An acknowledgement whose filter leaves `resourceSubscriptions` out
- [ ] Nothing at all
:::explain
We captured it: the server acknowledges only what it will honour. A careful client compares the acknowledgement with
its request and falls back (here: reading the status now and then).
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
