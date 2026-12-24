:::step{type=story title="One key for everyone is no key at all"}
Opsdesk's API key stops strangers. It also made every caller the same: the on-call assistant, a script, an
engineer's laptop all present one string, and Opsdesk cannot tell them apart. When an engineer leaves the company, the
only way to lock them out is to change the key for everyone. And the audit question "who rolled back checkout on
Tuesday?" has no answer.

Kaveri Cloud already has a **sign-in service**, as most companies do. People and programs sign in there once; it gives
them a short-lived, signed **access token** that says who they are, what they may do, and **which service** it is for.
Opsdesk's job is only to check tokens, never to see passwords.

The MCP specification's authorization section is built on exactly this: OAuth 2.1, where an MCP server is a **resource
server**. Your folder now has a small sign-in service, `signin/` (Spring Authorization Server, on port 9090). It knows one
client: Kaveri Cloud's on-call assistant, an AI assistant that may read incidents and nothing else.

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

:::step{type=concept title="Opsdesk as an OAuth resource server" file="06-oauth/src/main/java/com/opsdesk/SecurityConfig.java" line="1-25"}
The roles, as MCP's authorization specification names them:

| Role | Here |
|---|---|
| authorization server | Kaveri Cloud's sign-in service, `http://localhost:9090` |
| client | the on-call assistant (it signs in with its own name and secret, called client credentials) |
| resource server | Opsdesk: it checks tokens, nothing else |

How does a client that has never seen Opsdesk learn where to sign in? With **Protected Resource Metadata** (RFC 9728), a small
JSON document that the MCP specification requires of HTTP servers:

1. The client calls `http://localhost:8080/mcp` without a token and gets **401** with
   `WWW-Authenticate: Bearer resource_metadata="http://localhost:8080/.well-known/oauth-protected-resource"`.
2. It follows that link. The document names the **resource** it is about, the **authorization servers** to sign in at, and the
   scopes the resource knows.
3. It signs in at that authorization server, asking for a token **for this resource**, and calls again.

Between steps 2 and 3 the client must check one thing: the `resource` in the document has to be exactly the address that it
called. RFC 9728 says that a client must not use the document otherwise. Without this rule, a hostile server could hand out
a document about somebody else's service and collect tokens for it.

Spring Security 7 serves the document and adds the link to every 401. But it can only guess what is in it. With its default
settings, the document for Opsdesk said, captured in this lab:

```text
{"resource":"http://localhost:8080","bearer_methods_supported":["header"],"tls_client_certificate_bound_access_tokens":true}
```

It names no sign-in service, and two of its three statements are false for Opsdesk:

- `resource`: Spring takes it from the address of the document. Clients call `http://localhost:8080/mcp`, so a careful client
  throws this document away.
- `tls_client_certificate_bound_access_tokens`: it promises that a token works only together with its owner's TLS certificate.
  Opsdesk does no such thing.

Metadata is a promise to clients. You will write one that is true.

Opsdesk also stops using sessions and CSRF protection (CSRF is an attack in which another web page makes a signed-in browser
send a request; Spring stops it with a secret in every form). Here every request carries its own token, and a browser does not
add tokens by itself. The change manager's approval pages stay open for now (`/approvals/**`); chapter 7 is about people.

Check yourself: why must Opsdesk never ask the client for the user's password? (The sign-in service is the only place
passwords go. A resource server that handles passwords becomes a second place to steal them from.)
:::

:::step{type=try title="Try it: what the sign-in service tells about itself"}
Stop the Opsdesk of the chapter before (**Ctrl+C** in its terminal). In this chapter two programs run, so you need a terminal
for each, and a third one for commands. Start the sign-in service in the first:

```bash run
cd /workspace/06-oauth/signin && mvn -q -o spring-boot:run
```

A sign-in service publishes a document too, at a fixed address. Look at it from another terminal, only at the three lines that
matter today:

```bash run
curl -s localhost:9090/.well-known/oauth-authorization-server | jq '{issuer, token_endpoint, jwks_uri}'
```

```text
{
  "issuer": "http://localhost:9090",
  "token_endpoint": "http://localhost:9090/oauth2/token",
  "jwks_uri": "http://localhost:9090/oauth2/jwks"
}
```

The **issuer** is its name, and every token repeats it. Clients get tokens at the token endpoint. And `jwks_uri` has its public
keys: with them, everyone can check that a token was signed here, and nobody can sign one.
:::

:::step{type=example title="Worked example: the metrics dashboard checks tokens"}
Only to read; it is not in your project. Kaveri Cloud has a second service that takes tokens from the same sign-in service, a
metrics dashboard on `http://localhost:3000`. Its `/health` page is open to everybody. This is its configuration:

```java
@Configuration
public class MetricsSecurity {

    private final String issuer;

    public MetricsSecurity(@Value("${spring.security.oauth2.resourceserver.jwt.issuer-uri}") String issuer) {
        this.issuer = issuer;
    }

    @Bean
    SecurityFilterChain chain(HttpSecurity http) throws Exception {
        return http
                .csrf(c -> c.disable())
                .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .authorizeHttpRequests(a -> a.requestMatchers("/health").permitAll().anyRequest().authenticated())
                .oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults())
                        .protectedResourceMetadata(m -> m.protectedResourceMetadataCustomizer(b -> b
                                .resource("http://localhost:3000")
                                .authorizationServer(issuer)
                                .scope("metrics:read")
                                .resourceName("Kaveri Cloud's metrics dashboard")
                                .tlsClientCertificateBoundAccessTokens(false))))
                .build();
    }
}
```

We asked it for its metrics without a token, and followed the link:

```text
HTTP/1.1 401
WWW-Authenticate: Bearer resource_metadata="http://localhost:3000/.well-known/oauth-protected-resource"
{"resource":"http://localhost:3000","bearer_methods_supported":["header"],"tls_client_certificate_bound_access_tokens":false,"authorization_servers":["http://localhost:9090"],"scopes_supported":["metrics:read"],"resource_name":"Kaveri Cloud's metrics dashboard"}
```

1. `authorizeHttpRequests` has the rules, read from top to bottom: `/health` is open, everything else needs a valid token.
2. `oauth2ResourceServer(o -> o.jwt(...))` makes this a resource server. JWT is the token's format: a signed piece of JSON.
3. `protectedResourceMetadataCustomizer` gets a builder `b`. Each call on it becomes one entry of the document. Compare the two.
4. The issuer comes from the settings, so it is written down in one place only.
:::

:::step{type=task task=resource_metadata title="Your turn: a resource server" file="06-oauth/src/main/java/com/opsdesk/SecurityConfig.java" line="13-25"}
Tokens replace the shared key. There are three things to do.

**1. The key goes.** Delete `ApiKeyFilter.java`, and in `application.properties` the setting `opsdesk.api-key` with its comment:

```bash run
rm /workspace/06-oauth/src/main/java/com/opsdesk/ApiKeyFilter.java
```

**2. Opsdesk learns whom to trust.** Spring reads the issuer and the address of its keys from two settings,
`spring.security.oauth2.resourceserver.jwt.issuer-uri` and `spring.security.oauth2.resourceserver.jwt.jwk-set-uri`. Add both to
`application.properties`, with the values that the sign-in service told you. (With the second one, Opsdesk can start before
the sign-in service does: it fetches the keys when the first token comes.)

**3. `SecurityConfig` checks tokens.** Build the chain for Opsdesk:

| What | Opsdesk |
|---|---|
| open to everyone | the approval pages, `/approvals/**` |
| everything else | needs a valid token |
| CSRF protection and sessions | none |
| the resource | the address that MCP clients call: `http://localhost:8080/mcp` |
| the authorization server | the issuer from the settings |
| the scopes | `incidents:read` and `incidents:write` |
| the name | `Opsdesk, Kaveri Cloud's incident desk` |
| tokens bound to TLS certificates | no |

The libraries are in `pom.xml` already (`spring-boot-starter-security` and `spring-boot-starter-oauth2-resource-server`).

Press **Check**. It runs Opsdesk with a stand-in for the sign-in service. It knocks without a token, follows the link in your
401 as a client does, and reads your document. Then it comes back with a token.
:::

:::step{type=try title="Try it: from a closed door to an answer"}
Start Opsdesk in the second terminal:

```bash run
rm -rf /tmp/opsdesk-shared && cd /workspace/06-oauth && mvn -q -o spring-boot:run
```

In the third terminal, be a client that knows only Opsdesk's address. Knock, and follow the link:

```bash run
cd /workspace/06-oauth
curl -s -i -X POST http://localhost:8080/mcp | grep -E '^HTTP|^WWW'
curl -s http://localhost:8080/.well-known/oauth-protected-resource | jq .
```

```text
HTTP/1.1 401
WWW-Authenticate: Bearer resource_metadata="http://localhost:8080/.well-known/oauth-protected-resource"
{
  "resource": "http://localhost:8080/mcp",
  "bearer_methods_supported": [
    "header"
  ],
  "tls_client_certificate_bound_access_tokens": false,
  "authorization_servers": [
    "http://localhost:9090"
  ],
  "scopes_supported": [
    "incidents:read",
    "incidents:write"
  ],
  "resource_name": "Opsdesk, Kaveri Cloud's incident desk"
}
```

The `resource` is the address we called, so the document counts. `token.sh` does the next step of the client: it signs in as the
assistant and asks for a token for Opsdesk. `modern.sh` sends the token that it finds in the variable `OPSDESK_TOKEN`:

```bash run
cd /workspace/06-oauth && export OPSDESK_TOKEN=$(bash token.sh)
bash modern.sh server/discover | jq -c '.result | {supportedVersions, serverInfo: ._meta["io.modelcontextprotocol/serverInfo"]}'
```

```text
{"supportedVersions":["2026-07-28"],"serverInfo":{"name":"opsdesk","version":"1.0.0"}}
```

A token lives for five minutes. When `modern.sh` shows a 401 later, get a new one with the same `export` line.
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
(`http://localhost:3000`) accepts tokens from the same sign-in service. Without an audience check, a token the
assistant got for the dashboard works at Opsdesk too; worse, a malicious server that receives a user's token could
replay it against Opsdesk (the "confused deputy" and "token passthrough" problems in the specification's security
guidance).

The fix has two halves. The client asks for a token **for a resource** (RFC 8707: `resource=http://localhost:8080/mcp`),
and the sign-in service writes that into the token's `aud` claim (the `audienceFromResource` customizer in `signin/`). A
**claim** is one entry of a token. Take a token apart: it has three parts with dots between them, and the middle one is JSON in
base64url:

```bash run
cd /workspace/06-oauth
claims() { jq -Rc 'split(".")[1] | gsub("-"; "+") | gsub("_"; "/") | @base64d | fromjson'; }
bash token.sh | claims
```

```text
{"sub":"assistant","aud":"http://localhost:8080/mcp","nbf":1798063703,"scope":["incidents:read"],"iss":"http://localhost:9090","exp":1798064003,"iat":1798063703,"jti":"b21f0b5e-ccfb-4a39-b57d-081d5b99e179"}
```

`sub` says who it is, `aud` for which service, `scope` what it allows, and `iss` who signed it. The times are seconds since 1970:
from `iat` to `exp` are 300 seconds, five minutes. The other half is yours: Opsdesk refuses any token whose `aud` is not Opsdesk.

Check yourself: Opsdesk itself calls the model gateway (for `summarise_incident`). Should it forward the engineer's token there?
(No. That is token passthrough: the gateway would accept a token meant for Opsdesk. A server that calls another service
gets its own token for that service.)
:::

:::step{type=task task=audience_check title="Your turn: tokens for Opsdesk only" file="06-oauth/src/main/resources/application.properties" line="50-53"}
A token for the dashboard has the right signature, the right issuer and time left. Opsdesk lets it in so far. Try it if you like:
the command is in the next step.

Spring checks the audience only if you tell it which one to expect. The setting stands next to the two you have,
`spring.security.oauth2.resourceserver.jwt.audiences`. Give it the value that a token for Opsdesk carries. You have just seen
one.

Press **Check**. It presents a dashboard token, a token with no audience, an expired one, and one signed with a key the
sign-in service never published, then a good one.
:::

:::step{type=try title="Try it: the right pass at the wrong gate"}
Restart Opsdesk in its terminal (**Ctrl+C**, then the same command):

```bash run
rm -rf /tmp/opsdesk-shared && cd /workspace/06-oauth && mvn -q -o spring-boot:run
```

Ask the sign-in service for a token for the dashboard, and take it to Opsdesk:

```bash run
cd /workspace/06-oauth
curl -s -i -X POST localhost:8080/mcp -H 'Content-Type: application/json' -H "Authorization: Bearer $(bash token.sh incidents:read http://localhost:3000)" -d '{}' | grep -E '^HTTP|^WWW'
```

```text
HTTP/1.1 401
WWW-Authenticate: Bearer error="invalid_token", error_description="An error occurred while attempting to decode the Jwt: The aud claim is not valid", error_uri="https://tools.ietf.org/html/rfc6750#section-3.1", resource_metadata="http://localhost:8080/.well-known/oauth-protected-resource"
```

The token is genuine, and Opsdesk says what is wrong with it: `The aud claim is not valid`. The link to the metadata is there
again, so the client can find out which token it needs.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
An MCP client has never heard of Opsdesk's sign-in service. How does it find it?
:::
- [ ] Somebody enters its address by hand in every client that uses Opsdesk
- [ ] Opsdesk takes the password itself and passes it on to the sign-in service
- [x] It follows the link in the 401 to a document that names the sign-in service
:::explain
That is what Protected Resource Metadata is for. The client checks that the document is about the address it called. Then it
uses the authorization server's own metadata to find its token endpoint, and identifies itself as the specification describes.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A token is signed by the right sign-in service, not expired, and has `aud` `http://localhost:3000`. Should Opsdesk accept
it?
:::
- [ ] Yes: the signature proves that the token is genuine and unchanged
- [x] No: it is genuine, but it was made for another service
- [ ] Only for the tools that do nothing but read
:::explain
A genuine pass for Paris does not open another gate. Without the audience check, any token from the company's sign-in
service would work everywhere, and one leaked token would open every service.
:::
:::

:::step{type=deep-dive title="Go deeper: OAuth for MCP in practice"}
- **People, not only programs.** The assistant here uses client credentials (a program signing in as itself). For an
  engineer using an assistant, clients use the authorization code flow with PKCE, in a browser; Opsdesk's side is the
  same: check the token.
- **Client registration.** Our sign-in service knows its client in advance (pre-registration). For clients nobody knows, the
  2026-07-28 revision wants Client ID Metadata Documents: the client's id is a web address with a document about it. Dynamic
  client registration, the older way, is deprecated and stays only for old clients and servers.
- **Short tokens, refresh elsewhere.** Five-minute tokens limit the damage of a leak; the client refreshes them with
  the sign-in service, never with Opsdesk.
- **`mcp-server-security`.** The Spring AI community project `mcp-security` packages these settings for MCP servers (and API
  keys). Knowing the plain Spring Security setup first makes it easy to read.
- **Behind a proxy.** Clients call the public address, for example `https://opsdesk.kaveri.cloud/mcp`. That address, not
  `localhost`, then belongs into `resource` and `audiences`.
- **HTTPS.** Tokens are bearer credentials: anyone holding one can use it until it expires. Outside localhost, only over
  TLS.
- **Spec and docs:** MCP specification 2026-07-28, "Authorization", "Authorization Server Discovery" and "Security best
  practices" (token passthrough, confused deputy); RFC 9728 (Protected Resource Metadata, section 3.3 for the `resource`
  rule); RFC 8707 (Resource Indicators); Spring Security, "OAuth 2.0 Resource Server JWT".
:::

:::step{type=recap}
You can now:

- describe MCP's OAuth roles: authorization server, client, resource server;
- make a Spring server a resource server, and serve Protected Resource Metadata from Spring Security;
- point every 401 to the metadata, and keep the metadata truthful, first of all its `resource`;
- validate signature, issuer, expiry and audience, and explain token passthrough and the confused deputy;
- get a token for a resource with RFC 8707's `resource` parameter.

Next, chapter 7: what each caller may do (scopes), and what each team may see.
:::
