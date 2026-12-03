:::step{type=story title="Signed in is not the same as allowed"}
Since chapter 23, Opsdesk knows **who** calls. It still lets every caller do everything. The read-only on-call assistant
from chapter 15 has a token; with it, it could acknowledge incidents and draft rollbacks, if it simply asked. A growth
engineer could acknowledge a payments incident at 3 a.m. and the payments team would believe someone was on it. And the
change-stop switch from chapter 20 opens for any signed-in caller.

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

:::step{type=concept title="Scopes per tool, and step-up" file="24-scopes-and-tenants/src/main/java/com/opsdesk/SecurityConfig.java" line="1-42"}
Opsdesk's scopes, already listed in its metadata since chapter 23:

| Scope | Allows | Given to |
|---|---|---|
| `incidents:read` | every read tool and resource | everyone, the assistant included |
| `incidents:write` | `acknowledge_incident`, `draft_rollback`, `rollback_deploy`, `cancel_job` | on-call engineers |
| `opsdesk:admin` | the change-stop switch (`/admin/**`) | the platform lead |

Where to check? On the 2026-07-28 protocol, every `tools/call` carries its tool's name in the `Mcp-Name` header, and
Opsdesk already refuses a request whose header disagrees with its body (chapter 17's -32020). So Spring Security can
decide before MCP runs, with an ordinary request matcher:
`requestMatchers(r -> WRITE_TOOLS.contains(r.getHeader("Mcp-Name"))).hasAuthority("SCOPE_incidents:write")`. Spring turns
each scope in the token into an authority named `SCOPE_` plus the scope.

When a token lacks a scope, the specification's answer is **step-up authorization**: refuse with 403 and
`WWW-Authenticate: Bearer error="insufficient_scope", scope="incidents:write"`, and the client goes back to the sign-in
service for a token with that scope (if the person or program may have it). We tried Spring's default handler in this lab:

```text
HTTP/1.1 403
WWW-Authenticate: Bearer error="insufficient_scope", error_description="The request requires higher privileges than provided by the access token.", error_uri="https://tools.ietf.org/html/rfc6750#section-3.1"
```

It says "more" but not **which** scope. Opsdesk's own `accessDeniedHandler` names it.

The sign-in service in `signin/` now has team clients: `payments-oncall` and `growth-oncall` (read and write, with a
`team` claim), and `platform-lead` (read and admin). `token.sh` picks one with `OPSDESK_CLIENT`.

Check yourself: why not check scopes inside each tool method instead? (You can, and for rules that depend on data you
must. But a rule that depends only on the tool's name is best kept in one place, before any tool code runs.)
:::

:::step{type=task task=tool_scopes title="Your turn: scopes" file="24-scopes-and-tenants/src/main/java/com/opsdesk/SecurityConfig.java" line="23-42"}
In `SecurityConfig`:

1. A set `WRITE_TOOLS` with the four write tools.
2. Rules in this order: `/approvals/**` permitted; `/admin/**` needs `SCOPE_opsdesk:admin`; a request whose `Mcp-Name` is in
   `WRITE_TOOLS` needs `SCOPE_incidents:write`; anything else needs `SCOPE_incidents:read`.
3. An `accessDeniedHandler` on `oauth2ResourceServer`: status 403, and
   `WWW-Authenticate: Bearer error="insufficient_scope", scope="<the scope needed>", resource_metadata="<base>/.well-known/oauth-protected-resource"`,
   with a short JSON body.
4. Add `opsdesk:admin` to the scopes in the metadata.

Start `signin/` and Opsdesk, and call a write tool with the assistant's read-only token. Captured in this lab with the
finished code:

```text
HTTP/1.1 403
WWW-Authenticate: Bearer error="insufficient_scope", scope="incidents:write", resource_metadata="http://localhost:8080/.well-known/oauth-protected-resource"
{"error":"This needs the scope incidents:write. Ask the sign-in service for a token with it."}
```

Press **Check**. It tries reading and writing with read tokens, reading with a token that has no read scope, and the
switch with an engineer's token and the lead's.
:::

:::step{type=concept title="Teams and owners" file="24-scopes-and-tenants/src/main/java/com/opsdesk/Caller.java" line="1-27"}
Scopes cannot say "only payments incidents": they are the same for every incident. Rules about **which** data need the
data, so they live in the tools. Two helpers are ready:

- `Caller` reads the current token: `subject()` (who) and `team()` (the `team` claim). We checked in this lab that tools
  run on the request's own thread, so Spring Security's context holds the caller there.
- `Teams.owner(service)` says which team owns a service: checkout and payments-api are payments', search is growth's,
  notifications and storefront are platform's.

Captured in this lab, the claims of a payments engineer's token:

```text
{"sub":"payments-oncall","team":"payments","scope":["incidents:read","incidents:write"]}
```

Three rules:

| Action | Allowed when |
|---|---|
| acknowledge an incident | the caller's team is the **incident's** team (INC-2043 is on checkout but belongs to growth) |
| draft a rollback | the caller's team **owns the service** |
| read or carry out a draft | the caller **made** it (drafts now store their owner, the token's subject) |

The last one keeps chapter 18's promise. And for someone else's draft, say exactly what you say for one that does not
exist: telling a stranger "that draft is meera's" already tells them it exists.

Check yourself: a token with no `team` claim (the read-only assistant) asks to acknowledge an incident. What should
happen? (Refused: no team, no incidents. Here the scope check already stops it, and the team rule would too: two locks.)
:::

:::step{type=task task=team_isolation title="Your turn: each team its own" file="24-scopes-and-tenants/src/main/java/com/opsdesk/RollbackDrafts.java" line="50-70"}
1. In `IncidentTools.acknowledgeIncident` (at its TODO): unless `caller.team()` equals `i.team()`, return
   `Results.error` saying which team the incident belongs to.
2. In `RollbackDrafts.draftRollback`: unless `caller.team()` equals `Teams.owner(service.id())`, refuse, and draft nothing.
3. In `RollbackDrafts`, add `mine(handle)`: `drafts.find(handle)` filtered to drafts whose `owner()` is
   `caller.subject()`. Use it in `draftStatus` and in `problem(...)` instead of `drafts.find`, so another caller's draft
   is "No draft ...".

Captured in this lab with the finished code and real tokens: growth acknowledges INC-2041, payments does, payments drafts
a storefront rollback, and growth asks about payments' checkout draft:

```text
{"text":"INC-2041 belongs to the payments team; only its engineers may acknowledge it.","isError":true}
{"text":"INC-2041 acknowledged by meera.","isError":false}
{"text":"storefront belongs to the platform team; only its engineers may roll it back. Nothing was drafted.","isError":true}
{"text":"No draft rb_UFKzmz8Rr2x5E60VU0Nv4A. Drafts last 10 minutes; make a new one with draft_rollback.","isError":true}
```

Press **Check**. It acts as two payments engineers and a growth engineer.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A read-only token calls `rollback_deploy`. Where is it stopped, and how does the client learn what to do?
:::
- [ ] In the tool, with an error result
- [x] Before MCP runs, with 403 and `insufficient_scope`, `scope="incidents:write"`
- [ ] It is not stopped; the confirmation step will catch it
:::explain
The `Mcp-Name` header names the tool, so the scope rule runs in Spring Security's filter. The named scope lets a client
ask the sign-in service for a stronger token, or tell the person they lack the right.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does Opsdesk answer "No draft" for another engineer's draft, rather than "this draft is not yours"?
:::
- [ ] It is shorter
- [x] "Not yours" confirms the draft exists; "No draft" gives a stranger nothing to work with
- [ ] The specification requires that exact text
:::explain
The same idea as chapter 18's unknown handles and chapter 13's path errors: a refusal should not leak what it protects.
:::
:::

:::step{type=deep-dive title="Go deeper: authorization in practice"}
- **Per-user tool lists.** A read-only caller still sees write tools in `tools/list` and is refused when it calls them.
  You could filter the list per caller instead; then the list depends on who asks, and its cache scope must be
  `private` (chapter 17).
- **Rate limits per caller.** With identities, limits can be per subject or per team (so one runaway agent cannot use up
  the archive's capacity). A bucket per subject in a shared store (Redis) works across copies.
- **Audit.** Log who did what (`subject`, `team`, the tool, the incident), not the token. Chapter 27 puts the subject on
  each trace.
- **Where rules live.** Coarse rules (scopes) in the filter chain; rules about data in the service code, close to the
  data, and tested (chapter 16's tests can carry tokens too, with Spring Security's test support).
- **The approval pages.** The change manager's pages are still open; in production they sit behind the company's
  browser sign-in (OAuth login, the authorization code flow), with their own role.
- **Spec and docs:** MCP specification 2025-11-25, "Authorization" (scope challenge and step-up); RFC 6750 (bearer
  tokens, `insufficient_scope`); Spring Security, "Authorize HttpServletRequests" and "OAuth 2.0 Resource Server".
:::

:::step{type=recap}
You can now:

- give each tool a scope, and check it before MCP runs using the 2026 `Mcp-Name` header;
- answer a missing scope with 403 `insufficient_scope` naming the scope, so clients can step up;
- read the caller's subject and team from the token inside a tool;
- isolate teams and owners in the data rules, and refuse without leaking what exists.

That ends Part 5. Next, Part 6, chapter 25: measuring whether a model uses Opsdesk's tools well, and making it better.
:::
