:::step{type=story title="Out of the lab"}
Opsdesk can do a lot now, and other teams at Kaveri Cloud want it in their assistants too. All of them ask the same questions. Where does it run?
Can we start our own? What does it need? Which version is the newest?

The platform team does not want to answer them one by one. It wants a **container image** with a version, and an entry in the company's
**registry**, where every assistant can look it up. And it wants to run Opsdesk at a public address, in two copies, so that hardly anybody
notices when one of them dies.

A release usually changes something too, and this time it is a name. `incident_timeline` and `incident_notes` say what you get. `get_incident` says
only that you get something, and `incident_details` would be better. Changing the name takes a minute. Changing it without breaking every assistant,
saved prompt and golden set that says `get_incident` is the real work.

:::mission
Describe Opsdesk for a registry in `server.json`, so that a host can start it or reach it, with an image that proves whose it is. Then give
`get_incident` its better name, keep the old one working, and release it all as 1.1.0. At the end, run this release as a platform does, and
kill a copy while calls go on.
:::
:::

:::step{type=history title="One box for every port"}
Until the 1950s, most cargo travelled as loose sacks, crates and barrels, and was loaded piece by piece. On 26 April 1956, Malcom McLean's
converted tanker *Ideal X* left Newark for Houston with 58 boxes on a deck built to hold them. A crane set them down in Houston, trucks
drove them away, and nobody had to touch what was inside.

:::photo{src="/lesson-images/mcp-servers/ideal-x-1956.webp" alt="An ink drawing of a long tanker ship with rows of rectangular containers on raised frames along its deck" credit="Karsten Kunibert" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Ideal_X.jpg"}
A drawing of the Ideal X, a tanker from the Second World War that was rebuilt to carry containers.
:::

The box alone was not enough. McLean's were 35 feet long, and other companies built theirs in other sizes. Only when everybody agreed on the
sizes, in an international standard first published in 1968, could any port lift any box.

Software went the same way. A container image is one box with Opsdesk, its Java and its settings, and it runs on every platform that knows the
standard of the **Open Container Initiative** (OCI). The entry in a registry is the paper on the outside: what is in the box, and what it needs.
:::

:::step{type=concept title="A catalogue of servers" file="11-ship-it/server.json" line="1-5"}
The **MCP Registry** (registry.modelcontextprotocol.io) is the official catalogue of public MCP servers. It holds no programs, only facts about
them: for each release one file, `server.json`. The file says what the server is, and where to get it: in a package registry (npm, PyPI or
one for container images), or at an address where it runs already.

This is the way from a release to the first answer. The **pipeline** is a list of steps that a computer runs by itself when the code changes. At the
end of this chapter you see one say no.

:::trace{title="From a release to the first answer"}
| step | who | what happens |
|---|---|---|
| 1 | the pipeline | builds the image, and pushes it to the image registry `ghcr.io` |
| 2 | the pipeline | sends `server.json` to the MCP registry |
| 3 | the MCP registry | looks at the image: does it belong to the server in the entry? Only then does it list the release |
| 4 | an assistant | finds Opsdesk in the MCP registry |
| 5 | the assistant | asks its user for what the entry says is needed, for example a key |
| 6 | the assistant | starts the image, and writes a request to its standard input |
| 7 | Opsdesk | answers on its standard output |
:::

The official registry **does not take private servers** such as Opsdesk, which only Kaveri Cloud can reach. For them, its documentation says, run a
registry of your own. (The official one's code is not made for that. But its API is published, so look for a registry product that offers the
same API. It takes the same `server.json`. And the official registry is still a preview: things may change.)

**Versions.** Every publication needs a new version, and a published one cannot be changed any more: whoever installs 1.1.0 today must get the
same thing as somebody who installed it yesterday. Opsdesk says its version in four places: the pom, `spring.ai.mcp.server.version` (that is what
`server/discover` tells clients), `server.json`, and the tag of the image. One release, one number.
:::

:::step{type=example title="Worked example: an entry for tide tables"}
This is the entry of another server, an invented one. It knows the tide tables of India's ports. Only to read; it is not in your project:

```json
{
  "$schema": "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json",
  "name": "com.example/tide-tables",
  "title": "Tide tables",
  "description": "High and low water at India's ports, for today and the next 30 days.",
  "version": "3.2.0",
  "packages": [
    {
      "registryType": "npm",
      "identifier": "@example/tide-tables",
      "version": "3.2.0",
      "transport": {
        "type": "stdio"
      },
      "environmentVariables": [
        {
          "name": "TIDE_API_KEY",
          "description": "Your key for the tide service",
          "isRequired": true,
          "isSecret": true
        }
      ]
    }
  ],
  "remotes": [
    {
      "type": "streamable-http",
      "url": "https://mcp.example.com/tides"
    }
  ]
}
```

1. `$schema` says which format this file follows. Editors use it to find mistakes.
2. `name` begins with a domain that the company owns, **backwards**: `example.com` becomes `com.example`. Then come a slash and the server's own
   name. Whoever publishes must prove that the domain is theirs. (Without a domain you use your GitHub account, as in
   `io.github.your-name/tide-tables`.)
3. `description` is what people see when they search. It has at most 100 characters.
4. `packages` is for everybody who wants to run the server themselves. It is a **list**, also when there is only one package. This one lies in
   npm (`registryType`), under this name (`identifier`), in this `version`.
5. `transport` is an object of its own with a `type`: after the start, the host talks to this server over `stdio`.
6. `environmentVariables` is a list too: what must be set before the server starts. The entry holds only the **name** of the key, never the key
   itself, because everybody can read an entry. `isRequired` and `isSecret` tell a host to ask its user for it, and not to show it.
7. `remotes` is for everybody who wants to use the one that runs already: again a list, with a `type` and a `url`.

If the package is a **container image**, four things are different:

| | an npm package | a container image |
|---|---|---|
| `registryType` | `npm` | `oci` |
| `identifier` | the package's name | the image's whole address, with the version as its **tag**: `ghcr.io/example/tide-tables:3.2.0` |
| `version` inside the package | the package's version | left out. The tag says it, and the registry refuses an entry with both |
| the proof whose it is | `mcpName` in `package.json` | the label `io.modelcontextprotocol.server.name` on the image |

A **label** is a note on an image: a name with a value, written in the Dockerfile, such as `LABEL org.opencontainers.image.title="Tide tables"`. The
registry reads the label with that long name, and it must be exactly the entry's `name`. So nobody else can list your image as a server of
theirs.
:::

:::step{type=concept title="What is in the image" file="11-ship-it/Dockerfile" line="4-12"}
Your lab machine has no Docker, so you cannot build the image here. Kaveri Cloud's pipeline does it. (We did it once too, with the finished code.)

| Line | Why it is there |
|---|---|
| `FROM eclipse-temurin:25-jre` | a Linux with Java 25, the version the pom builds for. `jre` means: enough to run Java, without the compiler |
| `COPY target/opsdesk-*.jar opsdesk.jar` | Opsdesk in one file, with all its libraries |
| `COPY runbooks runbooks` | the tool `runbook_file` reads this folder. Without this line it answers: "The runbook folder cannot be read." |
| `USER 10001` | an ordinary user, not root. Whoever finds a hole in Opsdesk then does not own the whole container |
| `ENTRYPOINT [...]` | the command that runs when the container starts. Its last part switches on the profile `stdio` |

That profile is the file `application-stdio.properties`. With it, Opsdesk opens **no port**. A host starts the container and talks to it over
standard input and output, one JSON message on each line. That has three consequences:

- **Nothing else may go to standard output.** A line of log between the messages would be no JSON. So the profile sends the log to a file.
- **There is no token,** because the sign-in of chapter 6 belongs to HTTP. So nobody is in a team, and every tool that asks for a team says no.
- **It needs one secret,** the key from `OPSDESK_STATE_SECRET` that seals the forms (chapter 3). The key is not in the image, so the entry has to
  say that a host must ask for it.

Check yourself: why not write the key into the Dockerfile? (Everybody with the image could read it, and every Opsdesk in the world would use the
same one.)
:::

:::step{type=task task=server_json title="Your turn: an entry for Opsdesk" file="11-ship-it/server.json" line="1-5"}
Complete `server.json`, so that an assistant that has never heard of Opsdesk can start it, or reach the one that runs:

| What it should say | Facts about Opsdesk |
|---|---|
| which format | the same as the entry for the tide tables |
| the name | the server is called `opsdesk`, and Kaveri Cloud owns the domain `kaveri.cloud` |
| what it does | in your own words, at most 100 characters |
| how to run your own | the image `ghcr.io/kaveri-cloud/opsdesk`. It talks over standard input and output |
| what a host must ask for | `OPSDESK_STATE_SECRET`. The image does not start without it, and nobody may see it |
| where it runs already | `https://opsdesk.kaveri.cloud/mcp`, with the transport Streamable HTTP |

Two more things belong to it, outside this file:

- the image must show that it is Kaveri Cloud's (`Dockerfile`, at the TODO);
- the four places with a version must agree. The next task makes this release 1.1.0. You may write that already, or leave everything at 1.0.0
  for now.

Press **Check**. It reads the entry field by field, then the Dockerfile, the pom and `application.properties`.
:::

:::step{type=try title="Try it: be the host"}
You cannot start the image here, but you can start what is in it, the jar. `stdio.sh` does what a host does. It starts the jar with the command
from the Dockerfile, writes one request to its standard input, prints what comes back, and hangs up. Opsdesk ends then. Build the jar and ask it
something, without any server running, any port, or any token:

```bash run
cd /workspace/11-ship-it && mvn -q -o package -DskipTests
bash stdio.sh tools/call '{"name":"search_incidents","arguments":{"service":"CHECKOUT"}}' | jq -r '.result.content[0].text'
```

```text
INC-2041 SEV2 open: Card payments time out for some shops (team payments, since 2026-12-03T09:12)
INC-2043 SEV3 acknowledged: Coupon codes rejected on the mobile app (team growth, since 2026-12-03T10:40)
```

(Java starts anew for each question here. A real host starts Opsdesk once and keeps the connection.)

Now a host whose entry forgot the secret, and then a tool that wants to know who you are:

```bash run
cd /workspace/11-ship-it
env -u OPSDESK_STATE_SECRET bash stdio.sh server/discover
bash stdio.sh tools/call '{"name":"acknowledge_incident","arguments":{"id":"INC-2041"}}' | jq -r '.result.content[0].text'
```

```text
Opsdesk ended with exit code 1 and answered nothing. From its log, /tmp/opsdesk-stdio.log:
Caused by: java.lang.IllegalArgumentException: spring.ai.mcp.server.modern.request-state-secret must be at least 32 bytes; it is 23
INC-2041 belongs to the payments team; only its engineers may acknowledge it.
```

A host only sees that the program ended. The reason stands in a log file inside the container, where nobody looks, and it is hard to read: why 23?
Because `${OPSDESK_STATE_SECRET}` in `application.properties` has 23 characters. There is no such variable, so Spring took the text itself as the
key. That is what `environmentVariables` in your entry saves people from.

The second answer is the safe one: nobody has signed in, so nobody is in the payments team.
:::

:::step{type=concept title="Renaming without breaking" file="11-ship-it/src/main/java/com/opsdesk/IncidentTools.java" line="57-69"}
The names of your tools are a promise, like the addresses of a web API. They stand in places that you cannot see: in tool lists that assistants
keep for a while, in saved prompts, in other teams' golden sets, in code. If `get_incident` is gone tomorrow, all of them get an error.

So a name changes in three moves, with time between them: **add** the new one, **deprecate** the old one, **remove** it later. Deprecated means:
it still works, but do not use it for anything new. MCP treats its own features this way. The version of July 2026 marked sampling, roots and
logging as deprecated, and none of them can go before July 2027.

| Release | What changes | Which kind of release |
|---|---|---|
| 1.1.0 | `incident_details` is new. `get_incident` stays, and is marked as deprecated | **minor** (the second number): something was added, nothing breaks |
| later 1.x | nothing. Tell people, and count who still calls the old name (chapter 10) | |
| 2.0.0 | `get_incident` is gone | **major** (the first number): something breaks for whoever did not listen |

Two rules for the time in between:

- **Whoever calls the old name notices nothing:** the same argument, the same answer with its links and errors, the same hints (`readOnlyHint` and
  the others).
- **Whoever reads the old name learns three things:** that it is old, what to use instead, and until when it works. MCP has no field for this on a
  tool. So it stands at the very beginning of the description, where a person and a model both read it.
:::

:::step{type=example title="Worked example: tides becomes tide_table"}
The server with the tide tables once had a tool called `tides`. This is how its team renamed it. Only to read; it is not in your project:

```java
@McpTool(name = "tide_table", title = "Tide table",
        annotations = @McpTool.McpAnnotations(readOnlyHint = true, destructiveHint = false, openWorldHint = false),
        description = "The times and heights of high and low water at one port, for one day.")
public CallToolResult tideTable(@McpToolParam(description = "The port, like KOCHI") Port port) {
    return tables.forToday(port).map(Results::ok).orElseGet(() -> Results.error("No table for " + port + " today."));
}

/** The old name, for everybody who still uses it. It goes in 4.0.0. */
@McpTool(name = "tides", title = "Tide table (old name)",
        annotations = @McpTool.McpAnnotations(readOnlyHint = true, destructiveHint = false, openWorldHint = false),
        description = "Deprecated: call tide_table, it does the same. The name tides works until 4.0.0.")
public CallToolResult tides(@McpToolParam(description = "The port, like KOCHI") Port port) {
    return tideTable(port);
}
```

1. The method with the code gets the new name. Its description is the one that the old tool had.
2. The old name is a small method of its own. It calls the new one and returns the whole answer, whatever it is. With a second copy of the code,
   somebody would repair one of them and forget the other.
3. Both have the same annotations. If you leave them out, `@McpTool` announces a tool that may change and even destroy things. A host that goes
   by the hints then asks a person before every call. Suddenly everybody who uses the old name would have to click.
4. The old description says all three things in two short sentences.
:::

:::step{type=task task=deprecated_alias title="Your turn: rename, and keep the old name" file="11-ship-it/src/main/java/com/opsdesk/IncidentTools.java" line="57-69"}
From release 1.1.0 on, the tool `get_incident` is called `incident_details`:

- `incident_details` does everything that `get_incident` did, and has the description that it had;
- `get_incident` works on until 2.0.0, and nobody who calls it notices a difference;
- whoever reads its description learns in the first sentence that it is old, and then what to use instead and until when it works. Its title is
  up to you;
- this release is 1.1.0, in all four places.

Press **Check**. It lists the tools, asks both names for an open incident, a resolved one and one that does not exist, compares the answers and the
hints, and asks Opsdesk for its version.
:::

:::step{type=try title="Try it: two names, one answer"}
Stop the programs of chapter 10 (**Ctrl+C** in both terminals) and start this chapter's. First the sign-in service:

```bash run
cd /workspace/11-ship-it/signin && mvn -q -o spring-boot:run
```

Then Opsdesk, in the second terminal:

```bash run
rm -rf /tmp/opsdesk-shared && cd /workspace/11-ship-it && mvn -q -o spring-boot:run
```

In the third, look at the two tools. Then be an old client that still calls `get_incident`, ask Opsdesk for its version, and call a name that does
not exist. The last command shows the numbers from chapter 10:

```bash run
cd /workspace/11-ship-it && export OPSDESK_TOKEN=$(bash token.sh)
bash modern.sh tools/list | jq -c '.result.tools[] | select(.name == "get_incident" or .name == "incident_details") | {name, description}'
bash modern.sh tools/call '{"name":"get_incident","arguments":{"id":"INC-2036"}}' get_incident | jq -r '.result.content[0].text'
bash modern.sh server/discover | jq -c '.result._meta'
bash modern.sh tools/call '{"name":"incident_info","arguments":{"id":"INC-2036"}}' incident_info | jq -c '.error'
bash numbers.sh
```

```text
{"name":"get_incident","description":"Deprecated: use incident_details, which does the same. get_incident will be removed in Opsdesk 2.0.0."}
{"name":"incident_details","description":"Service, severity, status, title and team of one open or resolved incident, by its id (like INC-2041)."}
INC-2036 (storefront, SEV2, resolved)
Shop pages slow in the evening rush
Team: platform. Opened: 2026-12-02T19:48.
{"io.modelcontextprotocol/serverInfo":{"name":"opsdesk","version":"1.1.0"}}
HTTP/1.1 400 
{"code":-32602,"message":"Unknown tool: incident_info"}
tool                    calls  failed     average     slowest
get_incident                1       0       24 ms       24 ms
```

The old client got its answer. The error about `incident_info` is what it would have got if you had only changed the name. And as long as
`get_incident` stands in the table at the end, somebody still uses the old name.

One user of the old name sits in your own project: the golden set of chapter 8. In `src/main/resources/evals/golden.yaml`, two questions still
expect `get_incident`, so they would count the new name as a mistake. Write `incident_details` there. Then ask the model one of them five times:

```bash run
cd /workspace/11-ship-it && bash eval.sh INC-2036 5
```

```text
5 of 5 Which team had INC-2036, and is it closed?
     expected incident_details{id=INC-2036}, got 5x incident_details{id=INC-2036}
5 of 5 right (100%). The tool list: 19 tools, 1542 prompt tokens with every question. This run: 8369 tokens.
```

Both tools were in the list, and both would have given the right answer. The model took the new one every time.
:::

:::step{type=try title="Try it: a public address" file="11-ship-it/Platform.java" line="6-13"}
Your entry promises `https://opsdesk.kaveri.cloud/mcp`, and Opsdesk still runs at `localhost:8080`. What stands between the two is a **platform**, such as
Kubernetes or the container service of a cloud. Your lab machine has none, so `Platform.java` plays one. For each thing that it does, Opsdesk
needs something:

| What the platform does | What Opsdesk needs |
|---|---|
| Its door is `https://opsdesk.kaveri.cloud`. HTTPS ends there: a copy gets plain HTTP, and the header `X-Forwarded-Proto: https` | the setting `server.request.header.forwarded.strategy=framework`, which means: believe this header |
| Requests come for the public name, and tokens are made for the public address | the name in `opsdesk.allowed-hosts`, the address in `audiences` |
| Every second it asks each copy: are you ready? | `/actuator/health/**` open without a token (`permitAll()` in `SecurityConfig`) |
| It runs two copies | the same `OPSDESK_STATE_SECRET` for both, and a place that they share for the rest |

The settings are in `application-platform.properties`. So the jar is the same one everywhere, and a profile says where it runs.

Stop Opsdesk in the second terminal (**Ctrl+C**). The sign-in service stays. Build the jar, and start the platform. (The setting at the end lifts the
limit of chapter 7, because you are going to send many calls.)

```bash run
rm -rf /tmp/opsdesk-shared && cd /workspace/11-ship-it && mvn -q -o package -DskipTests && bash platform.sh --opsdesk.requests-per-minute=1000000
```

```text
15:09:55  copy 8081 starts
15:09:55  copy 8082 starts
15:10:08  copy 8081 is ready: it gets requests
15:10:08  copy 8082 is ready: it gets requests
15:10:08  Opsdesk is running at https://opsdesk.kaveri.cloud/mcp, in two copies. Ctrl+C ends everything.
```

Wait for the last line. Then knock without a token, in the third terminal: first directly at a copy, then at the door. No DNS knows the name, and no
computer trusts the lab's certificate. So curl needs `--resolve` (where the name is) and `--cacert` (what to trust):

```bash run
curl -s -i -X POST http://localhost:8081/mcp -H "Host: opsdesk.kaveri.cloud" | grep -o 'resource_metadata="[^"]*"'
curl -s -i -X POST --resolve opsdesk.kaveri.cloud:443:127.0.0.1 --cacert /tmp/opsdesk-platform/door.pem https://opsdesk.kaveri.cloud/mcp | grep -o 'resource_metadata="[^"]*"'
```

```text
resource_metadata="http://opsdesk.kaveri.cloud/.well-known/oauth-protected-resource"
resource_metadata="https://opsdesk.kaveri.cloud/.well-known/oauth-protected-resource"
```

One letter makes the difference. A client that follows the first link leaves HTTPS, and nobody answers there. The second time, the door had written
`X-Forwarded-Proto: https` into the request, and Opsdesk believed it. (It believes that from everybody. So on a real platform, nobody may reach a
copy except through the door.)

`door.sh` gives curl the two options, and then runs one of the other scripts. A token has to be made for the new address:

```bash run
cd /workspace/11-ship-it && export OPSDESK_TOKEN=$(bash token.sh incidents:read https://opsdesk.kaveri.cloud/mcp)
bash door.sh modern.sh server/discover | jq -c '.result._meta'
```

```text
{"io.modelcontextprotocol/serverInfo":{"name":"opsdesk","version":"1.1.0"}}
```

This is release 1.1.0, at the address in your entry.
:::

:::step{type=try title="Try it: a copy dies" file="11-ship-it/Platform.java" line="108-131"}
The second copy is there for the day when the first one dies. With a number, `door.sh` sends that many searches, 20 at the same time, and counts the
answers by their status. The part in brackets waits two seconds, and kills copy 8081 in the middle of its work:

```bash run
cd /workspace/11-ship-it && export OPSDESK_TOKEN=$(bash token.sh incidents:read https://opsdesk.kaveri.cloud/mcp)
(sleep 2; kill -9 $(cat /tmp/opsdesk-platform/copy-8081.pid)) &
bash door.sh 5000
```

```text
   4985 200
     15 502
```

The second terminal tells the story. (We left out most of the lines with 502.)

```text
15:10:33  502 for a request: copy 8081 broke off
15:10:33  copy 8081 has ended, exit code 137
15:10:33  copy 8081 does not answer: it gets no more requests
15:10:34  copy 8081 starts
15:10:52  copy 8081 is ready: it gets requests
```

- **Later calls** went to copy 8082. The door noticed at once, because nobody answered at port 8081 any more.
- **The new copy** got nothing until it said that it was ready. Without this question, calls would go to a program that is still starting.
- **The 15 calls with 502** were inside copy 8081 when it died. The door does not give them to the other copy, because it cannot know how far they
  had come. For a search, a second try does no harm. A rollback must not be done twice. So the door says 502, and the client decides (chapter 5).

(When a copy is replaced on purpose, for a new release, it should lose no call at all: first no new requests, then time to finish its work, and only
then the stop. "Go deeper" says how.)
:::

:::step{type=try title="Try it: how much can one copy take?"}
For a while, one copy had to answer everybody. How much can it take? Find out before your users do. The MCP Inspector (chapter 5) can also send the same
call again and again, from many callers at the same time. Send it to one copy, for five seconds each with 10, 1, 10 and 50 callers. The first round
is only to warm up: Java turns the busy parts of a program into fast machine code while it runs. (You see nothing for 20 seconds.)

```bash run
cd /workspace/11-ship-it
mcp-inspector --cli http://localhost:8082/mcp --transport http --protocol-era modern \
  --header "Authorization: Bearer $(bash token.sh incidents:read https://opsdesk.kaveri.cloud/mcp)" \
  --method tools/call --tool-name search_incidents --tool-arg service=CHECKOUT \
  --load --load-steps 10,1,10,50 --load-step-duration 5 --quiet --format text | tail -n 6
```

```text
  Latency:    min 0.5475 / mean 12.09 / p50 5.28 / p90 34.3 / p95 46.69 / p99 56.97 / p99.9 67.47 / max 76.72 ms
  Stages:
    1. concurrency 10: 4990 requests (992.01/s ok), 0.00% errors; p50 5.15 / p99 61.2 ms
    2. concurrency 1: 4952 requests (990.35/s ok), 0.00% errors; p50 0.8606 / p99 2.82 ms
    3. concurrency 10: 8665 requests (1732.05/s ok), 0.00% errors; p50 3.97 / p99 38.29 ms
    4. concurrency 50: 10124 requests (2022.13/s ok), 0.00% errors; p50 17.96 / p99 59.29 ms
```

- **With 50 callers in place of 10,** the copy answers hardly more calls: 2,022 a second in place of 1,732. The two processors are busy all the
  time, so everybody just waits longer: half of the calls (`p50`) took more than 18 ms in place of 4. This is the limit of one copy.
- **Read `p99`, not the average.** 99 of 100 calls were answered within 60 ms. People remember the slowest calls.
- **Your numbers will differ.** They depend on the computer, and on what else it is doing. On a busier one we saw 1,302 calls a second with 50
  callers. Here even the Inspector works on the same two processors. And if the last round answers far more calls than the one before it, your copy was
  still warming up. So run the command twice, and believe the second result.
- **Test the slow tools too,** with few callers. `summarise_incident` waits for a model, and each call costs money.

So Kaveri Cloud does not need the second copy for speed. Its engineers will never ask 2,000 times a second.
:::

:::step{type=try title="Try it: what two copies must share"}
Some mistakes show only when there are two copies. Be the payments team's engineer on call, acknowledge an incident, and look at it four times:

```bash run
cd /workspace/11-ship-it
export OPSDESK_TOKEN=$(OPSDESK_CLIENT=payments-oncall bash token.sh "incidents:read incidents:write" https://opsdesk.kaveri.cloud/mcp)
bash door.sh modern.sh tools/call '{"name":"acknowledge_incident","arguments":{"id":"INC-2041"}}' acknowledge_incident | jq -r '.result.content[0].text'
for i in 1 2 3 4; do bash door.sh modern.sh tools/call '{"name":"search_incidents","arguments":{"service":"CHECKOUT"}}' search_incidents | jq -r '.result.content[0].text' | head -1; done
```

```text
INC-2041 acknowledged by payments-oncall.
INC-2041 SEV2 open: Card payments time out for some shops (team payments, since 2026-12-03T09:12)
INC-2041 SEV2 acknowledged: Card payments time out for some shops (team payments, since 2026-12-03T09:12)
INC-2041 SEV2 open: Card payments time out for some shops (team payments, since 2026-12-03T09:12)
INC-2041 SEV2 acknowledged: Card payments time out for some shops (team payments, since 2026-12-03T09:12)
```

The incident is open and acknowledged, in turns. Each copy keeps this in its own memory, and the copies take turns. So it belongs in a place that
all copies share, a database. The drafts and approvals have one since chapter 3 (there, a shared folder plays the database).

Copies must also share the key that seals the forms. Stop the platform (**Ctrl+C**), and start it with a mistake. With `own-keys`, each copy gets a key
of its own:

```bash run
rm -rf /tmp/opsdesk-shared && cd /workspace/11-ship-it && bash platform.sh own-keys
```

Then roll back search, as the growth team's engineer on call. The last answer goes out twice:

```bash run
cd /workspace/11-ship-it
export OPSDESK_TOKEN=$(OPSDESK_CLIENT=growth-oncall bash token.sh "incidents:read incidents:write" https://opsdesk.kaveri.cloud/mcp)
bash door.sh rollback.sh draft SEARCH "INC-2044 old prices" > /dev/null
bash door.sh rollback.sh ask > /dev/null
for i in 1 2; do bash door.sh rollback.sh answer yes | tail -1; done
```

```text
HTTP/1.1 400 Bad Request
error -32602: Invalid or expired requestState
search rolled back from v151 to v150.
```

The same answer was refused once and accepted once. The first time it came to the copy that had not sealed the form. You know this error from chapter 3.
But here it comes and goes: whoever looks for it tries again, and everything works. So the key belongs in the platform's settings, once for all
copies.

Stop the platform and the sign-in service (**Ctrl+C** in both terminals). You do not need them any more.
:::

:::step{type=concept title="The release checklist"}
Before 1.1.0 goes out, the platform team walks through one list. Every line is something that you built, and that anybody can try out:

| Question | What Opsdesk does | Chapter | How to try it |
|---|---|---|---|
| Can it stop halfway through a task? | drafts live behind handles that expire | 2 | an expired handle is refused |
| Can a change happen by mistake? | a person confirms, and Opsdesk looks again before it acts | 3 | an old form changes nothing |
| Can we stop all changes? | the tools for changes leave the list | 4 | `listen.sh` shows it at once |
| What about long work? | jobs with a status and a way to cancel | 5 | a cancelled job stops |
| What if a system behind Opsdesk does not answer? | a time limit, two more tries, then a break | 5 | `--opsdesk.archive=down` |
| Who is calling? | tokens from the sign-in service, made for Opsdesk | 6 | a token for another service gets 401 |
| Who may do what? | a scope for each tool, a team for each incident, an owner for each draft and job | 7 | a token for reading gets 403 |
| Who changed what? | an audit record of every change, with the name from the token | 7 | `tail -n 1 /tmp/opsdesk-audit.jsonl` |
| What if a caller does not stop? | a limit for each caller | 7 | `--opsdesk.requests-per-minute=5` |
| Does a model find the right tool? | descriptions that were measured | 8 | `eval.sh` |
| Can a stranger's text fool a model? | outside text stands in a fence, and a name comes from the token | 9 | `probe.sh` |
| What happened last Tuesday? | a span for each tool call, in the caller's trace | 10 | `spans.sh` |
| Does anybody notice when calls fail? | numbers for each tool, and a rule for an alert | 10 | `numbers.sh` |
| What if a copy dies? | the other one goes on, and a new one starts | 11 | `door.sh 5000`, and `kill` |
| How much can one copy take? | between 1,300 and 2,000 searches a second on two processors | 11 | the Inspector with `--load` |
| Can others find it, and trust it? | one entry, one version, an image with its owner's label, and the old name still there | 11 | **Check** |

An honest list also has the lines that are **still open**. Opsdesk has two:

- **The memory of one copy.** You have seen it with the acknowledged incident. The change stop, the jobs and the count behind the limit live there too.
  With two copies, the switch would stop the changes on only one of them. Before Kaveri Cloud starts a second copy for its engineers, all this
  has to move to a place that the copies share.
- **The approval pages.** Everybody who can reach Opsdesk's address can open them and press the button (chapter 7). They belong behind the company's
  own sign-in page, with a role for change managers.
:::

:::step{type=try title="Try it: the pipeline says no" file="11-ship-it/ready.sh" line="10-28"}
A list that people have to remember is forgotten on the day when everybody is in a hurry. So the lines that a program can decide belong in a
**pipeline** (you will also hear the name CI, for continuous integration). It runs the same steps after every change, on a fresh computer. When one
of them fails, it stops, and nothing is published.

`ready.sh` is such a step. It looks at three things: the four places with a version, whether the jar starts with the image's command, and whether
every tool of the last release is still there with the same arguments. (`released-tools.txt` has the tools of 1.0.0.) Build the jar, and ask:

```bash run
cd /workspace/11-ship-it && mvn -q -o package -DskipTests && bash ready.sh
```

```text
ok    one version everywhere: 1.1.0
ok    the jar starts as it does in the image, and answers over standard input and output
ok    all 18 tools of the last release are still there. New: incident_details(id)
```

Now somebody is in a hurry and changes the name without a second thought. Do it in a copy of the project:

```bash run
rm -rf /tmp/hurry && cp -r /workspace/11-ship-it /tmp/hurry && cd /tmp/hurry
sed -i 's/"get_incident"/"incident_info"/' src/main/java/com/opsdesk/IncidentTools.java
mvn -q -o package -DskipTests && bash ready.sh; echo "exit code $?"
```

```text
ok    one version everywhere: 1.1.0
ok    the jar starts as it does in the image, and answers over standard input and output
STOP  gone since the last release: get_incident(id). Whoever calls it gets an error. Keep it for now, or call this release 2.0.0.
exit code 1
```

The code compiles, the jar starts, and whoever reads the change sees one better word. Only the list of the last release remembers the callers. The
**exit code** is how a script answers a pipeline: 0 means go on, anything else means stop.

"Go deeper" has the whole pipeline for GitHub. It builds the jar, asks `ready.sh`, and publishes the image and the entry only after a 0. Two scripts are
missing there on purpose, `eval.sh` and `probe.sh`. A model does not answer the same way each time, and an alarm that is wrong now and then is soon
ignored. A person runs them before a release, and reads the result.

Check yourself: one day `released-tools.txt` has to change. When? (As soon as 1.1.0 is out, to the 19 tools of 1.1.0. From then on, `incident_details`
is a promise too.)
:::

:::step{type=try title="On your own: one stop for both copies" file="11-ship-it/src/main/java/com/opsdesk/ChangeStop.java" line="16-49"}
The checklist ends with two open lines, and a piece of the first one is yours now. Start the sign-in service in the first terminal, and the platform
in the second:

```bash run
cd /workspace/11-ship-it/signin && mvn -q -o spring-boot:run
```

```bash run
rm -rf /tmp/opsdesk-shared && cd /workspace/11-ship-it && mvn -q -o package -DskipTests && bash platform.sh
```

When Opsdesk is running, be the platform lead in the third, and stop all changes. The switch reaches one copy, here 8081. Then ask both what they
offer:

```bash run
cd /workspace/11-ship-it
export OPSDESK_TOKEN=$(OPSDESK_CLIENT=platform-lead bash token.sh "incidents:read opsdesk:admin" https://opsdesk.kaveri.cloud/mcp)
switch() { curl -sS -X $1 localhost:8081/admin/change-stop -H "Authorization: Bearer $OPSDESK_TOKEN"; echo; }
offered() { for p in 8081 8082; do echo "$p $(MCP_URL=http://localhost:$p/mcp bash modern.sh tools/list | jq -c '[.result.tools[].name | select(test("rollback"))]')"; done; }
switch POST; sleep 2; offered
```

```text
Change stop is ON: changes to production are not offered.
8081 []
8082 ["draft_rollback","rollback_deploy"]
```

Everybody believes that the changes have stopped, and every second call can still roll back. The platform team wishes for one switch that holds for
every copy:

| What happens | Afterwards |
|---|---|
| the lead stops all changes, once | two seconds later, no copy offers the two tools, and clients that listen to the other copy have heard `tools/list_changed` |
| right after the switch, an engineer confirms a rollback on the other copy | nothing is rolled back |
| a copy dies during the stop, and comes back | it does not offer the two tools either |
| the lead ends the stop | both copies offer them again, and a draft on the copy that came back stands in the audit file, like every other |
| the pipeline asks `ready.sh` | three times `ok`, as before |

This time there is no Check and no TODO. You can see for yourself whether it works. Start the platform again with the same command, because it builds
your code first. Then, in the third terminal (in a new one, run the block above before: it defines `switch` and `offered`):

```bash
export OPSDESK_TOKEN=$(OPSDESK_CLIENT=platform-lead bash token.sh "incidents:read opsdesk:admin" https://opsdesk.kaveri.cloud/mcp); switch DELETE
growth() { OPSDESK_TOKEN=$(OPSDESK_CLIENT=growth-oncall bash token.sh "incidents:read incidents:write" https://opsdesk.kaveri.cloud/mcp) MCP_URL=http://localhost:8082/mcp bash rollback.sh "$@"; }
growth draft SEARCH "INC-2044 old prices"; growth ask > /dev/null
switch POST; growth answer yes; sleep 2; offered
kill -9 $(cat /tmp/opsdesk-platform/copy-8082.pid); until curl -s localhost:8082/actuator/health/readiness | grep -q UP; do sleep 1; done; offered
switch DELETE; sleep 2; offered
growth draft SEARCH "INC-2044 old prices"; tail -n 1 /tmp/opsdesk-audit.jsonl | jq -c '{time, who, tool}'
bash ready.sh
```

The answer `yes` is refused. Twice both copies answer `[]`, and then both offer the two tools again. The last draft is the last line of the audit file,
seconds old, and `ready.sh` comes to its end.

One warning: do not stop when the lists are right. In our first two versions they were, and the audit file and `ready.sh` told another story.

Chapters 3, 4 and 7 hold pieces that fit. Take an hour, or come back tomorrow. One way to do it is further down, in "Go deeper: shipping in practice".
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Opsdesk 1.1.0 is in the registry, and somebody finds a typo in the entry's description. The image is fine. What do you publish?
:::
- [ ] 1.1.0 once more, with the typo corrected
- [x] 1.1.1, with the corrected description
- [ ] 1.1.0-1, because only a text has changed
:::explain
What is published cannot change, so the correction needs a new version. A version with an ending, such as `1.1.0-1`, counts as a try **before** 1.1.0.
The registry would take it, and go on showing 1.1.0 as the latest one.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You want to remove `get_incident` in 2.0.0. How do you find out whether anybody still needs it?
:::
- [ ] Its description has said "Deprecated" for long enough now
- [ ] The registry's entry shows how often each tool is called
- [x] Opsdesk's own numbers show whether it still gets calls
:::explain
A description tells people something. It does not tell you whether they have read it. Opsdesk counts every call of the old name (chapter 10), and a
registry never sees a call. If there are calls, find out who makes them, and talk to those teams first. Do not count the spans for this: a busy server
keeps only a share of its traces.
:::
:::

:::step{type=deep-dive title="Go deeper: shipping in practice"}
**One way to stop both copies.** Look here after your own try. Yours may look different and be just as good. The switch becomes a row in the folder
that all copies share, and each copy makes its own tool list fit. In `ChangeStop`, `CHANGE_TOOLS`, `tools` and `removed` stay as they are, and the
constructor asks for two more things, `SharedFolder shared` and `ApplicationAvailability opsdesk`:

```java
public boolean active() {
    return shared.read("switches", "change-stop").equals(Optional.of(List.of("on")));
}

public void start() {
    shared.write("switches", "change-stop", List.of("on"));
}

public void end() {
    shared.write("switches", "change-stop", List.of("off"));
}

/** Makes the tool list of this copy fit the switch. */
public synchronized void follow() {
    if (opsdesk.getReadinessState() != ReadinessState.ACCEPTING_TRAFFIC) {
        return; // the audit record, the numbers and the spans are still being wrapped around the tools
    }
    boolean on = active();
    if (on && removed.isEmpty()) {
        for (String name : CHANGE_TOOLS) {
            removed.add(tools.find(null, name));
            tools.remove(name);
        }
    } else if (!on) {
        removed.forEach(tools::add);
        removed.clear();
    }
}
```

A new class says when a copy looks at the switch:

```java
@Component
@EnableScheduling
@ConditionalOnWebApplication
public class SwitchWatch extends OncePerRequestFilter {

    private final ChangeStop changeStop;

    public SwitchWatch(ChangeStop changeStop) {
        this.changeStop = changeStop;
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        changeStop.follow();
        chain.doFilter(request, response);
    }

    @Scheduled(fixedDelay = 1000)
    void everySecond() {
        changeStop.follow();
    }
}
```

- **Before every request,** so that no answer is older than the switch. When we looked only once a second, 9 of 10 rollbacks that were confirmed right
  after the switch still went through on the other copy. The look every second is for clients that only listen.
- **Not before the copy is ready.** While Opsdesk starts, three classes put a layer around its tools: the audit record, the numbers and the spans
  (chapters 7 and 10). Our first version took the two tools out before that. When they came back, they had no layers, and a rollback in production
  stood in no audit file.
- **Only where there is a web server.** Our second version had the timer in `ChangeStop`, and so in the image's program, too. A timer keeps a Java
  program alive. The host hung up, and Opsdesk never ended. `ready.sh` waited with it.

A message to all copies, over a queue, would be just as right, and faster. But a copy that starts later has missed it, so it must be able to ask for the
state all the same. The acknowledged incidents, the jobs and the counts can move out of one copy's memory in the same way.

**The same platform on Kubernetes.** What `Platform.java` does in code, you write there into files, and each part has a name. (The LabBox
course *Kubernetes from zero* runs them on a real cluster, all but the HTTPS.)

| In the lab | On Kubernetes |
|---|---|
| two copies, started again when they end | a Deployment with `replicas: 2` |
| the question "are you ready?" | a `readinessProbe` that asks `/actuator/health/readiness`. A second one, the `livenessProbe` at `/actuator/health/liveness`, restarts a copy that hangs |
| the door with HTTPS and its certificate | a Gateway, or an Ingress, which is older |
| the key that all copies share | a Secret, which arrives as the environment variable `OPSDESK_STATE_SECRET` |
| the profile `platform` | the environment variable `SPRING_PROFILES_ACTIVE=platform`, and in the pod `command: ["java", "-jar", "opsdesk.jar"]`. The image's own command asks for the profile `stdio`, and a command beats a variable |
| not in the lab: a copy that is replaced on purpose | a `preStop` pause of some seconds. In this time new requests stop coming, and only then is the copy told to end. Spring Boot then finishes the calls that it has begun |

**The whole pipeline, for GitHub.** Your lab machine has no internet, so here you only read it. In a repository of your own, it is the file
`.github/workflows/release.yml`:

```yaml
name: release
on:
  push:
    branches: [main]
    tags: ["v*"]
  pull_request:

jobs:
  check:
    runs-on: ubuntu-latest
    env:
      OPSDESK_STATE_SECRET: only-for-this-check-and-nothing-else
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-java@v6
        with: { distribution: temurin, java-version: "25" }
      - run: mvn -q package && bash ready.sh

  publish:
    needs: check
    if: startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-latest
    permissions: { contents: read, packages: write }
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-java@v6
        with: { distribution: temurin, java-version: "25" }
      - uses: docker/login-action@v4
        with: { registry: ghcr.io, username: "${{ github.actor }}", password: "${{ secrets.GITHUB_TOKEN }}" }
      - name: the image
        run: |
          [ "$GITHUB_REF_NAME" = "v$(jq -r .version server.json)" ] || { echo "the tag is not the version in server.json"; exit 1; }
          IMAGE=$(jq -r '.packages[0].identifier' server.json)
          mvn -q package && docker build -t "$IMAGE" . && docker push "$IMAGE"
      - name: the entry
        env:
          MCP_PRIVATE_KEY: ${{ secrets.MCP_PRIVATE_KEY }}
        run: |
          mcp-publisher login dns --domain=kaveri.cloud --registry=https://registry.kaveri.cloud
          mcp-publisher publish
```

- **`check`** builds the jar and asks `ready.sh`, after every push and for every pull request. So a mistake is found minutes after somebody made it,
  and not on the day of the release.
- **`publish`** runs only for a tag such as `v1.1.0`, and only when `check` was green (`needs`). A release is two commands, `git tag v1.1.0` and
  `git push origin v1.1.0`. The image's address comes out of `server.json`, so the two cannot disagree.
  And its first line compares the tag with the version there. Without it, a tag `v1.2.0` with 1.1.0 in the files would push over the image that people
  already use.
- **The entry** goes to a registry of Kaveri Cloud's own (`--registry`), because Opsdesk is not public. `mcp-publisher` has to be installed in a step
  before. The registry's documentation shows how, and how to check that the download is the real one.
- **The secrets** are kept in the repository's settings, and not in the file. Whoever may change this file can use them, so a second person should
  read such a change.

**The image on your own computer,** if it has Docker, Java 25 and Maven. Copy this folder there, build the image, make a secret, and let `stdio.sh`
start a container in place of the jar. We did it with the finished project, and got the two incidents of checkout from inside the container:

```bash
mvn -q clean package && docker build -t opsdesk .
export OPSDESK_STATE_SECRET=$(openssl rand -hex 32)
START="docker run -i -e OPSDESK_STATE_SECRET opsdesk" bash stdio.sh tools/call '{"name":"search_incidents","arguments":{"service":"CHECKOUT"}}' | jq -r '.result.content[0].text'
```

**And for the release itself:**

- **Publishing.** The tool `mcp-publisher` has three commands: `login` proves who you are (GitHub, a DNS record or a file on your website), `validate`
  looks for mistakes in `server.json`, `publish` sends it.
- **Tries before a release.** Versions such as `1.2.0-1` and `1.2.0-2` sort before `1.2.0`. That is useful when you want to publish an entry several
  times until everything is right.
- **A tag can be moved.** Somebody can push another image under the same tag. An address with a digest (`...@sha256:` and a checksum) always means
  exactly one image, and the registry takes that too. The `@v7` behind an action in a pipeline is such a tag as well.
- **Images age.** The Java and the Linux in the image get repairs every few weeks. Build it anew regularly, and let a scanner tell you what is
  inside.
- **Spec and docs:** MCP Registry, "About", "Package types", "Versioning", "Authentication"; MCP specification 2026-07-28, "stdio" and "Deprecated
  features"; Spring Boot, "Running Behind a Front-end Proxy Server", "Kubernetes Probes" and "Kubernetes Container Lifecycle"; Semantic Versioning
  2.0.0.
:::

:::step{type=recap}
You can now:

- describe a server for a registry: its name, how to run it, what it needs, and where it runs already;
- say what belongs in an image and what must stay out, and prove with a label whose it is;
- rename a tool without breaking anybody: add, deprecate, measure, and remove only in a major release;
- run a server at a public address behind HTTPS, in two copies, and say what the copies must share;
- see what a dying copy costs, and measure how much one copy can take;
- decide on a release with a list of things that you can try, and write down what is still open;
- let a pipeline check every change, and stop a release that would break somebody.

**The whole journey.** You started with an MCP server that worked, and made it one that others can rely on. Its state lives in handles and sealed forms
and not in sessions. Its lists change while clients listen, and long work runs in the background. Callers bring tokens, and see and change only what
is theirs. You measured how a real model reads your tools, marked what comes from outside, and learned what a mark cannot do. You can look up what
every call did. And you changed a name and killed a copy, and hardly anybody noticed.

Where next: a system of your own. Take the one that your team asks about most often, give it three tools that only read, and walk through the checklist
before anybody else connects to it.
:::