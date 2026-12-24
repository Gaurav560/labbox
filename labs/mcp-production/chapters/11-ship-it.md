:::step{type=story title="Out of the lab"}
Opsdesk can do a lot now. It keeps its state without sessions, knows who is calling, keeps the teams apart, marks text from outside, and
leaves a trace of every call. Other teams at Kaveri Cloud want it in their assistants too, and every one of them asks the same questions.
Where does it run? Can we start our own? What does it need? Which version is the newest?

The platform team does not want to answer them one by one. It wants a **container image** with a version, and an entry in the company's
**registry**, where every assistant can look it up.

A release usually changes something too, and that must not break it for the people who already use it. The first such change is waiting.
Look at these four names: `incident_timeline`, `incident_notes`, `incident_history`, `get_incident`. The first three say what you get. The
last one says only that you get something. `incident_details` would be better. Changing the name takes a minute. Changing it without
breaking every assistant, saved prompt and golden set that says `get_incident` is the real work.

:::mission
Describe Opsdesk for a registry in `server.json`, so that a host can start it or reach it, with an image that proves whose it is. Then give
`get_incident` its better name, keep the old one working, and release it all as 1.1.0.
:::
:::

:::step{type=history title="One box for every port"}
Until the 1950s, most cargo travelled as loose sacks, crates and barrels, and was loaded piece by piece. On 26 April 1956, Malcom McLean's
converted tanker *Ideal X* left Newark for Houston with 58 boxes on a deck built to hold them. They were the bodies of truck trailers. A
crane set them down in Houston, trucks drove them away, and nobody had to touch what was inside.

:::photo{src="/lesson-images/mcp-servers/ideal-x-1956.webp" alt="An ink drawing of a long tanker ship with rows of rectangular containers on raised frames along its deck" credit="Karsten Kunibert" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Ideal_X.jpg"}
A drawing of the Ideal X, a tanker from the Second World War that was rebuilt to carry containers.
:::

The box alone was not enough. McLean's were 35 feet long, and other shipping companies built theirs in other sizes, with other fittings. Only
when everybody agreed on the sizes, in an international standard first published in 1968, could any port lift any box.

Software went the same way. A container image is one box with Opsdesk, its Java and its settings. It runs on every platform that knows the
standard for such images, the one of the **Open Container Initiative** (OCI). And the entry in a registry is the paper on the outside: what is
in the box, and what it needs.
:::

:::step{type=concept title="A catalogue of servers" file="11-ship-it/server.json" line="1-5"}
The **MCP Registry** (registry.modelcontextprotocol.io) is the official catalogue of public MCP servers. It holds no programs, only facts about
them: for each release one file, `server.json`. The file says what the server is, and where to get it. The program itself lies in a package
registry, such as npm, PyPI or a registry for container images. Or it runs already, and the entry gives its address.

The way from a release to the first answer is long, and five parties take part in it:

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

The official registry **does not take private servers**, which only a small group can reach, such as servers inside a company's network.
Opsdesk is one. The registry's documentation says what to do then: run a registry of your own. Its API is published, so that private
registries can offer the same one and assistants can read them all the same way. The file is the same too. (The official registry is still a
preview: its documentation warns that things may change.)

**Versions.** Every publication needs a new version, and a published one cannot be changed any more. Opsdesk says its version in four places:
the pom, `spring.ai.mcp.server.version` (that is what `server/discover` tells clients), `server.json`, and the tag of the image. One release,
one number.

Check yourself: why can a published version never change? (Somebody who installed 1.1.0 yesterday, and somebody who installs it today, must get
the same thing. Otherwise "it happens with 1.1.0" would tell you nothing.)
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
2. `name` has two parts. The company owns the domain `example.com`, so the name begins with the domain **backwards**, `com.example`. Then come a
   slash and the server's own name. Whoever publishes must prove that the domain is theirs, for example with a DNS record. (Without a domain
   you use your GitHub account, as in `io.github.your-name/tide-tables`.)
3. `description` is what people see when they search. It has at most 100 characters.
4. `packages` is for everybody who wants to run the server themselves. It is a **list**, also when there is only one package. This one lies in
   npm (`registryType`), under this name (`identifier`), in this `version`.
5. `transport` is an object of its own with a `type`: after the start, the host talks to this server over `stdio`.
6. `environmentVariables` is a list too: what must be set before the server starts. The entry holds only the **name** of the key, never the key
   itself, because everybody can read an entry. `isRequired` and `isSecret` tell a host to ask its user for it, and not to show it.
7. `remotes` is for everybody who wants to use the server that runs already: again a list, with a `type` and a `url`.

If the package is a **container image**, four things are different:

| | an npm package | a container image |
|---|---|---|
| `registryType` | `npm` | `oci` |
| `identifier` | the package's name | the image's whole address, with the version as its **tag**: `ghcr.io/example/tide-tables:3.2.0` |
| `version` inside the package | the package's version | left out. The tag says it, and the registry refuses an entry with both |
| the proof whose it is | `mcpName` in `package.json` | the label `io.modelcontextprotocol.server.name` on the image |

The last row answers step 3 above. A **label** is a note on an image: a name with a value, written in the Dockerfile, such as
`LABEL org.opencontainers.image.title="Tide tables"`. The registry reads the label with that long name, and it must be exactly the entry's
`name`. So nobody else can list your image as a server of theirs.
:::

:::step{type=concept title="What is in the image" file="11-ship-it/Dockerfile" line="4-12"}
Your lab machine has no Docker, so you cannot build the image here. Kaveri Cloud's pipeline does it. (We did it once too, with the finished code,
to be sure that every line does what this table says.)

| Line | Why it is there |
|---|---|
| `FROM eclipse-temurin:25-jre` | a Linux with Java 25, the version the pom builds for. `jre` means: enough to run Java, without the compiler |
| `COPY target/opsdesk-*.jar opsdesk.jar` | Opsdesk in one file, with all its libraries |
| `COPY runbooks runbooks` | the tool `runbook_file` reads this folder. Without this line the image starts, and the tool answers: "The runbook folder cannot be read." |
| `USER 10001` | an ordinary user, not root. Whoever finds a hole in Opsdesk then does not own the whole container |
| `ENTRYPOINT [...]` | the command that runs when the container starts. Its last part switches on the profile `stdio` |

That profile is the file `application-stdio.properties`. With it, Opsdesk opens **no port**. A host starts the container and talks to it over
standard input and output, one JSON message on each line. That has three consequences:

- **Nothing else may go to standard output.** One line of log between the messages, and the host reads something that is no JSON. So the
  profile sends the log to a file.
- **There is no token.** The sign-in of chapter 6 belongs to HTTP. So nobody is signed in, nobody is in a team, and every tool that asks for a
  team says no. This Opsdesk can answer questions, and changes nothing.
- **It needs one secret.** Opsdesk seals its forms with a key from the environment variable `OPSDESK_STATE_SECRET` (chapter 3), and does not start
  without it. The key is not in the image, and must not be: everybody who gets the image could read it. So the entry has to say that a host
  must ask for it.

Check yourself: the pipeline could write `ENV OPSDESK_STATE_SECRET=...` into the Dockerfile, and nobody would have to ask for anything. Why not?
(The key would be readable for everybody with the image, and every Opsdesk in the world would use the same one.)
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
You cannot start the image here, but you can start what is in it. Build the jar:

```bash run
cd /workspace/11-ship-it && mvn -q -o package -DskipTests
```

`stdio.sh` does what a host does. It starts the jar with the command from the Dockerfile, writes one request to its standard input, prints what
comes back, and hangs up. Opsdesk ends then. Ask it something, without any server running, any port, or any token:

```bash run
cd /workspace/11-ship-it && bash stdio.sh tools/call '{"name":"search_incidents","arguments":{"service":"CHECKOUT"}}' | jq -r '.result.content[0].text'
```

```text
INC-2041 SEV2 open: Card payments time out for some shops (team payments, since 2026-12-03T09:12)
INC-2043 SEV3 acknowledged: Coupon codes rejected on the mobile app (team growth, since 2026-12-03T10:40)
```

(It takes a few seconds, because Java starts anew for each question. A real host starts Opsdesk once and keeps the connection.)

Now two things from the last step. First a host whose entry forgot the secret, then a tool that wants to know who you are:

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

A host only sees that the program ended. The reason stands in a log file inside the container, where nobody looks. And the reason is hard to
read: why 23? Because `${OPSDESK_STATE_SECRET}` in `application.properties` has 23 characters. There is no such variable, so Spring took the text
itself as the key. That is what `environmentVariables` in your entry saves people from.

The second answer is the safe one: nobody has signed in, so nobody is in the payments team.
:::

:::step{type=concept title="Renaming without breaking" file="11-ship-it/src/main/java/com/opsdesk/IncidentTools.java" line="57-69"}
The names of your tools are a promise, like the addresses of a web API. They stand in places that you cannot see: in tool lists that assistants
keep for a while (chapter 1 allows five minutes), in saved prompts, in other teams' golden sets, in code. If `get_incident` is gone tomorrow, all
of them get an error.

So a name changes in three moves, with time between them: **add** the new one, **deprecate** the old one, **remove** it later. Deprecated means:
it still works, but do not use it for anything new, because it will go. MCP treats its own features this way. The version of July 2026 marked
sampling, roots and logging as deprecated, and none of them can go before July 2027.

| Release | What changes | Which kind of release |
|---|---|---|
| 1.1.0 | `incident_details` is new. `get_incident` stays, and is marked as deprecated | **minor** (the second number): something was added, nothing breaks |
| later 1.x | nothing. Tell people, and count who still calls the old name (chapter 10) | |
| 2.0.0 | `get_incident` is gone | **major** (the first number): something breaks for whoever did not listen |

Two rules for the time in between:

- **Whoever calls the old name notices nothing.** It takes the same argument, gives the same answer, with its links and its errors, and has the
  same hints (`readOnlyHint` and the others).
- **Whoever reads the old name learns three things:** that it is old, what to use instead, and until when it works. MCP has no field for this on a
  tool. So it goes into the description, at the very beginning, where a person and a model both read it.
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
- whoever reads its description learns that it is old, what to use instead, and until when it works. Its title is up to you;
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

In the third, look at the two tools. Then be an old client that still calls `get_incident`, ask Opsdesk for its version, and last call a name that does
not exist:

```bash run
cd /workspace/11-ship-it && export OPSDESK_TOKEN=$(bash token.sh)
bash modern.sh tools/list | jq -c '.result.tools[] | select(.name == "get_incident" or .name == "incident_details") | {name, description}'
bash modern.sh tools/call '{"name":"get_incident","arguments":{"id":"INC-2036"}}' get_incident | jq -r '.result.content[0].text'
bash modern.sh server/discover | jq -c '.result._meta'
bash modern.sh tools/call '{"name":"incident_info","arguments":{"id":"INC-2036"}}' incident_info | jq -c '.error'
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
```

The old client got its answer. The last line is what it would have got if you had only changed the name.

One user of the old name sits in your own project: the golden set of chapter 8. Open `src/main/resources/evals/golden.yaml`. Two questions
still expect `get_incident`, so they would count the new name as a mistake. Write `incident_details` there. Then ask the model one of them five
times:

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

:::step{type=concept title="The release checklist"}
Before 1.1.0 goes out, the platform team walks through one list. Every line is something that you built, and every line can be tried out. So a
release is not a feeling, it is a list of answers:

| Question | What Opsdesk does | Chapter | How to try it |
|---|---|---|---|
| Can it stop halfway through a task? | drafts live behind handles that expire | 2 | an expired handle is refused, and the answer says what to do |
| Can a change happen by mistake? | a person confirms, and Opsdesk looks again before it acts | 3 | an old form changes nothing after somebody else rolled back |
| Can we stop all changes? | the tools for changes leave the list | 4 | `listen.sh` shows `notifications/tools/list_changed` at once |
| What about long work? | jobs with a status and a way to cancel | 5 | a cancelled job stops |
| Who is calling? | tokens from the sign-in service, made for Opsdesk | 6 | a token for another service gets 401 |
| Who may do what? | a scope for each tool, a team for each incident, an owner for each draft and job | 7 | a token for reading gets 403, and the name of the missing scope |
| Does a model find the right tool? | descriptions that were measured | 8 | `eval.sh`: no fewer right answers than in the last release |
| Can a stranger's text fool a model? | outside text stands in a fence, and a name comes from the token | 9 | `probe.sh`: the forged note is not believed, and no action carries another person's name |
| What happened last Tuesday? | a span for each tool call, in the caller's trace | 10 | `spans.sh` |
| Can others find it, and trust it? | one entry, one version, an image with its owner's label, and the old name still there | 11 | **Check** |

`eval.sh` and `probe.sh` ask a real model, which costs a little and does not always answer the same. Run them before a release, and read the result.
Everything else gives the same result every time, so a pipeline can do it after each change.

An honest list also has the lines that are **still open**. Opsdesk has two. It does not limit how many calls one caller may make (chapter 7). And the
change stop, the jobs and the acknowledgements live in the memory of one copy (chapters 4 and 5). Before Kaveri Cloud starts three copies, they need
a place that all three share, as the drafts have since chapter 3.

Check yourself: somebody improved a description, and now `eval.sh` finds 10 of 12 questions right, where the last release had all 12. Release it?
(No. Look at the two questions first: the new words probably take calls away from another tool. Repair the description and run the set again.)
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
- [x] You look for spans named `tools/call get_incident`
:::explain
A description tells people something. It does not tell you whether they have read it. Every call of the old name leaves a span (chapter 10), and a
registry never sees a call. If there are spans, talk to those callers first. And remember that a busy server keeps only a share of its traces: for this
question, count the calls in your metrics, or keep every trace for a while.
:::
:::

:::step{type=deep-dive title="Go deeper: shipping in practice"}
- **Publishing.** The official registry has a command-line tool, `mcp-publisher`. `login` proves who you are (GitHub, a DNS record or a file on your
  website), `validate` looks for mistakes in `server.json`, `publish` sends it. Other catalogues copy the registry from time to time, for example
  once an hour.
- **Tries before a release.** Versions such as `1.2.0-1` and `1.2.0-2` sort before `1.2.0`. That is useful when you want to publish an entry several
  times until everything is right, and the final one last.
- **A tag can be moved.** Somebody can push another image under the same tag. An address with a digest (`...@sha256:` and a checksum) always means
  exactly one image, and the registry takes that too.
- **One image, many places.** The image is the same in the test system and in production. Addresses, keys and allowed hosts come from the
  environment. Spring Boot reads each setting from there too: `OPSDESK_ALLOWEDHOSTS` sets `opsdesk.allowed-hosts`.
- **Images age.** The Java and the Linux in the image get repairs every few weeks. Build it anew regularly, and let a scanner tell you what is
  inside.
- **A list of changes.** Each release says what is new, what is deprecated, and what goes and when. An assistant's owner reads that, and never your
  code.
- **Spec and docs:** MCP Registry, "About", "Package types", "Versioning", "Authentication"; MCP specification 2026-07-28, "stdio" and "Deprecated
  features"; Semantic Versioning 2.0.0.
:::

:::step{type=recap}
You can now:

- describe a server for a registry: its name, how to run it, what it needs, and where it runs already;
- say what belongs in an image and what must stay out, and prove with a label whose it is;
- keep one version in the build, the server, the entry and the image;
- rename a tool without breaking anybody: add, deprecate, measure, and remove only in a major release;
- decide on a release with a list of things that you can try, and write down what is still open.

**The whole journey.** You started with an MCP server that worked, and made it one that others can rely on. Its state lives in handles and sealed forms
and not in sessions. Its lists change while clients listen, and long work runs in the background. Callers bring tokens, and see and change only
what is theirs. You measured how a real model reads your tools, marked what comes from outside and learned what a mark cannot do. You can look up what
every call did. And you changed a name without anybody noticing.

Where next: a system of your own. Take the one that your team asks about most often, give it three tools that only read, and walk through the checklist
before anybody else connects to it.
:::
