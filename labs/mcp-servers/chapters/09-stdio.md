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
line, from the first), and each `System.out.println` in your own code (chapter 7 already removed Opsdesk's). And a stdio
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

Press **Check**. It starts Opsdesk with the stdio profile, says hello, calls `export_logs` (which writes a log line), reads
every line on stdout, looks for that log line in the file, and knocks on port 8080.
:::

:::step{type=concept title="Telling a host how to start Opsdesk" file="09-stdio/mcp.json" line="1-8"}
Hosts read a JSON file listing the servers they may start. The shape most hosts share (Claude Desktop, Claude Code's
`.mcp.json`, Cursor and others; VS Code uses `servers` instead of `mcpServers`):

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

**Secrets do not belong in this file.** It is often shared, synced and checked into repositories. Pass keys through the
environment the host already has, or a key file only the user can read.

Check yourself: the configuration works on your laptop with `/home/you/opsdesk/...` paths. A colleague copies it. Will it
work for them? (Only if their files are in the same places. Each person's config names paths on their own machine.)
:::

:::step{type=task task=host_config title="Your turn: mcp.json" file="09-stdio/mcp.json" line="1-8"}
Fix `mcp.json`, so that a host can start Opsdesk from any folder:

- **java finds the jar.** The build puts it into the folder `target` of this chapter's folder, `/workspace/09-stdio`.
- **Opsdesk starts with its stdio profile,** the one you finished in the first task.
- **`runbook_file` finds the runbooks,** wherever Opsdesk was started. They are in `/workspace/09-stdio/runbooks`.

The keys `mcpServers` and `opsdesk` and the `command` stay as they are; everything you need goes into `args`. No secrets.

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
- test a stdio server the way a host starts it.

Next, chapter 10: the other side. A Spring AI assistant that connects to Opsdesk as an MCP client.
:::
