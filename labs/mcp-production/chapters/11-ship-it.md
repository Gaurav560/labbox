:::step{type=story title="Out of the lab"}
Opsdesk does a lot now: it keeps state without sessions, signs callers in, isolates teams, fences untrusted text, and
leaves a trace for every call. Other teams at Kaveri Cloud want it in their assistants, and the platform team wants to run it
properly: as a versioned container image, listed in the company's MCP registry, so any approved host can find it and
know how to start or reach it.

Shipping also means changing things without breaking the people already using you. The first change is waiting:
`get_incident` is the only Opsdesk tool named verb first. Every other read tool is noun first (`incident_timeline`,
`incident_history`, `incident_notes`). Renaming it is easy. Renaming it without breaking every assistant, saved prompt
and golden set that says `get_incident` is the real job.

:::mission
Describe Opsdesk for an MCP registry in `server.json`, with an image whose label proves who owns it and one version
everywhere; then rename `get_incident` to `incident_details` and keep the old name as a deprecated alias, released as
1.1.0.
:::
:::

:::step{type=history title="One box for every port"}
Until the 1950s, cargo travelled as loose sacks, crates and barrels, loaded piece by piece; a ship could spend longer in
port than at sea. On 26 April 1956 Malcom McLean's converted tanker *Ideal X* sailed from Newark to Houston carrying 58
truck-trailer bodies on a deck built to hold them. The **container** was standard: any port with the right crane could
load it, any truck could take it away, without opening it.

:::photo{src="/lesson-images/mcp-servers/ideal-x-1956.webp" alt="An ink drawing of a long tanker ship with rows of rectangular containers on raised frames along its deck" credit="Karsten Kunibert" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Ideal_X.jpg"}
A drawing of the Ideal X, the converted Second World War tanker that carried the first container cargo, from Newark to Houston, in 1956.
:::

A container image is the same idea for software: one box with Opsdesk, its Java and its settings, that any platform can
run without unpacking. And a registry entry is the shipping label that says what is in the box and where it goes.
:::

:::step{type=concept title="Registries and server.json" file="11-ship-it/server.json" line="1-5"}
The **MCP Registry** (registry.modelcontextprotocol.io) is the official catalogue of publicly available MCP servers. It
holds **metadata**, not code: each entry, a `server.json`, says what a server is and how to get it, and points to the
code in a package registry (npm, PyPI, NuGet, container registries) or to a running remote URL.

A `server.json` has:

| Field | Opsdesk |
|---|---|
| `$schema` | the registry's server schema, `https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json` |
| `name` | reverse DNS of a domain you own, then the server: `cloud.kaveri/opsdesk` (Kaveri Cloud owns `kaveri.cloud`) |
| `version` | the release; must be new for every publication, and cannot be changed afterwards |
| `packages` | how to run it locally: an OCI image `ghcr.io/kaveri-cloud/opsdesk:1.1.0`, over stdio |
| `remotes` | where it already runs: `streamable-http`, `https://opsdesk.kaveri.cloud/mcp` |

How does the registry know the image is really yours? For OCI images it reads the label
`io.modelcontextprotocol.server.name` from the image and compares it with `name`. Names are verified the same way through
GitHub accounts or DNS.

One thing the registry's own documentation is clear about: it **does not accept private servers**, such as servers on a
company's internal network. Opsdesk is one. The registry also publishes its API as an OpenAPI specification that private
registries can implement, and hosts that speak it can read them. So Kaveri Cloud lists Opsdesk in its **internal**
registry with the very same `server.json`. If one day Opsdesk were opened to the world, nothing about the file changes.

The versions: the registry recommends semantic versioning and aligning a server's version with its package's. Opsdesk
has four places that say its version: the pom, `spring.ai.mcp.server.version` (what `server/discover` reports),
`server.json`, and the image tag. One release, one number.

Check yourself: why must the version change for every publication? (Entries cannot be edited once published; a client
that read 1.1.0 yesterday must get exactly 1.1.0 today.)
:::

:::step{type=task task=server_json title="Your turn: server.json" file="11-ship-it/server.json" line="1-5"}
1. Complete `server.json` as in the table above.
2. In the `Dockerfile` (at its TODO), add `LABEL io.modelcontextprotocol.server.name="cloud.kaveri/opsdesk"`.
3. Make sure every version agrees. (The next task makes the release 1.1.0; you may set it now.)

The lab machine cannot build container images, so the image itself is built by Kaveri Cloud's pipeline; the Dockerfile
copies the jar, runs it as a non-root user, and starts Opsdesk's stdio profile (for hosts that start it themselves). Press **Check**. It reads
`server.json`, the Dockerfile, the pom and `application.properties`.
:::

:::step{type=concept title="Renaming without breaking" file="11-ship-it/src/main/java/com/opsdesk/IncidentTools.java" line="60-72"}
Tool names are an API. Assistants have them in cached lists, golden sets (chapter 8), saved prompts,
other teams' code. Remove `get_incident` and all of them fail at once, with "Unknown tool".

The safe way is the one MCP itself uses for its own features (the way sampling and roots were deprecated before removal): **add, deprecate, remove
later**.

| Release | Change | Semantic version |
|---|---|---|
| 1.1.0 | add `incident_details`; keep `get_incident`, marked deprecated, doing exactly the same | minor: something added, nothing broken |
| 1.x | tell users; watch traces (chapter 10) for calls to `get_incident` | |
| 2.0.0 | remove `get_incident` | major: something removed |

MCP has no standard "deprecated" flag on a tool, so the description says it, first, in words a model and a person both
read: `Deprecated: use incident_details, which does the same. get_incident will be removed in Opsdesk 2.0.0.` A model
choosing between the two reads that and picks the new one; an old client that calls the old one still works.

Check yourself: why must the alias call the new method instead of keeping its own copy of the code? (Two copies drift
apart. An alias that answers differently is a bug that appears only for old clients.)
:::

:::step{type=task task=deprecated_alias title="Your turn: rename, and keep the old name" file="11-ship-it/src/main/java/com/opsdesk/IncidentTools.java" line="60-72"}
1. Rename the tool to `incident_details` (annotation name and method `incidentDetails`), with the same description.
2. Add `get_incident` again as a small method that returns `incidentDetails(id)`, titled as the old name, with the
   deprecated description.
3. Release 1.1.0: the pom's `<version>`, `spring.ai.mcp.server.version`, `server.json` and its image tag.

Restart Opsdesk. Captured in this lab with the finished code, the two tools in `tools/list`, and what `server/discover`
says:

```text
{"name":"get_incident","description":"Deprecated: use incident_details, which does the same. get_incident will be removed in Opsdesk 2.0.0."}
{"name":"incident_details","description":"Everything about one incident, open or resolved, by its id (like INC-2041): service, severity, status, title, team and when it was opened. Use it after search_incidents, or when the user names an incident."}
{"io.modelcontextprotocol/serverInfo":{"name":"opsdesk","version":"1.1.0"}}
```

Press **Check**. It lists the tools, calls both names, and asks Opsdesk its version.
:::

:::step{type=concept title="The release checklist"}
Before 1.1.0 goes to the registry, the platform team walks one list. Every line is something this course built, and
every line has a way to prove it, so a release is a set of checks, not a feeling:

| Concern | What Opsdesk does | Built in | Proof before release |
|---|---|---|---|
| no sessions | every request stands alone; any copy answers | chapter 1 (the tour) | `server/discover` on each copy |
| multi-step work | drafts in expiring handles | chapter 2 | an expired handle is refused with what to do |
| confirmation | `input_required`, sealed state, shared key | chapter 3 | ask on one copy, confirm on another |
| change stop | tools leave the list; listeners hear at once | chapter 4 | `listen.sh` sees `tools/list_changed` |
| long work | jobs with status and cancel, bounded pool | chapter 5 | a cancelled job ends between hours |
| who calls | OAuth tokens, audience checked | chapter 6 | a token for another service gets 401 |
| who may do what | scopes per tool, teams per incident | chapter 7 | a read token gets 403 naming the scope |
| the model's view | golden set on a real model | chapter 8 | accuracy no lower than the last release |
| outside text | fenced as data; identity from the token | chapter 9 | the injection probes act on nothing |
| what happened | a span per tool call, joined to the caller's trace | chapter 10 | `SpanLog` shows `tools/call <name>` |
| what it is | one version everywhere, owned image, alias kept | chapter 11 | `server.json`, pom and discover agree |

Two lines need a real model or a real person (the golden set, the injection probes against gpt-4o-mini); the rest are
the same kind of checks you have been pressing **Check** for, and belong in CI. A team that runs this list on every
release ships changes on a Tuesday afternoon instead of fearing them.

Check yourself: the golden set's accuracy dropped from 9 of 10 to 7 of 10 after a description change. Ship or not?
(Not yet: find the two questions that now go wrong, fix the description, and run the set again. Descriptions are
instructions to a model, and this release changed them.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Opsdesk 1.1.0 is published to the company registry. A typo is found in its description. What do you publish?
:::
- [ ] 1.1.0 again, with the fix
- [x] A new version (1.1.1, or 1.1.0-1 for a metadata-only change), because a published version cannot change
- [ ] Nothing: descriptions do not matter
:::explain
Published entries are immutable. The registry suggests prerelease suffixes for metadata-only republishing; descriptions
matter a lot, as chapter 8 measured.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
In Opsdesk 2.0.0 you remove `get_incident`. What tells you whether anyone still uses it?
:::
- [ ] Nothing: removal is the only way to find out
- [x] Traces and metrics: count `tools/call get_incident` spans (chapter 10) during 1.x
- [ ] The registry counts calls for you
:::explain
Measure before you break. If the count is not zero, tell those callers first, or keep the alias a little longer.
:::
:::

:::step{type=deep-dive title="Go deeper: shipping in practice"}
- **Publishing.** The registry's command-line publisher (`mcp-publisher`) logs in (GitHub, or DNS/HTTP proofs for your
  own domain) and publishes `server.json`. Downstream catalogues pull from the registry, typically hourly.
- **Images.** Build in CI, scan the image, run as non-root, keep secrets (the sealing key, the model key) out of the image
  and in the platform's secret store. Spring Boot can build images itself (`mvn spring-boot:build-image`).
- **Configuration per environment.** The same image runs everywhere; addresses, keys and allowed hosts come from the
  environment, as Opsdesk's request-state key, API key and sign-in settings already do.
- **Remote and local.** A registry entry can offer both: the image for people who run Opsdesk themselves over stdio, the
  remote URL for those who use Kaveri Cloud's instance.
- **Changelog.** Every release says what changed, especially what is deprecated and when it goes.
- **Spec and docs:** MCP Registry documentation ("About", "Package types", "Versioning"); MCP specification,
  "Versioning" and the feature lifecycle policy; Semantic Versioning 2.0.0.
:::

:::step{type=recap}
You can now:

- describe a server for an MCP registry in `server.json`: name, version, packages and remotes;
- prove ownership of an image with its label, and know what the public registry will not list;
- keep one version number across the build, the server, the registry entry and the image;
- rename a tool safely: add, deprecate with a clear description, measure, remove in a major release;
- walk a release checklist where every production promise has a check.

**The whole journey.** You started from a working MCP server and toured it. Then you made it a production service: state
that lives in handles and sealed requests instead of sessions, so any copy can answer; lists that change while clients
listen; long work in the background with a way to cancel it. You replaced a shared key with OAuth, then gave every
caller only the tools and the teams it should have. You measured how a real model uses Opsdesk's tools and improved what
it reads, fenced text that comes from outside, traced every tool call, and shipped a release that renames a tool without
breaking anyone. Every behaviour you met in Spring AI 2.1 and the MCP Java SDK, you found in the lab yourself.

Where next: your own systems. Pick the one your team asks about most often, give it three read-only tools, and walk this
checklist before anyone else connects to it.
:::
