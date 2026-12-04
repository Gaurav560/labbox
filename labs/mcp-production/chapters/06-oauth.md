:::step{type=story title="One key for everyone is no key at all"}
Opsdesk's API key stops strangers. It also made every caller the same: the on-call assistant, a script, an
engineer's laptop all present one string, and Opsdesk cannot tell them apart. When an engineer leaves the company, the
only way to lock them out is to change the key for everyone. And the audit question "who rolled back checkout on
Tuesday?" has no answer.

Kaveri Cloud already has a **sign-in service**, as most companies do. People and programs sign in there once; it gives
them a short-lived, signed **access token** that says who they are, what they may do, and **which service** it is for.
Opsdesk's job is only to check tokens, never to see passwords.

The MCP specification's authorization section is built on exactly this: OAuth 2.1, where an MCP server is a **resource
server**. Your folder now has a small sign-in service, `signin/` (Spring Authorization Server, on port 9090), with one
client, the on-call assistant.

:::mission
Replace the shared key with OAuth: publish Opsdesk's Protected Resource Metadata and point every 401 to it; then accept
only tokens signed by the sign-in service, still valid, and made for Opsdesk.
:::
:::

:::step{type=history title="Let the bearer pass"}
On 18 May 1871, during the Paris Commune, an officer at Neuilly wrote a pass for Alix Payen, an ambulance nurse:
"Laisser passer la citoyenne Payen, ambulancière du 153e bataillon, pour se rendre à Paris et revenir": let her pass, to
go to Paris and come back. Two days later another officer checked it and added his own note.

:::photo{src="/lesson-images/mcp-servers/laissez-passer-1871.webp" alt="A small handwritten pass on yellowed paper with a round red stamp, dated Neuilly, May 1871, and signed by the officer on duty" credit="Baillo, officer on duty at Neuilly" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Alix_Payen_Laissez-passer_20_May_1871_Neuilly.jpg"}
Alix Payen's laissez-passer, written at Neuilly on 18 May 1871 and checked on 20 May. Issued by one officer, read by others, for one person, one purpose and one destination.
:::

An access token is that pass. One authority issues it; the guards who read it check the signature and stamp, who it is
for, what it allows, **where** it is valid, and until when. A pass for Paris is no use at another gate.
:::

:::step{type=concept title="Opsdesk as an OAuth resource server" file="06-oauth/src/main/java/com/opsdesk/SecurityConfig.java" line="1-21"}
The roles, as MCP's authorization specification names them:

| Role | Here |
|---|---|
| authorization server | Kaveri Cloud's sign-in service, `http://localhost:9090` |
| client | the on-call assistant (it signs in with client credentials) |
| resource server | Opsdesk: it checks tokens, nothing else |

How does a client that has never seen Opsdesk learn where to sign in? **Protected Resource Metadata** (RFC 9728), which
the MCP specification requires of HTTP servers:

1. The client calls `/mcp` without a token and gets **401** with
   `WWW-Authenticate: Bearer resource_metadata="http://localhost:8080/.well-known/oauth-protected-resource"`.
2. It reads that document: the resource's identifier, its **authorization servers**, the scopes it knows.
3. It signs in at that authorization server, asking for a token **for this resource**, and calls again.

Spring Security 7 does all of step 1 and 2 for you (we found it in the lab's jars): `oauth2ResourceServer(o ->
o.jwt(...).protectedResourceMetadata(...))` serves the document and adds `resource_metadata` to every 401. Captured in
this lab, with the default settings, the document said:

```text
"tls_client_certificate_bound_access_tokens":true
```

That means "tokens are bound to the client's TLS certificate", which Opsdesk does not do. Metadata is a promise to
clients; set it to `false` so it is true.

Opsdesk also stops using sessions and CSRF protection: every request carries its token, and there is no browser form
to protect. The change manager's approval pages stay open for now (`/approvals/**`); chapter 7 is about people.

Check yourself: why must Opsdesk never ask the client for the user's password? (The sign-in service is the only place
passwords go. A resource server that handles passwords becomes a second place to steal them from.)
:::

:::step{type=task task=resource_metadata title="Your turn: a resource server" file="06-oauth/src/main/java/com/opsdesk/SecurityConfig.java" line="9-21"}
1. Delete `ApiKeyFilter.java`: tokens replace the shared key. (The pom now has `spring-boot-starter-security` and
   `spring-boot-starter-oauth2-resource-server`.)
2. In `SecurityConfig`, take the issuer with `@Value("${spring.security.oauth2.resourceserver.jwt.issuer-uri}")` and build:
   CSRF off, sessions `STATELESS`, `/approvals/**` permitted, everything else authenticated, and
   `.oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults()).protectedResourceMetadata(m ->
   m.protectedResourceMetadataCustomizer(b -> b.authorizationServer(issuer).scope("incidents:read")
   .scope("incidents:write").resourceName("Opsdesk, Kaveri Cloud's incident desk").tlsClientCertificateBoundAccessTokens(false))))`.
3. Set the three `spring.security.oauth2.resourceserver.jwt` settings from the next task (issuer and keys are needed to
   start).

Start the sign-in service in a second terminal (`cd /workspace/06-oauth/signin && mvn -q -o spring-boot:run`), restart
Opsdesk, and knock without a token. Captured in this lab with the finished code:

```text
HTTP/1.1 401
WWW-Authenticate: Bearer resource_metadata="http://localhost:8080/.well-known/oauth-protected-resource"
```

and the document for `/mcp`:

```text
{"resource":"http://localhost:8080/mcp","bearer_methods_supported":["header"],"tls_client_certificate_bound_access_tokens":false,"authorization_servers":["http://localhost:9090"],"scopes_supported":["incidents:read","incidents:write"],"resource_name":"Opsdesk, Kaveri Cloud's incident desk"}
```

Then get a token and use it (`modern.sh` now sends `OPSDESK_TOKEN`):

```bash run
cd /workspace/06-oauth && export OPSDESK_TOKEN=$(bash token.sh) && bash modern.sh server/discover
```

Press **Check**. It runs Opsdesk against a stand-in sign-in service that signs tokens for the check.
:::

:::step{type=concept title="Who the token is for" file="06-oauth/signin/src/main/java/com/kaveri/signin/SigninApplication.java" line="17-37"}
A token is checked in four ways, all from settings:

| Check | Setting | Stops |
|---|---|---|
| signature | `jwk-set-uri`: the sign-in service's public keys | forged tokens |
| issuer | `issuer-uri` | tokens from another sign-in service |
| expiry | the token's `exp` (built in) | old, stolen tokens |
| **audience** | `audiences` | tokens made for **another service** |

The last is the one teams forget, and MCP's specification insists on it. Kaveri Cloud's metrics dashboard
(`http://localhost:3000`) also accepts tokens from the same sign-in service. Without an audience check, a token the
assistant got for the dashboard works at Opsdesk too; worse, a malicious server that receives a user's token could
replay it against Opsdesk (the "confused deputy" and "token passthrough" problems in the specification's security
guidance).

The fix has two halves. The client asks for a token **for a resource** (RFC 8707: `resource=http://localhost:8080/mcp`),
and the sign-in service writes that into the token's `aud` claim (the `audienceFromResource` customizer in `signin/`).
Captured in this lab, the claims of a token from `token.sh` (the middle part of the JWT, decoded):

```text
{"sub":"assistant","aud":"http://localhost:8080/mcp","nbf":1796335746,"scope":["incidents:read"],"iss":"http://localhost:9090","exp":1796336046,"iat":1796335746,"jti":"eb9f618f-29d8-466c-90c8-67be4898fb0b"}
```

Five minutes from `iat` to `exp`. The other half is yours: Opsdesk refuses any token whose `aud` is not Opsdesk.

Check yourself: Opsdesk itself calls the model gateway (for `summarise_incident`). Should it forward the engineer's token there?
(No. That is token passthrough: the gateway would accept a token meant for Opsdesk. A server that calls another service
gets its own token for that service.)
:::

:::step{type=task task=audience_check title="Your turn: tokens for Opsdesk only" file="06-oauth/src/main/resources/application.properties" line="50-53"}
In `application.properties`:

```text
spring.security.oauth2.resourceserver.jwt.issuer-uri=http://localhost:9090
spring.security.oauth2.resourceserver.jwt.jwk-set-uri=http://localhost:9090/oauth2/jwks
spring.security.oauth2.resourceserver.jwt.audiences=http://localhost:8080/mcp
```

Restart Opsdesk, and try a token made for the dashboard:

```bash run
cd /workspace/06-oauth && curl -s -i -X POST localhost:8080/mcp -H 'Content-Type: application/json' -H "Authorization: Bearer $(bash token.sh incidents:read http://localhost:3000)" -d '{}' | grep -E '^HTTP|^WWW'
```

Captured in this lab with the finished code:

```text
HTTP/1.1 401
WWW-Authenticate: Bearer error="invalid_token", error_description="An error occurred while attempting to decode the Jwt: The aud claim is not valid", error_uri="https://tools.ietf.org/html/rfc6750#section-3.1", resource_metadata="http://localhost:8080/.well-known/oauth-protected-resource"
```

Press **Check**. It presents a dashboard token, a token with no audience, an expired one, and one signed with a key the
sign-in service never published, then a good one.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
An MCP client has never heard of Opsdesk's sign-in service. How does it find it?
:::
- [ ] It must be configured by hand in every client
- [x] From the 401's `resource_metadata` link, whose document lists the authorization servers
- [ ] Opsdesk forwards the client's password to the sign-in service
:::explain
That is what Protected Resource Metadata is for. The client then uses the authorization server's own metadata to find
its token endpoint, and registers or identifies itself as the specification describes.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A token is signed by the right sign-in service, not expired, and has `aud` `http://localhost:3000`. Should Opsdesk accept
it?
:::
- [ ] Yes: the signature proves it is genuine
- [x] No: it is genuine, but made for another service
- [ ] Only for read-only tools
:::explain
A genuine pass for Paris does not open another gate. Without the audience check, any token from the company's sign-in
service would work everywhere, and one leaked token would open every service.
:::
:::

:::step{type=deep-dive title="Go deeper: OAuth for MCP in practice"}
- **People, not only programs.** The assistant here uses client credentials (a program signing in as itself). For an
  engineer using an assistant, clients use the authorization code flow with PKCE, in a browser; Opsdesk's side is the
  same: check the token.
- **Client registration.** MCP's 2025-11-25 authorization spec describes Client ID Metadata Documents and dynamic client
  registration; the 2026-07-28 revision deprecates dynamic registration in favour of the metadata documents.
- **Short tokens, refresh elsewhere.** Five-minute tokens limit the damage of a leak; the client refreshes them with
  the sign-in service, never with Opsdesk.
- **`mcp-server-security`.** The Spring AI community project packages these settings for MCP servers (and API keys).
  Knowing the plain Spring Security setup first makes it easy to read.
- **HTTPS.** Tokens are bearer credentials: anyone holding one can use it until it expires. Outside localhost, only over
  TLS.
- **Spec and docs:** MCP specification 2025-11-25 and 2026-07-28, "Authorization" and "Security best practices" (token
  passthrough, confused deputy); RFC 9728 (Protected Resource Metadata); RFC 8707 (Resource Indicators); Spring Security,
  "OAuth 2.0 Resource Server JWT".
:::

:::step{type=recap}
You can now:

- describe MCP's OAuth roles: authorization server, client, resource server;
- make a Spring server a resource server, and serve Protected Resource Metadata from Spring Security;
- point every 401 to the metadata, and keep the metadata truthful;
- validate signature, issuer, expiry and audience, and explain token passthrough and the confused deputy;
- get a token for a resource with RFC 8707's `resource` parameter.

Next, chapter 7: what each caller may do (scopes), and what each team may see.
:::
