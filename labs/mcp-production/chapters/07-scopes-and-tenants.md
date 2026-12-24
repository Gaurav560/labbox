:::step{type=story title="Signed in is not the same as allowed"}
Since chapter 6, Opsdesk knows **who** calls. It still lets every caller do everything. Kaveri Cloud's on-call assistant has
a token that says `incidents:read`, and nobody looks at that word: it can acknowledge incidents and draft rollbacks. A growth
engineer could acknowledge a payments incident at 3 a.m. and the payments team would believe someone was on it. And the
change-stop switch from chapter 4 opens for any signed-in caller.

Two questions remain, and they are different:

1. **What kind of thing may this caller do?** Read, change incidents, or run the platform? That is the token's
   **scopes**, granted by the sign-in service.
2. **Whose things?** Even an engineer allowed to change incidents should change only **their own team's**. Kaveri Cloud's
   teams share one Opsdesk; to each of them it must look as if it were theirs alone. That is **tenant isolation**.

:::mission
Require the right scope for each tool and for the change-stop switch, with a 403 that tells the client what to ask for;
then let engineers act only on their own team's incidents and services, and keep each engineer's drafts their own.
:::
:::

:::step{type=history title="Two keys for one box"}
A bank's safe deposit vault is shared by hundreds of customers, and each box opens with **two keys**: the bank's guard
key, which only the bank's staff hold, and the customer's own key, which fits that one box. The bank decides who may
enter the vault; the customer's key decides which box opens.

:::photo{src="/lesson-images/mcp-servers/safe-deposit-vault-1908.webp" alt="A massive round steel vault door standing open next to its circular doorway, with barred gates inside leading to the safe deposit boxes" credit="The Cleveland Trust Company (book of 1908)" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Safe_deposit_vault_1908.jpg"}
The door to the safe deposit vault of the Cleveland Trust Company, Cleveland, Ohio, photographed in 1908. One vault for every customer; inside, every box is someone's alone.
:::

Opsdesk gets the same two layers: scopes decide which kinds of request get in at all; the team and the owner decide
which incidents and drafts a request may touch.
:::

:::step{type=concept title="Scopes per tool, and step-up" file="07-scopes-and-tenants/src/main/java/com/opsdesk/SecurityConfig.java" line="1-48"}
Opsdesk has three scopes. The sign-in service decides who may have which:

| Scope | Allows | Given to |
|---|---|---|
| `incidents:read` | every read tool and resource | everyone, the assistant included |
| `incidents:write` | `acknowledge_incident`, `draft_rollback`, `rollback_deploy`, `cancel_job` | on-call engineers |
| `opsdesk:admin` | the change-stop switch (`/admin/**`) | the platform lead |

Spring turns each scope of a token into an **authority**, a right with a name: `SCOPE_` plus the scope. So the rule for the switch
is `requestMatchers("/admin/**").hasAuthority("SCOPE_opsdesk:admin")`.

Where to check the tools? On the 2026-07-28 protocol, every `tools/call` carries its tool's name in the `Mcp-Name` header, and
Opsdesk refuses a request whose header disagrees with its body (error -32020). So Spring Security can decide before MCP runs, by
that header. A request matcher may be any function that takes the request and answers yes or no. Two traps wait there:

1. **Most requests have no such header.** `tools/list` and `server/discover` name no tool, so `getHeader("Mcp-Name")` returns
   `null`. And `Set.of(...).contains(null)` does not answer "no": it throws a `NullPointerException`, and nobody can list the tools.
2. **The name may be encoded.** A header can carry only simple characters. For all others, MCP wraps the value like this:
   `=?base64?`, the name in base64, `?=`. MCP unwraps it before it compares and before it runs the tool, and the specification says
   that everyone who looks at this header MUST do the same.

The second trap is a hole that is easy to miss. The first version of this course's own code compared the header as it came. This is
what the read-only assistant got, once with the plain name and once with the same name wrapped:

```text
Mcp-Name: acknowledge_incident
HTTP/1.1 403
{"error":"This needs the scope incidents:write. Ask the sign-in service for a token with it."}

Mcp-Name: =?base64?YWNrbm93bGVkZ2VfaW5jaWRlbnQ=?=
HTTP/1.1 200
INC-2044 acknowledged by assistant.
```

The rule saw a name that it did not know and let the request pass as reading. MCP saw `acknowledge_incident` and ran it. The lesson
goes beyond this header: a check in front of a program must read the request **exactly as the program will**. So use the same
decoder as MCP does. It is in the SDK: `McpHeaderDecoder.decodeValue(header)` returns the plain name for both forms, and `null` when
the wrapping is broken (MCP refuses such a request).

Check yourself: why not check scopes inside each tool method instead? (You can, and for rules that depend on data you
must. But a rule that depends only on the tool's name is best kept in one place, before any tool code runs.)
:::

:::step{type=example title="Worked example: the dashboard says which scope is missing"}
When a token lacks a scope, the specification's answer is **step-up authorization**: refuse with **403**, and name the scope in the
`WWW-Authenticate` header. The client then goes back to the sign-in service for a token with that scope, if the person or program
may have it. Spring's own answer is a 403 too, but it only says that "higher privileges" are needed. To name the scope you write an
`accessDeniedHandler`.

Only to read; it is not in your project. The metrics dashboard of chapter 6 lets everyone with `metrics:read` look at numbers, and
asks for `metrics:write` to delete them:

```java
.authorizeHttpRequests(a -> a
        .requestMatchers("/health").permitAll()
        .requestMatchers(r -> r.getMethod().equals("DELETE")).hasAuthority("SCOPE_metrics:write")
        .anyRequest().hasAuthority("SCOPE_metrics:read"))
.oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults())
        .accessDeniedHandler((request, response, e) -> {
            response.setStatus(403);
            response.setHeader("WWW-Authenticate", "Bearer error=\"insufficient_scope\", scope=\"metrics:write\"");
            response.setContentType("application/json");
            response.getWriter().write("{\"error\":\"Deleting needs the scope metrics:write.\"}");
        })
```

A token with `metrics:read` reads the numbers, and then tries to delete them:

```text
HTTP/1.1 200
checkout 97.2

HTTP/1.1 403
WWW-Authenticate: Bearer error="insufficient_scope", scope="metrics:write"
{"error":"Deleting needs the scope metrics:write."}
```

1. The rules are read from top to bottom, and the first one that fits decides. `anyRequest()` comes last.
2. The second rule has a function as its matcher. It gets the request (an `HttpServletRequest`) and looks at its method.
3. The handler gets the request, the response and the exception. It writes the answer: the status, the header, a short body. Spring
   calls it only for callers with a valid token; a caller without one still gets the 401.
4. The dashboard is refused in one case only, so it names one scope. Opsdesk has three: its handler must work out which one **this**
   request needed.
:::

:::step{type=task task=tool_scopes title="Your turn: scopes" file="07-scopes-and-tenants/src/main/java/com/opsdesk/SecurityConfig.java" line="17-48"}
In `SecurityConfig`, let the scope decide:

| Request | Needs |
|---|---|
| the approval pages, `/approvals/**` | nothing, as before |
| the change-stop switch, `/admin/**` | `opsdesk:admin` |
| a call of one of the four write tools | `incidents:write` |
| anything else | `incidents:read` |

Whether a request calls a write tool is a question that your rule asks, and your handler too. So give it a method of its own, which
takes the `HttpServletRequest`, and mind the two traps. The decoder is in the package
`io.modelcontextprotocol.modern.server.transport`.

A request without its scope gets **403** and a `WWW-Authenticate` header with three things in it:

- `error="insufficient_scope"`;
- `scope="..."`, the scope that this request needs;
- `resource_metadata="..."`, the same link to the metadata as in chapter 6's 401. You can build it from `request.getScheme()`,
  `getServerName()` and `getServerPort()`.

Add a short JSON body for people who read along. And the metadata lists Opsdesk's scopes: there are three now.

Press **Check**. It reads with a read token, tries each write tool with it (with the plain name, and with the wrapped one), reads
with a token that has no read scope, and tries the switch with an engineer's token and with the lead's.
:::

:::step{type=try title="Try it: refused, and told why"}
Stop the programs of chapter 6 (**Ctrl+C** in both terminals): this chapter has its own sign-in service, with more clients.
`payments-oncall` and `growth-oncall` are the engineers on call of two teams, with a `team` in their tokens, and `platform-lead` may
use the switch. The assistant is still there. Start the sign-in service in the first terminal:

```bash run
cd /workspace/07-scopes-and-tenants/signin && mvn -q -o spring-boot:run
```

Start Opsdesk in the second:

```bash run
rm -rf /tmp/opsdesk-shared && cd /workspace/07-scopes-and-tenants && mvn -q -o spring-boot:run
```

In the third, be the assistant and call a write tool, first with the plain name and then with the wrapped one. `modern.sh` shows the
status line and `WWW-Authenticate` when an answer is not 200:

```bash run
cd /workspace/07-scopes-and-tenants && export OPSDESK_TOKEN=$(bash token.sh)
ACK='{"name":"acknowledge_incident","arguments":{"id":"INC-2044","engineer":"assistant"}}'
bash modern.sh tools/call "$ACK" acknowledge_incident
bash modern.sh tools/call "$ACK" "=?base64?$(printf acknowledge_incident | base64)?="
```

```text
HTTP/1.1 403 
WWW-Authenticate: Bearer error="insufficient_scope", scope="incidents:write", resource_metadata="http://localhost:8080/.well-known/oauth-protected-resource"
{"error":"This needs the scope incidents:write. Ask the sign-in service for a token with it."}
HTTP/1.1 403 
WWW-Authenticate: Bearer error="insufficient_scope", scope="incidents:write", resource_metadata="http://localhost:8080/.well-known/oauth-protected-resource"
{"error":"This needs the scope incidents:write. Ask the sign-in service for a token with it."}
```

A client that reads this knows what to ask the sign-in service for. The assistant asks, and the sign-in service says no. The
engineer on call for payments may have the scope. `as.sh` signs in as the client that you name and calls one tool:

```bash run
cd /workspace/07-scopes-and-tenants
bash token.sh "incidents:read incidents:write"
bash as.sh payments-oncall acknowledge_incident '{"id":"INC-2041","engineer":"meera"}'
```

```text
The sign-in service gave no token: {"error":"invalid_scope"}
isError false: INC-2041 acknowledged by meera.
```

The scope is right, so the call reaches the tool. But nothing stops this engineer from acknowledging another team's incidents too.
That is the next question.
:::

:::step{type=concept title="Teams and owners" file="07-scopes-and-tenants/src/main/java/com/opsdesk/Caller.java" line="1-27"}
Scopes cannot say "only payments incidents": they are the same for every incident. Rules about **which** data need the
data, so they live in the tools. Two helpers are ready:

- `Caller` reads the current token: `subject()` (who) and `team()` (the `team` claim). We checked in this lab that tools
  run on the request's own thread, so Spring Security's context holds the caller there.
- `Teams.owner(service)` says which team owns a service: checkout and payments-api are payments', search is growth's,
  notifications and storefront are platform's.

These are the claims of a payments engineer's token that matter here:

```text
{"sub":"payments-oncall","team":"payments","scope":["incidents:read","incidents:write"]}
```

Three rules:

| Action | Allowed when |
|---|---|
| acknowledge an incident | the caller's team is the **incident's** team (INC-2043 is on checkout but belongs to growth) |
| draft a rollback | the caller's team **owns the service** |
| read or carry out a draft | the caller **made** it (drafts now store their owner, the token's subject) |

The last one keeps chapter 2's promise. And for someone else's draft, say exactly what you say for one that does not
exist: telling a stranger "that draft is meera's" already tells them it exists.

`team()` returns an `Optional<String>`, because a token may have no team: the assistant's has none. An `Optional` is a box around a
value, and a box never equals what is in it: `caller.team().equals("platform")` compiles, and is always false. Look inside the box:

```java
boolean fromPlatform = caller.team().filter(team -> team.equals("platform")).isPresent();
```

`filter` keeps the value only if the test holds. An empty box stays empty, so a caller without a team never passes.

A colleague has already done the same work for chapter 5's jobs. Look at `mine(...)` in `ExportJobs`: a job belongs to the
engineer who started it, and for everybody else its id is unknown.

Check yourself: a token with no `team` claim (the assistant) asks to acknowledge an incident. What should
happen? (Refused: no team, no incidents. Here the scope check already stops it, and the team rule would too: two locks.)
:::

:::step{type=task task=team_isolation title="Your turn: each team its own" file="07-scopes-and-tenants/src/main/java/com/opsdesk/RollbackDrafts.java" line="50-70"}
Teach the tools the three rules. Every refusal is a `Results.error`, and changes nothing:

| Where | Refuse when | The answer says |
|---|---|---|
| `acknowledgeIncident`, in `IncidentTools` | the incident belongs to another team (`i.team()`) | whose incident it is |
| `draftRollback`, in `RollbackDrafts` | the service belongs to another team (`Teams.owner`) | whose service it is |
| everywhere a handle comes in, in `RollbackDrafts` | somebody else made the draft (`owner()` of the draft) | what it says for an unknown handle |

"Everywhere" is the word to watch in the third line. Reading somebody's draft is a leak; carrying it out is a rollback in production.
Find every place where this class looks up a draft by its handle.

Press **Check**. It acts as two payments engineers and a growth engineer. One of them will try to carry out a draft that is not theirs.
:::

:::step{type=try title="Try it: two teams, one Opsdesk"}
Restart Opsdesk in the second terminal (**Ctrl+C**, then the same command):

```bash run
rm -rf /tmp/opsdesk-shared && cd /workspace/07-scopes-and-tenants && mvn -q -o spring-boot:run
```

In the third terminal, be both engineers:

```bash run
cd /workspace/07-scopes-and-tenants
bash as.sh growth-oncall acknowledge_incident '{"id":"INC-2041","engineer":"arjun"}'
bash as.sh payments-oncall acknowledge_incident '{"id":"INC-2041","engineer":"meera"}'
bash as.sh payments-oncall draft_rollback '{"service":"STOREFRONT","reason":"INC-2041 card timeouts"}'
```

```text
isError true: INC-2041 belongs to the payments team; only its engineers may acknowledge it.
isError false: INC-2041 acknowledged by meera.
isError true: storefront belongs to the platform team; only its engineers may roll it back. Nothing was drafted.
```

INC-2041 and checkout are payments', storefront is not. Now payments drafts a rollback of its own service, and growth gets hold of the
handle:

```bash run
cd /workspace/07-scopes-and-tenants
bash as.sh payments-oncall draft_rollback '{"service":"CHECKOUT","reason":"INC-2041 card timeouts"}' | tee /tmp/draft.txt
HANDLE=$(grep -o 'rb_[A-Za-z0-9_-]*' /tmp/draft.txt | head -1)
bash as.sh payments-oncall draft_status "{\"handle\":\"$HANDLE\"}"
bash as.sh growth-oncall draft_status "{\"handle\":\"$HANDLE\"}"
bash as.sh growth-oncall rollback_deploy "{\"handle\":\"$HANDLE\"}"
```

```text
isError false: Draft rb_PuqDCVdgDVR2uyUi-4jB1g: roll checkout back from v413 to v412 (INC-2041 card timeouts). Nothing has changed yet. The draft is valid until 2026-12-23T22:27:39Z.
isError false: Draft rb_PuqDCVdgDVR2uyUi-4jB1g: roll checkout back from v413 to v412 (INC-2041 card timeouts). Valid until 2026-12-23T22:27:39Z.
isError true: No draft rb_PuqDCVdgDVR2uyUi-4jB1g. Drafts last 10 minutes; make a new one with draft_rollback.
isError true: No draft rb_PuqDCVdgDVR2uyUi-4jB1g. Drafts last 10 minutes; make a new one with draft_rollback.
```

To growth, the draft does not exist: not to read, and not to carry out.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A scope rule compares the `Mcp-Name` header, as it came, with the names of the write tools. A caller with a read token wraps
`rollback_deploy` as `=?base64?...?=`. What happens?
:::
- [x] The rule finds no write tool in that text, and MCP unwraps the name and runs the tool
- [ ] Opsdesk refuses the request, because the header does not agree with the body
- [ ] The rule sees the real name, because Spring decodes the headers of a request
:::explain
MCP decodes the name before it compares it with the body, so for MCP all is well. The rule must decode it the same way. Then the
request gets 403 before MCP runs, with `insufficient_scope` and the scope to ask for.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does Opsdesk answer "No draft" for another engineer's draft, rather than "this draft is not yours"?
:::
- [ ] The draft is really gone: a question from a stranger deletes it
- [ ] The specification fixes the words of this answer for every server
- [x] "Not yours" would tell a stranger that the draft exists
:::explain
The same idea as chapter 2's unknown handles and `runbook_file`'s path errors: a refusal should not leak what it protects.
:::
:::

:::step{type=deep-dive title="Go deeper: authorization in practice"}
- **Per-user tool lists.** A read-only caller still sees write tools in `tools/list` and is refused when it calls them.
  You could filter the list per caller instead; then the list depends on who asks, and its cache scope must be
  `private`.
- **Rate limits per caller.** With identities, limits can be per subject or per team (so one runaway agent cannot use up
  the archive's capacity). A bucket per subject in a shared store (Redis) works across copies. Opsdesk has no such limit yet.
- **Audit.** Log who did what (`subject`, `team`, the tool, the incident), not the token. Chapter 10 records every tool call as
  a trace; the subject is a good thing to add there.
- **Where rules live.** Coarse rules (scopes) in the filter chain; rules about data in the service code, close to the
  data, and tested (MCP client tests can carry tokens too, with Spring Security's test support).
- **The approval pages.** The change manager's pages are still open; in production they sit behind the company's
  browser sign-in (OAuth login, the authorization code flow), with their own role.
- **Spec and docs:** MCP specification 2026-07-28, "Authorization" ("Scope Challenge Handling" and "Step-Up Authorization
  Flow") and "Streamable HTTP" ("Value Encoding", for the header); RFC 6750 (bearer tokens, `insufficient_scope`); Spring
  Security, "Authorize HttpServletRequests" and "OAuth 2.0 Resource Server".
:::

:::step{type=recap}
You can now:

- give each tool a scope, and check it before MCP runs using the 2026 `Mcp-Name` header, read as MCP reads it;
- answer a missing scope with 403 `insufficient_scope` naming the scope, so clients can step up;
- read the caller's subject and team from the token inside a tool;
- isolate teams and owners in the data rules, and refuse without leaking what exists.

That ends Part 2. Next, Part 3, chapter 8: measuring whether a model uses Opsdesk's tools well, and making it better.
:::
