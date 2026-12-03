:::step{type=story title="When the assistant says it cannot connect"}
Sooner or later an engineer at Kaveri Cloud will tell you: "my assistant says it cannot connect to Opsdesk". The
assistant's error will be vague. To find out what went wrong, you need to see the conversation itself: which message
was sent, which header was missing, which status code came back.

In chapter 1 you pasted four `curl` commands and they worked. This chapter takes that conversation apart, one message
at a time, and you turn it into `wire.sh`: an MCP client written in about forty lines of `curl` and `jq`, with nothing
hidden. You will use it for the rest of the course, whenever you want to see exactly what Opsdesk says.

:::mission
Write `wire.sh`: the handshake, a tool call that reads either answer format, and JSON-RPC errors shown as errors; then
keep the session between runs, start a new one when the server forgets it, and end it properly.
:::
:::

:::step{type=history title="JSON-RPC, and a protocol borrowed from editors"}
Every MCP message is a **JSON-RPC 2.0** message. JSON-RPC is a small, old standard for "call a function on another
machine, with JSON": its 2.0 specification is dated 2010 and was last revised on 4 January 2013. It fits on one page,
which is why it is used everywhere.

MCP's designers took the idea from somewhere you may have used without knowing: the **Language Server Protocol**,
which Microsoft published in 2016 so that one language server (for Java, say) could serve every editor. Before it,
each editor needed its own plug-in for each language. The MCP specification says so itself: MCP "takes some inspiration
from the Language Server Protocol". Same problem, one layer up: then it was editors and languages, now it is AI
applications and systems.

:::photo{src="/lesson-images/mcp-servers/telegraph-1904.webp" alt="A man in a suit seated at a desk with a telegraph sounder and typewriter, in an office with tall wooden doors" credit="Unknown photographer, Library of Congress" license="Public domain" source="https://commons.wikimedia.org/wiki/File:D.C._Wash._-_White_House_Offices-_Telegraph_operator_at_work_LCCN2007678174.jpg"}
The telegraph operator in the White House offices, Washington, 9 November 1904. Every message on the wire followed a format both ends agreed on, down to the last signal. JSON-RPC is that agreement for MCP.
:::
:::

:::step{type=concept title="Three kinds of message" file="02-json-rpc/wire.sh" line="14-25"}
JSON-RPC has exactly three kinds of message, and you can tell them apart by two fields:

| Kind | Has `id`? | Has `method`? | Example |
|---|---|---|---|
| **request** | yes | yes | `{"jsonrpc":"2.0","id":2,"method":"tools/list"}` |
| **response** | yes, the request's | no: `result` or `error` instead | `{"jsonrpc":"2.0","id":2,"result":{...}}` |
| **notification** | no | yes | `{"jsonrpc":"2.0","method":"notifications/initialized"}` |

The `id` is how a response finds its request: the client picks it, and the server copies it. A notification has no
`id` because nobody answers it. An error response carries `error` with a number and a message:

| Code | Means | You saw it when |
|---|---|---|
| -32601 | method not found | asking for `incidents/list`, which MCP does not have |
| -32602 | invalid params | calling a tool the server does not have |
| -32603 | internal error | the server failed (Opsdesk also sends it when it does not know your session) |

Open `wire.sh`. Two helpers are written for you. `post` (line 14) sends one message and prints the answer with the HTTP
status on a last line. `json_of` (line 22) pulls the JSON out of the answer, which needs a word of explanation:
**Streamable HTTP** lets the server answer a `POST` in two forms. Plain JSON (`Content-Type: application/json`), or a
short **event stream** (`text/event-stream`), where the JSON sits on a `data:` line. The stream form exists so a server
can send progress and other messages before the final answer (chapter 11). Opsdesk answered `initialize` as plain JSON
and everything after it as a stream; `json_of` handles both. That is also why every request says
`Accept: application/json, text/event-stream`: the client must accept both.
:::

:::step{type=concept title="The lifecycle and the headers"}
An MCP session has a fixed order, called the **lifecycle**:

1. The client sends `initialize`, with the protocol version it wants, its **capabilities** (what it can do for the
   server) and its name. The server answers with its own version, capabilities and name, and, on Streamable HTTP, a
   session id in the `Mcp-Session-Id` header.
2. The client sends the notification `notifications/initialized`: "I read your answer, let us start".
3. Normal operation: `tools/list`, `tools/call` and the rest, each carrying two headers: `Mcp-Session-Id` and
   `MCP-Protocol-Version` (the version agreed in step 1).
4. The end: the client sends HTTP `DELETE` with its session id, or simply stops.

We tried every way to get this wrong against Opsdesk. Captured in this lab:

| What the client did | Status | Meaning |
|---|---|---|
| a notification | **202** | accepted; no answer body |
| called a tool that does not exist | **200** | the HTTP worked; the JSON-RPC answer is an error (-32602) |
| a session id the server does not know | **404** | "I do not know this session": start a new one |
| no session header after initialize | **400** | bad request |
| no `Accept` header with both types | **400** | bad request |
| a body that is not JSON | **400** | bad request |
| `DELETE` with the session id | **200** | session ended; the same id now gets 404 |

Two things in that table matter for `wire.sh`. A **200 does not mean success**: the JSON inside can be an error, so
you must read it. And **404 has a special meaning**: the specification says that when a client gets 404 for its
session, it must start a new session with a fresh `initialize`. A server forgets sessions when it restarts, so a real
client meets this all the time.

Check yourself: `wire.sh` gets HTTP 200 for a `tools/call`. Is the call guaranteed to have worked? (No. The JSON-RPC
answer inside can still be an error, like -32602 for an unknown tool.)
:::

:::step{type=example title="Worked example: the smallest request, ping"}
Only to read. MCP has a `ping` request: either side can send it to check the other is alive, and the answer is an empty
result. After the handshake, with the session headers:

```bash
curl -s -i localhost:8080/mcp -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" \
  -H "Mcp-Session-Id: $SID" -H "MCP-Protocol-Version: 2025-11-25" -d '{"jsonrpc":"2.0","id":7,"method":"ping"}'
```

Captured in this lab (some headers removed):

```text
HTTP/1.1 200
Content-Type: text/event-stream

id:f1c81a40-38e0-40e3-8341-a583d833a44a
event:message
data: {"jsonrpc":"2.0","id":7,"result":{}}
```

1. The answer came as an event stream: an event id, the event type `message`, and the JSON on the `data:` line.
2. The response carries `id: 7`, the request's id, so the client knows which request it answers.
3. `result` is empty: for a ping, being answered at all is the message.
:::

:::step{type=task task=wire_script title="Your turn: an MCP client in curl" file="02-json-rpc/wire.sh" line="27-39"}
In `wire.sh`, finish two functions:

1. `new_session` (line 27): send `initialize` with `protocolVersion` set to `$VERSION`, empty `capabilities` and a
   `clientInfo` named `wire.sh` (build the JSON with `jq -cn`, as line 47 does). Read the `Mcp-Session-Id` response
   header: `curl -s -D - -o /dev/null` prints only the headers; remove the `\r` at the end of each line with `tr -d '\r'`.
   If there is no session id, print an error to stderr and exit 1. Then send `notifications/initialized` with
   `post ... "$id"`, and print the id.
2. `show` (line 35): if the message has an `error`, print `error <code>: <message>` and exit 1. Otherwise print the
   `text` of every content item whose `type` is `text`, and exit 1 if `isError` is true.

Start Opsdesk (`mvn -q spring-boot:run`) in one terminal, and in a second:

```bash run
cd /workspace/02-json-rpc && bash wire.sh search_incidents '{"service":"checkout"}'; echo "exit $?"; bash wire.sh reboot_everything; echo "exit $?"
```

Captured in this lab with the finished code:

```text
INC-2041 SEV2 open: Card payments time out for some shops (team payments, since 2026-12-03T09:12)
INC-2043 SEV3 acknowledged: Coupon codes rejected on the mobile app (team growth, since 2026-12-03T10:40)
exit 0
error -32602: Unknown tool: invalid_tool_name
exit 1
```

Look closely at that error: the message says `invalid_tool_name`, not the name you sent. The SDK puts the real name in
the error's `data` field (`"Tool not found: reboot_everything"`). Small details like this are why you read the raw
answer when something is odd.

Press **Check**. It runs your `wire.sh` against Opsdesk: checkout, a service name with spaces, and a tool that does not
exist.
:::

:::step{type=task task=session_reuse title="Your turn: keep the session, and renew it" file="02-json-rpc/wire.sh" line="41-54"}
A real client keeps its session instead of shaking hands for every call. Make `wire.sh` do the same:

1. Read the session from `.session` if it exists; if not, start one with `new_session` and save it there.
2. Send the request. If the last line of `post`'s output is `404`, the server no longer knows the session: start a new
   one, save it, and send the request once more.
3. `bash wire.sh --end` (line 41): send `DELETE` to `$URL` with the `Mcp-Session-Id` header, remove `.session`, and print
   `session ended`.

```bash run
cd /workspace/02-json-rpc && rm -f .session && bash wire.sh search_incidents '{"service":"checkout"}' > /dev/null && cat .session && bash wire.sh search_incidents '{"service":"payments-api"}' && cat .session && echo stale > .session && bash wire.sh search_incidents '{"service":"search"}' && cat .session && bash wire.sh --end
```

Captured in this lab with the finished code:

```text
40b31c09-124c-4dcf-a969-42d319dabc6c
INC-2038 SEV1 open: Settlement batch stuck since 02:00 (team payments, since 2026-12-03T02:07)
40b31c09-124c-4dcf-a969-42d319dabc6c
INC-2044 SEV4 open: Search shows yesterday's prices for some products (team growth, since 2026-12-03T11:05)
08bb3517-8aad-48a6-b721-6d85e00d9cf6
session ended
```

The same session served two runs; a stale one was replaced without a word to the user; `--end` closed it. Try one more
thing: restart Opsdesk and run `wire.sh` again. It recovers on its own, because a restarted server knows no sessions.

Press **Check**. It runs `wire.sh` twice and expects the same session, plants a stale one, and after `--end` asks the
server whether the session still exists.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which of these is a JSON-RPC notification?
:::
- [ ] `{"jsonrpc":"2.0","id":3,"method":"tools/list"}`
- [x] `{"jsonrpc":"2.0","method":"notifications/initialized"}`
- [ ] `{"jsonrpc":"2.0","id":3,"result":{"tools":[]}}`
:::explain
A notification has a method and no `id`, so nobody answers it. The first is a request (it has both), the last a
response (an `id` and a `result`).
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Opsdesk was redeployed at 03:00. At 09:00 an engineer's assistant sends `tools/call` with yesterday's session id. What
should happen?
:::
- [ ] The server answers 400 and the assistant gives up
- [x] The server answers 404, and the client starts a new session with `initialize` and sends the call again
- [ ] The server accepts the old session id
:::explain
A restarted server has no sessions. The specification says a 404 for a session means the client must start a new one;
a well-written client does it without bothering the user, as yours now does.
:::
:::

:::step{type=deep-dive title="Go deeper: the details you will meet later"}
- **Protocol versions.** MCP versions are dates: `2024-11-05`, `2025-03-26`, `2025-06-18`, `2025-11-25` and the newest,
  `2026-07-28`. The client asks for one in `initialize`; the server answers with the one it will speak.
- **The GET stream.** A client may also send `GET /mcp` with `Accept: text/event-stream` to open a stream the server
  can use for messages that are not answers (for example "my tool list changed", chapter 20). It stays open, which is
  why `curl` just waited when we tried it.
- **Stack traces in error bodies.** When Opsdesk rejects a session or a header, the SDK answers with its Java exception
  as JSON, stack trace included. Harmless in a lab, but a stack trace tells an attacker which libraries you run. Chapter 22
  puts a proper error answer in front of it.
- **Resumability.** The event ids on `id:` lines let a client that lost its connection ask the server to resend what it
  missed (`Last-Event-ID`). Opsdesk does not need it yet.
- **Spec:** MCP specification 2025-11-25, "Base Protocol: Overview", "Lifecycle" and "Transports: Streamable HTTP";
  JSON-RPC 2.0 specification.
:::

:::step{type=recap}
You can now:

- tell a JSON-RPC request, response and notification apart, and read an error code;
- walk the MCP lifecycle by hand: initialize, initialized, operation, end;
- read both answer forms of Streamable HTTP, plain JSON and an event stream;
- explain what 202, 400 and 404 mean to an MCP client, and recover from a forgotten session.

Next, chapter 3: what makes a model choose your tool, and fill in its arguments correctly.
:::
