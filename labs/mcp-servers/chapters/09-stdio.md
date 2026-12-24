:::step{type=story title="Opsdesk on a laptop"}
Not every engineer reaches Opsdesk over the network. Some work on a train, some in a customer's office with no VPN, and
the security team wants to try Opsdesk inside their own desktop assistant before it goes on a server. For them, Opsdesk
should run **on the engineer's laptop**, started by the assistant itself.

That is MCP's other transport, **stdio**. The host (a desktop assistant, an IDE, a command-line agent) starts the server
as a child process and talks to it through the process's **standard input and output**: one JSON-RPC message per line
in, one per line out. No port, no network, no sign-in. The host learns how to start each server from a small JSON file.

A colleague tried it and gave up twice. The first time, the host did not even find the program: the file named it by a
relative path. With the full path in place, Opsdesk did start. Captured in this lab with `host.sh`, a small script in your
folder that does what a host does:

```text
host: starting opsdesk: java -jar /workspace/09-stdio/target/opsdesk-1.0.0.jar --spring.profiles.active=stdio  (in /tmp)
host: stdout is not JSON-RPC, giving up on opsdesk. The line was:
  2026-12-23T21:50:23.268Z  INFO 588 --- [opsdesk] [           main] com.opsdesk.OpsdeskApplication           : Starting OpsdeskApplication v1.0.0 using Java 25.0.5.1 with PID 588 (/workspace/09-stdio/target/opsdesk-1.0.0.jar started by learner in /tmp)
```

The very first line Opsdesk wrote was a log line, on the channel that only protocol messages may use. You repair that
first, and the path after it.

:::mission
Write Opsdesk's `stdio` profile so that stdout carries only JSON-RPC (no web server, no console logs, logs in a file);
then write the `mcp.json` a host needs to start Opsdesk from any folder.
:::
:::

:::step{type=history title="Programs coupled like garden hose"}
In 1964 Doug McIlroy, at Bell Labs, wrote a memo asking for "some ways of coupling programs like garden hose": the
output of one program screwed into the input of the next. Nine years later, in 1973, Ken Thompson added **pipes** to
Unix, and the idea became ordinary: every program reads standard input and writes standard output, and the shell
connects them, `grep ERROR app.log | sort | uniq -c`.

:::photo{src="/lesson-images/mcp-servers/thompson-ritchie.webp" alt="Two bearded men smiling, Ken Thompson on the left with glasses, Dennis Ritchie on the right" credit="Unknown author" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Ken_Thompson_and_Dennis_Ritchie--1973.jpg"}
Ken Thompson (left) and Dennis Ritchie, who created Unix at Bell Labs. Thompson added pipes to Unix in 1973, after years of McIlroy asking for them.
:::

The rule that makes pipes work is the rule stdio servers must follow: **standard output is data**. A program that
prints "starting up..." on stdout breaks every program downstream. Messages for people go to **standard error**, or a
file.
:::

:::step{type=concept title="The stdio transport" file="09-stdio/src/main/resources/application-stdio.properties" line="1-4"}
The specification's rules for stdio (the same in 2025-11-25 and 2026-07-28):

| Channel | Carries |
|---|---|
| stdin | messages from the client, one JSON-RPC message per line |
| stdout | messages from the server, one per line, and **nothing else** |
| stderr | anything the server wants to say to people: logs, warnings; the client may show it or ignore it |

The client starts the server and ends it by closing stdin (then, if needed, stopping the process). There is no session id
and no sign-in: whoever can start the process can use it. That is why stdio suits servers on the user's own machine.

Spring AI serves stdio with `spring.ai.mcp.server.stdio=true`. Opsdesk keeps its HTTP setup as the default and gets a
**profile**: a named set of extra settings. When Opsdesk is started with `--spring.profiles.active=stdio`, Spring Boot
reads `application-stdio.properties` on top of `application.properties`, and what the profile says wins.

Three things in a Spring Boot app write to stdout by default: the **banner** at the start, **console logging** (every log
line, from the first), and each `System.out.println` in your own code (Opsdesk has none; chapter 7 says why). And a stdio
server has no use for a web server, but with the WebMVC starter among its libraries, Spring Boot starts Tomcat on port 8080
unless a setting says otherwise. These settings decide about all that:

| Setting | What it decides | Values |
|---|---|---|
| `spring.main.web-application-type` | which kind of web server starts | `servlet` (Tomcat, the default here), `reactive`, `none` |
| `spring.main.banner-mode` | where the banner goes | `console`, `log`, `off` |
| `logging.threshold.console` | the lowest level that still appears on the console | a level such as `INFO` or `ERROR`; `OFF` for no line at all |
| `logging.file.name` | a file that gets every log line as well | a path |

Check yourself: Opsdesk's `export_logs` logs one INFO line per export (chapter 7). Over stdio, where must that line go?
(Not stdout. To the log file, or stderr.)
:::

:::step{type=task task=clean_stdout title="Your turn: a clean stdout" file="09-stdio/src/main/resources/application-stdio.properties" line="1-4"}
Complete the stdio profile, `application-stdio.properties`, with the settings of the table. When Opsdesk is started with
this profile:

- it **opens no port**: no web server starts;
- its **stdout is clean**: no banner and no log line, whatever their level. (The main file switches the banner off already.
  Say it here too, so that the profile stands on its own.)
- **no log line is lost**: all of them go to the file `/tmp/opsdesk-stdio.log`.

Is the Opsdesk of chapter 8 still running in the first tab? Stop it with **Ctrl+C**. In this chapter nobody listens on
port 8080: a host starts Opsdesk itself, once for each conversation. For now you play the host. Build the jar, start it with
the profile, and give it one line on stdin, the client's hello. (`sleep 15` then keeps stdin open for 15 seconds. A client
that closes stdin tells the server to stop. Without the pause, Opsdesk stopped before it had answered in 3 of our 14 tries.)

```bash run
cd /workspace/09-stdio && mvn -q -o package -DskipTests
(printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"me","version":"1"}}}'; sleep 15) | timeout 25 java -jar target/opsdesk-1.0.0.jar --spring.profiles.active=stdio | head -c 300; echo
```

Captured in this lab with the finished code, the first 300 characters on stdout (`head -c 300` cuts the rest):

```text
{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-11-25","capabilities":{"completions":{},"logging":{},"prompts":{"listChanged":true},"resources":{"subscribe":false,"listChanged":true},"tools":{"listChanged":true}},"serverInfo":{"name":"opsdesk","version":"1.0.0"},"instructions":"Opsdesk is 
```

JSON from the first character: this is Opsdesk's answer to `initialize`. If you see a date and `INFO` instead, a log line
came first, and the profile is not finished. The answer comes after a few seconds, the prompt after 15. If the prompt needs
25 seconds, a web server is running too, and only `timeout` ends it. (No answer at all? Then the machine was very busy, and
Opsdesk had not started before the 15 seconds were over. Try again.)

Now the log lines. They are in the file:

```bash run
tail -2 /tmp/opsdesk-stdio.log | cut -c1-172
```

```text
2026-12-23T21:48:43.365Z  INFO 268 --- [opsdesk] [pool-4-thread-1] i.m.server.McpAsyncServer                : Client initialize request - Protocol: 2025-11-25, Capabilities
2026-12-23T21:48:43.495Z  INFO 268 --- [opsdesk] [main] com.opsdesk.OpsdeskApplication           : Started OpsdeskApplication in 2.033 seconds (process running for 2.438)
```

Press **Check**. It starts Opsdesk with the stdio profile, says hello, and calls `export_logs`, which writes a log line. It
also lets one error happen inside Opsdesk. Then it reads every line on stdout, looks for both log lines in the file, and
looks whether the process has opened a port.
:::

:::step{type=concept title="Telling a host how to start Opsdesk" file="09-stdio/mcp.json" line="1-8"}
Hosts read a JSON file listing the servers they may start. Claude Desktop, Claude Code, Cursor and, by now, VS Code share
this shape. (VS Code's older file `.vscode/mcp.json` says `servers` instead of `mcpServers`; its documentation calls that
format deprecated.)

```json
{
  "mcpServers": {
    "name-of-server": {
      "command": "the program to run",
      "args": ["its", "arguments"],
      "env": {"OPTIONAL_VARIABLE": "value"}
    }
  }
}
```

The host runs `command` with `args`, **from a folder of its own choosing**, usually not your project. Your folder still has
the colleague's first attempt, with a relative path. Let `host.sh` start it, from `/tmp` as a host might:

```bash run
cd /workspace/09-stdio && bash host.sh
```

```text
host: starting opsdesk: java -jar target/opsdesk-1.0.0.jar  (in /tmp)
host: no answer from opsdesk. The last lines of its stderr (all of it is in /tmp/host-opsdesk.stderr):
  Error: Unable to access jarfile target/opsdesk-1.0.0.jar
```

From `/tmp`, the path `target/opsdesk-1.0.0.jar` means `/tmp/target/opsdesk-1.0.0.jar`, and there is no such file. So every
path in the configuration must be **absolute**: the program's own, and those of the files it reads. Here is the entry of
another server, a made-up one for notes, that starts from any folder:

```json
{
  "mcpServers": {
    "notes": {
      "command": "java",
      "args": ["-jar", "/home/you/notes/notes-2.1.jar", "--notes.folder=/home/you/notes/pages"],
      "env": {"NOTES_LANGUAGE": "en"}
    }
  }
}
```

Its last argument sets a Spring property: anything in `application.properties` can also be given on the command line, as
`--name=value`, and the command line wins. Each argument is an item of its own in the list.

Opsdesk reads files too. `opsdesk.runbook-dir=runbooks` (chapter 8) means "the folder runbooks **here**", and seen from
`/tmp` that is nowhere.

Check yourself: the configuration works on your laptop with `/home/you/opsdesk/...` paths. A colleague copies it. Will it
work for them? (Only if their files are in the same places. Each person's config names paths on their own machine.)
:::

:::step{type=task task=host_config title="Your turn: mcp.json" file="09-stdio/mcp.json" line="1-8"}
Fix `mcp.json`, so that a host can start Opsdesk from any folder:

- **java finds the jar.** The build puts it into the folder `target` of this chapter's folder, `/workspace/09-stdio`.
- **Opsdesk starts with its stdio profile,** the one you finished in the first task.
- **`runbook_file` finds the runbooks,** wherever Opsdesk was started. They are in `/workspace/09-stdio/runbooks`.

The keys `mcpServers` and `opsdesk` and the `command` stay as they are. What is missing goes into `args`.

Rebuild the jar, so that it holds your profile, then let `host.sh` start Opsdesk from `/tmp` and call a tool:

```bash run
cd /workspace/09-stdio && mvn -q -o package -DskipTests && bash host.sh runbook_file '{"name":"payments-api-settlement.md"}'
```

The first line that `host.sh` prints is the command it read from your `mcp.json`. The rest, captured in this lab with the
finished code:

```text
host: opsdesk is opsdesk 1.0.0
host: tools: export_logs, incident_history, incident_timeline, acknowledge_incident, error_rate_chart, get_incident, incidents_between, rollback_deploy, search_incidents, service_status, runbook_file, summarise_incident
# payments-api: settlement batch stuck

Written by the payments team after INC-1990.

1. Check the bank's settlement API status page first. A 503 there is not ours to fix.
2. Never restart the batch while it is running: payouts could be sent twice.
3. If the bank is down for more than an hour, email the shops (template: payouts-late).
```

From the start of the program to the runbook took about 3 seconds. If you see `The runbook folder cannot be read` instead,
the server is fine and the folder is still a relative one.

Press **Check**. It builds your jar, starts Opsdesk exactly as `mcp.json` says from `/tmp`, and reads a runbook through it.
:::

:::step{type=try title="What the server does not get" file="09-stdio/host.sh" line="17-25"}
A server that a host starts lives in the **environment** that the host gives it, and that is not always your terminal's. The
official MCP libraries for TypeScript and Python pass on only a few variables: on Linux and macOS these are `HOME`, `LOGNAME`,
`PATH`, `SHELL`, `TERM` and `USER`. That is a protection. Your shell may hold ten keys, and a server from somebody else should
not see them. `host.sh` does the same.

Not every host is so careful. We started Opsdesk from Claude Code (2.1.357) and from Spring AI's own client (chapter 10), and
looked at the running process: both had handed over everything they had, keys included. So never count on a variable that
happens to arrive, and think twice before you let a host start a server you do not know.

Opsdesk needs two variables more. `OPENAI_BASE_URL` and `OPENAI_API_KEY` tell it where its own model is (chapter 8). Both are
set in your terminal. Ask for a summary through the host:

```bash run
cd /workspace/09-stdio && bash host.sh summarise_incident '{"id":"INC-2041"}' | tail -6
```

Captured in this lab with the finished code:

```text
The summary model is not reachable right now, so here are INC-2041's key events instead:
09:12 Opened by an alert: card payment timeouts above 2% on checkout.
09:18 Pager alert sent to the payments team on call.
09:47 Suspected cause: checkout v413 lowered the gateway connection pool from 200 to 50.
10:05 Rollback of checkout to v412 proposed; waiting for the change freeze owner.
13:00 Update for leadership: about 4% of card payments fail; no data lost; rollback pending approval.
```

The model runs, and your terminal could reach it. Opsdesk could not, because nobody told it the address. (Its second-best
answer from chapter 8 kept the tool useful.) What a server needs beyond those few variables stands in its entry, under `env`.
Then it works in every host.

**Do not write a key there.** The file is often shared, synced and checked into repositories. Two ways are better:

- **A reference.** Claude Code and VS Code replace `"OPENAI_API_KEY": "${OPENAI_API_KEY}"` with the value from the environment
  they run in. The file then holds only the name. Not every host does this, and `host.sh` does not.
- **A file that only you can read.** The entry holds the path, and the server reads the key from there.

Check yourself: you type `export OPSDESK_API_KEY=...` in a terminal and start a host from it. Does Opsdesk see the key? (The
host sees it. Whether it hands the key on depends on the host. Opsdesk gets it for certain only if its entry names it under
`env`.)
:::

:::step{type=try title="Opsdesk in the MCP Inspector" file="09-stdio/mcp.json" line="1-8"}
`host.sh`, `wire.sh` and `rpc.sh` exist only in this course. The tool that MCP developers open for the same job is the **MCP
Inspector**. It comes from the MCP project itself, and it can show any MCP server. It is written in JavaScript and runs on
Node.js. Version 2.20.0 is ready in this machine.

It has a window for people and a command line for scripts. Begin with the command line. It reads your `mcp.json`, starts the
server that you name, sends one request, and prints the answer. Ask for an incident that does not exist:

```bash run
cd /workspace/09-stdio
mcp-inspector --cli -q --config mcp.json --server opsdesk --method tools/call --tool-name get_incident --tool-arg id=INC-9999
echo "exit code: $?"
```

It takes about ten seconds, because the Inspector starts Opsdesk first. Captured in this lab with the finished code:

```text
{
  "content": [
    {
      "type": "text",
      "text": "No incident INC-9999. Incident ids look like INC-2041. The closest are: INC-2044, INC-2043, INC-2041."
    }
  ],
  "isError": true
}
{"error":{"code":"tool_is_error","message":"Tool 'get_incident' returned isError:true."}}
exit code: 5
```

This is your answer from chapter 3, seen by a tool that knows nothing about Opsdesk. The exit code makes it useful in a build:
5 means that the server said no, 14 that it never came up, 0 that all went well. See the 14 with the colleague's relative path,
from `/tmp`:

```bash run
sed 's#/workspace/09-stdio/target#target#' /workspace/09-stdio/mcp.json > /tmp/relative.json
cd /tmp && mcp-inspector --cli -q --config relative.json --server opsdesk --method tools/list; echo "exit code: $?"
```

```text
{"error":{"code":"server_exited","message":"Connection closed"}}
exit code: 14
```

Prompts work the same way. This is the first message of your prompt from chapter 5:

```bash run
cd /workspace/09-stdio
mcp-inspector --cli -q --config mcp.json --server opsdesk --method prompts/get --prompt-name write_postmortem --prompt-args incident_id=INC-2041 | jq -r '.messages[0].content.text'
```

```text
Draft a blameless postmortem for INC-2041, written for engineers.

Facts from Opsdesk: Card payments time out for some shops. Service: checkout. Severity: SEV2. Status: open. Team: payments. Opened: 2026-12-03T09:12.

Write these sections: summary, impact, timeline, root cause, actions. Do not guess facts that are not given; mark them TO CONFIRM.
```

The window needs a browser on the same computer, so it is part of the next step, for your own computer. A server on HTTP needs no
settings file: `--server-url http://localhost:8080/mcp --transport http`.
:::

:::step{type=try title="At home: a real assistant uses Opsdesk" file="09-stdio/mcp.json" line="1-8"}
The colleague from the story wanted Opsdesk in a desktop assistant. This step is for **your own computer**. It is optional: Check
does not ask for it. You need a JDK 25 and Maven, and one of the assistants below.

**1. Take the project with you.** Pack it without `target`, the big folder that Maven builds again:

```bash run
cd /workspace && tar -czf opsdesk.tgz --exclude=target 09-stdio && ls -lh opsdesk.tgz
```

It has about 25 KB. In VS Code (the switch **IDE | Lite** beside the terminal's tabs), right-click `opsdesk.tgz` in the list of
files and choose **Download...**. On your computer, unpack and build it:

```bash
tar -xzf opsdesk.tgz
cd 09-stdio
mvn package -DskipTests
```

Then change both paths in `mcp.json` to this folder on your computer. (`pwd` prints it. On Windows, write each `\` twice,
because this is JSON.)

With Node.js on your computer you can open the Inspector's window now: `npx @modelcontextprotocol/inspector --config mcp.json`.
It prints an address with a secret token and opens it. Connect to `opsdesk`, and look at three tabs. **Tools** turns every input
schema into a form: now you see your names, descriptions and labels as a host sees them. **Protocol** shows each JSON-RPC
message, as `rpc.sh` does. **Console** shows what the server writes on stderr.

**2. Give it to an assistant.**

| Host | Where the entry `opsdesk` goes | Then |
|---|---|---|
| **Claude Desktop** | Settings, **Developer**, **Edit Config**: this opens `claude_desktop_config.json`. Put the entry under `mcpServers`. | Quit Claude Desktop completely and start it again. Click the plus sign in the input box, then **Connectors**, **Manage connectors**. |
| **Claude Code** | `.mcp.json`, in the folder where you start `claude`: `cp mcp.json .mcp.json` | It asks for your approval first. `claude mcp list` shows the state of each server. |
| **VS Code** with Copilot | the same `.mcp.json`, at the top of the open folder. Add `"type": "stdio"` and `"tools": ["*"]` to the entry. | Run **Chat: Open Customizations** from the command palette and select **MCP Servers**. |

Claude Code can also write its own entry. We tried that with version 2.1.357 and the finished Opsdesk:

```bash
claude mcp add --transport stdio opsdesk -- java -jar /workspace/09-stdio/target/opsdesk-1.0.0.jar --spring.profiles.active=stdio --opsdesk.runbook-dir=/workspace/09-stdio/runbooks
claude mcp list
```

```text
Checking MCP server health…

opsdesk: java -jar /workspace/09-stdio/target/opsdesk-1.0.0.jar --spring.profiles.active=stdio --opsdesk.runbook-dir=/workspace/09-stdio/runbooks - ✔ Connected
```

With the relative path from the colleague's first attempt, it could not connect: `claude mcp get opsdesk` then showed
`Status: ✘ Failed to connect` and `Issue: CONNECTION_CLOSED: Connection closed`.

Now ask the assistant something that only Opsdesk knows: "Use Opsdesk: which incidents are open for checkout, and what does
the runbook say?" Then look at more than the answer:

- **Was a tool called?** Open the tool call in the conversation, and compare its result with the answer. A good answer without
  a tool call proves nothing.
- **Were you asked first?** A careful host asks before it runs a tool that changes something. Your labels from chapter 4 are
  what it reads to decide.
- **Ask for a rollback of search.** Claude Code and VS Code can show a server's questions, so your form from chapter 7 can
  appear there. A host that cannot gets your sentence instead, and asks in the chat. (Not checkout: it is in the change freeze,
  and its approval page needs a web server. Opsdesk over stdio has none.)

If `opsdesk` does not appear, look into the host's log first. Claude Desktop writes what a server says on stderr into
`mcp-server-opsdesk.log` (macOS: `~/Library/Logs/Claude`, Windows: `%APPDATA%\Claude\logs`, Linux: `~/.config/Claude/logs`).
Two causes are common: a path that is not absolute, and a `java` that the host does not find or that is older than 25. Then
write the full path of the program into `command`.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A stdio server prints "Opsdesk ready" with `System.out.println` after start-up. What does the host see?
:::
- [ ] A friendly message, which it writes to its own log for the user
- [ ] Nothing: hosts ignore stdout until they have sent the first request
- [x] A line that is not JSON-RPC, so it may give up on the server
:::explain
On stdio, stdout is the protocol. A line that does not parse as a JSON-RPC message is an error; what a host does next
varies, and `host.sh` gives up, as some real hosts do. Write such messages to stderr or a log file.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does stdio need no sign-in, while Opsdesk over HTTP will (chapter 13)?
:::
- [ ] The operating system encrypts stdin and stdout
- [x] Only someone who can start the process can talk to it
- [ ] A host asks its user for a password before it starts a server
:::explain
A stdio server runs as the user, on their machine, started by their host: the operating system already decided who may
run it. An HTTP server can be reached by anyone on the network, so it must check who is calling.
:::
:::

:::step{type=deep-dive title="Go deeper: stdio in practice"}
- **Start-up time matters.** A host starts stdio servers when it starts, sometimes all of them. Opsdesk's jar starts in
  about 2 seconds here; Spring Boot's AOT processing (work done at build time instead of at every start) or a GraalVM
  native image (a program that needs no Java at run time) can make it much faster.
- **One user, one process.** Each host starts its own copy, so state is per user. Opsdesk's in-memory stores mean each
  engineer's laptop has its own incidents: fine for a demo, wrong for a team. Real stdio servers usually call a shared
  API behind the scenes.
- **Logs to stderr instead of a file.** Logback, the library that writes Spring Boot's log lines, can send console output
  to `System.err` (`<target>System.err</target>` in a `logback-spring.xml`); some hosts show a server's stderr in their
  logs panel.
- **An empty pattern is not the way.** A common piece of advice is `logging.pattern.console=` with nothing after it. We
  tried it in this lab: stdout stays clean, but Logback prints
  `ERROR in ch.qos.logback.classic.PatternLayout("") - Empty or null pattern.` on stderr at every start. The threshold
  setting gives the same clean stdout without the complaint.
- **Distribution.** Hosts often start servers with `npx`, `uvx` or `docker run -i`. For a Java server, a container image
  avoids "which Java is installed?".
- **The 2026 protocol over stdio** keeps the transport and its rules. Without HTTP there is no session header to drop;
  chapter 12 covers what changes in the messages themselves.
- **Spec and docs:** MCP specification, "Transports: stdio"; Spring AI reference, "MCP Server Boot Starter" (stdio).
:::

:::step{type=recap}
You can now:

- explain the stdio transport: a child process, stdin and stdout for JSON-RPC, stderr for people;
- run a Spring AI server over stdio with a profile, keeping stdout clean: no web server, no banner, no console logs;
- explain why `logging.threshold.console=OFF` beats an empty console pattern;
- write a host's `mcpServers` entry with absolute paths and no secrets;
- say which variables a server can count on, and where the others belong;
- test a stdio server the way a host starts it, look at it with the MCP Inspector, and, at home, give it to a real assistant.

Next, chapter 10: the other side. A Spring AI assistant that connects to Opsdesk as an MCP client.
:::
