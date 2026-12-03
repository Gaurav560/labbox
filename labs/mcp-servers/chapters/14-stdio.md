:::step{type=story title="Opsdesk on a laptop"}
Not every engineer reaches Opsdesk over the network. Some work on a train, some in a customer's office with no VPN, and
the security team wants to try Opsdesk inside their own desktop assistant before it goes on a server. For them, Opsdesk
should run **on the engineer's laptop**, started by the assistant itself.

That is MCP's other transport, **stdio**. The host (a desktop assistant, an IDE, a command-line agent) starts the server
as a child process and talks to it through the process's **standard input and output**: one JSON-RPC message per line
in, one per line out. No port, no network, no sign-in. The host learns how to start each server from a small JSON file.

A colleague tried it and gave up. Captured in this lab, their configuration started by `host.sh`, a small script in your
folder that does what a host does:

```text
host: starting opsdesk: java -jar /workspace/14-stdio/target/opsdesk-1.0.0.jar --spring.profiles.active=stdio  (in /tmp)
host: stdout is not JSON-RPC, giving up on opsdesk. The line was:
  2026-12-03T20:28:10.970Z  INFO 868 --- [opsdesk] [           main] com.opsdesk.OpsdeskApplication           : Starting OpsdeskApplication v1.0.0 using Java 21.0.13.1 with PID 868 (/workspace/14-stdio/target/opsdesk-1.0.0.jar started by learner in /tmp)
```

The very first line Opsdesk wrote was a log line, on the channel that only protocol messages may use.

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

:::step{type=concept title="The stdio transport" file="14-stdio/src/main/resources/application-stdio.properties" line="1-4"}
The specification's rules for stdio (the same in 2025-11-25 and 2026-07-28):

| Channel | Carries |
|---|---|
| stdin | messages from the client, one JSON-RPC message per line |
| stdout | messages from the server, one per line, and **nothing else** |
| stderr | anything the server wants to say to people: logs, warnings; the client may show it or ignore it |

The client starts the server and ends it by closing stdin (then, if needed, stopping the process). There is no session id
and no sign-in: whoever can start the process can use it. That is why stdio suits servers on the user's own machine.

Spring AI serves stdio with `spring.ai.mcp.server.stdio=true`. Opsdesk keeps its HTTP setup as the default and gets a
**profile**, `application-stdio.properties`, used when started with `--spring.profiles.active=stdio`. Three things in a
Spring Boot app write to stdout by default:

| Writes to stdout | Turn it off with |
|---|---|
| the banner | `spring.main.banner-mode=off` (Opsdesk already has it) |
| console logging (every log line, from the first) | `logging.threshold.console=OFF`, plus `logging.file.name` so logs still go somewhere |
| `System.out.println` in your code | removing it (chapter 11 already did) |

And one more thing a stdio server must not do: start a web server. With the WebMVC starter on the classpath, Spring
Boot starts Tomcat on port 8080 unless told `spring.main.web-application-type=none`.

We tried the common advice `logging.pattern.console=` (an empty pattern) in this lab: stdout stays clean, but Logback
prints `ERROR in ch.qos.logback.classic.PatternLayout("") - Empty or null pattern.` on stderr at every start.
`logging.threshold.console=OFF` gives the same clean stdout without the complaint.

Check yourself: Opsdesk's `export_logs` logs one INFO line per export (chapter 11). Over stdio, where must that line go?
(Not stdout. To the log file, or stderr.)
:::

:::step{type=task task=clean_stdout title="Your turn: a clean stdout" file="14-stdio/src/main/resources/application-stdio.properties" line="1-4"}
Complete `application-stdio.properties`:

1. `spring.main.web-application-type=none`
2. `spring.main.banner-mode=off` (already in the main file; say it here too, so the profile stands on its own)
3. `logging.threshold.console=OFF` and `logging.file.name=/tmp/opsdesk-stdio.log`

Build the jar and start it the way a host would. `mcp.json` is fixed in the next task, so for now try it by hand:

```bash run
cd /workspace/14-stdio && mvn -q -o package -DskipTests && printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"me","version":"1"}}}' | timeout 20 java -jar target/opsdesk-1.0.0.jar --spring.profiles.active=stdio | head -c 300
```

The first and only line should be Opsdesk's answer to `initialize`, JSON from the first character. Then read the log
file: `tail -2 /tmp/opsdesk-stdio.log`. Captured in this lab with the finished code, its last two lines:

```text
2026-12-03T20:28:21.111Z  INFO 1034 --- [opsdesk] [pool-4-thread-1] i.m.server.McpAsyncServer                : Client initialize request - Protocol: 2025-11-25, Capabilities: ClientCapabilities[experi...
2026-12-03T20:28:21.195Z  INFO 1034 --- [opsdesk] [main] com.opsdesk.OpsdeskApplication           : Started OpsdeskApplication in 1.414 seconds (process running for 1.663)
```

(The first line cut, marked `...`.) Every log line is still written, just not on stdout. Press **Check**. It starts
Opsdesk with the stdio profile, says hello, calls `export_logs` (which logs), reads every line on stdout, and knocks on
port 8080.
:::

:::step{type=concept title="Telling a host how to start Opsdesk" file="14-stdio/mcp.json" line="1-8"}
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

The host runs `command` with `args`, **from a folder of its own choosing**, usually not your project. Captured in this
lab, the colleague's relative path, started from `/tmp` as a host would:

```text
$ cd /tmp && java -jar target/opsdesk-1.0.0.jar; echo exit $?
Error: Unable to access jarfile target/opsdesk-1.0.0.jar
exit 1
```

So every path in the configuration must be **absolute**: the jar, and anything Opsdesk reads relative to its working
folder. Opsdesk has one: `opsdesk.runbook-dir=runbooks` (chapter 13) means "the runbooks folder **here**", and from
`/tmp` that is nowhere. Any Spring property can be set on the command line: `--opsdesk.runbook-dir=/absolute/path`.

**Secrets do not belong in this file.** It is often shared, synced and checked into repositories. Pass keys through the
environment the host already has, or a key file only the user can read.

Check yourself: the configuration works on your laptop with `/home/you/opsdesk/...` paths. A colleague copies it. Will it
work for them? (Only if their files are in the same places. Each person's config names paths on their own machine.)
:::

:::step{type=task task=host_config title="Your turn: mcp.json" file="14-stdio/mcp.json" line="1-8"}
Fix `mcp.json`:

1. The jar's absolute path: `/workspace/14-stdio/target/opsdesk-1.0.0.jar`.
2. The profile: `--spring.profiles.active=stdio`.
3. The runbook folder, absolute: `--opsdesk.runbook-dir=/workspace/14-stdio/runbooks`.

Rebuild if you changed code, then let `host.sh` start Opsdesk from `/tmp` and call a tool:

```bash run
cd /workspace/14-stdio && mvn -q -o package -DskipTests && bash host.sh runbook_file '{"name":"payments-api-settlement.md"}'
```

Captured in this lab with the finished code:

```text
host: starting opsdesk: java -jar /workspace/14-stdio/target/opsdesk-1.0.0.jar --spring.profiles.active=stdio --opsdesk.runbook-dir=/workspace/14-stdio/runbooks  (in /tmp)
host: opsdesk is opsdesk 1.0.0
host: tools: export_logs, incident_history, incident_timeline, acknowledge_incident, error_rate_chart, get_incident, incidents_between, rollback_deploy, search_incidents, service_status, runbook_file, summarise_incident
# payments-api: settlement batch stuck

Written by the payments team after INC-1990.
...
```

(The runbook's last lines cut, marked `...`.) Start to answer took 1.7 seconds. Press **Check**. It builds your jar,
starts Opsdesk exactly as `mcp.json` says from `/tmp`, and reads a runbook through it.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A stdio server prints "Opsdesk ready" with `System.out.println` after start-up. What does the host see?
:::
- [ ] A friendly message in its log
- [x] A line on stdout that is not JSON-RPC; many hosts stop talking to the server
- [ ] Nothing: hosts ignore stdout until the first request
:::explain
On stdio, stdout is the protocol. A line that does not parse as a JSON-RPC message is an error; what a host does next
varies, and `host.sh` gives up, as some real hosts do. Write such messages to stderr or a log file.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does stdio need no sign-in, while Opsdesk over HTTP will (chapters 22 to 24)?
:::
- [ ] stdio messages are encrypted
- [x] Only someone who can start the process on that machine can talk to it
- [ ] The specification forbids sign-in on stdio
:::explain
A stdio server runs as the user, on their machine, started by their host: the operating system already decided who may
run it. An HTTP server can be reached by anyone on the network, so it must check who is calling.
:::
:::

:::step{type=deep-dive title="Go deeper: stdio in practice"}
- **Start-up time matters.** A host starts stdio servers when it starts, sometimes all of them. Opsdesk's jar starts in
  about 1.5 seconds here; Spring Boot's AOT processing or a GraalVM native image can make it much faster.
- **One user, one process.** Each host starts its own copy, so state is per user. Opsdesk's in-memory stores mean each
  engineer's laptop has its own incidents: fine for a demo, wrong for a team. Real stdio servers usually call a shared
  API behind the scenes.
- **Logs to stderr instead of a file.** Logback can send console output to `System.err`
  (`<target>System.err</target>` in a `logback-spring.xml`); some hosts show a server's stderr in their logs panel.
- **Distribution.** Hosts often start servers with `npx`, `uvx` or `docker run -i`. For a Java server, a container image
  (chapter 28) avoids "which Java is installed?".
- **The 2026 protocol over stdio** keeps the transport and its rules. Without HTTP there is no session header to drop;
  chapter 17 covers what changes in the messages themselves.
- **Spec and docs:** MCP specification, "Transports: stdio"; Spring AI reference, "MCP Server Boot Starter" (stdio).
:::

:::step{type=recap}
You can now:

- explain the stdio transport: a child process, stdin and stdout for JSON-RPC, stderr for people;
- run a Spring AI server over stdio with a profile, keeping stdout clean: no web server, no banner, no console logs;
- explain why `logging.threshold.console=OFF` beats an empty console pattern;
- write a host's `mcpServers` entry with absolute paths and no secrets;
- test a stdio server the way a host starts it.

Next, chapter 15: the other side. A Spring AI assistant that connects to Opsdesk as an MCP client.
:::
