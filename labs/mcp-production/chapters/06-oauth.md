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

:::step{type=concept title="Opsdesk as an OAuth resource server" file="06-oauth/src/main/java/com/opsdesk/SecurityConfig.java" line="1-28"}
The roles, as MCP's authorization specification names them:

| Role | Here |
|---|---|
| authorization server | Kaveri Cloud's sign-in service, `http://localhost:9090` |
| client | the on-call assistant (it signs in with its own name and secret, called client credentials) |
| resource server | Opsdesk: it checks tokens, nothing else |

How does a client that has never seen Opsdesk learn where to sign in? With **Protected Resource Metadata** (RFC 9728), a small
JSON document. Signing in is optional in MCP, but a server that asks for tokens must publish this document:

1. The client calls `http://localhost:8080/mcp` without a token and gets **401** with
   `WWW-Authenticate: Bearer resource_metadata="http://localhost:8080/.well-known/oauth-protected-resource"`.
2. It follows that link. The document names the **resource** it is about, the **authorization servers** to sign in at, and the
   **scopes** to begin with. A scope is a name for what a token allows, like `incidents:read`.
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
add tokens by itself. The change manager's approval pages (`/approvals/**`) stay open in this course. They need a sign-in for the browser, and
the release checklist in chapter 11 has this on its list of open points.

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
5. `scope` names the scope to **begin with**, and nothing more. When the 401 names no scope, as here, MCP tells a client to ask for
   **every** scope on this list. The dashboard has another one, for deleting numbers. It is not on the list, so nobody asks for it
   without need. MCP's security guide puts "Publishing all possible scopes" first in its list of common mistakes.
:::

:::step{type=task task=resource_metadata title="Your turn: a resource server" file="06-oauth/src/main/java/com/opsdesk/SecurityConfig.java" line="16-28"}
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
| the scope to begin with | `incidents:read` |
| the name | `Opsdesk, Kaveri Cloud's incident desk` |
| tokens bound to TLS certificates | no |

The libraries are in `pom.xml` already (`spring-boot-starter-security` and `spring-boot-starter-oauth2-resource-server`), and the
imports that you need are at the top of `SecurityConfig.java`.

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
    "incidents:read"
  ],
  "resource_name": "Opsdesk, Kaveri Cloud's incident desk"
}
```

The `resource` is the address we called, so the document counts, and it sends us to the sign-in service. Go on by hand. Ask there
where the tokens come from. Then be the assistant, with its name and secret, and ask for one. Ask a second time for more than the
assistant may have:

```bash run
SIGNIN=$(curl -s http://localhost:8080/.well-known/oauth-protected-resource | jq -r '.authorization_servers[0]')
TOKENS=$(curl -s $SIGNIN/.well-known/oauth-authorization-server | jq -r .token_endpoint)
echo "tokens come from $TOKENS"
ask() {
  curl -s -u assistant:lab-only-assistant-secret $TOKENS -d grant_type=client_credentials -d "scope=$1" -d resource=http://localhost:8080/mcp |
    jq -c 'if .access_token then .access_token |= .[:20] + "..." else . end'
}
ask "incidents:read"
ask "incidents:read incidents:write"
```

```text
tokens come from http://localhost:9090/oauth2/token
{"access_token":"eyJraWQiOiJiYzJhYjA1...","scope":"incidents:read","token_type":"Bearer","expires_in":299}
{"error":"invalid_scope"}
```

The first answer is a token (we cut it short), with its scope and its lifetime in seconds. The second is the reason for your short
list of scopes. From this sign-in service, a client that asks for more than it may have gets **no token at all**, not a smaller one. (Another
service may give the smaller one. The rules allow both.) With `incidents:write` on
the list, every client without another hint would ask for both, and the assistant would stand outside.

`token.sh` is the first of these two requests as a script. `modern.sh` sends the token that it finds in the variable
`OPSDESK_TOKEN`:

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
assistant got for the dashboard works at Opsdesk too. And whoever breaks into the dashboard can take the tokens that arrive there
and use them at Opsdesk.

MCP's security guide names two more mistakes with tokens. Their names sound alike, so here they are side by side:

| Mistake | What goes wrong | The rule |
|---|---|---|
| **token passthrough** | a server hands the token that it received on to the next system. That system cannot tell the server from its caller, and its logs name the wrong one | a server gets a token of its own for every system that it calls |
| **confused deputy** | a server with rights of its own is tricked into using them for somebody else. In MCP: a server signs in at another company **for** its users, always under the same name. A user agreed to that name once, and the other company does not ask again. Now an attacker's program comes through the same server, and nobody asks the user | such a server asks the user itself, for every new program, before it sends them on |

Opsdesk signs in nowhere for its users, so the second one cannot happen here. Remember the name for the day when a server of yours does.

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
the command is in the next step. You will see **400**, and that is not a refusal at the door. The token was accepted, and only then
did Opsdesk look at the message, `{}`, and find nothing in it. A refused token gives 401.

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

**And with a real sign-in service?** Kaveri Cloud's is a small program in your folder. At work it will be Microsoft Entra ID, Auth0,
Keycloak or another one. Opsdesk needs no new code for it, because your three settings name it. Open
`https://<its address>/.well-known/openid-configuration` in a browser, and copy `issuer` and `jwks_uri` from there, letter by letter.
What differs is how such a service fills `aud`:

| Service | `aud` in a token for Opsdesk |
|---|---|
| Keycloak | it does not look at `resource`, unless you start it with `--features=resource-indicators` (still experimental there) and write Opsdesk's address into the attribute `resource_url` of Opsdesk's client. Without that, give the scope an **Audience** mapper with Opsdesk's address |
| Auth0 | it has a parameter of its own, `audience`. It takes `resource` too, once you switch on the "Resource Parameter Compatibility Profile" in its settings, when a **person** signs in. For a program's token (client credentials) use `audience` |
| Amazon Cognito | the address from `resource`, as here, but only when a **person** signs in on Cognito's own page. A program's token (client credentials) cannot be made for a resource |
| Microsoft Entra ID | in its v2.0 tokens always the client ID of Opsdesk's registration there, not Opsdesk's address. So this ID goes into `audiences`. The scopes stand in the claim `scp`, which Spring reads as well |

So get one real token first, take it apart as you did above, and only then write `audiences`. (This is for your own project: the lab
machine cannot reach these services.)
:::

:::step{type=try title="Try it: a person signs in" file="06-oauth/person.sh" line="17-65"}
So far a program signed in, with a secret of its own. Most people meet Opsdesk through an assistant on their own computer, in an
editor or a chat program. Such an assistant cannot keep a secret: everybody who installs the program could read it there. And it must
never see the person's password.

For this, OAuth has the **authorization code flow**. The assistant opens the browser, and the person signs in on the sign-in service's
own page. Then the browser comes back to the assistant with a **code**, and the assistant changes the code into a token. The code
travels in the browser's address, where other programs on the computer may read it. So MCP asks every client for one more protection,
**PKCE** (Proof Key for Code Exchange, spoken "pixy"):

| Part | What it is | Who sees it |
|---|---|---|
| verifier | a long random text, new for every sign-in | the assistant keeps it to itself |
| challenge | the SHA-256 of the verifier | goes out in the browser's address: anybody may see it |
| code | proof that the person has signed in. It works once, for a few minutes | comes back in the browser's address |
| the verifier again | goes with the code, straight to the sign-in service, which computes its SHA-256 and compares | only the sign-in service |

Nobody can compute the verifier from the challenge. So the code alone is worth nothing. Our sign-in service knows such an assistant,
`laptop-assistant`, and one person, Meera, an engineer in the payments team. There is no browser in the lab machine, so the script
`person.sh` plays both the assistant and Meera's browser. It shows the steps, and it follows the link from the 401 as you did:

```bash run
cd /workspace/06-oauth && export OPSDESK_TOKEN=$(bash person.sh)
claims() { jq -Rc 'split(".")[1] | gsub("-"; "+") | gsub("_"; "/") | @base64d | fromjson'; }
claims <<< "$OPSDESK_TOKEN" | jq -c '{sub, aud, scope}'
bash modern.sh tools/call '{"name":"search_incidents","arguments":{"service":"CHECKOUT"}}' search_incidents | jq -r '.result.content[0].text'
```

```text
1. Opsdesk answers 401, and its document sends the assistant to http://localhost:9090. The assistant will ask for incidents:read.
2. The assistant makes up the verifier and keeps it to itself. The challenge is its SHA-256: AufrG673V7_zKI1edO8kTmNM-SHO_FExYEK0Fcehhck
3. It opens the browser: http://localhost:9090/oauth2/authorize?response_type=code&client_id=laptop-assistant&scope=incidents:read&state=55Jc4aRyc3Ob&code_challenge=AufrG673V7_zKI1edO8kTmNM-SHO_FExYEK0Fcehhck&code_challenge_method=S256&resource=http://localhost:8080/mcp&redirect_uri=http://127.0.0.1:7777/callback
   The sign-in service shows its own login page. Meera types her password there, and nowhere else.
4. The browser comes back: http://127.0.0.1:7777/callback?code=Sez_JMwAmol7...&state=55Jc4aRyc3Ob
5. The assistant sends the code and the verifier, and gets a token for incidents:read.
{"sub":"meera","aud":"http://localhost:8080/mcp","scope":["incidents:read"]}
INC-2041 SEV2 open: Card payments time out for some shops (team payments, since 2026-12-03T09:12)
INC-2043 SEV3 acknowledged: Coupon codes rejected on the mobile app (team growth, since 2026-12-03T10:40)
```

Look at the long address in step 3: the challenge is in it, the verifier is not. The `state` is a random text too. The assistant
compares it when the browser comes back, so that it does not take the answer to somebody else's sign-in.

`sub` is `meera` now, and no longer `assistant`. Opsdesk knows which person is asking, and you changed nothing for it: Opsdesk checks a
token, however its owner came by it. Now somebody else reads the code on its way back, and is faster than the assistant:

```bash run
cd /workspace/06-oauth && bash person.sh thief 2>&1 | tail -2
```

```text
4. The browser comes back: http://127.0.0.1:7777/callback?code=NIJzQxZP7crU...&state=mEWXXQbhlxRA
5. A thief has the code, but not the verifier. The answer: {"error":"invalid_grant"}
```

The code was genuine. Without the verifier the sign-in service gives nothing for it.
:::

:::step{type=try title="Try it: an assistant that nobody knows" file="06-oauth/signin/src/main/java/com/kaveri/signin/ClientDocuments.java" line="60-82"}
How did the sign-in service know `laptop-assistant`? Somebody wrote it into its settings, together with the one address that its codes
may go to (`signin/src/main/resources/application.properties`, lines 12 to 17). This is called **pre-registration**. It works as long as
Kaveri Cloud knows every assistant, and nobody knows them all.

So MCP has **Client ID Metadata Documents**. The maker of an assistant puts a small file on the web, and the address of this file **is** the
client's id. Be such a maker. In a fourth terminal, write the file, and serve it with the small web server that comes with Java:

```bash run
mkdir -p /tmp/notes && cat > /tmp/notes/client.json <<'JSON'
{
  "client_id": "http://localhost:9091/client.json",
  "client_name": "Notes for engineers",
  "redirect_uris": ["http://127.0.0.1:7777/callback"],
  "token_endpoint_auth_method": "none"
}
JSON
jwebserver -p 9091 -d /tmp/notes
```

The file says who the client is, what it is called, and where its codes may go. `none` means that it has no secret. (The specification wants an
address with `https`. The lab's sign-in service makes one exception, for `http://localhost:9091/`.)

A sign-in service that takes such clients says so in its own document. Ask ours, in the third terminal. Then let Meera sign in once more,
now for an assistant that nobody has registered:

```bash run
cd /workspace/06-oauth
curl -s localhost:9090/.well-known/oauth-authorization-server | jq -c '{code_challenge_methods_supported, client_id_metadata_document_supported}'
CLIENT_ID=http://localhost:9091/client.json bash person.sh > /dev/null
```

```text
{"code_challenge_methods_supported":["S256"],"client_id_metadata_document_supported":true}
1. Opsdesk answers 401, and its document sends the assistant to http://localhost:9090. The assistant will ask for incidents:read.
2. The assistant makes up the verifier and keeps it to itself. The challenge is its SHA-256: G8OBlKzTJXatqciZn5HwIUXY8cDYC2fBLnmlmV_onJ0
3. It opens the browser: http://localhost:9090/oauth2/authorize?response_type=code&client_id=http://localhost:9091/client.json&scope=incidents:read&state=so4jfqzW9A2Q&code_challenge=G8OBlKzTJXatqciZn5HwIUXY8cDYC2fBLnmlmV_onJ0&code_challenge_method=S256&resource=http://localhost:8080/mcp&redirect_uri=http://127.0.0.1:7777/callback
   The sign-in service shows its own login page. Meera types her password there, and nowhere else.
   It asks her: A program that calls itself "Notes for engineers" asks for incidents:read in your name, meera. Its file: http://localhost:9091/client.json. The code goes to: 127.0.0.1, your own computer. Say yes only if you have just started this program yourself. Meera says yes.
4. The browser comes back: http://127.0.0.1:7777/callback?code=gHBpApZrP5lA...&state=so4jfqzW9A2Q
5. The assistant sends the code and the verifier, and gets a token for incidents:read.
```

It worked, and nobody had to write anything into any settings. The fourth terminal shows how: the sign-in service has fetched your file. (It did so
six times. A real one keeps the file for a while.)

After the login comes a new question, once for each file, and again when the file has changed. Anybody can write a file, with any name in it.
So the page shows what cannot be a lie: where the file lies, and which computer gets the code.

(The first line of the output has a second entry. `S256` is the SHA-256 of PKCE. A client must stop when a sign-in service does not list it.)

Now two tricks. First copy the file to another address. Then change the address for the codes in it:

```bash run
cd /workspace/06-oauth
cp /tmp/notes/client.json /tmp/notes/copy.json
CLIENT_ID=http://localhost:9091/copy.json bash person.sh 2>&1 | tail -1
sed -i 's#/callback#/elsewhere#' /tmp/notes/client.json
CLIENT_ID=http://localhost:9091/client.json bash person.sh 2>&1 | tail -1
```

```text
   The sign-in service refuses, and sends the browser nowhere: [invalid_request] OAuth 2.0 Parameter: client_id
   The sign-in service refuses, and sends the browser nowhere: [invalid_request] OAuth 2.0 Parameter: redirect_uri
```

A sign-in service reports most mistakes to the assistant: it sends the browser back there, with an `error` in the address. Not these two. Here
it does not trust the address, so the browser goes nowhere.

These are the rules. Spring's sign-in service does not know such files yet, so `ClientDocuments.java` has them:

| What the sign-in service checks | What it stops |
|---|---|
| the `client_id` in the file is exactly the address that it fetched | a copy of somebody else's file |
| the address for the code is in `redirect_uris` | a stranger who uses this assistant's id, and wants the code for himself |
| the file's address begins with `https`, and does not lead into the company's own network | a stranger who lets the sign-in service open pages that he cannot reach himself (server-side request forgery, SSRF) |
| the person says yes | a program that the person has not started |

Stop the web server with **Ctrl+C**. (There is also an older way, **Dynamic Client Registration**: a client registers itself with a request. It is
deprecated since the 2026-07-28 revision.)

Check yourself: a bad program on Meera's own computer uses the id of the genuine assistant. Which of the first three rules stops it? (None. The file
is genuine, and the code goes to 127.0.0.1, where any program on her computer can wait for it. MCP's specification says that these documents
cannot prevent this. That is why the page warns her.)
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
- **Short tokens, refresh elsewhere.** Five-minute tokens limit the damage of a leak; the client refreshes them with
  the sign-in service, never with Opsdesk.
- **Sign-in managed by the company.** People at Kaveri Cloud also use MCP servers of other companies, each with a sign-in service of its
  own. With MCP's extension **Enterprise-Managed Authorization** they do not have to say yes at every one of them. The assistant asks the
  **company's** sign-in service for a signed note: this is Meera, and she may use that server. The server's own sign-in service takes
  the note, and gives an access token for it. So the company decides in one place who may use what.
- **`mcp-server-security`.** The Spring AI community project `mcp-security` packages these settings for MCP servers (and API
  keys). Knowing the plain Spring Security setup first makes it easy to read.
- **HTTPS.** Tokens are bearer credentials: anyone holding one can use it until it expires. Outside localhost, only over TLS. In chapter 11
  Opsdesk gets a public address with HTTPS.
- **Spec and docs:** MCP specification 2026-07-28, "Authorization" ("Scope Selection Strategy" for the short list), "Authorization
  Server Discovery", "Client Registration", "Security Considerations" and "Security best practices" (token passthrough, confused deputy,
  scope minimization); RFC 9728 (Protected Resource Metadata, section 3.3 for the `resource` rule); RFC 8707 (Resource Indicators); RFC
  7636 (PKCE); the IETF draft "OAuth Client ID Metadata Document"; Spring Security, "OAuth 2.0 Resource Server JWT".
:::

:::step{type=recap}
You can now:

- describe MCP's OAuth roles: authorization server, client, resource server;
- make a Spring server a resource server, and serve Protected Resource Metadata from Spring Security;
- point every 401 to the metadata, and keep the metadata truthful: its `resource`, and only the scope to begin with;
- validate signature, issuer, expiry and audience, and explain token passthrough and the confused deputy;
- follow the link from a 401 by hand, and get a token for a resource with RFC 8707's `resource` parameter;
- explain how a person signs in for an assistant with a code and PKCE;
- sign in with an assistant that nobody has registered, and say which rules make that safe, and what they cannot stop.

Next, chapter 7: what each caller may do (scopes), and what each team may see.
:::
