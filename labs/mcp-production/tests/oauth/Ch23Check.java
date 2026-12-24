package com.opsdesk.check;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.regex.Pattern;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Chapter 6: Opsdesk as an OAuth resource server, with a fake sign-in service that signs tokens for the check. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.DEFINED_PORT)
class Ch23Check {

    static final int PORT = Ports.free();
    static final FakeAuth AUTH = new FakeAuth();
    static final String MCP = "http://localhost:8080/mcp";
    static final HttpClient HTTP = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();
    static final Pattern LINK = Pattern.compile("resource_metadata=\"([^\"]+)\"");
    static final JsonMapper JSON = JsonMapper.builder().build();

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry r) {
        r.add("server.port", () -> PORT);
        r.add("opsdesk.allowed-hosts", () -> "127.0.0.1:" + PORT + ",localhost:" + PORT);
        r.add("spring.security.oauth2.resourceserver.jwt.issuer-uri", AUTH::issuer);
        r.add("spring.security.oauth2.resourceserver.jwt.jwk-set-uri", AUTH::jwks);
    }

    @AfterAll
    static void stop() {
        AUTH.stop();
    }

    static final String DISCOVER = "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"server/discover\",\"params\":{\"_meta\":{"
            + "\"io.modelcontextprotocol/protocolVersion\":\"2026-07-28\",\"io.modelcontextprotocol/clientInfo\":{\"name\":\"check\",\"version\":\"1\"},"
            + "\"io.modelcontextprotocol/clientCapabilities\":{}}}}";

    static HttpResponse<String> discover(String token) throws Exception {
        var b = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + PORT + "/mcp")).timeout(Duration.ofSeconds(20))
                .header("Content-Type", "application/json").header("Accept", "application/json, text/event-stream")
                .header("MCP-Protocol-Version", "2026-07-28").header("Mcp-Method", "server/discover");
        if (token != null) b.header("Authorization", "Bearer " + token);
        return HTTP.send(b.POST(HttpRequest.BodyPublishers.ofString(DISCOVER)).build(), HttpResponse.BodyHandlers.ofString());
    }

    static HttpResponse<String> get(String url) throws Exception {
        return HTTP.send(HttpRequest.newBuilder(URI.create(url)).timeout(Duration.ofSeconds(20)).build(), HttpResponse.BodyHandlers.ofString());
    }

    static final List<String> READ = List.of("incidents:read");

    @Test
    void resourceMetadata() {
        R.task("resource_metadata", () -> {
            var good = discover(AUTH.token(MCP, READ, "check-engineer", 300));
            if (good.statusCode() != 200) {
                String said = good.headers().firstValue("WWW-Authenticate").orElse("");
                String why = good.body().contains("API key") ? "ApiKeyFilter still wants the shared key: delete ApiKeyFilter.java, tokens replace it."
                        : said.contains("aud claim") ? "a token that was made for " + MCP + " was refused because of its audience. Compare that address with "
                                + "the value of spring.security.oauth2.resourceserver.jwt.audiences."
                        : "a valid token from the sign-in service was refused. Require a JWT with oauth2ResourceServer(o -> o.jwt(...)).";
                R.fail("resource_metadata", why, "200", (good.statusCode() + " " + said + " " + good.body()).strip());
                return;
            }
            var none = discover(null);
            String www = none.headers().firstValue("WWW-Authenticate").orElse("");
            if (none.statusCode() != 401 || !www.contains("resource_metadata=") || !www.contains("/.well-known/oauth-protected-resource")) {
                R.fail("resource_metadata", "a request with no token must get 401, and its WWW-Authenticate must point to the protected resource "
                        + "metadata (Spring Security does it once protectedResourceMetadata is configured).",
                        "401, WWW-Authenticate: Bearer resource_metadata=\".../.well-known/oauth-protected-resource\"", none.statusCode() + " " + www);
                return;
            }
            // Spring opens a session only for a caller that would take a web page, as curl does (Accept: */*). So knock like that.
            var knock = HTTP.send(HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + PORT + "/mcp")).timeout(Duration.ofSeconds(20))
                    .POST(HttpRequest.BodyPublishers.noBody()).build(), HttpResponse.BodyHandlers.ofString());
            String cookie = knock.headers().firstValue("Set-Cookie").orElse("");
            if (!cookie.isEmpty()) {
                R.fail("resource_metadata", "the 401 sets a cookie: Spring still opens a session for every caller. Here each request brings its own token, so "
                        + "say that there are none: sessionCreationPolicy(SessionCreationPolicy.STATELESS).", "no Set-Cookie header", cookie);
                return;
            }
            // What a client does next (RFC 9728): follow the link, and use the document only if it is about the address it called.
            var link = LINK.matcher(www);
            String url = link.find() ? link.group(1) : "";
            var meta = get(url.isEmpty() ? "http://127.0.0.1:" + PORT + "/.well-known/oauth-protected-resource" : url);
            JsonNode m = meta.statusCode() == 200 && meta.body().startsWith("{") ? JSON.readTree(meta.body()) : JSON.createObjectNode();
            if (meta.statusCode() != 200) {
                R.fail("resource_metadata", "the 401 points to " + url + ", and that address does not answer with the metadata.", "200 and a JSON document",
                        meta.statusCode() + " " + meta.body());
                return;
            }
            String resource = m.path("resource").asString("");
            if (!resource.equals(MCP) && !resource.equals("http://127.0.0.1:" + PORT + "/mcp")) {
                R.fail("resource_metadata", "the 401 points to " + url + ", and the document there says that it is about " + resource + ". Clients call "
                        + MCP + ", and RFC 9728 tells them not to use a document about another address. Name the resource in the metadata.", MCP, resource);
                return;
            }
            if (!m.path("authorization_servers").toString().contains(AUTH.issuer())) {
                R.fail("resource_metadata", "the metadata must name the sign-in service in authorization_servers: use the issuer-uri setting "
                        + "(@Value), not a written address.", AUTH.issuer(), meta.statusCode() + " " + meta.body());
                return;
            }
            JsonNode scopes = m.path("scopes_supported");
            if (!scopes.toString().contains("\"incidents:read\"")) {
                R.fail("resource_metadata", "the metadata should name the scope that a client begins with, incidents:read (scope(...)).",
                        "scopes_supported: [incidents:read]", m.toString());
                return;
            }
            if (scopes.size() > 1) {
                R.fail("resource_metadata", "the metadata names more than the scope to begin with. A client asks for everything on this list, and the assistant, "
                        + "which may only read, would then get no token at all. Name incidents:read only.", "[incidents:read]", scopes.toString());
                return;
            }
            if (!m.path("resource_name").asString("").contains("Opsdesk")) {
                R.fail("resource_metadata", "the metadata has no name that a person can read. Give it the one from the table (resourceName).",
                        "Opsdesk, Kaveri Cloud's incident desk", m.path("resource_name").asString("(no resource_name)"));
                return;
            }
            if (m.path("tls_client_certificate_bound_access_tokens").asBoolean(false)) {
                R.fail("resource_metadata", "the metadata claims that tokens are bound to TLS certificates. Opsdesk does not do that, so say no: "
                        + "tlsClientCertificateBoundAccessTokens(false).", "false", m.toString());
                return;
            }
            var page = get("http://127.0.0.1:" + PORT + "/approvals/CHG-1");
            if (page.statusCode() != 200) {
                R.fail("resource_metadata", "the change manager opens the approval pages in a browser, without a token. Keep /approvals/** open.", "200",
                        String.valueOf(page.statusCode()));
                return;
            }
            int button = HTTP.send(HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + PORT + "/approvals/CHG-1/approve")).timeout(Duration.ofSeconds(20))
                    .POST(HttpRequest.BodyPublishers.noBody()).build(), HttpResponse.BodyHandlers.ofString()).statusCode();
            if (button == 401 || button == 403) {
                R.fail("resource_metadata", "the approval page opens, but its button is refused: Spring's CSRF protection is still on. Switch it off "
                        + "(csrf(c -> c.disable())).", "no 401 or 403", String.valueOf(button));
                return;
            }
            R.pass("resource_metadata", "No token: 401 with a link; the document there is about " + resource + " and names the sign-in service and the "
                    + "scope to begin with; a token from the sign-in service gets in.");
        });
    }

    @Test
    void audienceCheck() {
        R.task("audience_check", () -> {
            var cases = new LinkedHashMap<String, String>();
            cases.put("a token signed with a key the sign-in service never published", AUTH.forged(MCP, READ, "check-engineer"));
            cases.put("an expired token", AUTH.token(MCP, READ, "check-engineer", -120));
            cases.put("a token for the metrics dashboard (aud http://localhost:3000)", AUTH.token("http://localhost:3000", READ, "check-engineer", 300));
            cases.put("a token with no audience", AUTH.token(null, READ, "check-engineer", 300));
            for (var c : cases.entrySet()) {
                var r = discover(c.getValue());
                if (r.statusCode() != 401) {
                    R.fail("audience_check", c.getKey() + " got in. Only tokens signed by the sign-in service, still valid, and made for Opsdesk may. "
                            + "The audience is checked when spring.security.oauth2.resourceserver.jwt.audiences names it.", "401", String.valueOf(r.statusCode()));
                    return;
                }
            }
            if (discover(AUTH.token(MCP, READ, "check-engineer", 300)).statusCode() != 200) {
                R.fail("audience_check", "a good token, made for " + MCP + ", was refused. Compare it with the value of "
                        + "spring.security.oauth2.resourceserver.jwt.audiences.", "200", "401");
                return;
            }
            R.pass("audience_check", "Tokens for another service, with no audience, expired, or signed with an unknown key all get 401; a token "
                    + "made for Opsdesk gets in.");
        });
    }
}
